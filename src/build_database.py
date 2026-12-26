"""Build a dedicated SQLite file from Phase 4. Run from the repository root."""
import csv
import math
import os
import sqlite3
import tempfile
from pathlib import Path
from contextlib import closing

SQL = Path(__file__).resolve().parents[1] / "sql"
NUMERIC = {"lcu_amount", "lcu_fee", "fx_margin", "total_cost_pct"}
SERVICE = {"payment_instrument", "access_point", "pickup_method", "speed_actual"}
UNKNOWN = {"n/a", "na", "unknown", "not available", "not applicable", "unspecified",
           "not specified", "none", "-", "other", "..", "null"}


def value(key, raw):
    text = (raw or "").strip()
    if not text:
        return None
    if key in NUMERIC:
        number = float(text)
        if not math.isfinite(number):
            raise ValueError(f"Invalid number in {key}")
        return number
    if key == "excel_row":
        return int(text)
    if key in SERVICE:
        label = " ".join(text.lower().split())
        return None if label in UNKNOWN else label
    return text


def load(db, folder):
    cols = [x[1] for x in db.execute("PRAGMA table_info(quotes)")]
    statement = "INSERT INTO quotes VALUES (" + ",".join("?" for _ in cols) + ")"
    for status in ("clean", "review"):
        path = folder / f"quotes_{status}.csv"
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            missing = set(cols) - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{path.name} missing columns: {sorted(missing)}")
            for row in reader:
                if bool(row["review_reason"].strip()) != (status == "review"):
                    raise ValueError(f"Unexpected review flag in {path.name}, row {reader.line_num}")
                db.execute(statement, [value(k, row[k]) for k in cols])
    broken = db.execute("""SELECT 1 FROM quotes GROUP BY source_sheet,excel_row
        HAVING COUNT(*)<>2 OR COUNT(DISTINCT destination_code)<>1 LIMIT 1""").fetchone()
    if broken:
        raise ValueError("Unpaired amounts or conflicting country codes. Rerun Phase 4.")
    with (folder / "sheet_audit.csv").open(encoding="utf-8-sig", newline="") as f:
        expected = {(r["sheet"], d): 2*int(r["MYS_"+d]) for r in csv.DictReader(f)
                    for d in ("BGD", "IDN") if int(r["MYS_"+d])}
    actual = {(s,d): n for s,d,n in db.execute(
        "SELECT source_sheet,destination_code,count(*) FROM quotes GROUP BY 1,2")}
    if not expected or actual != expected:
        raise ValueError("Row counts differ from sheet_audit.csv. Rerun Phase 4.")


def build(folder):
    folder = Path(folder)
    output = folder / "sql_results"
    output.mkdir(parents=True, exist_ok=True)
    target = output / "pricing.sqlite"
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        stage = Path(tmp)
        with closing(sqlite3.connect(stage / target.name)) as db:
            db.executescript((SQL / "01_schema.sql").read_text(encoding="utf-8"))
            load(db, folder)
            db.executescript((SQL / "02_analysis.sql").read_text(encoding="utf-8"))
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("SQLite integrity check failed")
            for name, order in [("coverage","1"), ("quarterly_summary","1,2,3,4"),
                                ("fee_comparisons","gap_rm DESC,1,2,3,4"), ("fee_summary","1"), ("matched_2022","1,2,4"), ("change_summary","1,2")]:
                cursor = db.execute(f"SELECT * FROM {name} ORDER BY {order}")
                labels = [v[0] for v in cursor.description]
                rows = cursor.fetchall()
                with (stage / (name+".csv")).open("w", encoding="utf-8-sig", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(labels)
                    writer.writerows(rows)
                if name in ("coverage", "fee_summary", "change_summary"):
                    print(name, *labels, sep=" | ")
                    for row in rows:
                        print("  ", *("N/A" if x is None else x for x in row), sep=" | ")
        os.replace(stage / target.name, target)
        for file in stage.glob("*.csv"):
            os.replace(file, output / file.name)
    print("Database and six CSV reports saved in", output)


if __name__ == "__main__":
    from config import PROCESSED_DATA_DIR
    build(PROCESSED_DATA_DIR)
