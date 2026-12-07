import os
import sqlite3

DB_PATH = os.path.join("data", "finance_data.db")

def get_connection():
    os.makedirs("data", exist_ok=True)
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Master Companies Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS companies (
            ticker TEXT PRIMARY KEY,
            company_name TEXT,
            sector TEXT,
            currency TEXT
        )
    """)

    # 2. Income Statements Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS income_statements (
            ticker TEXT,
            fiscal_year INTEGER,
            revenue REAL,
            gross_profit REAL,
            operating_income REAL,
            net_income REAL,
            PRIMARY KEY (ticker, fiscal_year),
            FOREIGN KEY (ticker) REFERENCES companies(ticker)
        )
    """)

    # 3. Balance Sheets Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS balance_sheets (
            ticker TEXT,
            fiscal_year INTEGER,
            current_assets REAL,
            total_assets REAL,
            current_liabilities REAL,
            total_debt REAL,
            total_equity REAL,
            PRIMARY KEY (ticker, fiscal_year),
            FOREIGN KEY (ticker) REFERENCES companies(ticker)
        )
    """)

    # 4. Cash Flow Statements Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cash_flows (
            ticker TEXT,
            fiscal_year INTEGER,
            operating_cash_flow REAL,
            capex REAL,
            free_cash_flow REAL,
            PRIMARY KEY (ticker, fiscal_year),
            FOREIGN KEY (ticker) REFERENCES companies(ticker)
        )
    """)

    # Drop old view to apply FCF & Cash Flow columns
    cursor.execute("DROP VIEW IF EXISTS vw_financial_ratios")

    # 5. Complete SQL View: Ratios + DuPont + YoY LAG() + Free Cash Flow
    cursor.execute("""
        CREATE VIEW vw_financial_ratios AS
        WITH base_metrics AS (
            SELECT 
                c.ticker,
                c.company_name,
                c.sector,
                c.currency,
                i.fiscal_year,
                i.revenue,
                i.net_income,
                cf.operating_cash_flow,
                cf.capex,
                cf.free_cash_flow,
                b.total_assets,
                b.total_equity,
                ROUND(b.current_assets / NULLIF(b.current_liabilities, 0), 2) AS current_ratio,
                ROUND((i.gross_profit / NULLIF(i.revenue, 0)) * 100, 2) AS gross_margin_pct,
                ROUND((i.net_income / NULLIF(i.revenue, 0)) * 100, 2) AS net_margin_pct,
                ROUND((cf.free_cash_flow / NULLIF(i.revenue, 0)) * 100, 2) AS fcf_margin_pct,
                ROUND((i.net_income / NULLIF(b.total_equity, 0)) * 100, 2) AS roe_pct,
                ROUND(b.total_debt / NULLIF(b.total_equity, 0), 2) AS debt_to_equity,
                ROUND(i.revenue / NULLIF(b.total_assets, 0), 2) AS asset_turnover,
                ROUND(b.total_assets / NULLIF(b.total_equity, 0), 2) AS equity_multiplier,
                LAG(i.revenue) OVER (PARTITION BY c.ticker ORDER BY i.fiscal_year) AS prev_revenue,
                LAG(i.net_income) OVER (PARTITION BY c.ticker ORDER BY i.fiscal_year) AS prev_net_income
            FROM income_statements i
            JOIN balance_sheets b 
                ON i.ticker = b.ticker AND i.fiscal_year = b.fiscal_year
            LEFT JOIN cash_flows cf
                ON i.ticker = cf.ticker AND i.fiscal_year = cf.fiscal_year
            JOIN companies c 
                ON i.ticker = c.ticker
        )
        SELECT 
            ticker,
            company_name,
            sector,
            currency,
            fiscal_year,
            revenue,
            net_income,
            operating_cash_flow,
            capex,
            free_cash_flow,
            ROUND(((revenue - prev_revenue) / NULLIF(ABS(prev_revenue), 0)) * 100, 2) AS rev_growth_yoy_pct,
            ROUND(((net_income - prev_net_income) / NULLIF(ABS(prev_net_income), 0)) * 100, 2) AS ni_growth_yoy_pct,
            current_ratio,
            gross_margin_pct,
            net_margin_pct,
            fcf_margin_pct,
            roe_pct,
            debt_to_equity,
            asset_turnover,
            equity_multiplier
        FROM base_metrics
        ORDER BY ticker, fiscal_year ASC
    """)

    conn.commit()
    conn.close()

def delete_company(ticker_symbol):
    """Deletes a company and all its financial records across all 4 tables."""
    conn = get_connection()
    cursor = conn.cursor()
    t = ticker_symbol.upper()
    cursor.execute("DELETE FROM cash_flows WHERE ticker = ?", (t,))
    cursor.execute("DELETE FROM income_statements WHERE ticker = ?", (t,))
    cursor.execute("DELETE FROM balance_sheets WHERE ticker = ?", (t,))
    cursor.execute("DELETE FROM companies WHERE ticker = ?", (t,))
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database upgraded with Cash Flows table.")
