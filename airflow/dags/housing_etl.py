from datetime import datetime
from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator

# this is your actual pipeline function
def run_housing_pipeline():
    print("Running housing pipeline...")
    # call your scrape / transform / load logic here
    # example:
    # df_housing = extract_and_transform()
    # main(df_housing)

with DAG(
    dag_id="housing_etl_pipeline",
    start_date=datetime(2026, 4, 18),
    schedule="@daily",
    catchup=False,
    tags=["housing", "etl"],
) as dag:

    run_pipeline_task = PythonOperator(
        task_id="run_housing_pipeline",
        python_callable=run_housing_pipeline,
    )