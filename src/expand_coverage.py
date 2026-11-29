
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from collections import Counter

from rental_collect import (
    NYCClient,
    CompareScope,
    BOROUGHS,
    TYPES,
    literal,
    nyc_now,
)

from load_rental_clean import (
    connect,
    capacity,
    report,
    sync,
    SAFE_BYTES,
)


# ============================================================
# 1. KHẢO SÁT DỮ LIỆU NYC 311
# ============================================================

def inventory(client, cutoff):
    before = client.metadata()

    where = (
        "created_date >= '2022-01-01T00:00:00' "
        f"AND created_date < {literal(cutoff)} "
        f"AND complaint_type IN ({','.join(map(literal, TYPES))}) "
        f"AND borough IN ({','.join(map(literal, sorted(BOROUGHS)))}) "
        "AND incident_zip IS NOT NULL"
    )

    raw = client.query({
        "$select": "borough,incident_zip,count(*) AS n",
        "$where": where,
        "$group": "borough,incident_zip",
        "$order": "borough ASC,incident_zip ASC",
        "$limit": 5000,
    })

    if len(raw) >= 5000 or client.metadata() != before:
        raise RuntimeError(
            "Inventory incomplete or source changed. Retry."
        )

    return sorted(
        [
            {
                "borough": r["borough"],
                "zip": str(r["incident_zip"]),
                "rows": int(r["n"]),
            }
            for r in raw
            if r.get("borough") in BOROUGHS
            and re.fullmatch(
                r"\d{5}", str(r.get("incident_zip", ""))
            )
            and int(r["n"]) > 0
        ],
        key=lambda r: (r["borough"], r["zip"]),
    )


# ============================================================
# 2. KIỂM TRA ZIP ĐÃ CÓ TRONG SUPABASE
# ============================================================

def existing_pairs(snapshot):
    return {
        (borough, zipcode)
        for row in snapshot["coverage"]
        if row["status"] == "complete"
        and row.get("backfill_completed_at")
        and not row["scope"].get("bbls")
        for borough in row["scope"]["boroughs"]
        for zipcode in row["scope"]["incident_zips"]
    }


# ============================================================
# 3. LỰA CHỌN ZIP PHÙ HỢP
# ============================================================

def choose(
    candidates,
    covered,
    used,
    budget,
    max_records,
    min_rows,
    max_new,
):
    counts = Counter(b for b, z in covered)

    remaining = [
        row for row in candidates
        if (row["borough"], row["zip"]) not in covered
        and min_rows <= row["rows"] <= max_records
    ]

    result = []

    while remaining and (
        not max_new or len(result) < max_new
    ):
        # Ưu tiên quận có ít ZIP đã thu thập.
        # Sau đó ưu tiên ZIP có dung lượng thấp hơn.

        remaining.sort(
            key=lambda r: (
                counts[r["borough"]],
                r["rows"],
                r["borough"],
                r["zip"],
            )
        )

        row = remaining.pop(0)

        # Ước tính sơ bộ, chưa phải dung lượng thực tế.
        estimate = row["rows"] * 8192

        if used + estimate >= budget:
            continue

        result.append(
            dict(row, provisional_bytes=estimate)
        )

        used += estimate
        counts[row["borough"]] += 1

    return result


# ============================================================
# 4. LẬP KẾ HOẠCH VÀ MỞ RỘNG DỮ LIỆU
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="NYC311 geographic coverage expansion"
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Thực hiện backfill các ZIP đã lựa chọn",
    )

    parser.add_argument(
        "--budget-mb",
        type=int,
        default=350,
    )

    parser.add_argument(
        "--min-rows",
        type=int,
        default=500,
    )

    parser.add_argument(
        "--max-records",
        type=int,
        default=50000,
    )

    parser.add_argument(
        "--max-new",
        type=int,
        default=0,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path(
            "data/rental/coverage_expansion_plan.json"
        ),
    )

    args = parser.parse_args()

    if not (
        0 < args.budget_mb <= 350
        and 1 <= args.max_records <= 50000
        and 1 <= args.min_rows <= args.max_records
        and args.max_new >= 0
    ):
        parser.error("Invalid capacity or row limit.")

    url = os.getenv("DATABASE_URL")

    if not url:
        raise SystemExit(
            "DATABASE_URL is not configured."
        )

    budget = args.budget_mb * 1_000_000

    client = NYCClient()
    cutoff = nyc_now()

    with connect(url) as conn:

        print(
            "Checking existing PostgreSQL coverage...",
            flush=True,
        )

        snapshot = report(conn)

        if not snapshot["verification"]["passed"]:
            raise RuntimeError(
                "Existing coverage verification failed."
            )

        covered = existing_pairs(snapshot)
        used = snapshot["database_bytes"]

        print(
            f"Database size: {used / 1_000_000:.2f} MB",
            flush=True,
        )

        print(
            f"Existing borough-ZIP pairs: {len(covered)}",
            flush=True,
        )

        print(
            "Surveying NYC 311 ZIP coverage...",
            flush=True,
        )

        candidates = inventory(client, cutoff)

        print(
            f"Available borough-ZIP pairs: {len(candidates)}",
            flush=True,
        )

        proposed = choose(
            candidates,
            covered,
            used,
            budget,
            args.max_records,
            args.min_rows,
            args.max_new,
        )

        confirmed = []
        reserved = used

        for row in proposed:

            scope = CompareScope(
                end_exclusive=cutoff,
                boroughs=(row["borough"],),
                incident_zips=(row["zip"],),
            )

            plan = client.plan(
                scope,
                args.max_records,
            )

            estimate = plan[
                "estimated_peak_additional_bytes"
            ]

            if (
                plan["within_record_limit"]
                and plan["expected_rows"] >= args.min_rows
                and reserved + estimate < budget
            ):
                confirmed.append({
                    "borough": row["borough"],
                    "zip": row["zip"],
                    "scope": plan["scope"],
                    "rows": plan["expected_rows"],
                    "estimated_peak_bytes": estimate,
                })

                reserved += estimate

        result = {
            "cutoff_nyc": cutoff,
            "database_bytes": used,
            "expansion_ceiling_bytes": budget,
            "scheduled_sync_ceiling_bytes": SAFE_BYTES,
            "min_rows_per_zip": args.min_rows,
            "existing_borough_zip_pairs": sorted(covered),
            "inventory": candidates,
            "selected": confirmed,
            "reserved_estimate_bytes": reserved,
            "applied": [],
            "mode": (
                "apply" if args.apply else "read_only_plan"
            ),
        }

        def save():
            args.output.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            args.output.write_text(
                json.dumps(
                    result,
                    indent=2,
                    default=str,
                ),
                encoding="utf-8",
            )

        save()

        print(
            json.dumps(
                {
                    k: v
                    for k, v in result.items()
                    if k != "inventory"
                },
                indent=2,
                default=str,
            ),
            flush=True,
        )

        if not args.apply:
            print(
                "\nPLAN ONLY - No data loaded into Supabase."
            )
            return

        # ====================================================
        # 5. THU THẬP, LÀM SẠCH VÀ NẠP DỮ LIỆU
        # ====================================================

        for index, item in enumerate(confirmed):

            current = report(conn)

            if not current["verification"]["passed"]:
                raise RuntimeError(
                    "Verification failed. Expansion stopped."
                )

            pair = (item["borough"], item["zip"])

            if pair in existing_pairs(current):
                continue

            scope = CompareScope(**item["scope"])

            capacity(
                conn,
                sum(
                    r["estimated_peak_bytes"]
                    for r in confirmed[index:]
                ),
                budget,
            )

            print(
                f"\nBackfill: {item['borough']} "
                f"- ZIP {item['zip']}",
                flush=True,
            )

            after = sync(
                conn,
                client,
                scope,
                args.max_records,
                budget,
                initial_backfill=True,
            )

            if (
                not after["verification"]["passed"]
                or pair not in existing_pairs(after)
            ):
                raise RuntimeError(
                    "Backfill verification failed."
                )

            result["applied"].append({
                "borough": item["borough"],
                "zip": item["zip"],
                "database_bytes": after["database_bytes"],
            })

            save()

        result["final_database_bytes"] = (
            report(conn)["database_bytes"]
        )

        save()

        print(
            "\nExpansion completed.",
            flush=True,
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit(
            "Expansion stopped: "
            + type(exc).__name__
            + ". Check capacity, connection, source and audit."
        ) from None
