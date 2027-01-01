# CSV Aggregation Batch Verification (pandas vs Polars vs DuckDB)

Reproducible verification suite for comparing `pandas` (3.1.2), `Polars` (2.2.0), and `DuckDB` (2.0.1) on 1M-row and 3M-row Japanese business order CSV aggregation, including strict container memory limits (`512MB`) and common data pitfalls (leading-zero codes, UTF-8 BOM, Shift_JIS / CP932).

## Files

- `generate_data.py` — Generates synthetic `orders_1m.csv` (1,000,000 rows), `orders_3m.csv` (3,000,000 rows), and edge-case CSVs under `/work/data`.
- `bench_worker.py` — Runs identical filter + group-by + sort + CSV export across `pandas_default`, `pandas_pyarrow`, `polars_in_memory`, `polars_streaming`, `duckdb_default`, and `duckdb_300mb`.
- `test_edge_cases.py` / `extra_checks.py` — Verifies leading-zero preservation, late alphanumeric inference failures, UTF-8 BOM, and CP932 (`Shift_JIS`) handling.

## Reproducing in Isolated Docker Containers

1. Install wheel packages inside an unprivileged container into `./pkgs`:

```bash
docker run --rm --cap-drop=ALL --security-opt=no-new-privileges \
  -v "$PWD:/work" -w /work python:3.12-slim \
  pip install --no-cache-dir --only-binary=:all: --target /work/pkgs \
  duckdb polars pandas pyarrow
```

2. Generate data and run edge-case checks with `--network=none`:

```bash
docker run --rm --network=none --cap-drop=ALL --security-opt=no-new-privileges \
  -v "$PWD:/work" -w /work python:3.12-slim \
  sh -c "python3 /work/generate_data.py && python3 /work/test_edge_cases.py && python3 /work/extra_checks.py"
```

3. Run the 3M-row (246.5 MB) 512MB memory-limit test:

```bash
for mode in pandas_default pandas_pyarrow polars_in_memory polars_streaming duckdb_default duckdb_300mb; do
  docker run --rm --network=none --cap-drop=ALL --security-opt=no-new-privileges \
    --memory=512m --memory-swap=512m \
    -v "$PWD:/work" -w /work python:3.12-slim \
    python3 /work/bench_worker.py "$mode" /work/data/orders_3m.csv "/work/data/out_3m_512m_${mode}.csv"
  echo "exit=$?"
done
```

## Measured Summary (Python 3.12.16 / linux-aarch64 / 16 vCPU)

- **1M rows (82.2 MB, 2GB limit, median of 3 runs)**:
  - `pandas` 3.1.2 (default): `0.356s` / `374.1 MB` RSS
  - `pandas` 3.1.2 (pyarrow): `0.873s` / `555.9 MB` RSS
  - `Polars` 2.2.0 (`scan_csv`): `0.074s` / `300.6 MB` RSS
  - `Polars` 2.2.0 (streaming): `0.074s` / `299.1 MB` RSS
  - `DuckDB` 2.0.1: `0.141s` / `198.4 MB` RSS
- **3M rows (246.5 MB, 512MB container cap)**:
  - `pandas` (default & pyarrow): **OOM killed (`exit 137`)**
  - `Polars` 2.2.0 (`scan_csv` / streaming): `0.156s` (`500.3 MB`) / `0.162s` (`508.7 MB`)
  - `DuckDB` 2.0.1 (default): `0.217s` (`343.3 MB`)
  - `DuckDB` 2.0.1 (`memory_limit='300MB'`): `0.219s` (`243.4 MB`)
