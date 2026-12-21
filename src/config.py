"""
Cross-Border Remittance Pricing Intelligence

Central project configuration.
"""

from pathlib import Path


# Project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Data directories
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
SAMPLE_DATA_DIR = DATA_DIR / "sample"

# Project directories
REPORTS_DIR = BASE_DIR / "reports"
ASSETS_DIR = BASE_DIR / "assets"
SQL_DIR = BASE_DIR / "sql"
DASHBOARD_DIR = BASE_DIR / "dashboard"

# Dataset location
RAW_DATA_FILE = RAW_DATA_DIR / "world_bank_remittance.xlsx"

# Database location
DATABASE_FILE = PROCESSED_DATA_DIR / "remittance.db"

# Initial research scope
SENDING_COUNTRY = "Malaysia"

RECEIVING_COUNTRIES = [
    "Bangladesh",
    "Indonesia"
]

# Country identifiers
COUNTRY_CODES = {
    "Malaysia": "MYS",
    "Bangladesh": "BGD",
    "Indonesia": "IDN"
}

# Currency identifiers
CURRENCY_CODES = {
    "Malaysia": "MYR",
    "Bangladesh": "BDT",
    "Indonesia": "IDR"
}

# Data source
DATA_SOURCE = "World Bank Remittance Prices Worldwide"

DATA_SOURCE_URL = (
    "https://remittanceprices.worldbank.org/data-download"
)


def create_directories():
    """Create required project directories."""

    directories = [
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        SAMPLE_DATA_DIR,
        REPORTS_DIR,
        ASSETS_DIR,
        SQL_DIR,
        DASHBOARD_DIR
    ]

    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    create_directories()

    print("Project configuration successful.")
    print(f"Project directory: {BASE_DIR}")
    print(f"Dataset location: {RAW_DATA_FILE}")
    print(f"Sending country: {SENDING_COUNTRY}")
    print(f"Receiving countries: {RECEIVING_COUNTRIES}")