"""PySpark transformation (Buổi 2): bản Spark của daily_merchant_revenue().

Cùng logic nghiệp vụ với finrecon/etl/transform.py để kiểm tra "parity":
kết quả Spark phải giống kết quả pandas trên cùng dữ liệu (tests/test_spark_parity.py).

Chạy local:  pip install pyspark==3.5.*  (cần Java 17)
            python spark_jobs/daily_revenue_spark.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession

# Windows + venv: Spark worker phải dùng đúng Python đang chạy, nếu không sẽ lỗi
# "Python worker failed to connect back".
os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)
from pyspark.sql import functions as F


def daily_revenue(tx: DataFrame, merchants: DataFrame) -> DataFrame:
    """Grain: 1 dòng / (business_date, merchant_id). Tiền là long (VND), không dùng double."""
    # TODO (Buổi 2): bản PySpark của daily_merchant_revenue — prompt P2.4
    raise NotImplementedError("TODO Buổi 2: daily_revenue")


def main(root: Path) -> None:
    import sqlite3
    import pandas as pd
    spark = (SparkSession.builder.appName("finrecon-daily-revenue").master("local[*]")
             .config("spark.sql.shuffle.partitions", "8")            # dữ liệu nhỏ: giảm số partition shuffle
             .config("spark.sql.adaptive.enabled", "true").getOrCreate())
    con = sqlite3.connect(root / "data" / "warehouse" / "finrecon.db")
    tx = spark.createDataFrame(pd.read_sql("SELECT * FROM stg_transactions", con))
    mer = spark.createDataFrame(pd.read_sql("SELECT * FROM dim_merchants", con))
    out = daily_revenue(tx, mer)
    out.show(10, truncate=False)
    out.explain(mode="formatted")
    target = root / "output" / "spark_daily_revenue"
    try:
        out.write.mode("overwrite").parquet(str(target))
    except Exception as e:  # Windows chưa cài winutils: Spark không ghi được file
        if "HADOOP_HOME" not in str(e):
            raise
        target.mkdir(parents=True, exist_ok=True)
        out.toPandas().to_csv(target / "daily_revenue.csv", index=False)
        print(f"[cảnh báo] Windows thiếu winutils (HADOOP_HOME) -> đã ghi CSV qua pandas: {target}")
    spark.stop()


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
