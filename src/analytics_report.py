import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / "warehouse.db"
REPORT_FILE = BASE_DIR / "reports" / "summary_report.md"


def generate_report(db_path: Path = DB_FILE, out_path: Path = REPORT_FILE) -> str:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    rows = cur.execute(
        """
        SELECT
            d.region_code,
            d.region_name,
            COUNT(f.event_id) AS total_events,
            ROUND(SUM(f.amount_usd), 2) AS total_amount_usd,
            ROUND(AVG(f.latency_sec), 1) AS avg_latency_sec,
            SUM(f.sla_breach) AS sla_breaches
        FROM fact_operations f
        JOIN dim_regions d ON f.region_code = d.region_code
        GROUP BY d.region_code, d.region_name
        ORDER BY total_amount_usd DESC
        """
    ).fetchall()
    conn.close()

    lines = [
        "# Regional Operations Summary Report",
        "",
        "| Region | Name | Events | Total Amount (USD) | Avg Latency (s) | SLA Breaches (>30s) |",
        "| :--- | :--- | :---: | :---: | :---: | :---: |",
    ]
    for r in rows:
        lines.append(f"| {r[0]} | {r[1]} | {r[2]} | ${r[3]:,.2f} | {r[4]} | {r[5]} |")

    report_text = "\n".join(lines) + "\n"
    out_path.write_text(report_text, encoding="utf-8")
    print(f"Report written to {out_path}")
    return report_text


if __name__ == "__main__":
    print(generate_report())
