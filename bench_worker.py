import json
import os
import sys
import time

sys.path.insert(0, "/work/pkgs")


def get_peak_rss_mb() -> float:
    with open("/proc/self/status", "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("VmHWM:"):
                kb = int(line.split()[1])
                return kb / 1024.0
    return 0.0


def run_pandas(csv_path: str, out_path: str, use_pyarrow: bool = False) -> dict:
    import pandas as pd

    t0 = time.perf_counter()
    read_kwargs = {
        "dtype": {"dept_code": "string", "sku_code": "string", "status": "string", "category": "string"},
        "usecols": ["order_date", "dept_code", "category", "status", "qty", "unit_price"],
    }
    if use_pyarrow:
        read_kwargs["engine"] = "pyarrow"
        read_kwargs["dtype_backend"] = "pyarrow"
    df = pd.read_csv(csv_path, **read_kwargs)
    df = df[~df["status"].isin(["cancelled", "returned"])].copy()
    df["month"] = df["order_date"].astype(str).str.slice(0, 7)
    df["amount"] = df["qty"] * df["unit_price"]
    summary = (
        df.groupby(["month", "dept_code", "category"], as_index=False)
        .agg(
            order_count=("amount", "count"),
            total_qty=("qty", "sum"),
            total_sales=("amount", "sum"),
            avg_order_amount=("amount", "mean"),
        )
        .sort_values(["month", "total_sales"], ascending=[True, False])
    )
    summary.to_csv(out_path, index=False)
    elapsed = time.perf_counter() - t0
    return {
        "engine": "pandas_pyarrow" if use_pyarrow else "pandas_default",
        "version": pd.__version__,
        "elapsed_s": round(elapsed, 3),
        "peak_rss_mb": round(get_peak_rss_mb(), 1),
        "out_rows": int(len(summary)),
        "grand_total_sales": int(summary["total_sales"].sum()),
    }


def run_polars(csv_path: str, out_path: str, streaming: bool = False) -> dict:
    import polars as pl

    t0 = time.perf_counter()
    q = (
        pl.scan_csv(
            csv_path,
            schema_overrides={"dept_code": pl.String, "sku_code": pl.String},
        )
        .select(["order_date", "dept_code", "category", "status", "qty", "unit_price"])
        .filter(~pl.col("status").is_in(["cancelled", "returned"]))
        .with_columns([
            pl.col("order_date").str.slice(0, 7).alias("month"),
            (pl.col("qty").cast(pl.Int64) * pl.col("unit_price").cast(pl.Int64)).alias("amount"),
        ])
        .group_by(["month", "dept_code", "category"])
        .agg([
            pl.len().alias("order_count"),
            pl.col("qty").sum().alias("total_qty"),
            pl.col("amount").sum().alias("total_sales"),
            pl.col("amount").mean().alias("avg_order_amount"),
        ])
        .sort(["month", "total_sales"], descending=[False, True])
    )
    if streaming:
        df = q.collect(engine="streaming")
    else:
        df = q.collect()
    df.write_csv(out_path)
    elapsed = time.perf_counter() - t0
    return {
        "engine": "polars_streaming" if streaming else "polars_in_memory",
        "version": pl.__version__,
        "elapsed_s": round(elapsed, 3),
        "peak_rss_mb": round(get_peak_rss_mb(), 1),
        "out_rows": int(df.height),
        "grand_total_sales": int(df["total_sales"].sum()),
    }


def run_duckdb(csv_path: str, out_path: str, memory_limit: str | None = None) -> dict:
    import duckdb

    t0 = time.perf_counter()
    con = duckdb.connect(":memory:")
    if memory_limit:
        os.makedirs("/work/tmp_duckdb", exist_ok=True)
        con.execute(f"SET memory_limit='{memory_limit}'")
        con.execute("SET temp_directory='/work/tmp_duckdb'")

    sql = f"""
    COPY (
        SELECT
            substr(order_date, 1, 7) AS month,
            dept_code,
            category,
            count(*)::BIGINT AS order_count,
            sum(qty)::BIGINT AS total_qty,
            sum(qty::BIGINT * unit_price::BIGINT)::BIGINT AS total_sales,
            avg(qty::BIGINT * unit_price::BIGINT) AS avg_order_amount
        FROM read_csv('{csv_path}', types={{'order_date': 'VARCHAR', 'dept_code': 'VARCHAR', 'sku_code': 'VARCHAR'}})
        WHERE status NOT IN ('cancelled', 'returned')
        GROUP BY month, dept_code, category
        ORDER BY month ASC, total_sales DESC
    ) TO '{out_path}' (HEADER, DELIMITER ',')
    """
    con.execute(sql)
    totals = con.execute(
        f"SELECT count(*), sum(total_sales)::BIGINT FROM read_csv('{out_path}')"
    ).fetchone()
    elapsed = time.perf_counter() - t0
    return {
        "engine": f"duckdb_{memory_limit or 'default'}",
        "version": duckdb.__version__,
        "elapsed_s": round(elapsed, 3),
        "peak_rss_mb": round(get_peak_rss_mb(), 1),
        "out_rows": int(totals[0]),
        "grand_total_sales": int(totals[1]),
    }


if __name__ == "__main__":
    mode = sys.argv[1]
    csv_file = sys.argv[2]
    out_file = sys.argv[3]
    if mode == "pandas_default":
        res = run_pandas(csv_file, out_file, use_pyarrow=False)
    elif mode == "pandas_pyarrow":
        res = run_pandas(csv_file, out_file, use_pyarrow=True)
    elif mode == "polars_in_memory":
        res = run_polars(csv_file, out_file, streaming=False)
    elif mode == "polars_streaming":
        res = run_polars(csv_file, out_file, streaming=True)
    elif mode == "duckdb_default":
        res = run_duckdb(csv_file, out_file, memory_limit=None)
    elif mode == "duckdb_300mb":
        res = run_duckdb(csv_file, out_file, memory_limit="300MB")
    elif mode == "duckdb_200mb":
        res = run_duckdb(csv_file, out_file, memory_limit="200MB")
    else:
        raise ValueError(f"Unknown mode: {mode}")
    print(json.dumps(res, ensure_ascii=False))
