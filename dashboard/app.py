"""Interactive 5-page Streamlit Dashboard for Bluestock Mutual Fund Analytics."""

from pathlib import Path
import sys
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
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
    path = PROCESSED_DIR / name
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


@st.cache_data
def load_all_datasets() -> dict[str, pd.DataFrame]:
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
    st.title("Page 1 — Indian Mutual Fund Industry Overview")
    aum = data["aum"].copy()
    folios = data["folios"].copy()
    sip = data["sip"].copy()
    cat = data["cat_inflows"].copy()

    col_f1, col_f2, col_f3 = st.columns(3)
    years = sorted(aum["year"].unique().tolist())
    sel_years = col_f1.multiselect("Filter Years (AUM & Growth)", years, default=years)
    amcs = sorted(aum["fund_house"].unique().tolist())
    sel_amcs = col_f2.multiselect("Filter Fund Houses (AMCs)", amcs, default=amcs)
    cat_list = sorted(cat["category"].unique().tolist())
    sel_cats = col_f3.multiselect("Filter Inflow Categories", cat_list, default=cat_list)

    aum_f = aum[aum["year"].isin(sel_years) & aum["fund_house"].isin(sel_amcs)]
    latest_aum = aum[aum["date"] == aum["date"].max()]
    sbi_peak = latest_aum.loc[latest_aum["fund_house"].str.contains("SBI", na=False), "aum_lakh_crore"].max()
    latest_sip = sip.sort_values("month").iloc[-1]
    latest_folio = folios.sort_values("month").iloc[-1]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("SBI MF AUM (Dec 2025)", f"₹{sbi_peak:.2f}L Cr", "+106.6% vs Mar 2022")
    m2.metric("Monthly SIP Inflow (Dec 2025)", f"₹{latest_sip['sip_inflow_crore']:,.0f} Cr", "All-Time High")
    m3.metric("Total Folios (Dec 2025)", f"{latest_folio['total_folios_crore']:.2f} Cr", "vs 13.26 Cr Jan 2022")
    m4.metric("Selected AMC Avg AUM", f"₹{aum_f['aum_lakh_crore'].mean():.2f}L Cr" if not aum_f.empty else "₹0.00L Cr")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("AUM Growth by Fund House (₹ Lakh Crore)")
        if not aum_f.empty:
            fig_aum = px.bar(
                aum_f.sort_values("date"),
                x="fund_house",
                y="aum_lakh_crore",
                color="month_label",
                barmode="group",
                labels={"aum_lakh_crore": "AUM (₹ Lakh Cr)", "fund_house": "AMC", "month_label": "Snapshot"},
                template="plotly_white",
            )
            fig_aum.update_layout(xaxis_tickangle=-25, legend_title="Snapshot")
            st.plotly_chart(fig_aum, width="stretch")

    with c2:
        st.subheader("Industry Folio Count Growth (Crore)")
        fig_fol = px.line(
            folios.sort_values("month"),
            x="month",
            y=["total_folios_crore", "equity_folios_crore", "debt_folios_crore"],
            markers=True,
            labels={"value": "Folios (Crore)", "month": "Month", "variable": "Segment"},
            template="plotly_white",
        )
        fig_fol.update_layout(xaxis_tickangle=-30)
        st.plotly_chart(fig_fol, width="stretch")

    st.subheader("Net Category Inflows Heatmap (₹ Crore)")
    cat_f = cat[cat["category"].isin(sel_cats)]
    if not cat_f.empty:
        piv = cat_f.pivot_table(index="category", columns="month", values="net_inflow_crore", aggfunc="sum").fillna(0)
        fig_hm = px.imshow(
            piv,
            color_continuous_scale="RdYlGn",
            aspect="auto",
            labels={"color": "Net Inflow (₹ Cr)", "x": "Month", "y": "Category"},
        )
        st.plotly_chart(fig_hm, width="stretch")


def render_fund_performance(data: dict[str, pd.DataFrame]) -> None:
    st.title("Page 2 — Fund Performance & Composite Scorecard")
    sc = data["scorecard"].copy()
    nav = data["nav"].copy()
    bench = data["benchmarks"].copy()

    col_f1, col_f2, col_f3, col_f4 = st.columns(4)
    cats = ["All"] + sorted(sc["category"].dropna().unique().tolist())
    sel_cat = col_f1.selectbox("Category", cats)
    risks = sorted(sc["risk_category"].dropna().unique().tolist())
    sel_risk = col_f2.multiselect("Risk Category", risks, default=risks)
    min_score = col_f3.slider("Min Composite Score", 0.0, 100.0, 0.0, 1.0)
    top_n = col_f4.slider("Top N Funds to Chart", 3, 15, 5, 1)

    sc_f = sc[sc["risk_category"].isin(sel_risk) & (sc["composite_score"] >= min_score)]
    if sel_cat != "All":
        sc_f = sc_f[sc_f["category"] == sel_cat]
    sc_f = sc_f.sort_values("composite_score", ascending=False)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Matching Schemes", f"{len(sc_f)}")
    if not sc_f.empty:
        top_row = sc_f.iloc[0]
        m2.metric("Leader Scheme", str(top_row["scheme_name"])[:28], f"Score {top_row['composite_score']:.2f}")
        m3.metric("Median Sharpe Ratio", f"{sc_f['sharpe_ratio'].median():.2f}")
        m4.metric("Median 3Y CAGR", f"{sc_f['cagr_3yr_pct'].median():.2f}%")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader(f"Top {min(top_n, len(sc_f))} Funds by Composite Score (0–100)")
        top_df = sc_f.head(top_n)
        if not top_df.empty:
            fig_bar = px.bar(
                top_df.sort_values("composite_score"),
                x="composite_score",
                y="scheme_name",
                color="risk_category",
                orientation="h",
                labels={"composite_score": "Composite Score", "scheme_name": "Scheme", "risk_category": "Risk"},
                template="plotly_white",
            )
            st.plotly_chart(fig_bar, width="stretch")

    with c2:
        st.subheader("Risk vs Return Profile (3Y CAGR vs Annualised Volatility)")
        if not sc_f.empty:
            fig_sc = px.scatter(
                sc_f,
                x="ann_std_dev_pct",
                y="cagr_3yr_pct",
                size="aum_crore",
                color="risk_category",
                hover_name="scheme_name",
                hover_data=["sharpe_ratio", "alpha_pct", "beta", "composite_score"],
                labels={"ann_std_dev_pct": "Annual Volatility (%)", "cagr_3yr_pct": "3Y CAGR (%)"},
                template="plotly_white",
            )
            st.plotly_chart(fig_sc, width="stretch")

    st.subheader("Cumulative Normalized Growth: Selected Top Funds vs Benchmarks (Base = 100)")
    if not sc_f.empty and not nav.empty and not bench.empty:
        top_map = sc_f.head(top_n).set_index(sc_f.head(top_n)["amfi_code"].astype(str))["scheme_name"].to_dict()
        nav["amfi_code_str"] = nav["amfi_code"].astype(str)
        sub_nav = nav[nav["amfi_code_str"].isin(list(top_map.keys()))].copy()
        sub_nav["scheme_name"] = sub_nav["amfi_code_str"].map(top_map)
        cutoff = sub_nav["nav_date"].max() - pd.DateOffset(years=3)
        sub_nav = sub_nav[sub_nav["nav_date"] >= cutoff].sort_values("nav_date")
        sub_nav["norm_nav"] = sub_nav.groupby("scheme_name")["nav"].transform(lambda s: s / s.iloc[0] * 100.0)

        bench_sub = bench[(bench["date"] >= cutoff) & (bench["index_name"].isin(["NIFTY50", "NIFTY100"]))].copy()
        bench_sub = bench_sub.sort_values("date")
        bench_sub["norm_nav"] = bench_sub.groupby("index_name")["close_value"].transform(lambda s: s / s.iloc[0] * 100.0)

        fig_cum = go.Figure()
        for name, grp in sub_nav.groupby("scheme_name"):
            fig_cum.add_trace(go.Scatter(x=grp["nav_date"], y=grp["norm_nav"], mode="lines", name=name))
        for bname, bgrp in bench_sub.groupby("index_name"):
            fig_cum.add_trace(
                go.Scatter(
                    x=bgrp["date"],
                    y=bgrp["norm_nav"],
                    mode="lines",
                    name=bname,
                    line={"dash": "dash", "width": 2.5},
                )
            )
        fig_cum.update_layout(template="plotly_white", yaxis_title="Indexed Value (Base=100)", xaxis_title="Date")
        st.plotly_chart(fig_cum, width="stretch")

    st.subheader("Full Filtered Fund Scorecard Table")
    display_cols = [
        "overall_rank",
        "amfi_code",
        "scheme_name",
        "fund_house",
        "sub_category",
        "risk_category",
        "cagr_3yr_pct",
        "sharpe_ratio",
        "sortino_ratio",
        "alpha_pct",
        "beta",
        "max_drawdown_pct",
        "expense_ratio_pct",
        "composite_score",
    ]
    avail_cols = [c for c in display_cols if c in sc_f.columns]
    st.dataframe(sc_f[avail_cols].reset_index(drop=True), width="stretch")


def render_investor_analytics(data: dict[str, pd.DataFrame]) -> None:
    st.title("Page 3 — Investor Behaviour, Cohorts & SIP Continuity")
    txns = data["txns"].copy()
    cohorts = data["cohorts"].copy()
    continuity = data["continuity"].copy()

    col_f1, col_f2, col_f3, col_f4 = st.columns(4)
    tiers = ["All"] + sorted(txns["city_tier"].dropna().unique().tolist())
    sel_tier = col_f1.selectbox("City Tier", tiers)
    tx_types = ["All"] + sorted(txns["transaction_type"].dropna().unique().tolist())
    sel_tx = col_f2.selectbox("Transaction Type", tx_types)
    kycs = ["All"] + sorted(txns["kyc_status"].dropna().unique().tolist())
    sel_kyc = col_f3.selectbox("KYC Status", kycs)
    states = sorted(txns["state"].dropna().unique().tolist())
    sel_states = col_f4.multiselect("States", states, default=states)

    tx_f = txns[txns["state"].isin(sel_states)]
    if sel_tier != "All":
        tx_f = tx_f[tx_f["city_tier"] == sel_tier]
    if sel_tx != "All":
        tx_f = tx_f[tx_f["transaction_type"] == sel_tx]
    if sel_kyc != "All":
        tx_f = tx_f[tx_f["kyc_status"] == sel_kyc]

    total_cr = tx_f["amount_inr"].sum() / 1e7
    uniq_inv = tx_f["investor_id"].nunique()
    avg_ticket = tx_f["amount_inr"].mean() if not tx_f.empty else 0.0
    verified_pct = (tx_f["kyc_status"] == "Verified").mean() * 100.0 if not tx_f.empty else 0.0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Filtered Gross Volume", f"₹{total_cr:,.2f} Cr")
    m2.metric("Unique Investors", f"{uniq_inv:,}")
    m3.metric("Avg Ticket Size", f"₹{avg_ticket:,.0f}")
    m4.metric("KYC Verified Share", f"{verified_pct:.1f}%")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Investment Volume by State (₹ Crore)")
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
        st.subheader("T30 vs B30 City Tier Split")
        tier_agg = tx_f.groupby("city_tier", as_index=False)["amount_inr"].sum()
        fig_tier = px.pie(
            tier_agg,
            names="city_tier",
            values="amount_inr",
            hole=0.45,
            title="Volume Split by City Tier",
            template="plotly_white",
        )
        st.plotly_chart(fig_tier, width="stretch")

    c3, c4 = st.columns(2)
    with c3:
        st.subheader("Investor Age-Group Ticket Distribution")
        age_agg = (
            tx_f.groupby(["age_group", "gender"], as_index=False)["amount_inr"]
            .mean()
            .rename(columns={"amount_inr": "avg_amount_inr"})
        )
        fig_age = px.bar(
            age_agg,
            x="age_group",
            y="avg_amount_inr",
            color="gender",
            barmode="group",
            labels={"avg_amount_inr": "Avg Transaction (₹)", "age_group": "Age Group", "gender": "Gender"},
            template="plotly_white",
        )
        st.plotly_chart(fig_age, width="stretch")

    with c4:
        st.subheader("SIP Continuity Status (Investors with 6+ SIPs)")
        if not continuity.empty:
            cont_agg = continuity["continuity_status"].value_counts().reset_index()
            cont_agg.columns = ["status", "investors"]
            fig_cont = px.pie(
                cont_agg,
                names="status",
                values="investors",
                hole=0.4,
                title="Consistent (<=35d gap) vs At-Risk (>35d gap)",
                template="plotly_white",
            )
            st.plotly_chart(fig_cont, width="stretch")

    if not cohorts.empty:
        st.subheader("First-Transaction Cohort Summary")
        st.dataframe(cohorts, width="stretch")


def render_sip_market_trends(data: dict[str, pd.DataFrame]) -> None:
    st.title("Page 4 — SIP Inflows, Benchmarks & Portfolio Allocation")
    sip = data["sip"].copy()
    bench = data["benchmarks"].copy()
    holdings = data["holdings"].copy()
    hhi = data["hhi"].copy()

    col_f1, col_f2, col_f3 = st.columns(3)
    sip_years = sorted(sip["year"].unique().tolist())
    sel_sip_years = col_f1.multiselect("SIP Calendar Years", sip_years, default=sip_years)
    bench_names = sorted(bench["index_name"].unique().tolist())
    sel_bench = col_f2.multiselect("Benchmark Indices", bench_names, default=bench_names[:3])
    holding_cats = ["All"] + sorted(holdings["sub_category"].dropna().unique().tolist())
    sel_hcat = col_f3.selectbox("Holdings Sub-Category", holding_cats)

    sip_f = sip[sip["year"].isin(sel_sip_years)].sort_values("month")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Peak Monthly SIP (Selection)", f"₹{sip_f['sip_inflow_crore'].max():,.0f} Cr" if not sip_f.empty else "₹0")
    m2.metric("Latest Active SIP A/Cs", f"{sip_f['active_sip_accounts_crore'].iloc[-1]:.2f} Cr" if not sip_f.empty else "0")
    m3.metric("Mean Equity Sector HHI", f"{hhi['sector_hhi'].mean():,.0f}" if not hhi.empty else "0")
    m4.metric("High Concentration Funds (>2500)", f"{int((hhi['sector_hhi'] > 2500).sum())}" if not hhi.empty else "0")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Monthly SIP Inflows (₹ Crore)")
        if not sip_f.empty:
            fig_sip = px.area(
                sip_f,
                x="month",
                y="sip_inflow_crore",
                markers=True,
                labels={"sip_inflow_crore": "SIP Inflow (₹ Cr)", "month": "Month"},
                template="plotly_white",
            )
            st.plotly_chart(fig_sip, width="stretch")

    with c2:
        st.subheader("Benchmark Indices Normalized Performance (Base = 100)")
        bench_f = bench[bench["index_name"].isin(sel_bench)].sort_values("date").copy()
        if not bench_f.empty:
            bench_f["norm_close"] = bench_f.groupby("index_name")["close_value"].transform(lambda s: s / s.iloc[0] * 100.0)
            fig_b = px.line(
                bench_f,
                x="date",
                y="norm_close",
                color="index_name",
                labels={"norm_close": "Indexed Level", "date": "Date", "index_name": "Index"},
                template="plotly_white",
            )
            st.plotly_chart(fig_b, width="stretch")

    c3, c4 = st.columns(2)
    with c3:
        st.subheader("Aggregate Sector Weight Allocation (%)")
        hold_f = holdings if sel_hcat == "All" else holdings[holdings["sub_category"] == sel_hcat]
        if not hold_f.empty:
            sec = hold_f.groupby("sector", as_index=False)["weight_pct"].sum().sort_values("weight_pct", ascending=False)
            fig_sec = px.pie(sec.head(10), names="sector", values="weight_pct", hole=0.45, template="plotly_white")
            st.plotly_chart(fig_sec, width="stretch")

    with c4:
        st.subheader("Portfolio Sector HHI Concentration (Top 12)")
        if not hhi.empty:
            hhi_top = hhi.sort_values("sector_hhi", ascending=False).head(12)
            fig_hhi = px.bar(
                hhi_top.sort_values("sector_hhi"),
                x="sector_hhi",
                y="scheme_name",
                color="concentration_tier",
                orientation="h",
                labels={"sector_hhi": "Sector HHI", "scheme_name": "Scheme"},
                template="plotly_white",
            )
            st.plotly_chart(fig_hhi, width="stretch")


def render_bonus_quant(data: dict[str, pd.DataFrame]) -> None:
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
        else:
            st.info("Run `python scripts/bonus_quant.py` to generate Monte Carlo projections.")

    with c_right:
        st.subheader("Markowitz Efficient Frontier Allocations")
        if not mk.empty:
            st.dataframe(mk, width="stretch")
        else:
            st.info("Run `python scripts/bonus_quant.py` to generate Markowitz weights.")


def main() -> None:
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
