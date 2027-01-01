import csv
import os
import random
import time

OUT_DIR = "/work/data"
os.makedirs(OUT_DIR, exist_ok=True)

CATEGORIES = ["家電", "オフィス用品", "消耗品", "保守サービス", "周辺機器", "ソフトウェア"]
REGIONS = ["関東", "関西", "中部", "九州", "東北"]
STATUSES = ["completed"] * 82 + ["pending"] * 8 + ["cancelled"] * 6 + ["returned"] * 4
NOTES = ["通常発送", "定期発注", "法人向け見積", "営業経由", "Web注文"]


def generate_orders_csv(filename: str, rows: int, seed: int = 42) -> None:
    rng = random.Random(seed)
    path = os.path.join(OUT_DIR, filename)
    t0 = time.perf_counter()
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "order_id",
            "order_date",
            "dept_code",
            "sku_code",
            "category",
            "region",
            "status",
            "qty",
            "unit_price",
            "note",
        ])
        for i in range(1, rows + 1):
            month = rng.randint(1, 12)
            day = rng.randint(1, 28)
            dept = f"{rng.randint(1, 20):02d}"
            sku = f"{rng.randint(1, 5000):05d}"
            cat = CATEGORIES[rng.randrange(len(CATEGORIES))]
            reg = REGIONS[rng.randrange(len(REGIONS))]
            st = STATUSES[rng.randrange(len(STATUSES))]
            qty = rng.randint(1, 15)
            price = rng.randint(5, 800) * 100
            note = NOTES[rng.randrange(len(NOTES))]
            w.writerow([
                f"ORD-{i:07d}",
                f"2026-{month:02d}-{day:02d}",
                dept,
                sku,
                cat,
                reg,
                st,
                qty,
                price,
                note,
            ])
    elapsed = time.perf_counter() - t0
    size_mb = os.path.getsize(path) / (1024 * 1024)
    print(f"Generated {filename}: {rows:,} rows, {size_mb:.1f} MB in {elapsed:.2f}s")


def generate_edge_cases() -> None:
    # 1. Leading zero + late alphanumeric SKU after 15,000 rows
    p1 = os.path.join(OUT_DIR, "edge_leading_zero.csv")
    with open(p1, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["row_no", "sku_code", "qty"])
        for i in range(1, 20001):
            sku = "00123A" if i == 15001 else f"{(i % 900) + 1:05d}"
            w.writerow([i, sku, (i % 5) + 1])

    # 2. UTF-8 with BOM
    p2 = os.path.join(OUT_DIR, "edge_utf8_bom.csv")
    with open(p2, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dept_code", "name", "amount"])
        w.writerow(["01", "東京第一営業", 12000])
        w.writerow(["02", "大阪支社", 8500])

    # 3. Shift_JIS (CP932) exported from legacy Japanese system / Excel
    p3 = os.path.join(OUT_DIR, "edge_cp932.csv")
    with open(p3, "w", encoding="cp932", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dept_code", "name", "amount"])
        w.writerow(["01", "東京第一営業", 12000])
        w.writerow(["02", "髙島株式会社", 8500])


if __name__ == "__main__":
    generate_orders_csv("orders_1m.csv", 1_000_000, seed=202601)
    generate_orders_csv("orders_3m.csv", 3_000_000, seed=202602)
    generate_edge_cases()
