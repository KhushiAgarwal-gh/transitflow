"""
TransitFlow PySpark Medallion ETL Pipeline.

A standalone Apache Spark (PySpark) batch workflow implementing the same
Bronze -> Silver -> Gold architecture as the FastAPI Pandas engine, suitable
for large-scale distributed public transport datasets.

Usage:
    python -m app.pipeline.pyspark_etl --input ../data/sample_data.csv --output ../data/spark_lake

NOTE:
    This runs locally using Spark local mode (`local[*]`). It does NOT require
    or claim a live Azure Databricks connection. To run on Databricks or an EMR
    cluster, upload this script and pass ABFSS/S3 URIs for --input and --output.
"""

from __future__ import annotations

import argparse
from pathlib import Path


def run_pyspark_pipeline(input_path: str, output_dir: str, on_time_threshold: int = 5) -> None:
    try:
        from pyspark.sql import SparkSession
        from pyspark.sql import functions as F
        from pyspark.sql.types import DoubleType, IntegerType
    except ImportError as exc:
        raise RuntimeError(
            "PySpark is not installed in this environment. Install it with:\n"
            "  pip install pyspark\n"
            "Requirements: Java 17+ for PySpark 4.x (or Java 8/11 for PySpark 3.5.x)."
        ) from exc

    out = Path(output_dir)
    bronze_path = str(out / "bronze" / "raw_trips")
    silver_path = str(out / "silver" / "cleaned_trips")
    gold_route_path = str(out / "gold" / "route_summary")
    gold_daily_path = str(out / "gold" / "daily_summary")
    gold_hourly_path = str(out / "gold" / "hourly_summary")

    spark = (
        SparkSession.builder.appName("TransitFlow-Medallion-ETL")
        .master("local[*]")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )

    try:
        # 1. EXTRACT & BRONZE LAYER (Raw ingestion as Parquet with audit metadata)
        raw_df = (
            spark.read.option("header", True)
            .option("inferSchema", False)
            .csv(input_path)
            .withColumn("_source_file", F.input_file_name())
            .withColumn("_ingested_at", F.current_timestamp())
        )
        bronze_count = raw_df.count()
        raw_df.write.mode("overwrite").parquet(bronze_path)
        print(f"[BRONZE] Wrote {bronze_count} raw records -> {bronze_path}")

        # 2. SILVER LAYER (Deduplicate, cast types, validate, derive metrics)
        typed_df = (
            raw_df.withColumn("trip_id", F.trim(F.col("trip_id")))
            .withColumn("route_id", F.upper(F.trim(F.col("route_id"))))
            .withColumn("service_date", F.to_date(F.col("date"), "yyyy-MM-dd"))
            .withColumn("departure_time", F.trim(F.col("departure_time")))
            .withColumn("arrival_time", F.trim(F.col("arrival_time")))
            .withColumn("passenger_count", F.col("passenger_count").cast(IntegerType()))
            .withColumn("scheduled_duration_min", F.col("scheduled_duration").cast(IntegerType()))
            .withColumn("actual_duration_min", F.col("actual_duration").cast(IntegerType()))
            .withColumn("delay_min", F.col("delay").cast(IntegerType()))
            .withColumn("vehicle_capacity", F.col("vehicle_capacity").cast(IntegerType()))
        )

        # Deduplicate on (trip_id, service_date)
        dedup_df = typed_df.dropDuplicates(["trip_id", "service_date"])

        # Validate required business rules
        valid_time_regex = r"^([01]?[0-9]|2[0-3]):[0-5][0-9]$"
        valid_df = dedup_df.filter(
            (F.col("trip_id").isNotNull())
            & (F.col("trip_id") != "")
            & (F.col("route_id").isNotNull())
            & (F.col("route_id") != "")
            & (F.col("service_date").isNotNull())
            & (F.col("departure_time").rlike(valid_time_regex))
            & (F.col("passenger_count").isNotNull())
            & (F.col("passenger_count") >= 0)
            & (F.col("scheduled_duration_min") > 0)
            & (F.col("actual_duration_min") > 0)
            & (F.abs(F.col("delay_min")) <= 240)
        )

        # Standardize & enrich features
        silver_df = (
            valid_df.withColumn(
                "departure_hour", F.split(F.col("departure_time"), ":").getItem(0).cast(IntegerType())
            )
            .withColumn(
                "is_on_time", F.when(F.col("delay_min") <= on_time_threshold, F.lit(True)).otherwise(F.lit(False))
            )
            .withColumn(
                "delay_category",
                F.when(F.col("delay_min") <= on_time_threshold, F.lit("On Time"))
                .when(F.col("delay_min") <= 12, F.lit("Minor Delay"))
                .when(F.col("delay_min") <= 20, F.lit("Moderate Delay"))
                .otherwise(F.lit("Major Delay")),
            )
            .withColumn(
                "utilization_pct",
                F.round(
                    F.least(
                        F.lit(150.0),
                        (F.col("passenger_count").cast(DoubleType()) / F.col("vehicle_capacity").cast(DoubleType())) * 100.0,
                    ),
                    2,
                ),
            )
            .withColumn("_cleaned_at", F.current_timestamp())
        )

        silver_count = silver_df.count()
        silver_df.write.mode("overwrite").partitionBy("service_date").parquet(silver_path)
        print(f"[SILVER] Wrote {silver_count} cleaned records -> {silver_path}")

        # 3. GOLD LAYER (Aggregated analytics tables)
        gold_route = silver_df.groupBy("route_id", "route_name", "route_type").agg(
            F.count("*").alias("total_trips"),
            F.sum("passenger_count").alias("total_passengers"),
            F.round(F.avg("passenger_count"), 2).alias("avg_passengers_per_trip"),
            F.round(F.avg("delay_min"), 2).alias("avg_delay_min"),
            F.round(F.avg(F.col("is_on_time").cast(DoubleType())) * 100, 2).alias("on_time_pct"),
            F.round(F.avg("utilization_pct"), 2).alias("avg_utilization_pct"),
        )
        gold_route.write.mode("overwrite").parquet(gold_route_path)

        gold_daily = silver_df.groupBy("service_date", "route_id").agg(
            F.count("*").alias("total_trips"),
            F.sum("passenger_count").alias("total_passengers"),
            F.round(F.avg("delay_min"), 2).alias("avg_delay_min"),
            F.max("delay_min").alias("max_delay_min"),
            F.round(F.avg(F.col("is_on_time").cast(DoubleType())) * 100, 2).alias("on_time_pct"),
        )
        gold_daily.write.mode("overwrite").parquet(gold_daily_path)

        gold_hourly = silver_df.groupBy("departure_hour", "route_id").agg(
            F.count("*").alias("total_trips"),
            F.sum("passenger_count").alias("total_passengers"),
            F.round(F.avg("delay_min"), 2).alias("avg_delay_min"),
        )
        gold_hourly.write.mode("overwrite").parquet(gold_hourly_path)

        print(
            f"[GOLD] Wrote route ({gold_route.count()}), daily ({gold_daily.count()}), "
            f"hourly ({gold_hourly.count()}) summary tables."
        )
    finally:
        spark.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run TransitFlow PySpark Medallion ETL")
    parser.add_argument("--input", required=True, help="Path to raw transport CSV file")
    parser.add_argument("--output", default="data/spark_lake", help="Output directory for Parquet layers")
    parser.add_argument("--on-time-threshold", type=int, default=5, help="Delay threshold in minutes")
    args = parser.parse_args()
    run_pyspark_pipeline(args.input, args.output, args.on_time_threshold)


if __name__ == "__main__":
    main()
