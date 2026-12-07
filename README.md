# 📊 Automated Financial Statement & Ratio Pipeline

An end-to-end financial data engineering and business intelligence application built with **Python**, **SQLite**, **Plotly**, and **Streamlit**.

## 🚀 Key Features
- **Automated ETL Ingestion:** Fetches multi-year Income Statements, Balance Sheets, and Cash Flow Statements via `yfinance` or custom multi-year CSV templates (ideal for PSE / private companies).
- **Normalized Relational Schema (SQLite):** Stores raw financial figures across 4 relational tables (`companies`, `income_statements`, `balance_sheets`, `cash_flows`).
- **SQL Analytical Engine:** Uses a dynamic SQL View (`vw_financial_ratios`) with `LAG()` window functions to compute YoY revenue/net income growth, Liquidity, Profitability, Solvency, Free Cash Flow (FCF) Margin, and DuPont ROE components directly in the database layer.
- **Interactive BI Dashboard & Excel Export:** Features peer benchmarking charts, automated executive summaries, financial health risk alerts, compact/raw number toggles, and 1-click multi-sheet styled `.xlsx` report generation.

## 🛠️ Tech Stack
- **Language:** Python 3.10+
- **Database:** SQLite3 (Relational Schema + SQL Views + Window Functions)
- **Data & Reporting:** Pandas, OpenPyXL, yfinance
- **Frontend & Visualization:** Streamlit, Plotly

## 💻 How to Run Locally
1. Clone the repository:
   ```bash
   git clone https://github.com
   cd financial-ratio-pipeline
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the ETL pipeline (optional, app also auto-initializes):
   ```bash
   python -m src.pipeline
   ```
4. Launch the Streamlit dashboard:
   ```bash
   streamlit run app.py
   ```
