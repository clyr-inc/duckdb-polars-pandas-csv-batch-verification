import sys

sys.path.insert(0, "/work/pkgs")
import duckdb
import pandas as pd
import polars as pl


def test_leading_zero_and_late_string():
    p = "/work/data/edge_leading_zero.csv"
    print("=== 1. Leading zero & late alphanumeric (row 15,001) ===")

    # pandas default
    df_pd = pd.read_csv(p, low_memory=False)
    print("pandas default sku dtype:", df_pd["sku_code"].dtype, "head:", df_pd["sku_code"].head(2).tolist())
    df_pd_str = pd.read_csv(p, dtype={"sku_code": str})
    print("pandas dtype=str head:", df_pd_str["sku_code"].head(2).tolist(), "row15001:", df_pd_str.iloc[15000]["sku_code"])

    # polars default vs schema_overrides
    try:
        df_pl = pl.read_csv(p)
        print("polars default head:", df_pl["sku_code"].head(2).to_list())
    except Exception as e:
        print("polars default FAILED:", type(e).__name__, str(e).splitlines()[0])
    df_pl_str = pl.read_csv(p, schema_overrides={"sku_code": pl.String})
    print("polars schema_overrides=String head:", df_pl_str["sku_code"].head(2).to_list(), "row15001:", df_pl_str[15000, "sku_code"])

    # duckdb default vs types
    try:
        r_duck = duckdb.sql(f"SELECT typeof(sku_code), sku_code FROM read_csv('{p}') LIMIT 2").fetchall()
        print("duckdb default:", r_duck)
    except Exception as e:
        print("duckdb default FAILED:", type(e).__name__, str(e).splitlines()[0])
    r_duck_str = duckdb.sql(f"SELECT typeof(sku_code), sku_code FROM read_csv('{p}', types={{'sku_code': 'VARCHAR'}}) WHERE row_no IN (1, 15001)").fetchall()
    print("duckdb types=VARCHAR:", r_duck_str)


def test_bom_and_cp932():
    print("\n=== 2. UTF-8 BOM & CP932 (Shift_JIS) ===")
    bom_p = "/work/data/edge_utf8_bom.csv"
    sjis_p = "/work/data/edge_cp932.csv"

    print("pandas BOM cols:", pd.read_csv(bom_p).columns.tolist())
    print("polars BOM cols:", pl.read_csv(bom_p).columns)
    print("duckdb BOM cols:", duckdb.sql(f"SELECT * FROM read_csv('{bom_p}')").columns)

    for name, fn in [
        ("pandas default", lambda: pd.read_csv(sjis_p)),
        ("pandas cp932", lambda: pd.read_csv(sjis_p, encoding="cp932", dtype={"dept_code": str}).to_dict("records")),
        ("polars default", lambda: pl.read_csv(sjis_p)),
        ("polars encoding=cp932", lambda: pl.read_csv(sjis_p, encoding="cp932", schema_overrides={"dept_code": pl.String}).to_dicts()),
        ("duckdb default", lambda: duckdb.sql(f"SELECT * FROM read_csv('{sjis_p}')").fetchall()),
        ("duckdb encoding=shift_jis", lambda: duckdb.sql(f"SELECT * FROM read_csv('{sjis_p}', encoding='shift_jis')").fetchall()),
    ]:
        try:
            res = fn()
            print(f"{name}: OK -> {res}")
        except Exception as e:
            print(f"{name}: FAILED -> {type(e).__name__}: {str(e).splitlines()[0]}")


if __name__ == "__main__":
    test_leading_zero_and_late_string()
    test_bom_and_cp932()
