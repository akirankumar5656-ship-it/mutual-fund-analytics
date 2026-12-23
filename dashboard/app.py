"""Interactive 5-page Streamlit Dashboard for Bluestock Mutual Fund Analytics."""

from pathlib import Path
import sys
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.recommender import recommend_funds  # noqa: E402

st.set_page_config(
    page_title="Bluestock Mutual Fund Analytics",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data
def load_csv(name: str) -> pd.DataFrame:
    """Load a processed CSV file by filename if it exists."""
    path = PROCESSED_DIR / name
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


@st.cache_data
def load_all_datasets() -> dict[str, pd.DataFrame]:
    """Load and parse all cleaned datasets and analytics outputs for dashboard pages."""
    names = {
        "fund_master": "clean_fund_master.csv",
        "nav": "clean_nav.csv",
        "aum": "clean_aum_by_fund_house.csv",
        "sip": "clean_monthly_sip_inflows.csv",
        "cat_inflows": "clean_category_inflows.csv",
        "folios": "clean_industry_folio_count.csv",
        "scheme_perf": "clean_performance.csv",
        "txns": "clean_transactions.csv",
        "holdings": "clean_portfolio_holdings.csv",
        "benchmarks": "clean_benchmark_indices.csv",
        "scorecard": "fund_scorecard.csv",
        "alpha_beta": "alpha_beta.csv",
        "var_cvar": "var_cvar_report.csv",
        "cohorts": "cohort_analysis.csv",
        "continuity": "sip_continuity.csv",
        "hhi": "sector_hhi.csv",
        "monte_carlo": "monte_carlo_5yr.csv",
        "markowitz": "markowitz_weights.csv",
    }
    data = {k: load_csv(v) for k, v in names.items()}
    if not data["nav"].empty:
        data["nav"]["nav_date"] = pd.to_datetime(data["nav"]["nav_date"])
    if not data["benchmarks"].empty:
        data["benchmarks"]["date"] = pd.to_datetime(data["benchmarks"]["date"])
    if not data["txns"].empty:
        data["txns"]["transaction_date"] = pd.to_datetime(data["txns"]["transaction_date"])
    if not data["aum"].empty:
        dt = pd.to_datetime(data["aum"]["date"])
        data["aum"]["date_dt"] = dt
        data["aum"]["year"] = dt.dt.year
        data["aum"]["month_label"] = dt.dt.strftime("%b %Y")
    if not data["sip"].empty:
        data["sip"]["year"] = data["sip"]["month"].astype(str).str.slice(0, 4).astype(int)
    if not data["scorecard"].empty and not data["scheme_perf"].empty:
        aum_map = data["scheme_perf"].set_index("amfi_code")["aum_crore"].to_dict()
        data["scorecard"]["aum_crore"] = data["scorecard"]["amfi_code"].map(aum_map).fillna(5000.0)
    if not data["holdings"].empty and not data["fund_master"].empty:
        sub_map = data["fund_master"].set_index("amfi_code")["sub_category"].to_dict()
        data["holdings"]["sub_category"] = data["holdings"]["amfi_code"].map(sub_map).fillna("Other")
    return data


def render_industry_overview(data: dict[str, pd.DataFrame]) -> None:
    """Render Page 1 (Industry Overview) with Year and AMC slicers."""
    st.title("Page 1 — Industry Overview (2022–2025)")
    aum = data["aum"].copy()
    folios = data["folios"].copy()
    sip = data["sip"].copy()

    col_f1, col_f2 = st.columns(2)
    years = sorted(aum["year"].unique().tolist())
    sel_years = col_f1.multiselect("Filter Years (2022–2025)", years, default=years)
    amcs = sorted(aum["fund_house"].unique().tolist())
    sel_amcs = col_f2.multiselect("Filter Fund Houses (AMCs)", amcs, default=amcs)

    aum_f = aum[aum["year"].isin(sel_years) & aum["fund_house"].isin(sel_amcs)]
    latest_date = aum["date"].max()
    latest_aum_df = aum[aum["date"] == latest_date]
    total_aum_latest = latest_aum_df["aum_lakh_crore"].sum()
    total_schemes_latest = int(latest_aum_df["num_schemes"].sum())
    latest_sip = sip.sort_values("month").iloc[-1]
    latest_folio = folios.sort_values("month").iloc[-1]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Top-10 AMC AUM (Dec 2025)", f"₹{total_aum_latest:.2f}L Cr", "Industry ~₹81L Cr")
    m2.metric("Monthly SIP Inflow (Dec 2025)", f"₹{latest_sip['sip_inflow_crore']:,.0f} Cr", "All-Time Peak")
    m3.metric("Total Folios (Dec 2025)", f"{latest_folio['total_folios_crore']:.2f} Cr", "vs 13.26 Cr Jan 2022")
    m4.metric("Top-10 AMC Schemes", f"{total_schemes_latest:,}", "40 tracked in Nav/Master")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Industry Top-10 AMC AUM Trend (2022–2025)")
        if not aum_f.empty:
            trend = aum_f.groupby("date_dt", as_index=False)["aum_lakh_crore"].sum().sort_values("date_dt")
            fig_trend = px.line(
                trend,
                x="date_dt",
                y="aum_lakh_crore",
                markers=True,
                labels={"aum_lakh_crore": "Aggregate AUM (₹ Lakh Cr)", "date_dt": "Reporting Date"},
                template="plotly_white",
            )
            fig_trend.update_traces(line={"width": 3, "color": "#1D4ED8"})
            st.plotly_chart(fig_trend, width="stretch")

    with c2:
        st.subheader("AUM by Fund House — Latest Snapshot (₹ Lakh Crore)")
        if not aum_f.empty:
            latest_f = aum_f[aum_f["date"] == aum_f["date"].max()].sort_values("aum_lakh_crore", ascending=True)
            fig_amc = px.bar(
                latest_f,
                x="aum_lakh_crore",
                y="fund_house",
                orientation="h",
                text="aum_lakh_crore",
                color="aum_lakh_crore",
                color_continuous_scale="Blues",
                labels={"aum_lakh_crore": "AUM (₹ Lakh Cr)", "fund_house": "AMC"},
                template="plotly_white",
            )
            st.plotly_chart(fig_amc, width="stretch")

    st.subheader("Industry Folio Expansion (13.26 Cr Jan 2022 -> 26.12 Cr Dec 2025)")
    fig_fol = px.line(
        folios.sort_values("month"),
        x="month",
        y=["total_folios_crore", "equity_folios_crore", "debt_folios_crore"],
        markers=True,
        labels={"value": "Folios (Crore)", "month": "Month", "variable": "Segment"},
        template="plotly_white",
    )
    st.plotly_chart(fig_fol, width="stretch")


def render_fund_performance(data: dict[str, pd.DataFrame]) -> None:
    """Render Page 2 (Fund Performance, Scorecard & NAV Drill-Through)."""
    st.title("Page 2 — Fund Performance, Risk-Return & NAV Drill-Through")
    sc = data["scorecard"].copy()
    nav = data["nav"].copy()
    bench = data["benchmarks"].copy()

    col_f1, col_f2, col_f3 = st.columns(3)
    houses = sorted(sc["fund_house"].dropna().unique().tolist())
    sel_houses = col_f1.multiselect("Slicer: Fund House", houses, default=houses)
    cats = ["All"] + sorted(sc["category"].dropna().unique().tolist())
    sel_cat = col_f2.selectbox("Slicer: Category", cats)
    plans = ["All"] + sorted(sc["plan"].dropna().unique().tolist())
    sel_plan = col_f3.selectbox("Slicer: Plan (Direct / Regular)", plans)

    sc_f = sc[sc["fund_house"].isin(sel_houses)]
    if sel_cat != "All":
        sc_f = sc_f[sc_f["category"] == sel_cat]
    if sel_plan != "All":
        sc_f = sc_f[sc_f["plan"] == sel_plan]
    sc_f = sc_f.sort_values("composite_score", ascending=False)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Filtered Schemes", f"{len(sc_f)}")
    if not sc_f.empty:
        top_row = sc_f.iloc[0]
        m2.metric("Leader Scheme", str(top_row["scheme_name"])[:28], f"Score {top_row['composite_score']:.2f}")
        m3.metric("Median Sharpe Ratio", f"{sc_f['sharpe_ratio'].median():.2f}")
        m4.metric("Median 3Y CAGR", f"{sc_f['cagr_3yr_pct'].median():.2f}%")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Return (X) vs Risk/StdDev (Y) — Bubble Size = AUM")
        if not sc_f.empty:
            fig_sc = px.scatter(
                sc_f,
                x="cagr_3yr_pct",
                y="ann_std_dev_pct",
                size="aum_crore",
                color="risk_category",
                hover_name="scheme_name",
                hover_data=["amfi_code", "sharpe_ratio", "alpha_pct", "beta", "composite_score"],
                labels={"cagr_3yr_pct": "3Y Return CAGR (%)", "ann_std_dev_pct": "Annualized StdDev / Risk (%)"},
                template="plotly_white",
            )
            st.plotly_chart(fig_sc, width="stretch")

    with c2:
        st.subheader("Sortable Fund Scorecard Table")
        display_cols = [
            "overall_rank",
            "amfi_code",
            "scheme_name",
            "fund_house",
            "category",
            "plan",
            "cagr_3yr_pct",
            "sharpe_ratio",
            "alpha_pct",
            "max_drawdown_pct",
            "composite_score",
        ]
        avail = [c for c in display_cols if c in sc_f.columns]
        st.dataframe(sc_f[avail].reset_index(drop=True), width="stretch", height=360)

    st.subheader("Interactive Drill-Through: Fund NAV Line vs NIFTY Benchmarks")
    if not sc_f.empty and not nav.empty and not bench.empty:
        scheme_options = sc_f["scheme_name"].tolist()
        selected_scheme = st.selectbox("Drill-Through Fund Selector (from Scorecard above)", scheme_options, index=0)
        sel_code = str(sc_f.loc[sc_f["scheme_name"] == selected_scheme, "amfi_code"].iloc[0])

        nav["amfi_code_str"] = nav["amfi_code"].astype(str)
        f_nav = nav[nav["amfi_code_str"] == sel_code].sort_values("nav_date").copy()
        f_nav["norm"] = f_nav["nav"] / f_nav["nav"].iloc[0] * 100.0
        b_sub = bench[bench["index_name"].isin(["NIFTY50", "NIFTY100"])].sort_values("date").copy()
        b_sub["norm"] = b_sub.groupby("index_name")["close_value"].transform(lambda s: s / s.iloc[0] * 100.0)

        fig_drill = go.Figure()
        fig_drill.add_trace(
            go.Scatter(
                x=f_nav["nav_date"],
                y=f_nav["norm"],
                mode="lines",
                name=f"{selected_scheme} (Indexed)",
                line={"width": 2.5, "color": "#1D4ED8"},
                customdata=f_nav["nav"],
                hovertemplate="%{x|%Y-%m-%d}<br>Indexed: %{y:.2f}<br>NAV: ₹%{customdata:.2f}<extra></extra>",
            )
        )
        for bname, bgrp in b_sub.groupby("index_name"):
            fig_drill.add_trace(
                go.Scatter(
                    x=bgrp["date"],
                    y=bgrp["norm"],
                    mode="lines",
                    name=bname,
                    line={"dash": "dash", "width": 2},
                )
            )
        fig_drill.update_layout(
            template="plotly_white",
            yaxis_title="Indexed Growth (Base = 100)",
            xaxis_title="Date",
            hovermode="x unified",
        )
        st.plotly_chart(fig_drill, width="stretch")


def render_investor_analytics(data: dict[str, pd.DataFrame]) -> None:
    """Render Page 3 (Investor Analytics & Demographics) with state/age/tier slicers."""
    st.title("Page 3 — Investor Analytics, Demographics & Monthly Volume")
    txns = data["txns"].copy()

    col_f1, col_f2, col_f3 = st.columns(3)
    states = sorted(txns["state"].dropna().unique().tolist())
    sel_states = col_f1.multiselect("Slicer: State", states, default=states)
    ages = sorted(txns["age_group"].dropna().unique().tolist())
    sel_ages = col_f2.multiselect("Slicer: Age Group", ages, default=ages)
    tiers = ["All"] + sorted(txns["city_tier"].dropna().unique().tolist())
    sel_tier = col_f3.selectbox("Slicer: City Tier", tiers)

    tx_f = txns[txns["state"].isin(sel_states) & txns["age_group"].isin(sel_ages)]
    if sel_tier != "All":
        tx_f = tx_f[tx_f["city_tier"] == sel_tier]

    total_cr = tx_f["amount_inr"].sum() / 1e7
    uniq_inv = tx_f["investor_id"].nunique()
    avg_sip = tx_f.loc[tx_f["transaction_type"] == "SIP", "amount_inr"].mean() if not tx_f.empty else 0.0
    verified_pct = (tx_f["kyc_status"] == "Verified").mean() * 100.0 if not tx_f.empty else 0.0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Filtered Transaction Volume", f"₹{total_cr:,.2f} Cr")
    m2.metric("Unique Investors", f"{uniq_inv:,}")
    m3.metric("Avg SIP Ticket Size", f"₹{avg_sip:,.0f}" if pd.notna(avg_sip) else "₹0")
    m4.metric("KYC Verified Rate", f"{verified_pct:.1f}%")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Transaction Amount by State (₹ Crore)")
        st_agg = (
            tx_f.groupby("state", as_index=False)["amount_inr"]
            .sum()
            .assign(amount_cr=lambda d: d["amount_inr"] / 1e7)
            .sort_values("amount_cr")
        )
        fig_st = px.bar(
            st_agg,
            x="amount_cr",
            y="state",
            orientation="h",
            labels={"amount_cr": "Volume (₹ Cr)", "state": "State"},
            template="plotly_white",
        )
        st.plotly_chart(fig_st, width="stretch")

    with c2:
        st.subheader("SIP / Lumpsum / Redemption Split (Donut)")
        tx_split = tx_f.groupby("transaction_type", as_index=False)["amount_inr"].sum()
        fig_donut = px.pie(
            tx_split,
            names="transaction_type",
            values="amount_inr",
            hole=0.5,
            template="plotly_white",
        )
        st.plotly_chart(fig_donut, width="stretch")

    c3, c4 = st.columns(2)
    with c3:
        st.subheader("Age Group vs Avg SIP Amount (₹)")
        sip_only = tx_f[tx_f["transaction_type"] == "SIP"]
        age_agg = sip_only.groupby("age_group", as_index=False)["amount_inr"].mean()
        fig_age = px.bar(
            age_agg,
            x="age_group",
            y="amount_inr",
            color="age_group",
            labels={"amount_inr": "Average SIP (₹)", "age_group": "Age Group"},
            template="plotly_white",
        )
        st.plotly_chart(fig_age, width="stretch")

    with c4:
        st.subheader("Monthly Transaction Volume Trend (₹ Crore)")
        if not tx_f.empty:
            monthly = (
                tx_f.assign(ym=tx_f["transaction_date"].dt.to_period("M").astype(str))
                .groupby("ym", as_index=False)["amount_inr"]
                .sum()
                .assign(amount_cr=lambda d: d["amount_inr"] / 1e7)
                .sort_values("ym")
            )
            fig_m = px.line(
                monthly,
                x="ym",
                y="amount_cr",
                markers=True,
                labels={"ym": "Month", "amount_cr": "Gross Volume (₹ Cr)"},
                template="plotly_white",
            )
            st.plotly_chart(fig_m, width="stretch")


def render_sip_market_trends(data: dict[str, pd.DataFrame]) -> None:
    """Render Page 4 (Dual-axis SIP + Nifty 50 & FY25 Category Flows)."""
    st.title("Page 4 — SIP Inflows, Nifty 50 & Category Flows")
    sip = data["sip"].copy()
    bench = data["benchmarks"].copy()
    cat = data["cat_inflows"].copy()

    col_f1, col_f2 = st.columns(2)
    sip_years = sorted(sip["year"].unique().tolist())
    sel_sip_years = col_f1.multiselect("Slicer: SIP Calendar Years", sip_years, default=sip_years)
    cat_list = sorted(cat["category"].unique().tolist())
    sel_cats = col_f2.multiselect("Slicer: Flow Categories", cat_list, default=cat_list)

    sip_f = sip[sip["year"].isin(sel_sip_years)].sort_values("month").copy()
    sip_f["ym"] = sip_f["month"].astype(str)

    nifty = bench[bench["index_name"] == "NIFTY50"].copy()
    nifty["ym"] = nifty["date"].dt.to_period("M").astype(str)
    nifty_m = nifty.groupby("ym", as_index=False)["close_value"].mean()
    dual_df = sip_f.merge(nifty_m, on="ym", how="left")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Peak Monthly SIP", f"₹{sip_f['sip_inflow_crore'].max():,.0f} Cr" if not sip_f.empty else "₹0")
    m2.metric("Active SIP Accounts", f"{sip_f['active_sip_accounts_crore'].iloc[-1]:.2f} Cr" if not sip_f.empty else "0")
    cat_f = cat[cat["category"].isin(sel_cats)]
    top_cat = cat_f.groupby("category")["net_inflow_crore"].sum().idxmax() if not cat_f.empty else "-"
    m3.metric("Top FY25 Net Inflow Category", top_cat)
    m4.metric("Selected FY25 Net Flow", f"₹{cat_f['net_inflow_crore'].sum():,.0f} Cr" if not cat_f.empty else "₹0")

    st.subheader("Dual-Axis: Monthly SIP Inflow (Bar) + NIFTY 50 Average Level (Line, 2022–2025)")
    if not dual_df.empty:
        fig_dual = make_subplots(specs=[[{"secondary_y": True}]])
        fig_dual.add_trace(
            go.Bar(x=dual_df["ym"], y=dual_df["sip_inflow_crore"], name="SIP Inflow (₹ Cr)", marker_color="#93C5FD"),
            secondary_y=False,
        )
        fig_dual.add_trace(
            go.Scatter(x=dual_df["ym"], y=dual_df["close_value"], name="NIFTY 50 Level", mode="lines+markers", line={"color": "#0F172A", "width": 2.5}),
            secondary_y=True,
        )
        fig_dual.update_layout(template="plotly_white", hovermode="x unified")
        fig_dual.update_yaxes(title_text="Monthly SIP Inflow (₹ Crore)", secondary_y=False)
        fig_dual.update_yaxes(title_text="NIFTY 50 Index Close", secondary_y=True)
        st.plotly_chart(fig_dual, width="stretch")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Category Inflow Heatmap (FY25 Monthly Flows)")
        if not cat_f.empty:
            piv = cat_f.pivot_table(index="category", columns="month", values="net_inflow_crore", aggfunc="sum").fillna(0)
            fig_hm = px.imshow(piv, color_continuous_scale="RdYlGn", aspect="auto", labels={"color": "Net Inflow (₹ Cr)"})
            st.plotly_chart(fig_hm, width="stretch")

    with c2:
        st.subheader("Top 5 Categories by Cumulative Net Inflow (FY25)")
        if not cat_f.empty:
            top5 = cat_f.groupby("category", as_index=False)["net_inflow_crore"].sum().sort_values("net_inflow_crore", ascending=False).head(5)
            fig_t5 = px.bar(
                top5.sort_values("net_inflow_crore"),
                x="net_inflow_crore",
                y="category",
                orientation="h",
                text_auto=".0f",
                labels={"net_inflow_crore": "Net Inflow (₹ Crore)", "category": "Category"},
                template="plotly_white",
            )
            st.plotly_chart(fig_t5, width="stretch")


def render_bonus_quant(data: dict[str, pd.DataFrame]) -> None:
    """Render Page 5 (Bonus Quant Lab: Recommender, Monte Carlo & Markowitz)."""
    st.title("Page 5 — Bonus Quant Lab & Risk Recommender")
    mc = data["monte_carlo"]
    mk = data["markowitz"]

    st.subheader("Risk-Profile Mutual Fund Recommender (Ranked by Sharpe Ratio)")
    c1, c2, c3 = st.columns(3)
    risk_choice = c1.selectbox("Investor Risk Appetite", ["Low", "Moderate", "High"], index=1)
    top_n = c2.slider("Number of Recommendations", 1, 8, 3, 1)
    include_adj = c3.checkbox("Include Adjacent Risk Tiers", value=False)
    recs = recommend_funds(risk_appetite=risk_choice, top_n=top_n, include_adjacent=include_adj)
    st.dataframe(recs, width="stretch")

    c_left, c_right = st.columns(2)
    with c_left:
        st.subheader("Monte Carlo 5-Year NAV Projection (1,000 Paths)")
        if not mc.empty:
            fig_mc = go.Figure()
            fig_mc.add_trace(go.Scatter(x=mc["year"], y=mc["p95"], mode="lines", name="P95 Bullish", line={"dash": "dot"}))
            fig_mc.add_trace(go.Scatter(x=mc["year"], y=mc["p50_median"], mode="lines", name="P50 Median", line={"width": 3}))
            fig_mc.add_trace(go.Scatter(x=mc["year"], y=mc["p05"], mode="lines", name="P05 Stress", line={"dash": "dot"}))
            fig_mc.update_layout(template="plotly_white", xaxis_title="Years Ahead", yaxis_title="Projected NAV (₹)")
            st.plotly_chart(fig_mc, width="stretch")

    with c_right:
        st.subheader("Markowitz Efficient Frontier Allocations")
        if not mk.empty:
            st.dataframe(mk, width="stretch")


def main() -> None:
    """Run the multipage Streamlit mutual fund analytics application."""
    data = load_all_datasets()
    st.sidebar.title("Bluestock MF Analytics")
    st.sidebar.caption("Indian Mutual Fund Capstone Dashboard (2022–2026)")
    page = st.sidebar.radio(
        "Navigate Dashboard",
        [
            "1. Industry Overview",
            "2. Fund Performance",
            "3. Investor Analytics",
            "4. SIP & Market Trends",
            "5. Bonus Quant Lab",
        ],
    )
    if page.startswith("1"):
        render_industry_overview(data)
    elif page.startswith("2"):
        render_fund_performance(data)
    elif page.startswith("3"):
        render_investor_analytics(data)
    elif page.startswith("4"):
        render_sip_market_trends(data)
    else:
        render_bonus_quant(data)


if __name__ == "__main__":
    main()
