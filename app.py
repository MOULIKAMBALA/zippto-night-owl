from __future__ import annotations

import base64
import hashlib
import json
import math
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
ASSET = ROOT / "night_owl_brand.svg"

st.set_page_config(
    page_title="Zippto Night Owl | Business Intelligence",
    page_icon=":material/dark_mode:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

COLORS = {
    "purple": "#A78BFA",
    "blue": "#67C7F5",
    "lavender": "#D6C7FF",
    "green": "#55D6A4",
    "red": "#FF7188",
}

st.html("""
<style>
.brand-banner{display:block;width:100%;height:auto;max-height:280px;object-fit:contain}
@media(min-width:1505px){.brand-banner{background:linear-gradient(110deg,#171334,#211b4c 58%,#11182d);border-radius:18px}}

.brand strong{font-size:1.14rem;color:#f4f2ff}
.brand small,.decision small{display:block;color:#c4b5fd;font-weight:600;letter-spacing:.05em}
.decision{background:linear-gradient(115deg,#251f49,#151b33);padding:1rem 1.2rem;
 border:1px solid #44366b;border-radius:16px;display:flex;align-items:center;gap:1rem;flex-wrap:wrap}
.decision h2{font-size:1.28rem!important;padding:.25rem 0!important;line-height:1.25}
.decision div:first-child{flex:2 1 300px}
.decision div+div{flex:1 1 120px}
.decision b{font-size:1.45rem;font-variant-numeric:tabular-nums}
.decision p{margin:0;color:#cad1e6;font-size:.89rem}
.st-key-kpis [data-testid="stMetric"]{background:#141c32;padding:.68rem!important;border-radius:14px}
.st-key-kpis [data-testid="stMetricValue"]{font-size:clamp(1.05rem,2vw,1.65rem)}
.st-key-kpis [data-testid="stMetricLabel"] p{font-size:.83rem;line-height:1.2}
.st-key-kpis [data-testid="stMetricLabel"] *{white-space:normal!important;text-overflow:clip!important}
.st-key-kpis [data-testid="stMetricLabel"]{height:auto!important;min-height:2.2em}
.st-key-kpis [data-testid="stMetric"]{border-color:#303955}
.decision h2{margin:0!important}
.st-key-nav label:focus-within{outline:2px solid #c4b5fd}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p,
.stCaption p,.limitations{color:#cbd3e8!important;opacity:1}
.st-key-nav [role=radiogroup]{gap:.4rem}
.st-key-nav [role=radiogroup] label{padding:.36rem .65rem;border:1px solid #333957;
 border-radius:10px;background:#121a30;margin:0}
.st-key-nav label:has(input:checked){background:#352762!important;border-color:#a78bfa!important}
.st-key-nav label p{font-size:.87rem}
@media(max-width:600px){
.brand strong{font-size:.96rem}
.st-key-nav [role=radiogroup] label{padding:.2rem .35rem}
.st-key-nav label p{font-size:.78rem}
.st-key-kpis [data-testid="stMetric"]{padding:.55rem!important}
.st-key-kpis [data-testid="stMetricLabel"] p{font-size:.75rem}
.decision{gap:.55rem;padding:.8rem}.decision b{font-size:1.15rem}
}
.st-key-card_m2_confirmed_ist_night_cm_all_cleaned [data-testid="stMetricValue"],
.st-key-card_m2_confirmed_ist_night_cm_per_order_all_cleaned [data-testid="stMetricValue"]{color:#ff8196}
</style>
""")

def currency_inr(value: float | int | None, decimals: int = 0) -> str:
    """Group the last three digits, then pairs, and put the sign before INR."""
    if value is None or pd.isna(value):
        return "—"
    amount = f"{abs(value):.{decimals}f}"
    whole, dot, fraction = amount.partition(".")
    prefix, tail = whole[:-3], whole[-3:]
    groups = [tail]
    while prefix:
        groups.append(prefix[-2:])
        prefix = prefix[:-2]
    sign = "−" if value < 0 and float(amount) else ""
    return sign + "₹" + ",".join(reversed(groups)) + dot + fraction


def compact_rupees(value, *, axis=False):
    if value is None or pd.isna(value):
        return "—"
    for scale, suffix in [(10_000_000, " Cr"), (100_000, " L")]:
        if abs(value) >= scale:
            return currency_inr(value / scale, 2).rstrip("0").rstrip(".") + suffix
    return currency_inr(value, 0 if axis and float(value).is_integer() else 2)


def number_compact(value: float | int | None) -> str:
    if value is None or pd.isna(value):
        return "—"
    absolute = abs(float(value))
    if absolute >= 1_000_000:
        return f"{value / 1_000_000:,.2f}M"
    if absolute >= 1_000:
        return f"{value / 1_000:,.1f}K"
    return f"{value:,.0f}"


def chart_theme(fig: go.Figure) -> go.Figure:
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#D8DCEE"},
        margin={"l": 18, "r": 18, "t": 12, "b": 10},
        legend={"bgcolor": "rgba(0,0,0,0)", "orientation": "h", "y": 1.02, "yanchor": "bottom", "title_text": ""},
        showlegend=False, height=265, coloraxis_showscale=False,
        hoverlabel={"bgcolor": "#191D34", "font_color": "#F5F2FF"},
    )
    fig.update_xaxes(automargin=True, title_text=None, showgrid=False, zeroline=False)
    fig.update_yaxes(automargin=True, title_standoff=6, gridcolor="rgba(140,151,183,.13)", zeroline=False)
    return fig


def empty_chart(message: str) -> None:
    st.info(message)


def margin_colors(values):
    return [COLORS["red" if v < 0 else "green" if v > 0 else "lavender"] for v in values]


GROUP_NAMES = {"control": "Control", "free_delivery": "Free Delivery"}
NIGHT = "Night 00:00–04:00 IST"
DAY = "Day 04:00–24:00 IST"


def rupee_ticks(axis, values, *, include_zero):
    """Format ticks without scaling the plotted values or changing their units."""
    values = [float(v) for v in values if pd.notna(v)]
    if not values:
        return
    if include_zero:
        values.append(0)
    low, high = min(values), max(values)
    if high == low:
        ticks = [low]
    else:
        raw = (high - low) / 4
        power = 10 ** math.floor(math.log10(raw))
        step = min(n * power for n in (1, 2, 2.5, 5, 10) if n * power >= raw)
        ticks = [round(i * step, 8) for i in range(math.ceil(low / step), math.floor(high / step) + 1)]
    labels = [compact_rupees(v, axis=True) for v in ticks]
    if len(set(labels)) != len(ticks):
        labels = [currency_inr(v, 2) for v in ticks]
    axis.update(tickmode="array", tickvals=ticks, ticktext=labels, tickfont_size=11)


def format_plot(fig, money_axis, hourly):
    for t in fig.data:
        if t.name in GROUP_NAMES:
            t.name = GROUP_NAMES[t.name]
            if not t.legendgroup or t.legendgroup in GROUP_NAMES:
                t.legendgroup = t.name
            t.x = [GROUP_NAMES.get(x, x) for x in t.x]
            if not money_axis:
                fmt = ",.0f" if fig.layout.yaxis.title.text == "Assigned users" else ".3f"
                t.hovertemplate = "%{x}<br>%{y:" + fmt + "}<extra></extra>"
        axis = "y" if hourly and t.yaxis == "y2" else money_axis
        if not axis:
            continue
        amounts = [currency_inr(v, 2) for v in t[axis]]
        if t.customdata is not None and not hourly and "Period" in (t.hovertemplate or ""):
            amounts = [f"{a} per delivery<br>{int(row[0]):,} deliveries<br>Total CM {currency_inr(row[1], 2)}"
                       for a, row in zip(amounts, t.customdata)]
        t.hovertext = amounts
        label = "%{y}" if axis == "x" else "%{x}"
        t.hovertemplate = label + "<br>%{hovertext}<extra>%{fullData.name}</extra>"
    if money_axis:
        rupee_ticks(fig.layout[money_axis + "axis"],
                    [v for t in fig.data for v in t[money_axis]], include_zero=fig.data[0].type == "bar")
    if hourly:
        rupee_ticks(fig.layout.yaxis2, fig.data[1].y, include_zero=False)


def render_plotly(fig: go.Figure, alt: str, *, margin_axis=None, legend=False, money=None, hourly=False) -> None:
    st.markdown(f"**{fig.layout.title.text}**")
    chart_theme(fig).update_layout(title_text=None, showlegend=legend)
    if margin_axis:
        for trace in fig.data:
            trace.marker.color = margin_colors(trace[margin_axis])
    if not fig.data:
        empty_chart("No values available.")
        return
    for trace in fig.data:
        if trace.type == "scatter" and len(trace.y) <= 4 and fig.layout.xaxis.type == "category" and len(fig.data) == 1:
            trace.mode = "lines+markers+text"
            trace.text = [compact_rupees(v) for v in trace.y]
            trace.textposition = "top center"
            trace.cliponaxis = False
            trace.textfont.size = 11
            fig.update_xaxes(type="category", range=[-0.45, len(trace.y) - 0.55])
        if trace.type == "bar" and len(trace.y) <= 4 and not legend and len(fig.data) == 1:
            axis = "x" if trace.orientation == "h" else "y"
            values = trace[axis]
            if margin_axis or axis == "x":
                trace.text = [compact_rupees(v) for v in values]
            else:
                trace.text = [f"{v:,.0f}" for v in values]
            trace.textposition = "auto"
            trace.textfont.size = 12
            trace.insidetextfont.color = "#09162b" if margin_axis or axis == "y" else None
        if trace.type == "bar" and trace.name in ("control", "free_delivery") and not legend:
            if margin_axis:
                trace.text = [compact_rupees(v) for v in trace.y]
            else:
                trace.texttemplate = "%{y:,.3f}" if alt.startswith("Orders") else "%{y:,.0f}"
            trace.textposition = "inside"
            trace.insidetextfont.color = "#09162b"
    format_plot(fig, margin_axis or money, hourly)
    st.plotly_chart(fig, width="stretch", theme=None, alt=alt,
                    config={"displayModeBar": False, "scrollZoom": False})


def highlight(data, field, label, unit):
    row = data.loc[data[field].idxmax()]
    value = compact_rupees(row[field]) if unit == "₹" else f"{row[field]:,.0f} {unit}"
    prefix = "Highest" if len(data) > 1 else "Selected"
    st.caption(f"{prefix} · {row[label]} · {value}")


# The private audit checks the combined release. Reject changed inputs even
# if a replacement file has the same schema or additional filter choices.
summary = (ROOT / "summary.json").read_bytes()
if hashlib.sha256(summary).hexdigest() != "e5658da86e9eb3b023dcc5532f04b5f4106db3e37c2898c240b8c9f218db3978":
    st.error("This summary has not passed the release review.")
    st.stop()
data = json.loads(summary)
night_cm, day_cm = [r[3] for r in data["bands"]]
cities = pd.DataFrame(data["cities"], columns=["City", "GMV", "Variable CM", "Night CM", "Night CM per order"])
effects = pd.DataFrame(data["effects"], columns=["absolute_difference", "percentage_difference", "ci_lower", "ci_upper", "p"])
orders_effect, effect = effects.iloc[0], effects.iloc[1]
hero_data = base64.b64encode(ASSET.read_bytes()).decode("ascii")
st.html(
    f'<img class="brand-banner" alt="Zippto Night Owl" src="data:image/svg+xml;base64,{hero_data}">',
    width="stretch",
)
with st.container(horizontal=True, vertical_alignment="center", wrap=False):
    st.html(f"""
    <div class="brand">
      <div><strong>Late-night Profitability</strong>
      <small>03 Aug 2026 – 23 Nov 2026 · ₹ INR</small></div>
    </div>
    """, width="stretch")

views = ["Overview", "City Analysis", "Time Analysis", "Experiment Analysis", "Business Recommendations"]
view = st.radio("Dashboard view", views, key="nav", horizontal=True, label_visibility="collapsed")

payload = (ROOT / "filters.json").read_bytes()
if hashlib.sha256(payload).hexdigest() != "3cd1c54e08b33868dc8e8cdd45183679e14af82df1374925358b2596587a32d4":
    st.error("The filter data has not passed disclosure review.")
    st.stop()
tables = json.loads(payload)
months = {pd.Timestamp(m).strftime("%B %Y"): m for m, _, _ in data["months"]}
calendar = pd.DataFrame(tables["calendar"], columns=["month", "date", "order_records", "gmv"])
dates = pd.to_datetime(calendar.date)
calendar["week"] = (dates - pd.to_timedelta(dates.dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
weeks = {"Week of " + pd.Timestamp(w).strftime("%d %b %Y"): w for w in calendar.week.unique()}
hours_map = {NIGHT: "Night", DAY: "Day", **{f"{h:02}:00 IST": h for h in range(24)}, "Unknown time": "Unknown"}
controls = {
    "City": ("All cities", {c: c for c in cities.City}),
    "Hour": ("All hours", hours_map),
    "Reporting Period": ("All months", months | weeks),
    "Experiment Group": ("Both groups", {v: k for k, v in GROUP_NAMES.items()}),
}


def reset_filters():
    for label, (default, _) in controls.items():
        st.session_state[label] = default
    st.session_state["frequency"] = "Monthly"
    if "grain" in st.session_state:
        st.session_state["grain"] = "Monthly"


with st.container(border=True):
    with st.grid(4, min_column_width=200):
        chosen = [mapping.get(st.selectbox(label, [default, *mapping], key=label))
                  for label, (default, mapping) in controls.items()]
    city_filter, hour, period, arm = chosen
    st.button("Reset All", key="reset_filters", on_click=reset_filters)
    st.caption("Overview combines city and group with a month, or a month with a band, unknown time or individual hour from 08:00. "
               "City, Time and Experiment charts each use only their own filter. CFO guidance stays fixed.")

selected = {views[1]: city_filter, views[2]: hour.lower() if isinstance(hour, str) else hour,
            views[3]: arm}.get(view)
market = bool(city_filter or arm)
weekly = period in weeks.values()
single = isinstance(hour, int)
full_only = single and str(hour) not in {row[1] for row in tables["slots"]}
blocked = ((market and hour is not None) or (weekly and (market or hour is not None))
           or (period and full_only))
if blocked:
    st.warning("Overview blocked for disclosure protection. Clear Hour to use City or Group. "
               "Weeks require all cities, hours and groups. 00:00–07:00 individual hours require All months.")
    if view == views[0]:
        st.stop()


def overview_rows():
    if market:
        return [r for r in tables["market"] if (not city_filter or r[1] == city_filter)
                and (not arm or r[2] == arm)]
    if full_only:
        return [["Full pilot", n, g] for h, n, g in tables["clock"] if h == hour]
    key = "slots" if single else "bands"
    return [r for r in tables[key] if r[1] == str(hour)]


def trend_table(grain):
    if market or hour is not None:
        rows = [[r[0], *r[-2:]] for r in overview_rows() if not period or r[0] == period]
    else:
        frame = calendar
        if period:
            frame = frame.loc[frame["week" if weekly else "month"] == period]
        field = {"Monthly": "month", "Weekly": "week", "Daily": "date"}[grain]
        rows = frame[[field, "order_records", "gmv"]].values.tolist()
    result = pd.DataFrame(rows, columns=["Period", "order_records", "gmv"])
    result["gmv"] = (result.gmv * 100).round().astype("int64")
    result = result.groupby("Period", as_index=False).sum()
    result["gmv"] /= 100
    return result


def decision_banner():
    st.html(f"""
    <div class="decision">
      <div><small>CFO RECOMMENDATION</small>
      <h2>Pause expansion. Redesign the pilot.</h2>
      <p>Test a minimum basket in Bengaluru before funding more night shifts.</p></div>
      <div><small>{NIGHT}</small>
      <b style="color:{margin_colors([night_cm])[0]}">{compact_rupees(night_cm)}</b>
      <p>per delivery</p></div>
      <div><small>{DAY}</small>
      <b style="color:{margin_colors([day_cm])[0]}">{compact_rupees(day_cm)}</b>
      <p>per delivery</p></div>
    </div>""")
    st.caption("Fixed M3 v1.1 · Since 28 Sep, excluding each end time. We count deliveries with confirmed IST times and clear order IDs. "
               "Charging every night shift against this smaller set may overstate losses.")


if view == views[0]:
    decision_banner()
    count, gmv, aov, ontime, repeat, rate, total, per_order = data["kpis"]
    limited = market or hour is not None
    if limited:
        grain = "Monthly"
    else:
        choice = st.radio("Trend frequency", ["Monthly", "Weekly", "Daily"], horizontal=True,
                          index=["Monthly", "Weekly", "Daily"].index(st.session_state.get("frequency", "Monthly")),
                          key="grain")
        st.session_state["frequency"] = grain = choice

    if limited:
        st.info("Full pilot total only for this hour." if full_only else
                "Monthly totals only. Clear City, Hour and Experiment Group for daily or weekly detail.")
    trend = trend_table(grain)
    count, gmv = int(trend.order_records.sum()), round(trend.gmv.sum(), 2)
    aov = gmv / count
    st.caption("Filters update Orders, GMV, Average Order Value and both trends. Other cards stay fixed. "
               "Includes refunds and cancellations. All hours includes unknown times. Specific hours use confirmed IST.")
    with st.container(key="kpis", gap="small"):
        with st.grid(4, min_column_width=145, gap="small"):
            st.metric("Total Orders", number_compact(count), border=True)
            st.metric("Total GMV", compact_rupees(gmv), border=True)
            st.metric("Average Order Value", currency_inr(aov, 2), border=True)
            st.metric("On-Time Delivery", f"{ontime:.1%}", help="Fixed across all months.", border=True)
        st.caption("Fixed · Repeat buyers across all weeks · M2 night contribution margin (CM) at night-enabled stores")
        with st.grid(4, min_column_width=145, gap="small"):
            st.metric("Repeat Customers", number_compact(repeat), border=True)
            st.metric("Repeat Customer Rate", f"{rate:.1%}", border=True)
            with st.container(key="card_m2_confirmed_ist_night_cm_all_cleaned"):
                st.metric("Night Contribution Margin", compact_rupees(total), border=True)
            with st.container(key="card_m2_confirmed_ist_night_cm_per_order_all_cleaned"):
                st.metric("Night CM per Order", compact_rupees(per_order), border=True)


    merged = {"2026-08-31": "31 Aug 2026 – 01 Sep 2026",
              "2026-10-31": "31 Oct 2026 – 01 Nov 2026",
              "2026-11-22": "22 Nov 2026 – 23 Nov 2026"}
    def period_label(d):
        if d == "Full pilot":
            return d
        if grain == "Daily" and d in merged:
            return merged[d]
        return pd.Timestamp(d).strftime("%b %Y" if grain == "Monthly" else "%d %b %Y")

    trend["Period"] = trend.Period.map(period_label)
    left, right = st.columns(2, border=True)
    prefix = "Full pilot" if full_only else grain
    for panel, field, title in [(left,"order_records",f"{prefix} order records"), (right,"gmv",f"{prefix} GMV")]:
        with panel:
            chart = px.bar if field == "order_records" else px.line
            fig = chart(trend, x="Period", y=field, title=title, labels={field: title},
                        color_discrete_sequence=[COLORS["purple" if chart == px.bar else "blue"]])
            ticks = trend.Period.iloc[::math.ceil(len(trend)/4)].tolist()
            fig.update_xaxes(type="category", tickmode="array", tickvals=ticks,
                             ticktext=["<br>–<br>".join("<br>".join(part.rsplit(" ", 1))
                                                       for part in s.split(" – ")) for s in ticks])
            render_plotly(fig, title, money="y" if field=="gmv" else None)
            highlight(trend, field, "Period", "₹" if field=="gmv" else "records")
    st.caption("Partial August and November. Months follow source dates. Days use IST where confirmed, "
               "otherwise source dates. Weeks start Monday. For privacy, 31 Aug–1 Sep, 31 Oct–1 Nov "
               "and 22–23 Nov are paired. The last week includes the refund-only 23 Nov. Period filters can clip pairs or weeks.")

elif view == views[1]:
    if selected is not None:
        cities = cities.loc[cities.City.eq(selected)]
    st.caption("City filter · All four charts follow the selected city. Dates and hours stay fixed.")
    for scope, fields in [
        ("M3 v1.1 · Confirmed night deliveries since launch, including refunds and store costs",
         ["Night CM", "Night CM per order"]),
        ("M2 · All hours. Rider costs use the recorded hour. Shared store costs are excluded.",
         ["GMV", "Variable CM"]),
    ]:
        st.markdown(f"**{scope}**")
        for panel, field in zip(st.columns(2, border=True), fields):
            with panel:
                city = cities[["City",field]].sort_values(field)
                horizontal = not field.startswith("Night")
                axis = "x" if horizontal else "y"
                fig = px.bar(city, x=field if horizontal else "City", y="City" if horizontal else field,
                             orientation="h" if horizontal else "v", title=field+" by city (₹)",
                             color_discrete_sequence=[COLORS["purple"]])
                render_plotly(fig, field+" by city", margin_axis=None if field=="GMV" else axis, money=axis)
                leader = city.iloc[-1]
                label = ("Lowest loss" if not horizontal else "Highest") if selected is None else field
                st.caption(f"{label} · {leader.City} · {compact_rupees(leader[field])}")

elif view == views[2]:
    st.markdown("**M3 v1.1 · Individual hours filter deliveries and variable CM. Store costs stay at band level. Confirmed IST deliveries since launch. End times excluded.**")
    night_day = pd.DataFrame(data["bands"], columns=["Period","Delivered orders","Contribution margin (₹)","Contribution / order (₹)"])
    if hour == "Unknown":
        st.info("Unknown times cannot be placed on an IST chart. Showing the fixed confirmed-time comparison.")
        selected = None
    if single:
        st.caption("Store costs are available only for the containing band.")
    if selected is not None:
        selected = ("night" if hour < 4 else "day") if single else selected
        night_day = night_day.loc[night_day.Period.eq(selected)].copy()
    night_day["Period"] = night_day.Period.map({"night": NIGHT, "day": DAY})
    fig = px.bar(
        night_day,
        x="Period",
        y="Contribution / order (₹)",
        title="Contribution per delivery after store costs",
        labels={"Contribution / order (₹)": "CM per delivery (₹)"},
        hover_data=["Delivered orders", "Contribution margin (₹)"],
    )
    fig.update_xaxes(tickmode="array", tickvals=night_day.Period,
                     ticktext=[s.replace(" ", "<br>", 1) for s in night_day.Period])
    render_plotly(fig, "Confirmed-IST delivered night and day contribution margin per order", margin_axis="y")
    st.caption(f"Fixed comparison · After night store costs, each confirmed night delivery contributes {compact_rupees(night_cm)} "
               f"versus {compact_rupees(day_cm)} by day. Unclassified demand could change the result.")
    financial = pd.DataFrame(data["hours"], columns=["order_hour","delivered_orders","variable_cm"])
    financial["order_hour"] = financial["order_hour"].astype(str).str.zfill(2)
    # Preserve missing hours as gaps in both series, including the line.
    hours = [hour] if single else {None: range(24), "night": range(4), "day": range(4, 24)}[selected]
    financial = financial.set_index("order_hour").reindex([f"{h:02d}" for h in hours]).reset_index()
    missing_hours = financial.loc[financial["delivered_orders"].isna(), "order_hour"].tolist()
    no_deliveries = financial.delivered_orders.isna().all()
    fig = px.bar(
        financial,
        x="order_hour",
        y="delivered_orders",
        title="Hourly Deliveries (bars) and Variable CM (line) · IST",
        labels={"order_hour": "IST hour", "delivered_orders": "Delivered orders"},
        color_discrete_sequence=["#5974C0"],
    )
    fig.update_traces(name="Deliveries", showlegend=True, hovertemplate="%{x}:00 IST · %{y:,} deliveries<extra></extra>")
    fig.add_scatter(
        x=financial["order_hour"],
        y=financial["variable_cm"],
        name="Variable CM", showlegend=True,
        yaxis="y2",
        mode="lines+markers", connectgaps=False,
        marker={"color": margin_colors(financial["variable_cm"]), "size": 8, "line": {"color": "#191D34", "width": 1}},
        line={"color": "#FFE49A", "width": 3},
    )
    # Stagger adjacent hours so all 24 labels fit on narrow screens.
    hour_ticks = financial["order_hour"].tolist()
    fig.update_xaxes(
        type="category", tickmode="array", tickvals=hour_ticks, tickangle=0,
        ticktext=[("<br>" if i % 2 else "") + h for i, h in enumerate(hour_ticks)],
        tickfont_size=11,
    )
    fig.update_layout(
        yaxis2={"title": "Variable CM (₹)", "overlaying": "y", "side": "right", "showgrid": False}
    )
    if no_deliveries:
        fig.add_annotation(text="No qualifying deliveries", x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)
    render_plotly(fig, "Confirmed-IST hourly delivered order counts and variable contribution", legend=True, hourly=True)
    if no_deliveries:
        st.caption("Overview still includes other order records.")
        st.stop()
    peak = financial.loc[financial["delivered_orders"].idxmax()]
    st.caption(f"Peak volume · {peak.order_hour}:00 IST · {peak.delivered_orders:,.0f} deliveries. "
               "The line excludes shared store costs. "
               + (f"No qualifying deliveries at {', '.join(missing_hours)} IST." if missing_hours else ""))

elif view == views[3]:
    st.markdown("**M4 · Free delivery increased orders but reduced contribution**")
    st.caption("Fixed comparison · Free Delivery vs Control across all hours after assignment. The full comparison includes cancellations. "
               "Rider costs use the recorded hour. Store costs are excluded.")
    st.markdown(
        f"**+{orders_effect.percentage_difference:.2f}% orders** per assigned customer · "
        f":red[**{compact_rupees(effect.absolute_difference)} contribution**] per assigned customer "
        f"(95% interval {compact_rupees(effect.ci_lower)} to {compact_rupees(effect.ci_upper)})."
    )
    exp = pd.DataFrame(data["arms"], columns=["experiment_group","assigned_users","orders_per_assigned_user",
                                               "contribution_margin_per_assigned_user"])
    if selected is not None:
        exp = exp.loc[exp.experiment_group.eq(selected)]
    st.caption("Group filter · All four charts show the selected group. Statistical comparisons always use both groups.")
    assigned_chart, order_chart, cm_chart = st.columns(3, border=True)
    with assigned_chart:
        fig = px.bar(
            exp,
            x="experiment_group",
            y="assigned_users",
            title="Assigned Users by Group",
            labels={"assigned_users": "Assigned users", "experiment_group": "Group"},
            color="experiment_group",
            color_discrete_map={"control": COLORS["blue"], "free_delivery": COLORS["purple"]},
        )
        render_plotly(fig, "Assigned users by experiment group across all cities")
        st.caption("Includes everyone assigned, even if they placed no orders.")
    with order_chart:
        fig = px.bar(
            exp,
            x="experiment_group",
            y="orders_per_assigned_user",
            title="Orders per Assigned User",
            labels={"orders_per_assigned_user": "Orders / assigned user"},
            color="experiment_group",
            color_discrete_map={"control": COLORS["blue"], "free_delivery": COLORS["purple"]},
        )
        render_plotly(fig, "Orders per assigned user compared between experiment groups")
        st.caption("Orders divided by everyone assigned, including non-buyers.")
    with cm_chart:
        fig = px.bar(
            exp,
            x="experiment_group",
            y="contribution_margin_per_assigned_user",
            title="Contribution per Assigned User (₹)",
            labels={"contribution_margin_per_assigned_user": "Contribution / assigned user (₹)"},
            color="experiment_group",
            color_discrete_map={"control": COLORS["blue"], "free_delivery": COLORS["purple"]},
        )
        render_plotly(fig, "Contribution margin per assigned user compared between experiment groups", margin_axis="y")
        st.caption("Contribution per assigned customer before shared store costs.")
    weekly = pd.DataFrame(data["weeks"], columns=["week_start","experiment_group","contribution_margin_per_assigned_user"])
    if selected is not None:
        weekly = weekly.loc[weekly.experiment_group.eq(selected)].copy()
    weekly["week_start"] = [pd.Timestamp(d).strftime("%d %b %Y") + ("✱" if d=="2026-11-16" else "")
                            for d in weekly.week_start]
    weekly_fig = px.bar(
        weekly,
        x="week_start",
        y="contribution_margin_per_assigned_user",
        color="experiment_group",
        barmode="group",
        pattern_shape="experiment_group",
        pattern_shape_map={"control": "", "free_delivery": "/"},
        title="Weekly Contribution Margin per Assigned User",
        labels={
            "week_start": "Week",
            "contribution_margin_per_assigned_user": "Contribution / assigned user (₹)",
            "experiment_group": "Group",
        },
    )
    week_ticks = weekly["week_start"].unique().tolist()
    week_labels = [s[:2] + ("✱" if s.endswith("✱") else "") + "<br>" + s[3:6] + "<br>" + s[7:11]
                   for s in week_ticks]
    weekly_fig.update_xaxes(type="category", tickangle=0, tickmode="array", tickvals=week_ticks,
                            ticktext=week_labels, tickfont_size=11, categoryorder="array",
                            categoryarray=week_ticks)
    render_plotly(weekly_fig, "Weekly experiment contribution per assigned user by group",
                  margin_axis="y", legend=True)
    st.caption("✱ The last bar combines 16–23 November, including the refund-only final date. "
               "It covers eight dates. M4 uses the dates on file and keeps the same assigned customers.")
    st.caption(f"Fixed M3 · Confirmed night deliveries rose {data['night_lift']:.2f}% per assigned customer. "
               "This does not establish whether free delivery paid for itself at night.")
    st.write(f"Across all hours, orders per assigned customer increased by {orders_effect.absolute_difference:.3f} "
             f"(95% interval {orders_effect.ci_lower:.3f} to {orders_effect.ci_upper:.3f}, p={orders_effect.p:.5f}). "
             f"The decline in contribution had p={effect.p:.4f}. Both tests compare customers, not individual orders.")

elif view == views[4]:
    decision_banner()
    st.markdown("### What to fund next")
    best = cities.nlargest(1, "Night CM per order").iloc[0]
    with st.container(border=True):
        st.markdown("**01 · Stop blanket free delivery**")
        st.write(f"M4 found {orders_effect.percentage_difference:.2f}% more orders across all hours but "
                 f"{compact_rupees(abs(effect.absolute_difference))} less contribution per assigned customer "
                 "before shared store costs. Keep standard fees outside the test.")
    with st.container(border=True):
        st.markdown("**02 · Verify demand before changing shifts**")
        st.write(f"Confirm the app time zone for {data['unresolved']:,} delivered records. "
                 "Reconcile conflicting IDs, cancellation costs and actual opening nights before closing stores.")
    with st.container(border=True):
        st.markdown(f"**03 · Test a minimum basket in {best.City}**")
        st.write(f"The smallest confirmed night loss was {compact_rupees(best['Night CM per order'])} "
                 "per delivery. Randomly compare standard fees with free delivery above a minimum basket.")
    st.info("Expand only if stores cover their night costs and the full 95% confidence interval for the gain in "
            "contribution per assigned customer is above zero. Count each shift once.")

with st.expander("Methodology, data limitations, and definitions"):
    st.markdown(
        f"""
        <div class="limitations">
        <b>Data scope and known limitations</b><br>
        • M2 starts with {data["kpis"][0]:,} records after cleaning. Test orders are excluded. Each refund reduces GMV in a separate row.<br>
        • Some app records have no verified time zone. Monthly sales keep the recorded dates. Hourly charts exclude those records. We assume neither IST nor UTC.<br>
        • M2 keeps disputed order IDs. M3 uses only deliveries with clear IDs and confirmed IST times for night comparisons.<br>
        • Repeat rates use deliveries with clear IDs across all weeks. The M2 night cards include adjustments, so they differ from M3.<br>
        • M3 links refunds to deliveries and charges each enabled night shift once, even with no orders. Hourly contribution excludes these shared costs.<br>
        • M4 counts every assigned customer, even those who never ordered. The original group sizes stay fixed.<br>
        • M4 uses the recorded hour for rider costs and excludes shared store costs. Cancellations remain because their cost treatment is unresolved.
        </div>
        """,
        unsafe_allow_html=True,
    )
