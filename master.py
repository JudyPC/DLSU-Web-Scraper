import argparse
import csv
import json
import time
import zmq
from urllib.parse import urlparse

from utils import EMAIL_RE, absolutise, allowed

CTX = zmq.Context()

TASK_PORT = 5557  # PUSH: master → workers
RES_PORT = 5558   # PULL: workers → master


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--minutes", type=int, default=1)
    ap.add_argument("--nodes", type=int, default=2)
    args = ap.parse_args()

    deadline = time.time() + args.minutes * 60

    #zeromq sockets
    task_sock = CTX.socket(zmq.PUSH)
    task_sock.bind(f"tcp://*:{TASK_PORT}")

    res_sock = CTX.socket(zmq.PULL)
    res_sock.bind(f"tcp://*:{RES_PORT}")

    #crawl state
    frontier = {args.url}
    visited = set()
    emails: dict[str, dict] = {}  # email → {name, url}
    scraped_pages = 0

    #seed tasks
    for url in frontier:
        task_sock.send_json({"cmd": "scrape", "url": url})

    frontier.clear()

    print(f"[MASTER] Running until {time.ctime(deadline)}…")
    poller = zmq.Poller()
    poller.register(res_sock, zmq.POLLIN)

    newtime = time.time()
    next_minute = int(deadline) // 60
    while newtime < deadline:
        remaining_time = max(0, int((deadline - time.time()) * 1000))
        max_time = min(100, remaining_time) #keeps checking for deadline
        socks = dict(poller.poll(timeout=max_time)) # handle worker replies 
        
        if res_sock in socks: 
            msg = res_sock.recv_json()
            if msg["cmd"] == "result":
                scraped_pages += 1
                visited.add(msg["url"])

                # merge new emails
                for e in msg["emails"]:
                    if e["email"] not in emails:
                        emails[e["email"]] = e

                # enqueue fresh links
                for link in msg["links"]:
                    if link not in visited:
                        frontier.add(link)

            # push any queued URLs out to workers
            while frontier:
                task_sock.send_json({"cmd": "scrape", "url": frontier.pop()})

        #print every minute para di magtimeout
        time_left = int(deadline - time.time()) #keep checking if minute passed or not
        minutes_left = time_left // 60
        seconds_left = time_left % 60

        if minutes_left < next_minute:
            next_minute = minutes_left
            print(f"[MASTER] {minutes_left} minute(s) {seconds_left} second(s) remaining...")
        
        newtime = time.time()    
        

    #broadcast stop signal
    print(f"[MASTER] Time budget exhausted. Signalling workers to quit…")
    for i in range(args.nodes):
        print(f"[MASTER] Sending stop to worker {i+1}")
        task_sock.send_json({"cmd": "stop"})

    write_outputs(args.url, scraped_pages, emails)
    print("[MASTER] Done. See emails.csv and scrape_stats.txt.")

def write_outputs(seed_url: str, pages: int, emails: dict[str, dict]):
    with open("emails.csv", "w", newline="", encoding="utf-8") as fp:
        wr = csv.writer(fp)
        wr.writerow(["Email", "Associated Name", "Context URL"])
        for rec in emails.values():
            wr.writerow([rec["email"], rec["name"], rec["url"]])

    with open("scrape_stats.txt", "w", encoding="utf-8") as fp:
        fp.write(f"Seed Url:    {seed_url}\n")
        fp.write(f"Pages Scraped:   {pages}\n")
        fp.write(f"Number of Emails Found:  {len(emails)}\n")


if __name__ == "__main__":
    main()
