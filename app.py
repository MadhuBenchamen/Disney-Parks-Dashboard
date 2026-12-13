from pathlib import Path
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(
    page_title="Walt Disney World | Executive Operations Dashboard",
    page_icon="🏰",
    layout="wide"
)

# Resolve paths relative to app.py so it runs cleanly on Streamlit Cloud and locally
BASE_DIR = Path(__file__).resolve().parent
RIDES_PATH = BASE_DIR / "Disney_Rides.xlsx"
RESTAURANTS_PATH = BASE_DIR / "Disney_Restauraunts.xlsx"  # Intentional spelling

RED = "#C0392B"
BLUE = "#1F618D"
GRAY = "#BDC3C7"
DARK_GRAY = "#5D6D7E"

@st.cache_data
def load_data():
    rides = pd.read_excel(RIDES_PATH, sheet_name="Rides")
    park_months = pd.read_excel(RIDES_PATH, sheet_name="Park months")
    restaurants = pd.read_excel(RESTAURANTS_PATH, sheet_name="Restaurants")

    # 1. Rides Summary
    rides["Weighted_Rating"] = rides["Guest rating (1–5)"] * rides["Survey responses"]
    rides["Weighted_Wait"] = rides["Mean wait (min)"] * rides["Rider boardings"]
    ride_summary = rides.groupby(["Park", "Ride", "Ride type"], as_index=False).agg(
        Total_Boardings=("Rider boardings", "sum"),
        Total_Places=("Available rider places", "sum"),
        Total_Scheduled=("Scheduled hours", "sum"),
        Total_Downtime=("Downtime hours", "sum"),
        Total_OpCost=("Operating cost (USD)", "sum"),
        Total_Surveys=("Survey responses", "sum"),
        Weighted_Rating=("Weighted_Rating", "sum"),
        Weighted_Wait=("Weighted_Wait", "sum"),
    )
    ride_summary["Utilization"] = ride_summary["Total_Boardings"] / ride_summary["Total_Places"]
    ride_summary["Cost_per_Boarding"] = ride_summary["Total_OpCost"] / ride_summary["Total_Boardings"]
    ride_summary["Downtime_Rate"] = ride_summary["Total_Downtime"] / ride_summary["Total_Scheduled"]
    ride_summary["Guest_Rating"] = ride_summary["Weighted_Rating"] / ride_summary["Total_Surveys"]
    ride_summary["Mean_Wait"] = ride_summary["Weighted_Wait"] / ride_summary["Total_Boardings"]

    # 2. Park Months Summary
    park_months["Month"] = pd.to_datetime(park_months["Month"])
    park_months["Skip_Rate"] = park_months["Skipped a ride for wait"] / park_months["Exit surveys"]
    park_summary = park_months.groupby(["Park", "Park type"], as_index=False).agg(
        Total_Admissions=("Park admissions", "sum"),
        Total_Surveys=("Exit surveys", "sum"),
        Total_Skipped=("Skipped a ride for wait", "sum"),
    )
    park_summary["Skip_Rate"] = park_summary["Total_Skipped"] / park_summary["Total_Surveys"]
    park_summary["Est_Affected_Visits"] = park_summary["Total_Admissions"] * park_summary["Skip_Rate"]

    # 3. Restaurants Summary
    restaurants["Direct_Contribution"] = (
        restaurants["Net sales (USD)"]
        - restaurants["Food cost (USD)"]
        - restaurants["Labor cost (USD)"]
        - restaurants["Other direct cost (USD)"]
    )
    restaurants["Weighted_Rating"] = restaurants["Guest rating (1–5)"] * restaurants["Survey responses"]
    restaurants["Weighted_Wait"] = restaurants["Mean service wait (min)"] * restaurants["Diners served"]
    rest_summary = restaurants.groupby(["Park", "Restaurant", "Service type"], as_index=False).agg(
        Total_Diners=("Diners served", "sum"),
        Total_Sales=("Net sales (USD)", "sum"),
        Total_Food=("Food cost (USD)", "sum"),
        Total_Labor=("Labor cost (USD)", "sum"),
        Total_Other=("Other direct cost (USD)", "sum"),
        Total_Contribution=("Direct_Contribution", "sum"),
        Total_Surveys=("Survey responses", "sum"),
        Weighted_Rating=("Weighted_Rating", "sum"),
        Weighted_Wait=("Weighted_Wait", "sum"),
    )
    rest_summary["Contribution_Margin"] = rest_summary["Total_Contribution"] / rest_summary["Total_Sales"]
    rest_summary["Guest_Rating"] = rest_summary["Weighted_Rating"] / rest_summary["Total_Surveys"]
    rest_summary["Mean_Wait"] = rest_summary["Weighted_Wait"] / rest_summary["Total_Diners"]

    return rides, park_months, restaurants, ride_summary, park_summary, rest_summary

# Verify files exist before loading
if not RIDES_PATH.exists() or not RESTAURANTS_PATH.exists():
    st.error(
        "Required Excel files not found in the repository root. "
        "Confirm both `Disney_Rides.xlsx` and `Disney_Restauraunts.xlsx` are uploaded alongside `app.py`."
    )
    st.stop()

rides_raw, park_months_raw, rest_raw, ride_summary, park_summary, rest_summary = load_data()

# --- Header & Executive KPIs ---
st.title("Walt Disney World: Capital Allocation & Venue Optimization")
st.caption("April–September 2024 Operating Review | Presented to Walt Disney World Management")

k1, k2, k3 = st.columns(3)
k1.metric("1. Ride to Remove", "Tomorrowland Speedway", "47.3% Utilization | $5.99/boarding", delta_color="inverse")
k2.metric("2. Park for Next New Ride", "Hollywood Studios", "26.5% Skip Rate (~1.37M visits)", delta_color="normal")
k3.metric("3. Restaurant to Remove", "Pizzafari", "-$240.7K Contribution (-8.7% margin)", delta_color="inverse")
st.divider()

tab1, tab2, tab3, tab4 = st.tabs([
    "1. Ride Removal",
    "2. Next New Ride",
    "3. Restaurant Removal & Predictor",
    "4. Management Summary & Data"
])

# TAB 1: RIDE REMOVAL (CHARTS 1, 2, 3)
with tab1:
    st.subheader("Recommendation: Remove Tomorrowland Speedway (Magic Kingdom)")

    df_util = ride_summary.sort_values("Utilization", ascending=True)
    median_util = df_util["Utilization"].median()
    fig1 = go.Figure(go.Bar(
        x=df_util["Utilization"] * 100,
        y=df_util["Ride"],
        orientation="h",
        marker_color=[RED if r == "Tomorrowland Speedway" else GRAY for r in df_util["Ride"]],
        customdata=np.stack((df_util["Park"], df_util["Total_Boardings"], df_util["Total_Places"]), axis=-1),
        hovertemplate="<b>%{y}</b> (%{customdata[0]})<br>Utilization: %{x:.1f}%<br>Boardings: %{customdata[1]:,.0f} / %{customdata[2]:,.0f}<extra></extra>"
    ))
    fig1.add_vline(x=median_util * 100, line_dash="dash", line_color=DARK_GRAY,
                   annotation_text=f"Resort Median ({median_util:.1%})", annotation_position="top right")
    fig1.update_layout(
        title="Chart 1: Tomorrowland Speedway Fills the Smallest Share of Its Seats (47.3%) Across All 30 Rides",
        xaxis_title="Capacity Utilization (%)", yaxis_title="",
        xaxis=dict(ticksuffix="%", range=[0, 105]), height=660
    )
    st.plotly_chart(fig1, use_container_width=True)

    c_left, c_right = st.columns([1.2, 1])
    with c_left:
        ride_summary["Group"] = np.where(ride_summary["Ride"] == "Tomorrowland Speedway",
                                         "Tomorrowland Speedway (Remove)", "Other 29 Rides")
        fig2 = px.scatter(
            ride_summary, x="Cost_per_Boarding", y="Guest_Rating", size="Total_Boardings",
            color="Group", color_discrete_map={"Tomorrowland Speedway (Remove)": RED, "Other 29 Rides": GRAY},
            hover_name="Ride",
            hover_data={"Park": True, "Cost_per_Boarding": ":$.2f", "Guest_Rating": ":.2f", "Total_Boardings": ":,", "Group": False},
            title="Chart 2: Highest Cost per Boarding ($5.99) & Lowest Rating (3.45)"
        )
        fig2.add_vline(x=ride_summary["Cost_per_Boarding"].median(), line_dash="dot", line_color=DARK_GRAY)
        fig2.add_hline(y=ride_summary["Guest_Rating"].median(), line_dash="dot", line_color=DARK_GRAY)
        fig2.update_layout(xaxis_title="Operating Cost per Boarding (USD)", yaxis_title="Weighted Guest Rating (1–5)",
                           xaxis=dict(tickprefix="$"), yaxis=dict(range=[3.25, 4.98]), legend_title="", height=450)
        st.plotly_chart(fig2, use_container_width=True)

    with c_right:
        top_dt = ride_summary.sort_values("Downtime_Rate", ascending=False).head(10).iloc[::-1]
        median_dt = ride_summary["Downtime_Rate"].median()
        fig3 = go.Figure(go.Bar(
            x=top_dt["Downtime_Rate"] * 100, y=top_dt["Ride"], orientation="h",
            marker_color=[RED if r == "Tomorrowland Speedway" else GRAY for r in top_dt["Ride"]],
            customdata=top_dt["Total_Downtime"],
            hovertemplate="<b>%{y}</b><br>Downtime Rate: %{x:.1f}%<br>Hours Lost: %{customdata:,.0f} hrs<extra></extra>"
        ))
        fig3.add_vline(x=median_dt * 100, line_dash="dash", line_color=DARK_GRAY,
                       annotation_text=f"Median ({median_dt:.1%})", annotation_position="bottom right")
        fig3.update_layout(title="Chart 3: Highest Downtime Rate (11.3% / 243 hrs Lost)",
                           xaxis_title="Downtime Rate (% of Scheduled Hours)", yaxis_title="",
                           xaxis=dict(ticksuffix="%", range=[0, 13.5]), height=450)
        st.plotly_chart(fig3, use_container_width=True)

# TAB 2: NEXT NEW RIDE (CHARTS 4, 5)
with tab2:
    st.subheader("Recommendation: Build the Next New Ride at Disney's Hollywood Studios")

    p_ord = park_summary.sort_values("Skip_Rate", ascending=False).reset_index(drop=True)
    short_names = [p.replace("Disney's ", "") for p in p_ord["Park"]]
    bar_cols = [BLUE if p == "Disney's Hollywood Studios" else GRAY for p in p_ord["Park"]]

    fig4 = make_subplots(rows=1, cols=2, subplot_titles=("Total Attendance (Millions)", "Share Skipping a Ride Due to Wait (%)"))
    fig4.add_trace(go.Bar(x=short_names, y=p_ord["Total_Admissions"] / 1e6, marker_color=bar_cols,
                          text=[f"{v/1e6:.2f}M" for v in p_ord["Total_Admissions"]], textposition="outside",
                          showlegend=False), row=1, col=1)
    fig4.add_trace(go.Bar(x=short_names, y=p_ord["Skip_Rate"] * 100, marker_color=bar_cols,
                          text=[f"{r*100:.1f}%<br>(~{e/1e6:.2f}M)" for r, e in zip(p_ord["Skip_Rate"], p_ord["Est_Affected_Visits"])],
                          textposition="outside", showlegend=False), row=1, col=2)
    fig4.update_yaxes(title_text="Admissions (Millions)", range=[0, 9.8], row=1, col=1)
    fig4.update_yaxes(title_text="Exit Respondents Skipping (%)", ticksuffix="%", range=[0, 34], row=1, col=2)
    fig4.update_layout(title="Chart 4: Hollywood Studios Leads All Parks in Wait-Driven Skipping (26.5%) and Total Affected Visits (~1.37M)", height=460)
    st.plotly_chart(fig4, use_container_width=True)

    pm_plot = park_months_raw.copy()
    pm_plot["Month_Label"] = pm_plot["Month"].dt.strftime("%b %Y")
    pm_plot["Park_Short"] = pm_plot["Park"].str.replace("Disney's ", "", regex=False)
    pm_plot["Skip_Pct"] = pm_plot["Skip_Rate"] * 100
    fig5 = px.line(
        pm_plot, x="Month_Label", y="Skip_Pct", color="Park_Short", markers=True,
        color_discrete_map={"Hollywood Studios": BLUE, "Animal Kingdom": "#D68910", "EPCOT": "#7D3C98",
                            "Magic Kingdom": "#5D6D7E", "Typhoon Lagoon": "#95A5A6"},
        title="Chart 5: Hollywood Studios Held the Highest Ride-Skip Rate in Every Single Month (23.5%–28.1%)",
        labels={"Month_Label": "Reporting Month (2024)", "Skip_Pct": "Exit Respondents Skipping (%)", "Park_Short": "Park"}
    )
    fig5.update_traces(line=dict(width=2))
    fig5.update_traces(selector=dict(name="Hollywood Studios"), line=dict(width=4.5))
    fig5.update_layout(yaxis=dict(ticksuffix="%", range=[0, 32]), height=430)
    st.plotly_chart(fig5, use_container_width=True)

# TAB 3: RESTAURANT REMOVAL & INTERACTIVE PREDICTOR (CHARTS 6, 7)
with tab3:
    st.subheader("Recommendation: Remove Pizzafari (Disney's Animal Kingdom)")

    rest_plot = rest_summary.copy()
    rest_plot["Margin_Pct"] = rest_plot["Contribution_Margin"] * 100
    rest_plot["Category"] = np.where(rest_plot["Restaurant"] == "Pizzafari", "Pizzafari (Remove)", rest_plot["Service type"])
    fig6 = px.scatter(
        rest_plot, x="Margin_Pct", y="Guest_Rating", size="Total_Sales", color="Category",
        color_discrete_map={"Pizzafari (Remove)": RED, "Quick service": "#85C1E9", "Table service": "#AF7AC5"},
        hover_name="Restaurant",
        hover_data={"Park": True, "Margin_Pct": ":.1f", "Total_Contribution": ":$,.0f", "Guest_Rating": ":.2f", "Total_Diners": ":,", "Category": False},
        title="Chart 6: Pizzafari Is the Only Money-Losing Restaurant (-8.7% Margin) and Ranks Lowest in Guest Rating"
    )
    fig6.add_vline(x=0, line_dash="dash", line_color=RED, annotation_text="Break-Even (0%)", annotation_position="top left")
    fig6.update_layout(xaxis_title="6-Month Contribution Margin (%)", yaxis_title="Weighted Guest Rating (1–5)",
                       xaxis=dict(ticksuffix="%", range=[-11.5, 25]), yaxis=dict(range=[3.40, 4.95]), legend_title="", height=460)
    st.plotly_chart(fig6, use_container_width=True)

    st.divider()
    st.markdown("### Chart 7 (Interactive Prediction): Restaurant Demand Scenario Simulator")
    ctrl1, ctrl2 = st.columns([1, 1.3])
    with ctrl1:
        selected_rest = st.selectbox("Select a Restaurant:", options=sorted(rest_summary["Restaurant"].unique()),
                                     index=sorted(rest_summary["Restaurant"].unique()).index("Pizzafari"))
    with ctrl2:
        pct_change = st.slider("Projected Change in Diners (%):", min_value=-30, max_value=60, value=20, step=5, format="%d%%")

    row = rest_summary[rest_summary["Restaurant"] == selected_rest].iloc[0]
    mult = 1 + (pct_change / 100.0)
    obs_sales, obs_contrib, obs_margin = row["Total_Sales"], row["Total_Contribution"], row["Contribution_Margin"]
    proj_sales = obs_sales * mult
    proj_contrib = proj_sales - (row["Total_Food"] * mult) - (row["Total_Labor"] * (0.50 + 0.50 * mult)) - row["Total_Other"]
    proj_margin = proj_contrib / proj_sales if proj_sales > 0 else 0.0
    inc_contrib_100 = obs_sales - row["Total_Food"] - 0.50 * row["Total_Labor"]
    breakeven_pct = (-obs_contrib / inc_contrib_100) * 100 if inc_contrib_100 > 0 else np.nan

    m1, m2, m3 = st.columns(3)
    m1.metric("Observed Contribution", f"${obs_contrib:,.0f}", f"{obs_margin:.1%} margin", delta_color="off")
    m2.metric(f"Projected ({pct_change:+d}% Diners)", f"${proj_contrib:,.0f}", f"{proj_contrib - obs_contrib:+,.0f} vs. observed")
    m3.metric("Projected Margin", f"{proj_margin:.1%}", f"{(proj_margin - obs_margin)*100:+.1f} pts")

    fig7 = go.Figure(go.Bar(
        x=["Observed (Apr–Sep 2024)", f"Projected ({pct_change:+d}% Diners)"],
        y=[obs_contrib / 1e3, proj_contrib / 1e3],
        marker_color=[RED if obs_contrib < 0 else BLUE, RED if proj_contrib < 0 else BLUE],
        text=[f"${obs_contrib/1e3:,.1f}K ({obs_margin:.1%})", f"${proj_contrib/1e3:,.1f}K ({proj_margin:.1%})"],
        textposition="outside", width=0.45
    ))
    fig7.add_hline(y=0, line_color="black", line_width=1.2)
    y_max = max(abs(obs_contrib), abs(proj_contrib), 200000) / 1e3
    fig7.update_layout(
        title=f"Chart 7: {selected_rest} — Observed vs. {pct_change:+d}% Diner Scenario",
        yaxis_title="6-Month Direct Contribution (Thousands USD)",
        yaxis=dict(tickprefix="$", ticksuffix="K",
                   range=[min(obs_contrib/1e3, proj_contrib/1e3, 0) - y_max*0.25, max(obs_contrib/1e3, proj_contrib/1e3, 0) + y_max*0.25]),
        height=420
    )
    st.plotly_chart(fig7, use_container_width=True)

    if obs_contrib < 0:
        st.info(f"**Break-Even Insight:** Under these cost assumptions, **{selected_rest}** requires a **{breakeven_pct:+.1f}%** diner increase just to reach $0 direct contribution.")
    st.caption("**Modeled Assumptions:** Constant net sales/diner and food cost/diner; labor is 50% fixed / 50% variable; other direct costs remain fixed.")

# TAB 4: SUMMARY & DATA
with tab4:
    st.subheader("Executive Management Summary")
    st.markdown(r"""
    1. **Remove Tomorrowland Speedway (Magic Kingdom):** Lowest utilization (**47.3%**), highest cost per boarding (**\$5.99**), lowest guest rating (**3.45 / 5.00**), and highest downtime (**11.3%** / 243 hrs lost). *Tradeoff:* Temporarily reduces Magic Kingdom's ride count and removes a low-wait (14.8 min) family attraction until redeveloped.
    2. **Add the Next New Ride to Disney's Hollywood Studios:** Highest wait-driven skip rate (**26.5%**, leading every month from 23.5%–28.1%), impacting an estimated **1.37M** guest visits across 5.16M admissions. *Tradeoff:* Magic Kingdom serves more total guests (8.37M) and Animal Kingdom carries the second-highest skip rate (21.7%).
    3. **Remove Pizzafari (Disney's Animal Kingdom):** Only money-losing venue (**-\$240,729**; **-8.7%** margin) and lowest guest rating (**3.56 / 5.00**). Under modeled cost assumptions, even a **+20%** diner surge leaves it at **-\$45,189** (-1.4% margin), requiring **+24.6%** growth just to break even. *Tradeoff:* Displaces 175,614 diners who currently benefit from a 6.4-min wait and \$15.74 average check, likely requiring lunch queue management at Satu'li Canteen and Flame Tree Barbecue.
    """)
    with st.expander("Preview Uploaded Datasets (First 5 Rows Each)"):
        st.write("**Rides (`Disney_Rides.xlsx` → `Rides`)**")
        st.dataframe(rides_raw.head(), use_container_width=True)
        st.write("**Park months (`Disney_Rides.xlsx` → `Park months`)**")
        st.dataframe(park_months_raw.head(), use_container_width=True)
        st.write("**Restaurants (`Disney_Restauraunts.xlsx` → `Restaurants`)**")
        st.dataframe(rest_raw.head(), use_container_width=True)
