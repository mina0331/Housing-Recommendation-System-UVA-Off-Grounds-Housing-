FROM apache/airflow:3.2.0

USER root

COPY airflow/requirements.txt /tmp/requirements.txt
COPY init_db.py model.py /opt/airflow/app/

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libglib2.0-0 \
        libnspr4 \
        libnss3 \
        libatk1.0-0 \
        libatk-bridge2.0-0 \
        libdbus-1-3 \
        libcups2 \
        libxcb1 \
        libxkbcommon0 \
        libatspi2.0-0 \
        libx11-6 \
        libxcomposite1 \
        libxdamage1 \
        libxext6 \
        libxfixes3 \
        libxrandr2 \
        libgbm1 \
        libcairo2 \
        libpango-1.0-0 \
        libasound2 \
    && rm -rf /var/lib/apt/lists/*

USER airflow

RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && playwright install chromium
