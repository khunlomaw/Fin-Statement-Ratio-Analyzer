import pandas as pd
import yfinance as yf
from src.db import get_connection, init_db

def safe_get(df, row_names, col):
    """Safely extracts a value even if Yahoo Finance varies the row label."""
    if df is None or df.empty or col not in df.columns:
        return 0.0
    for name in row_names:
        if name in df.index:
            val = df.loc[name, col]
            return float(val) if pd.notna(val) else 0.0
    return 0.0

def ingest_company(ticker_symbol):
    print(f"Fetching data for {ticker_symbol}...")
    ticker = yf.Ticker(ticker_symbol)
    info = ticker.info

    inc_stmt = ticker.financials
    bal_sheet = ticker.balance_sheet
    cash_flow = ticker.cashflow

    if inc_stmt.empty or bal_sheet.empty:
        print(f"No financial statement data found for {ticker_symbol}.")
        return

    conn = get_connection()
    cursor = conn.cursor()

    # 1. Insert Company Metadata
    cursor.execute(
        """
        INSERT OR REPLACE INTO companies (ticker, company_name, sector, currency)
        VALUES (?, ?, ?, ?)
    """,
        (
            ticker_symbol.upper(),
            info.get("shortName", ticker_symbol),
            info.get("sector", "Unknown"),
            info.get("financialCurrency", "USD"),
        ),
    )

    # 2. Extract & Load Income Statement
    for col in inc_stmt.columns:
        year = col.year
        revenue = safe_get(inc_stmt, ["Total Revenue", "Operating Revenue"], col)
        gross_profit = safe_get(inc_stmt, ["Gross Profit"], col)
        op_income = safe_get(
            inc_stmt, ["Operating Income", "Total Operating Income As Reported"], col
        )
        net_income = safe_get(inc_stmt, ["Net Income"], col)

        cursor.execute(
            """
            INSERT OR REPLACE INTO income_statements 
            (ticker, fiscal_year, revenue, gross_profit, operating_income, net_income)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
            (ticker_symbol.upper(), year, revenue, gross_profit, op_income, net_income),
        )

    # 3. Extract & Load Balance Sheet
    for col in bal_sheet.columns:
        year = col.year
        curr_assets = safe_get(bal_sheet, ["Current Assets"], col)
        tot_assets = safe_get(bal_sheet, ["Total Assets"], col)
        curr_liab = safe_get(bal_sheet, ["Current Liabilities"], col)
        tot_debt = safe_get(
            bal_sheet, ["Total Debt", "Long Term Debt And Capital Lease Obligation"], col
        )
        tot_equity = safe_get(
            bal_sheet, ["Stockholders Equity", "Total Equity Gross Minority Interest"], col
        )

        cursor.execute(
            """
            INSERT OR REPLACE INTO balance_sheets 
            (ticker, fiscal_year, current_assets, total_assets, current_liabilities, total_debt, total_equity)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
            (
                ticker_symbol.upper(),
                year,
                curr_assets,
                tot_assets,
                curr_liab,
                tot_debt,
                tot_equity,
            ),
        )

    # 4. Extract & Load Cash Flow Statement
    if cash_flow is not None and not cash_flow.empty:
        for col in cash_flow.columns:
            year = col.year
            ocf = safe_get(
                cash_flow,
                ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"],
                col,
            )
            # Yahoo Finance typically reports CapEx as a negative cash outflow
            raw_capex = safe_get(
                cash_flow, ["Capital Expenditure", "Purchase Of PPE"], col
            )
            capex = abs(raw_capex)
            fcf = ocf - capex

            cursor.execute(
                """
                INSERT OR REPLACE INTO cash_flows
                (ticker, fiscal_year, operating_cash_flow, capex, free_cash_flow)
                VALUES (?, ?, ?, ?, ?)
            """,
                (ticker_symbol.upper(), year, ocf, capex, fcf),
            )

    conn.commit()
    conn.close()
    print(f"Successfully loaded {ticker_symbol}!")

def ingest_csv(uploaded_file):
    """Ingests a standardized CSV (including Cash Flow metrics) into SQLite."""
    df = pd.read_csv(uploaded_file)

    required_cols = {
        "ticker", "company_name", "sector", "currency", "fiscal_year",
        "revenue", "gross_profit", "operating_income", "net_income",
        "current_assets", "total_assets", "current_liabilities",
        "total_debt", "total_equity", "operating_cash_flow", "capex"
    }
    if not required_cols.issubset(set(df.columns)):
        missing = required_cols - set(df.columns)
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    conn = get_connection()
    cursor = conn.cursor()

    for _, row in df.iterrows():
        ticker = str(row["ticker"]).strip().upper()
        year = int(row["fiscal_year"])
        ocf = float(row["operating_cash_flow"])
        capex = abs(float(row["capex"]))
        fcf = ocf - capex

        cursor.execute("""
            INSERT OR REPLACE INTO companies (ticker, company_name, sector, currency)
            VALUES (?, ?, ?, ?)
        """, (ticker, row["company_name"], row["sector"], row["currency"]))

        cursor.execute("""
            INSERT OR REPLACE INTO income_statements 
            (ticker, fiscal_year, revenue, gross_profit, operating_income, net_income)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            ticker, year,
            float(row["revenue"]), float(row["gross_profit"]),
            float(row["operating_income"]), float(row["net_income"])
        ))

        cursor.execute("""
            INSERT OR REPLACE INTO balance_sheets 
            (ticker, fiscal_year, current_assets, total_assets, current_liabilities, total_debt, total_equity)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            ticker, year,
            float(row["current_assets"]), float(row["total_assets"]),
            float(row["current_liabilities"]), float(row["total_debt"]),
            float(row["total_equity"])
        ))

        cursor.execute("""
            INSERT OR REPLACE INTO cash_flows
            (ticker, fiscal_year, operating_cash_flow, capex, free_cash_flow)
            VALUES (?, ?, ?, ?, ?)
        """, (ticker, year, ocf, capex, fcf))

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    for symbol in ["AAPL", "MSFT", "GOOGL"]:
        ingest_company(symbol)
