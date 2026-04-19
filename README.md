# 🏠 Housing Recommender Agent

This project builds an end-to-end **data pipeline + recommendation system** for housing listings.

It combines:
- **PostgreSQL (Docker)** → structured data storage  
- **Apache Airflow (Docker)** → ETL pipeline orchestration  
- **Python (local)** → data processing + feature engineering  
- **Flask** → API layer for accessing data  

---

# 🚀 System Overview (Step-by-Step)

This project follows a standard **data engineering pipeline architecture**:

---

## 1. Extract (Scraping)

Housing data is collected from external sources (e.g., UVA housing site).

Typical raw data includes:
- property names  
- listings (price, bedrooms, sqft)  
- amenities  
- policies (fees, utilities, etc.)  

---

## 2. Transform (Cleaning & Structuring)

Raw data is cleaned using **pandas**.

Key steps:
- normalize column names  
- handle missing values  
- extract structured fields (price, frequency, etc.)  
- deduplicate records  

---

## 3. Load (PostgreSQL)

Cleaned data is inserted into a relational database using:

```
upsert_dataframe(...)
```

Behavior:
- inserts new rows  
- updates existing rows when possible  
- skips duplicates (`ON CONFLICT DO NOTHING`) when no updates are possible  

---

## 4. Orchestration (Airflow DAG)

The ETL pipeline is managed by an Airflow DAG:

```
housing_pipeline
```

Responsibilities:
- schedules pipeline runs  
- executes extract → transform → load  
- handles retries and failures  

---

## 5. Storage Layer (Database Schema)

The database is normalized into:

### `property`
Stores general property-level information.

### `listing`
Stores unit-level details:
- price  
- bedrooms  
- bathrooms  
- sqft  

### `policy`
Stores:
- fees  
- utilities  
- rules  

### `property_amenity`
Stores amenities for each property.

---

## 6. Data Access Layer

After loading, data is accessed via:

### A. SQL Queries
Used to:
- join tables  
- aggregate data  
- build datasets  

### B. Pandas
```
df = pd.read_sql(query, engine)
```

Used for:
- feature engineering  
- ML preparation  
- analysis  

### C. Flask API
Serves data to frontend or external apps.

Example:
```
/health/db
```

---

## 7. Feature Engineering (Future Layer)

Derived features may include:
- rent per bedroom  
- distance buckets  
- amenity flags (has_parking, has_laundry)  
- pet friendliness  
- policy-based features  

---

# ▶️ How to Run This Project

This project uses **Docker for infrastructure** and **Python locally**.

---

## Step 1. Start Docker Services

Run:

```bash
docker compose -f airflow/docker-compose.yml up -d
```

This starts:
- PostgreSQL database  
- Airflow scheduler  
- Airflow webserver  

---

## Step 2. Verify Containers

```bash
docker ps
```

You should see:
- airflow-postgres  
- airflow-scheduler  
- airflow-webserver  

---

## Step 3. Install Python Dependencies

```bash
pip install -r requirements.txt
```

---

## Step 4. Initialize Database Schema

```bash
python init_db.py
```

This creates all tables:
- property  
- listing  
- policy  
- property_amenity  

---

## Step 5. Open Airflow UI

Go to:

```
http://localhost:8080
```

Login:

```
username: your own username that you set up  
password: your own password that you set up
```

---

## Step 6. Run the Pipeline

### Option A: Airflow UI
1. Go to **DAGs**  
2. Find `housing_pipeline`  
3. Click **Trigger**

---

### Option B: Terminal

```bash
docker compose -f airflow/docker-compose.yml exec -T airflow-scheduler \
airflow dags trigger housing_pipeline
```

---

## Step 7. Verify Data

You can:
- check Airflow logs  
- query PostgreSQL  
- or use Python:

```python
import pandas as pd
from sqlalchemy import create_engine

engine = create_engine("your_database_url")
df = pd.read_sql("SELECT * FROM property", engine)
print(df.head())
```

---

## Step 8. Run Flask App (Optional)

```bash
python app.py
```

Test:

```
http://127.0.0.1:5000/health/db
```

---

# ⚙️ Configuration

The app reads database settings in this order:

1. DATABASE_URL  
2. SQLALCHEMY_DATABASE_URI  
3. Individual variables:
   - POSTGRES_USER  
   - POSTGRES_PASSWORD  
   - POSTGRES_HOST  
   - POSTGRES_PORT  
   - POSTGRES_DB  

---

## Docker Environment File

Located at:

```
airflow/.env
```

Example:

```
POSTGRES_USER=airflow
POSTGRES_PASSWORD=airflow
POSTGRES_DB=airflow
POSTGRES_HOST=localhost
POSTGRES_PORT=5433
```

---

# 🔄 Development Workflow

1. Start Docker services  
2. Modify pipeline code  
3. Trigger DAG  
4. Inspect database  
5. Query into pandas  
6. Build features / recommendations  

---

# ⚠️ Common Issues

## Port Already in Use

```bash
lsof -i :5433
kill -9 <PID>
```

---

## DAG Not Showing

```bash
docker compose -f airflow/docker-compose.yml down
docker compose -f airflow/docker-compose.yml up -d
```

---

## Database Connection Issues

Check:

```bash
docker ps
```

Ensure `.env` is correct.

---

## Upsert Error

```
ValueError: set parameter dictionary must not be empty
```

Cause:
- no columns available to update  

Fix:
- use `ON CONFLICT DO NOTHING`

---

# 📈 Future Improvements

- ML-based recommendation ranking  
- feature tables for analytics  
- incremental ETL  
- frontend UI  
- better normalization (amenity lookup table)  

---

# 🧠 Key Takeaway

This project demonstrates a full **data engineering workflow**:

```
ingestion → cleaning → storage → orchestration → feature engineering → serving
```

---

