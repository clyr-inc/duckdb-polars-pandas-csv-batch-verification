import csv
import os
import sys

sys.path.insert(0, "/work/pkgs")
import duckdb
import pandas as pd
import polars as pl


def test_pure_digits_and_25k_row():
    p_digits = "/work/data/edge_pure_digits.csv"
    with open(p_digits, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dept_code", "amount"])
        w.writerow(["01", 1000])
        w.writerow(["02", 2000])

    print("=== Pure digits without dtype/schema ===")
    print("pandas:", pd.read_csv(p_digits)["dept_code"].tolist())
    print("polars:", pl.read_csv(p_digits)["dept_code"].to_list())
    print("duckdb:", duckdb.sql(f"SELECT dept_code FROM read_csv('{p_digits}')").fetchall())

    p_25k = "/work/data/edge_25k_late_alpha.csv"
    with open(p_25k, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["row_no", "sku_code"])
        for i in range(1, 30001):
            w.writerow([i, "00123A" if i == 25001 else f"{(i % 900) + 1:05d}"])

    print("\n=== Alphanumeric at row 25,001 (beyond DuckDB default 20,480 sample) ===")
    try:
        r = duckdb.sql(f"SELECT count(*) FROM read_csv('{p_25k}')").fetchall()
        print("duckdb default:", r)
    except Exception as e:
        print("duckdb default FAILED:", type(e).__name__, str(e).splitlines()[0])

    r2 = duckdb.sql(f"SELECT count(*) FROM read_csv('{p_25k}', types={{'sku_code': 'VARCHAR'}})").fetchall()
    print("duckdb types=VARCHAR:", r2)


if __name__ == "__main__":
    test_pure_digits_and_25k_row()
