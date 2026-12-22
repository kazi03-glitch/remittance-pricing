"""Read both RPW worksheets once and retain Malaysian quotes for review."""
from collections import Counter
from pathlib import Path
import re
import pandas as pd
from openpyxl import load_workbook
from config import RAW_DATA_FILE, PROCESSED_DATA_DIR

SHEETS = ("Dataset (up to Q1 2016)", "Dataset (from Q2 2016)")
TARGETS = {"BGD", "IDN"}
FIELDS = ("lcu_amount", "denomination_amount", "lcu_code", "lcu_fee",
          "lcu_fx_rate", "fx_margin", "total_cost_pct")
REQUIRED = {"id", "period", "source_code", "destination_code", "firm"}
REQUIRED.update(f"{band}_{field}" for band in ("cc1", "cc2") for field in FIELDS)


def header(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value).lower().replace("%", "pct")).strip("_")


def code(value):
    return str(value or "").strip().upper()


def read_quotes(filename):
    book = load_workbook(filename, read_only=True, data_only=True)
    records, audit = [], []
    try:
        for sheet in SHEETS:
            print("Reading", sheet, flush=True)
            ws = book[sheet]
            rows = ws.iter_rows(values_only=True)
            names = [header(v) if v is not None else "" for v in next(rows)]
            missing = REQUIRED.difference(names)
            if missing:
                raise ValueError(f"{sheet} missing columns: {sorted(missing)}")
            if any(n and count > 1 for n, count in Counter(names).items()):
                raise ValueError(f"Duplicate headers in {sheet}")
            src, dst = names.index("source_code"), names.index("destination_code")
            counts = Counter()
            for rownum, row in enumerate(rows, 2):
                if all(v is None for v in row):
                    continue
                counts["rows"] += 1
                if not code(row[src]) or not code(row[dst]):
                    counts["missing_code"] += 1
                dest = code(row[dst])
                if code(row[src]) != "MYS" or dest not in TARGETS:
                    continue
                counts[dest] += 1
                item = {key: val for key, val in zip(names, row) if key}
                item.update(source_code="MYS", destination_code=dest,
                            source_sheet=sheet, excel_row=rownum)
                records.append(item)
            audit.append(dict(sheet=sheet, rows=counts["rows"],
                              missing_code=counts["missing_code"],
                              MYS_BGD=counts["BGD"], MYS_IDN=counts["IDN"]))
    finally:
        book.close()
    print(pd.DataFrame(audit).to_string(index=False))
    if not records:
        raise ValueError("No matching rows. Check workbook country codes.")
    df = pd.DataFrame(records)
    for col in df.select_dtypes(include=["object", "string"]):
        df[col] = df[col].map(lambda v: v.strip() if isinstance(v, str) else v)
    df = df.replace(["..", "", "N/A", "n/a"], pd.NA)
    df["repeated_id_period"] = df.duplicated(
        ["source_sheet", "period", "id"], keep=False) & df.id.notna()
    absent = TARGETS - set(df.destination_code)
    if absent:
        print("WARNING: No records for", sorted(absent))
    return df, pd.DataFrame(audit)


def validate():
    if not Path(RAW_DATA_FILE).is_file():
        raise FileNotFoundError(RAW_DATA_FILE)
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    df, audit = read_quotes(RAW_DATA_FILE)
    audit.to_csv(PROCESSED_DATA_DIR / "sheet_audit.csv", index=False)
    df.isna().sum().rename("missing_rows").to_csv(
        PROCESSED_DATA_DIR / "missing_values.csv", index_label="column")
    print("Selected source rows:", len(df))
    print("Rows with repeated IDs in the same period and sheet:", int(df.repeated_id_period.sum()))
    return df


if __name__ == "__main__":
    validate()
