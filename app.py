import io
import sqlite3
import pandas as pd
import plotly.express as px
import streamlit as st
from openpyxl.styles import Alignment, Font, PatternFill
from src.db import DB_PATH, delete_company, init_db
from src.pipeline import ingest_company, ingest_csv

st.set_page_config(page_title="Financial Ratio Analyzer", layout="wide")
st.title("📊 Automated Financial Statement & Ratio Analyzer")
st.markdown("End-to-end financial analytics pipeline powered by **Python**, **SQLite (Window Functions)**, and **Streamlit**.")

init_db()
def format_compact(val):
    """Formats large financial figures into readable K, M, B, T suffixes."""
    if pd.isna(val) or val is None:
        return "N/A"
    num = float(val)
    sign = "-" if num < 0 else ""
    num = abs(num)
    for unit in ["", "K", "M", "B", "T"]:
        if num < 1000.0:
            return f"{sign}{num:,.2f}{unit}" if unit else f"{sign}{num:,.0f}"
        num /= 1000.0
    return f"{sign}{num:,.2f}P"

def build_styled_excel(tickers):
    """Exports a multi-sheet formatted Excel workbook directly from SQLite tables."""
    conn = sqlite3.connect(DB_PATH)
    placeholders = ",".join(["?"] * len(tickers))

    sheets = {
        "Summary_Ratios": pd.read_sql(f"SELECT * FROM vw_financial_ratios WHERE ticker IN ({placeholders})", conn, params=tickers),
        "Income_Statements": pd.read_sql(f"SELECT * FROM income_statements WHERE ticker IN ({placeholders}) ORDER BY ticker, fiscal_year", conn, params=tickers),
        "Balance_Sheets": pd.read_sql(f"SELECT * FROM balance_sheets WHERE ticker IN ({placeholders}) ORDER BY ticker, fiscal_year", conn, params=tickers),
        "Cash_Flows": pd.read_sql(f"SELECT * FROM cash_flows WHERE ticker IN ({placeholders}) ORDER BY ticker, fiscal_year", conn, params=tickers),
    }
    conn.close()

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        for sheet_name, sheet_df in sheets.items():
            sheet_df.to_excel(writer, index=False, sheet_name=sheet_name)
            ws = writer.sheets[sheet_name]

            for col_idx, col_cells in enumerate(ws.columns, start=1):
                header_cell = col_cells[0]
                header_cell.fill = header_fill
                header_cell.font = header_font
                header_cell.alignment = Alignment(horizontal="center")

                max_len = max(len(str(cell.value or "")) for cell in col_cells)
                ws.column_dimensions[header_cell.column_letter].width = max(max_len + 4, 14)

    return buffer.getvalue()

# --- SIDEBAR: 1. API FETCH ---
st.sidebar.header("⚙️ 1. Fetch Live Ticker")
new_ticker = st.sidebar.text_input("Ticker Symbol (e.g., NVDA, JPM, JFC.PS)").strip().upper()
if st.sidebar.button("Fetch & Load to SQLite"):
    if new_ticker:
        with st.spinner(f"Ingesting {new_ticker} financial statements..."):
            ingest_company(new_ticker)
        st.sidebar.success(f"Loaded {new_ticker}!")
        st.rerun()
    else:
        st.sidebar.warning("Please enter a valid ticker symbol.")

st.sidebar.divider()

# --- SIDEBAR: 2. CUSTOM / PSE CSV UPLOAD ---
st.sidebar.header("📂 2. Upload Custom / PSE CSV")

sample_csv = pd.DataFrame([
    {
        "ticker": "JFC_CUSTOM", "company_name": "Jollibee Foods Corp (Sample)",
        "sector": "Consumer Cyclical", "currency": "PHP", "fiscal_year": 2023,
        "revenue": 244000, "gross_profit": 45000, "operating_income": 14400, "net_income": 8700,
        "current_assets": 61000, "total_assets": 240000, "current_liabilities": 58000,
        "total_debt": 52000, "total_equity": 81000, "operating_cash_flow": 22100, "capex": 11200
    },
    {
        "ticker": "JFC_CUSTOM", "company_name": "Jollibee Foods Corp (Sample)",
        "sector": "Consumer Cyclical", "currency": "PHP", "fiscal_year": 2024,
        "revenue": 269000, "gross_profit": 51000, "operating_income": 16500, "net_income": 10300,
        "current_assets": 68000, "total_assets": 255000, "current_liabilities": 62000,
        "total_debt": 54000, "total_equity": 89000, "operating_cash_flow": 26400, "capex": 13500
    }
]).to_csv(index=False).encode("utf-8")

st.sidebar.download_button(
    label="⬇️ Download Multi-Year CSV Template",
    data=sample_csv,
    file_name="financial_statement_template.csv",
    mime="text/csv"
)

uploaded_csv = st.sidebar.file_uploader("Upload Filled CSV", type=["csv"])
if uploaded_csv is not None:
    if st.sidebar.button("Import CSV into SQLite"):
        try:
            ingest_csv(uploaded_csv)
            st.sidebar.success("CSV data imported successfully!")
            st.rerun()
        except Exception as e:
            st.sidebar.error(f"Upload failed: {e}")

st.sidebar.divider()
# --- LOAD DATA FROM SQLITE VIEW ---
conn = sqlite3.connect(DB_PATH)
df = pd.read_sql("SELECT * FROM vw_financial_ratios", conn)
conn.close()

if df.empty:
    st.warning("No data in database yet. Use the sidebar to fetch a ticker or upload a CSV!")
    st.stop()

available_tickers = df["ticker"].unique().tolist()
selected_tickers = st.sidebar.multiselect(
    "Select Companies to Compare",
    options=available_tickers,
    default=available_tickers[:3]
)

# --- SIDEBAR: 3. DATABASE RECORD MANAGER ---
st.sidebar.divider()
st.sidebar.header("🗑️ 3. Manage Database")
ticker_to_delete = st.sidebar.selectbox("Remove Company from DB", options=[""] + available_tickers)
if st.sidebar.button("Delete Selected Company"):
    if ticker_to_delete:
        delete_company(ticker_to_delete)
        st.sidebar.success(f"Removed {ticker_to_delete} from SQLite.")
        st.rerun()

if not selected_tickers:
    st.info("Select at least one company in the sidebar to view analytics.")
    st.stop()

filtered_df = df[df["ticker"].isin(selected_tickers)]

# --- SECTION 1: LATEST YEAR KPI SNAPSHOT & AUTOMATED COMMENTARY ---
st.subheader("📌 Latest Fiscal Year Snapshot")
latest_year = filtered_df["fiscal_year"].max()
latest_df = filtered_df[filtered_df["fiscal_year"] == latest_year]

cols = st.columns(len(latest_df))
for idx, (_, row) in enumerate(latest_df.iterrows()):
    with cols[idx]:
        rev_delta = f"{row['rev_growth_yoy_pct']}% YoY Rev" if pd.notna(row['rev_growth_yoy_pct']) else None
        st.metric(
            label=f"{row['ticker']} ({int(row['fiscal_year'])}) Net Margin",
            value=f"{row['net_margin_pct']}%",
            delta=rev_delta
        )
        fcf_display = f"{row['fcf_margin_pct']}%" if pd.notna(row['fcf_margin_pct']) else "N/A"
        st.caption(f"FCF Margin: **{fcf_display}** | Current: **{row['current_ratio']}** | ROE: **{row['roe_pct']}%**")

# Automated Executive Analyst Commentary
if len(latest_df) >= 1:
    top_margin_row = latest_df.loc[latest_df["net_margin_pct"].idxmax()]
    top_roe_row = latest_df.loc[latest_df["roe_pct"].idxmax()]

    driver = "high financial leverage" if top_roe_row["equity_multiplier"] > 3.0 else (
        "strong net profit margins" if top_roe_row["net_margin_pct"] > 15.0 else "efficient asset turnover"
    )

    summary_text = (
        f"**Executive Summary ({int(latest_year)}):** **{top_margin_row['company_name']} ({top_margin_row['ticker']})** "
        f"led the selected peer group in profitability with a **{top_margin_row['net_margin_pct']}%** Net Margin. "
        f"Meanwhile, **{top_roe_row['company_name']} ({top_roe_row['ticker']})** generated the highest Return on Equity "
        f"at **{top_roe_row['roe_pct']}%**, supported primarily by **{driver}** "
        f"(Equity Multiplier: {top_roe_row['equity_multiplier']}x, Asset Turnover: {top_roe_row['asset_turnover']}x)."
    )
    st.info(summary_text)

st.divider()

# --- SECTION 2: INTERACTIVE TREND CHARTS ---
st.subheader("📈 Profitability, Cash Flow & Solvency Trends")

col1, col2 = st.columns(2)

with col1:
    fig_margin = px.line(
        filtered_df, x="fiscal_year", y="net_margin_pct", color="ticker", markers=True,
        title="Net Profit Margin (%) Over Time",
        labels={"fiscal_year": "Fiscal Year", "net_margin_pct": "Net Margin (%)"}
    )
    fig_margin.update_xaxes(dtick=1)
    st.plotly_chart(fig_margin, use_container_width=True)

with col2:
    fig_fcf = px.line(
        filtered_df.dropna(subset=["fcf_margin_pct"]),
        x="fiscal_year", y="fcf_margin_pct", color="ticker", markers=True,
        title="Free Cash Flow (FCF) Margin (%) Over Time",
        labels={"fiscal_year": "Fiscal Year", "fcf_margin_pct": "FCF Margin (%)"}
    )
    fig_fcf.update_xaxes(dtick=1)
    st.plotly_chart(fig_fcf, use_container_width=True)

col3, col4 = st.columns(2)

with col3:
    fig_growth = px.bar(
        filtered_df.dropna(subset=["rev_growth_yoy_pct"]),
        x="fiscal_year", y="rev_growth_yoy_pct", color="ticker", barmode="group",
        title="YoY Revenue Growth (%) [Computed via SQL LAG()]",
        labels={"fiscal_year": "Fiscal Year", "rev_growth_yoy_pct": "YoY Revenue Growth (%)"}
    )
    fig_growth.update_xaxes(dtick=1)
    st.plotly_chart(fig_growth, use_container_width=True)

with col4:
    fig_curr = px.bar(
        filtered_df, x="fiscal_year", y="current_ratio", color="ticker", barmode="group",
        title="Current Ratio (Liquidity) Comparison",
        labels={"fiscal_year": "Fiscal Year", "current_ratio": "Current Ratio"}
    )
    fig_curr.add_hline(y=1.0, line_dash="dash", line_color="red", annotation_text="1.0 Liquidity Threshold")
    fig_curr.update_xaxes(dtick=1)
    st.plotly_chart(fig_curr, use_container_width=True)

st.divider()
# --- SECTION 3: DUPONT ROE DECOMPOSITION ---
st.subheader("🔬 DuPont ROE Decomposition (Latest Year)")
st.markdown(r"$\text{ROE} = \text{Net Profit Margin} \times \text{Asset Turnover} \times \text{Equity Multiplier}$")

dupont_cols = ["ticker", "company_name", "fiscal_year", "net_margin_pct", "asset_turnover", "equity_multiplier", "roe_pct"]
st.dataframe(
    latest_df[dupont_cols].rename(columns={
        "ticker": "Ticker",
        "company_name": "Company",
        "fiscal_year": "Year",
        "net_margin_pct": "Net Margin (%)",
        "asset_turnover": "Asset Turnover (x)",
        "equity_multiplier": "Equity Multiplier (x)",
        "roe_pct": "ROE (%)"
    }),
    use_container_width=True,
    hide_index=True
)

st.divider()

# --- SECTION 4: AUTOMATED FINANCIAL HEALTH ALERTS & MULTI-SHEET EXCEL EXPORT ---
st.subheader("🚦 Automated Financial Health Alerts (Latest Year)")
for _, row in latest_df.iterrows():
    alerts = []
    if pd.notna(row["current_ratio"]) and row["current_ratio"] < 1.0:
        alerts.append(f"⚠️ Low Liquidity (Current Ratio: {row['current_ratio']} < 1.0)")
    if pd.notna(row["debt_to_equity"]) and row["debt_to_equity"] > 2.0:
        alerts.append(f"⚠️ High Leverage (D/E: {row['debt_to_equity']} > 2.0)")
    if pd.notna(row["fcf_margin_pct"]) and row["fcf_margin_pct"] < 0:
        alerts.append(f"💸 Negative Free Cash Flow Margin ({row['fcf_margin_pct']}%)")
    if pd.notna(row["rev_growth_yoy_pct"]) and row["rev_growth_yoy_pct"] < 0:
        alerts.append(f"📉 Revenue Contraction ({row['rev_growth_yoy_pct']}% YoY)")

    if alerts:
        st.warning(f"**{row['company_name']} ({row['ticker']})**: " + " | ".join(alerts))
    else:
        st.success(f"**{row['company_name']} ({row['ticker']})**: Healthy liquidity, cash generation, growth, and leverage metrics.")

with st.expander("📋 View Full SQLite Ratio Table & Multi-Sheet Excel Export"):
    number_mode = st.radio(
        "Number Display Format",
        options=["Compact (e.g., 1.25B / 450M)", "Raw Full Digits (e.g., 1,250,000,000)"],
        horizontal=True
    )

    display_df = filtered_df.copy()
    money_cols = ["revenue", "net_income", "operating_cash_flow", "capex", "free_cash_flow"]

    if number_mode.startswith("Compact"):
        for col in money_cols:
            if col in display_df.columns:
                display_df[col] = display_df[col].apply(format_compact)
    else:
        for col in money_cols:
            if col in display_df.columns:
                display_df[col] = display_df[col].apply(lambda x: f"{x:,.0f}" if pd.notna(x) else "N/A")

    st.dataframe(display_df, use_container_width=True, hide_index=True)

    excel_data = build_styled_excel(selected_tickers)
    st.download_button(
        label="📊 Download Full Multi-Sheet Financial Workbook (.xlsx)",
        data=excel_data,
        file_name="financial_analysis_workbook.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
