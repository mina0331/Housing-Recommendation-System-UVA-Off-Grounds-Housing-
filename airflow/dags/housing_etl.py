import sys
from pathlib import Path

from datetime import datetime
from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator

AIRFLOW_ROOT = Path(__file__).resolve().parents[1]
if str(AIRFLOW_ROOT) not in sys.path:
    sys.path.append(str(AIRFLOW_ROOT))

from include.extractors.extract_uva_offgrounds_housing import (
    main as extract_uva_offgrounds_housing,
)
from include.load.migrate_to_db import main as migrate_to_db
from include.transform.clean_housing_info import main as clean_housing_info
from include.transform.feature_data import main as feature_data

def run_pipeline():
    extracted_housing = extract_uva_offgrounds_housing()
    if extracted_housing is None:
        print("No housing listings were extracted; skipping transform and load.")
        return
    if hasattr(extracted_housing, "empty") and extracted_housing.empty:
        print("No housing listings were extracted; skipping transform and load.")
        return
    if not hasattr(extracted_housing, "empty") and not extracted_housing:
        print("No housing listings were extracted; skipping transform and load.")
        return
    cleaned_housing = clean_housing_info(extracted_housing)
    migrate_to_db(cleaned_housing)
    feature_data()
    print("Feature data was successfully extracted")


with DAG(
    dag_id="housing_pipeline",
    start_date=datetime(2026, 4, 18),
    schedule="@daily",
    catchup=False,
) as dag:

    run = PythonOperator(
        task_id="run_pipeline",
        python_callable=run_pipeline,
    )
