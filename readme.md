## HOW TO RUN THE PROGRAM:

1. Clone the repository or download all files
```sh
    git clone rep
```
```sh
    cd dlsu-scraper
```

2. Build the Docker Containers
```sh
    docker compose build
```
or
```sh
    docker build -t dlsu-scraper:latest
```

3. Run the Docker Containers
```sh
    MINUTES=X WORKERS=Y docker compose up --scale worker=Y
```
Replace X and Y with the preferred values
Ex: MINUTES=2 WORKERS=5 docker compose up --scale worker=5
- This launched 5 worker nodes and runs the scraper for 2 minutes

3. Retrieve the Output Files
```sh
    docker cp dlsu-scraper-master-1:/app/emails.csv .
```
```sh
    docker cp dlsu-scraper-master-1:/app/scrape_stats.txt .
```
where "dlsu-scraper" may vary depending on the configuration

4. Stop the Containers
```sh
    docker compose down
```

