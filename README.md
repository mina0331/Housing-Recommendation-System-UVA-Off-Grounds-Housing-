# Housing Recommender Agent 

This repo can connect to PostgreSQL without waiting for the rest of Airflow to be set up.

## PostgreSQL Only

1. Start just the Postgres container:
   `docker compose -f airflow/docker-compose.yml up -d postgres`
2. Install app dependencies:
   `pip install -r requirements.txt`
3. Initialize the database schema:
   `python init_db.py`
4. Start the Flask app:
   `python app.py`
5. Verify the app can reach Postgres:
   Open `http://127.0.0.1:5000/health/db`

## Connection Settings

The app reads PostgreSQL settings from environment variables in this order:

- `DATABASE_URL`
- `SQLALCHEMY_DATABASE_URI`
- `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`

When using the included Docker setup, the app reads `airflow/.env` automatically.
