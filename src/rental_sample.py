from pathlib import Path
import requests
import pandas as pd

URL = "https://data.cityofnewyork.us/resource/erm2-nwe9.json"

# Ba BBL lấy từ kết quả API thực tế vừa kiểm tra
BBLS = ["1010780049", "2023650001", "3049810001"]

TYPES = [
    "HEAT/HOT WATER",
    "Noise - Residential",
    "UNSANITARY CONDITION",
    "PLUMBING",
]

columns = [
    "unique_key", "created_date", "complaint_type",
    "descriptor", "incident_address", "bbl",
    "borough", "status", "closed_date",
    "resolution_description",
]

where = (
    "created_date >= '2022-01-01T00:00:00' "
    "AND bbl IN (" + ",".join(f"'{x}'" for x in BBLS) + ") "
    "AND complaint_type IN (" +
    ",".join(f"'{x}'" for x in TYPES) + ")"
)

session = requests.Session()
all_rows = []
limit = 2000

for offset in range(0, 100000, limit):
    response = session.get(
        URL,
        params={
            "$select": ",".join(columns),
            "$where": where,
            "$order": "created_date ASC, unique_key ASC",
            "$limit": limit,
            "$offset": offset,
        },
        timeout=60,
    )
    response.raise_for_status()

    batch = response.json()
    all_rows.extend(batch)

    print(f"Da tai: {len(all_rows)} dong")

    if len(batch) < limit:
        break

df = pd.DataFrame(all_rows)

if df.empty:
    print("KHONG - Khong co ban ghi phu hop")
    raise SystemExit(1)

df = df.drop_duplicates("unique_key")
df["created_date"] = pd.to_datetime(
    df["created_date"], errors="coerce"
)
df["date"] = df["created_date"].dt.date

out = Path("outputs/tables/rental_sample.csv")
out.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(out, index=False, encoding="utf-8-sig")

summary = df.groupby("bbl").agg(
    requests=("unique_key", "nunique"),
    complaint_days=("date", "nunique"),
    first_request=("created_date", "min"),
    last_request=("created_date", "max"),
)

print("\n=== SO SANH SO BO ===")
print(summary.to_string())

print("\n=== LOAI PHAN ANH ===")
print(pd.crosstab(df["bbl"], df["complaint_type"]))

print("\nCO - Da luu:", out)
