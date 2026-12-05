import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_FILE = BASE_DIR / "data" / "raw_events.json"
DB_FILE = BASE_DIR / "warehouse.db"


def run_etl(raw_path: Path = RAW_FILE, db_path: Path = DB_FILE) -> None:
    with open(raw_path, "r", encoding="utf-8") as f:
        events = json.load(f)

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.executescript(
        """
        DROP TABLE IF EXISTS fact_operations;
        DROP TABLE IF EXISTS dim_regions;

        CREATE TABLE dim_regions (
            region_code TEXT PRIMARY KEY,
            region_name TEXT NOT NULL
        );

        CREATE TABLE fact_operations (
            event_id TEXT PRIMARY KEY,
            region_code TEXT NOT NULL,
            event_type TEXT NOT NULL,
            amount_usd REAL NOT NULL CHECK (amount_usd >= 0),
            latency_sec INTEGER NOT NULL CHECK (latency_sec >= 0),
            status TEXT NOT NULL CHECK (status IN ('completed', 'delayed', 'failed')),
            sla_breach INTEGER NOT NULL,
            notes TEXT,
            FOREIGN KEY (region_code) REFERENCES dim_regions(region_code)
        );
        """
    )

    valid_statuses = {"completed", "delayed", "failed"}
    loaded_count = 0

    for row in events:
        amount = float(row["amount_usd"])
        latency = int(row["latency_sec"])
        status = str(row["status"]).strip().lower()
        if amount < 0 or status not in valid_statuses:
            continue

        cur.execute(
            "INSERT OR IGNORE INTO dim_regions (region_code, region_name) VALUES (?, ?)",
            (row["region_code"], row["region_name"]),
        )
        sla_breach = 1 if latency > 30 else 0
        cur.execute(
            """
            INSERT OR REPLACE INTO fact_operations
            (event_id, region_code, event_type, amount_usd, latency_sec, status, sla_breach, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["event_id"],
                row["region_code"],
                row["event_type"],
                amount,
                latency,
                status,
                sla_breach,
                row.get("notes", ""),
            ),
        )
        loaded_count += 1

    conn.commit()
    conn.close()
    print(f"ETL complete: loaded {loaded_count} valid records into {db_path.name}.")


if __name__ == "__main__":
    run_etl()
