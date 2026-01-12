#  Build:
#     docker build -t dlsu-scraper:latest .
#
#  Run examples:
#     # master
#     docker run --rm --name master \
#       -p 5557:5557 -p 5558:5558 \
#       dlsu-scraper python master.py \
#         --url https://www.dlsu.edu.ph --minutes 3 --nodes 3
#
#     # worker (start on ANY host that can reach the master)
#     docker run --rm dlsu-scraper \
#       python worker.py --master <MASTER_IP>


FROM python:3.12-slim

#defaults
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

#build
RUN apt-get update -qq && \
    apt-get install -y --no-install-recommends \
        build-essential \
        libxml2-dev \
        libxslt1-dev && \
    rm -rf /var/lib/apt/lists/*

#python reqs
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

#sources
COPY . .

#match masters
EXPOSE 5557 5558

#ENTRYPOINT ["python"]
#CMD ["master.py"]
