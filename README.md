# Housing Recommender Agent

This project is a Flask-based housing recommendation app backed by PostgreSQL.

Right now the practical setup path is:
- connect PostgreSQL
- initialize the schema
- run the Flask app locally

Apache Airflow files are in the repo, but that pipeline setup is still in progress and is not required to get the database connected or the app running.

## Current App Capabilities

- PostgreSQL-backed storage for properties, listings, policies, amenities, and derived listing features
- Flask routes for browsing listings and running recommendation flows
- JSON endpoints for listing and amenity data
- A database health check at `/health/db`

## Project Structure

- [app.py](/Users/sominahn/housing-rec-app/app.py): Flask app and recommendation routes
- [model.py](/Users/sominahn/housing-rec-app/model.py): PostgreSQL connection setup
- [init_db.py](/Users/sominahn/housing-rec-app/init_db.py): schema initialization script
- [airflow/docker-compose.yml](/Users/sominahn/housing-rec-app/airflow/docker-compose.yml): Docker services, including PostgreSQL
- [airflow/include/recommendation](/Users/sominahn/housing-rec-app/airflow/include/recommendation): recommendation logic

## Database Schema

The current schema created by `init_db.py` includes:

- `public.property`
- `public.listing`
- `public.policy`
- `public.property_amenity`
- `public.listing_features`

These tables support both cleaned housing data storage and recommendation feature generation.

## PostgreSQL-Only Setup

If you only want PostgreSQL connected and do not want to run the Airflow pipeline yet, use this flow.

### 1. Start only PostgreSQL

```bash
docker compose -f airflow/docker-compose.yml up -d postgres
```

The included Docker setup exposes PostgreSQL on local port `5433`.

### 2. Configure environment variables

You can copy values from [.env.example](/Users/sominahn/housing-rec-app/.env.example).

Supported variables:
- `DATABASE_URL`
- `SQLALCHEMY_DATABASE_URI`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_HOST`
- `POSTGRES_PORT`
- `POSTGRES_DB`
- `OPENAI_API_KEY`
- `OLLAMA_MODEL`
- `OLLAMA_BASE_URL`

If `DATABASE_URL` is not set, the app builds the connection string from the `POSTGRES_*` variables.

Example local values:

```env
POSTGRES_DB=housing_rec
POSTGRES_USER=airflow_housing
POSTGRES_PASSWORD=housing_rec_AI
POSTGRES_HOST=localhost
POSTGRES_PORT=5433
```

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
```

If `psycopg2-binary` fails to build on your machine, that is usually a local package/toolchain issue rather than an app issue.

### 4. Initialize the schema

```bash
python init_db.py
```

This creates the current PostgreSQL tables used by the app.

### 5. Start the Flask app

```bash
python app.py
```

### 6. Verify the database connection

Open:

```text
http://127.0.0.1:5000/health/db
```

If the connection is working, the route returns a JSON response with `status: ok`.

## Local LLM Setup With Ollama

The chat-style LLM helpers in `airflow/llm` can run in three modes:

- OpenAI API if `OPENAI_API_KEY` is set
- Ollama if `OLLAMA_MODEL` is set
- heuristic fallback if neither is available

### Install Ollama on macOS

```bash
brew install --cask ollama
```

If you do not use Homebrew, install it from [ollama.com/download](https://ollama.com/download).

### Start Ollama

```bash
ollama serve
```

### Pull a local model

```bash
ollama pull llama3.1:8b
```

### Configure the app to use Ollama

```bash
export OLLAMA_MODEL=llama3.1:8b
export OLLAMA_BASE_URL=http://localhost:11434
```

If `OPENAI_API_KEY` is not set and `OLLAMA_MODEL` is set, the app will use Ollama automatically.

## App Routes

Useful routes in the current app:

- `/`: browse page
- `/recommendation`: recommendation form
- `/results`: recommendation results
- `/api/listings`: listing data API
- `/api/property-amenities`: property amenity API
- `/health/db`: database connectivity check

## Airflow Status

The repository includes Airflow DAGs, extract/transform/load modules, and Docker config under [airflow](/Users/sominahn/housing-rec-app/airflow), but that part of the project is still being set up.

For now:
- PostgreSQL setup works independently
- Flask app development can continue independently
- no Airflow run is required just to connect the database

## Quick Start

```bash
docker compose -f airflow/docker-compose.yml up -d postgres
pip install -r requirements.txt
python init_db.py
python app.py
```
