-- A row is one price quote at one of two amounts, never a completed transfer.
CREATE TABLE quotes (
    source_sheet TEXT NOT NULL,
    excel_row INTEGER NOT NULL,
    amount_band TEXT NOT NULL CHECK(amount_band IN ('cc1','cc2')),
    source_code TEXT NOT NULL CHECK(source_code='MYS'),
    destination_code TEXT NOT NULL CHECK(destination_code IN ('BGD','IDN')),
    quarter TEXT,
    firm TEXT,
    firm_type TEXT,
    lcu_code TEXT,
    lcu_amount REAL,
    lcu_fee REAL,
    fx_margin REAL,
    total_cost_pct REAL,
    payment_instrument TEXT,
    access_point TEXT,
    pickup_method TEXT,
    speed_actual TEXT,
    review_reason TEXT,
    PRIMARY KEY (source_sheet, excel_row, amount_band),
    CHECK (review_reason IS NOT NULL OR (
        quarter IS NOT NULL AND firm IS NOT NULL AND lcu_code IS 'MYR'
        AND lcu_amount IS NOT NULL AND lcu_amount > 0 AND lcu_fee IS NOT NULL
        AND lcu_fee >= 0 AND fx_margin IS NOT NULL AND total_cost_pct IS NOT NULL))
);
CREATE INDEX quote_filter ON quotes(destination_code,quarter,amount_band,lcu_amount);
CREATE VIEW clean_quotes AS
SELECT *, ROUND(lcu_amount * total_cost_pct / 100.0, 2) AS total_cost_rm
FROM quotes WHERE review_reason IS NULL;
