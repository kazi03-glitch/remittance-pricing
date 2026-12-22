"""
Cross-Border Remittance Pricing Intelligence

Module: Data Acquisition and Initial Inspection
Source: World Bank Remittance Prices Worldwide
"""

import pandas as pd

from config import RAW_DATA_FILE


def check_dataset():
    """Verify that the dataset exists."""

    if not RAW_DATA_FILE.exists():
        raise FileNotFoundError(
            f"Dataset not found at {RAW_DATA_FILE}"
        )

    file_size = RAW_DATA_FILE.stat().st_size / (1024 ** 2)

    print("=" * 60)
    print("DATASET VERIFICATION")
    print("=" * 60)

    print(f"File name: {RAW_DATA_FILE.name}")
    print(f"File size: {file_size:.2f} MB")
    print("Status: Dataset located successfully")


def inspect_workbook():
    """Identify available Excel worksheets."""

    with pd.ExcelFile(
        RAW_DATA_FILE,
        engine="openpyxl"
    ) as workbook:

        print("\n" + "=" * 60)
        print("AVAILABLE WORKSHEETS")
        print("=" * 60)

        for index, sheet in enumerate(workbook.sheet_names):
            print(f"{index}: {sheet}")

        return workbook.sheet_names


def preview_dataset(sheet_name):
    """Preview the first five rows of a worksheet."""

    df = pd.read_excel(
        RAW_DATA_FILE,
        sheet_name=sheet_name,
        engine="openpyxl",
        nrows=5
    )

    print("\n" + "=" * 60)
    print(f"WORKSHEET: {sheet_name}")
    print("=" * 60)

    print(f"Number of columns: {len(df.columns)}")

    print("\nCOLUMN NAMES")

    for index, column in enumerate(df.columns, start=1):
        print(f"{index}. {column}")

    print("\nSAMPLE DATA")
    print(df.iloc[:, :8].to_string(index=False))


if __name__ == "__main__":

    check_dataset()

    sheets = inspect_workbook()

    for sheet in sheets:
        preview_dataset(sheet)

    print("\nDataset inspection completed successfully.")