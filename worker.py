import argparse
import json
import re
import requests
import zmq
from bs4 import BeautifulSoup, Tag
from collections import deque
from requests.exceptions import HTTPError, ConnectTimeout

from utils import EMAIL_RE, absolutise

CTX = zmq.Context()

TASK_PORT = 5557  #match sa masters
RES_PORT = 5558


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--master", required=True, help="Master IP/hostname")
    args = ap.parse_args()

    task_sock = CTX.socket(zmq.PULL)
    task_sock.connect(f"tcp://{args.master}:{TASK_PORT}")

    res_sock = CTX.socket(zmq.PUSH)
    res_sock.connect(f"tcp://{args.master}:{RES_PORT}")

    poller = zmq.Poller()
    poller.register(task_sock, zmq.POLLIN)

    task_queue = deque()
    stopped = False
    ctr = 0
    max_ctr = 10

    while True:
        socks = dict(poller.poll(timeout=1000)) #set to 1000 so 1 second, basically ends in 10 seconds if no more tasks

        if task_sock in socks: 
            while True:
                try: #add a queueing system so that the cmd = stop requests won't get buried
                    task = task_sock.recv_json(flags=zmq.NOBLOCK) #get all messages without blocking
                    if task["cmd"] == "stop":
                        print(f"[WORKER] Stop received, exiting.")
                        stopped = True
                        break
                    
                    task_queue.append(task) # add task to queue
                    ctr = 0 #reset
                except:
                    break

        if stopped:
            break

        elif task_queue:
            task = task_queue.popleft() #popleft so FIFO
            url = task["url"]

            try:
                emails, links = scrape_one(url)
            except HTTPError:
                emails, links = [], [] # skip since URL is unavailable or not found
            except ConnectTimeout:
                print(f"[WORKER] Timeout on {url} - retrying...")
                try:
                    emails, links = scrape_one(url)
                except Exception as exc:
                    emails, links = [], []
                    print(f"[WORKER] Failed after retry on {url}: {exc!r}")
            except Exception as exc:
                emails, links = [], []
                print(f"[WORKER] Error on {url}: {exc!r}")

            res_sock.send_json(
                {
                    "cmd": "result",
                    "url": url,
                    "emails": emails,
                    "links": links,
                }
            )

            if emails:
                print(f"[WORKER] Emails found on {url}:")
                for record in emails:
                    print(f"    - {record['email']} (name: {record['name']})")

        else:
            ctr += 1
            if ctr >= max_ctr: #no more tasks within 10 seconds so end
                print("[WORKER] 10 seconds passed... Stop received, exiting.")
                break

def decode_cloudflare(encoded: str) -> str:
    key = int(encoded[:2], 16) 
    characters = []
    for i in range(2, len(encoded), 2):
        pair = int(encoded[i:i+2], 16)
        decode_XOR = pair ^ key # XOR with the key to decode
        characters.append(chr(decode_XOR)) # add to list of characters
    decoded_email = ''.join(characters) 
    return decoded_email

def extract_emails(soup: BeautifulSoup, url: str) -> list:
    URL_CODES = {       #Common College Abbreviations from URL
        'cos': 'College of Science',
        'ccs': 'College of Computer Studies',
        'rvrcob': 'Ramon V. del Rosario College of Business',
        'gcoe': 'Gokongwei College of Engineering',
        'cla': 'College of Liberal Arts',
        'bagced': 'Br. Andrew Gonzalez College of Education',
        'soe': 'School of Economics',
        'tdsol': 'DLSU Tanada-Diokno School of Law'
    }
    KEYWORDS = ['department', 'college', 'office', 'school'] #Possible contact information
    results = []
    list_of_emails = []

    # Loop through all protected email spans
    for span in soup.select("span.__cf_email__"):
        encoded = span.get("data-cfemail")
        if not encoded:
            continue

        duplicate_email = True
        try:
            email = decode_cloudflare(encoded)
            if email not in list_of_emails:
                list_of_emails.append(email)
                duplicate_email = False
        except Exception:
            continue

        if duplicate_email:
            continue #skip

        associated_name = None
        parts = url.strip('/').split('/')
        for part in parts:
            part_lower = part.lower()
            if part_lower in URL_CODES:
                associated_name = URL_CODES[part_lower]

        nearest_strongs = []
        if not associated_name:
            for elem in span.previous_elements: #find elements that are in Bold since it may provide clue on associated name
                if isinstance(elem, Tag) and elem.name == "strong":
                    nearest_strongs.append(elem)
                if len(nearest_strongs) == 3: #only 3 nearest ones
                    break

            for s in nearest_strongs:
                text = s.get_text(strip=True).lower()
                if text.startswith("office hours"):
                    continue #One keyword includes "Office" so exclude if Office Hours
                if any(keyword in text for keyword in KEYWORDS):
                    associated_name = s.get_text(strip=True)
                    break

        if not associated_name: #Last resort, use the username part in email
            username = email.split('@')[0]
            parts = username.split('.')
            capital = [part.capitalize() for part in parts]
            associated_name = ' '.join(capital)

        results.append({"email": email, "name": associated_name, "url": url})
        
    return results

def scrape_one(url: str):
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    email_records = extract_emails(soup, url)

    # harvest new links
    links = set()
    for a in soup.find_all("a", href=True):
        absu = absolutise(url, a["href"])
        if absu:
            links.add(absu)

    return email_records, list(links)

if __name__ == "__main__":
    main()
