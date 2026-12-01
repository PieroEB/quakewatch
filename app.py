"""
QuakeWatch — Earthquake awareness dashboard built with Streamlit.

Data sources (free, no API key):
  * USGS Earthquake Catalog API (GeoJSON)  https://earthquake.usgs.gov/fdsnws/event/1/
  * Open-Meteo Geocoding API (JSON)        https://open-meteo.com/en/docs/geocoding-api

Run:  streamlit run app.py
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pydeck as pdk
import requests
import streamlit as st

USGS_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
TIMEOUT = 20

# Plain-language magnitude scale (USGS / Michigan Tech classes)
MAG_CLASSES = [
    (0, 3, "Minor", "Usually not felt."),
    (3, 4, "Light", "Often felt, rarely causes damage."),
    (4, 5, "Moderate", "Noticeable shaking, minor damage possible."),
    (5, 6, "Strong", "Can damage poorly built structures."),
    (6, 7, "Major", "Serious damage over large areas."),
    (7, 8, "Great", "Severe damage, can trigger tsunamis."),
    (8, 11, "Extreme", "Devastating near the epicenter."),
]


def mag_class(m: float) -> str:
    for low, high, name, _ in MAG_CLASSES:
        if low <= m < high:
            return name
    return "Minor"


# ---------------------------------------------------------------- API layer
@st.cache_data(ttl=3600, show_spinner=False)
def geocode(place: str) -> list[dict]:
    """Return up to 5 matching places for a free-text name."""
    r = requests.get(GEOCODE_URL, params={"name": place, "count": 5, "language": "en"}, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json().get("results", []) or []


@st.cache_data(ttl=600, show_spinner=False)
def fetch_quakes(start: date, end: date, min_mag: float, limit: int,
                 lat: float | None, lon: float | None, radius_km: int | None) -> pd.DataFrame:
    """Query the USGS catalog and flatten the GeoJSON into a DataFrame."""
    params = {
        "format": "geojson",
        "starttime": start.isoformat(),
        "endtime": (end + timedelta(days=1)).isoformat(),  # include the whole end day
        "minmagnitude": min_mag,
        "limit": limit,
        "orderby": "time",
    }
    if lat is not None:
        params.update(latitude=lat, longitude=lon, maxradiuskm=radius_km)

    r = requests.get(USGS_URL, params=params, timeout=TIMEOUT)
    r.raise_for_status()
    features = r.json().get("features", [])

    rows = []
    for f in features:
        p, (lo, la, depth) = f["properties"], f["geometry"]["coordinates"][:3]
        if p.get("mag") is None:
            continue
        mag = round(float(p["mag"]), 1)
        rows.append({
            "Time (UTC)": datetime.fromtimestamp(p["time"] / 1000, tz=timezone.utc).replace(tzinfo=None),
            "Magnitude": mag,
            "Class": mag_class(mag),
            "Place": p.get("place") or "Unknown location",
            "Depth (km)": round(float(depth or 0), 1),
            "Felt reports": int(p.get("felt") or 0),
            "Tsunami flag": bool(p.get("tsunami")),
            "Alert": (p.get("alert") or "none").title(),
            "Type": p.get("type", "earthquake"),
            "lat": la,
            "lon": lo,
            "USGS page": p.get("url"),
        })
    return pd.DataFrame(rows)


def hex_to_rgb(h: str) -> list[int]:
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


# ---------------------------------------------------------------- page setup
st.set_page_config(page_title="QuakeWatch", layout="wide")

st.title("QuakeWatch")
st.subheader("Know the ground under your feet.")
st.caption("Live earthquake data from the U.S. Geological Survey, explained in plain language "
           "for students, travelers and families.")

if "history" not in st.session_state:
    st.session_state.history = []  # recent searches (memorability)

# ---------------------------------------------------------------- sidebar: inputs
with st.sidebar:
    st.header("1 · Where?")
    scope = st.radio("Search area", ["Near a place", "Whole world"], horizontal=True,
                     help="Pick a city to see quakes around it, or browse the entire planet.")

    place_choice, radius = None, None
    if scope == "Near a place":
        place_text = st.text_input("City or region", value="Los Angeles",
                                   placeholder="e.g. Tokyo, Lima, Anchorage",
                                   help="Type any city name. We look up its coordinates for you.")
        radius = st.slider("Radius (km)", 50, 2000, 500, step=50,
                           help="How far from the city to search.")
        if place_text.strip():
            try:
                matches = geocode(place_text.strip())
            except requests.RequestException:
                matches = []
                st.error("Couldn't reach the place-lookup service. Try again or choose 'Whole world'.")
            if matches:
                labels = [", ".join(x for x in (m["name"], m.get("admin1"), m.get("country")) if x)
                          for m in matches]
                idx = st.selectbox("Did you mean…", range(len(labels)), format_func=lambda i: labels[i])
                place_choice = matches[idx] | {"label": labels[idx]}
            elif not matches and place_text.strip():
                st.warning(f"No place called “{place_text}” was found. Check the spelling.")
        else:
            st.info("Type a city name to begin.")

    st.header("2 · When?")
    today = date.today()
    period = st.select_slider("Quick range", ["24 hours", "7 days", "30 days", "90 days", "Custom"],
                              value="30 days")
    if period == "Custom":
        dr = st.date_input("Date range", (today - timedelta(days=30), today),
                           min_value=date(1900, 1, 1), max_value=today)
        if isinstance(dr, (tuple, list)) and len(dr) == 2:
            start, end = dr
        else:  # user has picked only the first date so far
            start = end = dr[0] if dr else today
            st.caption("Pick an end date too.")
    else:
        days = {"24 hours": 1, "7 days": 7, "30 days": 30, "90 days": 90}[period]
        start, end = today - timedelta(days=days), today

    st.header("3 · How strong?")
    min_mag = st.slider("Minimum magnitude", 0.0, 8.0, 2.5, 0.5,
                        help="Smaller numbers include many tiny quakes nobody feels.")
    limit = st.number_input("Max results", min_value=10, max_value=5000, value=1000, step=100,
                            help="Caps the download size so the app stays fast.")

    with st.expander("Display & accessibility"):
        dot_color = st.color_picker("Map marker color", "#D7263D",
                                    help="Choose a color that is easy for you to see.")
        size_by_mag = st.checkbox("Scale markers by magnitude", value=True)
        tsunami_only = st.checkbox("Only show events with a tsunami flag", value=False)

    search = st.button("Show earthquakes", type="primary", width="stretch")

    if st.session_state.history:
        st.caption("Recent searches")
        for h in st.session_state.history[-3:][::-1]:
            st.caption(f"• {h}")

# ---------------------------------------------------------------- validation (error prevention)
problems = []
if start > end:
    problems.append("The start date is after the end date.")
if (end - start).days > 3650 and min_mag < 4:
    problems.append("Ranges over 10 years with low magnitudes are too large. Raise the magnitude to 4+ or shorten the range.")
if scope == "Near a place" and place_choice is None:
    problems.append("Pick a valid place first (step 1).")

if "df" not in st.session_state and not search:
    st.info("Choose **where**, **when** and **how strong** in the sidebar, then press **Show earthquakes**.")
    c1, c2, c3 = st.columns(3)
    c1.markdown("**Map**  \nSee every quake as a dot.")
    c2.markdown("**Trends**  \nIs activity rising or calm?")
    c3.markdown("**Table**  \nSort, search and download.")
    with st.expander("What does magnitude mean?"):
        st.table(pd.DataFrame([(f"{lo}–{hi}", n, d) for lo, hi, n, d in MAG_CLASSES],
                              columns=["Magnitude", "Class", "What you'd notice"]))
    st.stop()

# ---------------------------------------------------------------- fetch
if search:
    if problems:
        for p in problems:
            st.error(p)
        st.stop()
    lat = place_choice["latitude"] if place_choice else None
    lon = place_choice["longitude"] if place_choice else None
    progress = st.progress(0, text="Contacting USGS…")
    try:
        df = fetch_quakes(start, end, min_mag, int(limit), lat, lon, radius)
        progress.progress(100, text="Done")
    except requests.Timeout:
        progress.empty()
        st.error("USGS took too long to answer. Try a shorter date range or higher magnitude.")
        st.stop()
    except requests.RequestException as e:
        progress.empty()
        st.error("We couldn't download earthquake data right now.")
        with st.expander("Technical details"):
            st.exception(e)
        st.stop()
    progress.empty()
    where = place_choice["label"] if place_choice else "Whole world"
    st.session_state.df = df
    st.session_state.ctx = dict(where=where, lat=lat, lon=lon, radius=radius,
                                start=start, end=end, min_mag=min_mag, limit=int(limit))
    st.session_state.history.append(f"{where} · {period} · M{min_mag}+")

df: pd.DataFrame = st.session_state.df
ctx = st.session_state.ctx

if tsunami_only:
    df = df[df["Tsunami flag"]]

# ---------------------------------------------------------------- feedback
area = f"within {ctx['radius']} km of **{ctx['where']}**" if ctx["lat"] is not None else "**worldwide**"
if df.empty:
    st.warning(f"No earthquakes of magnitude {ctx['min_mag']}+ {area} between {ctx['start']} and {ctx['end']}. "
               "Try a lower magnitude, a bigger radius, or a longer range.")
    st.stop()

st.success(f"Found **{len(df):,}** earthquakes {area} from {ctx['start']} to {ctx['end']}.")
if len(st.session_state.df) >= ctx["limit"]:
    st.warning(f"Results hit your limit of {ctx['limit']}. Older events may be missing — raise *Max results* "
               "or the minimum magnitude.")

# KPI row
strongest = df.loc[df["Magnitude"].idxmax()]
k1, k2, k3, k4 = st.columns(4)
k1.metric("Earthquakes", f"{len(df):,}")
k2.metric("Strongest", f"M {strongest['Magnitude']}", strongest["Class"], delta_color="off", delta_arrow="off")
k3.metric("Average depth", f"{df['Depth (km)'].mean():.0f} km")
k4.metric("Felt by people", f"{(df['Felt reports'] > 0).sum():,}")
st.caption(f"Strongest event: {strongest['Place']} on {strongest['Time (UTC)']:%b %d, %Y %H:%M} UTC.")

big = df[df["Magnitude"] >= 6]
if not big.empty:
    st.warning(f"{len(big)} major (M6+) earthquake(s) in this period. Check the table for details.")

tab_map, tab_trends, tab_data, tab_learn = st.tabs(["Map", "Trends", "Data", "Learn & prepare"])

# ---------------------------------------------------------------- map
with tab_map:
    st.markdown("Each dot is one earthquake. **Bigger = stronger.** Hover a dot for details.")
    rgb = hex_to_rgb(dot_color)
    mdf = df.assign(
        radius=(np.power(np.clip(df["Magnitude"], 0.5, None), 2.6) * 400) if size_by_mag else 8000,
        when=df["Time (UTC)"].dt.strftime("%Y-%m-%d %H:%M"),
    )
    layers = [pdk.Layer("ScatterplotLayer", data=mdf, get_position="[lon, lat]", get_radius="radius",
                        get_fill_color=rgb + [170], get_line_color=[255, 255, 255], line_width_min_pixels=1,
                        stroked=True, pickable=True, radius_min_pixels=3)]
    if ctx["lat"] is not None:
        layers.append(pdk.Layer("ScatterplotLayer", data=pd.DataFrame([{"lat": ctx["lat"], "lon": ctx["lon"]}]),
                                get_position="[lon, lat]", get_radius=ctx["radius"] * 1000,
                                get_fill_color=[30, 136, 229, 25], get_line_color=[30, 136, 229],
                                stroked=True, line_width_min_pixels=2))
        view = pdk.ViewState(latitude=ctx["lat"], longitude=ctx["lon"],
                             zoom=max(1.0, min(9.0, math.log2(20000 / ctx["radius"]))), pitch=0)
    else:
        view = pdk.ViewState(latitude=15, longitude=0, zoom=0.8)
    st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=view, map_style=None,
                             tooltip={"text": "M{Magnitude} ({Class})\n{Place}\n{when} UTC\nDepth {Depth (km)} km"}),
                    width="stretch")
    st.caption("Blue circle = your search radius. Map tiles © OpenStreetMap / CARTO.")

# ---------------------------------------------------------------- trends
with tab_trends:
    left, right = st.columns(2)

    daily = df.set_index("Time (UTC)").resample("D").size().rename("Earthquakes per day")
    with left:
        st.markdown("**How many quakes per day?**")
        st.bar_chart(daily, color=dot_color, height=300)
        busiest = daily.idxmax()
        st.caption(f"Busiest day: {busiest:%b %d} with {daily.max()} events.")

    with right:
        st.markdown("**How strong were they?**")
        order = [c[2] for c in MAG_CLASSES]
        counts = df["Class"].value_counts().reindex(order).dropna().astype(int)
        st.bar_chart(counts.rename("Earthquakes"), color="#1E88E5", height=300, horizontal=True, sort=False)
        st.caption("Most earthquakes are small — strong ones are rare.")

    st.markdown("**Strongest quake each day**")
    peak = df.set_index("Time (UTC)").resample("D")["Magnitude"].max().dropna().rename("Max magnitude")
    st.line_chart(peak, color=dot_color, height=260)

    st.markdown("**Depth vs. magnitude**")
    st.scatter_chart(df, x="Depth (km)", y="Magnitude", color="Class", height=300)
    st.caption("Shallow quakes (under 70 km) usually shake the surface harder than deep ones.")

# ---------------------------------------------------------------- data
with tab_data:
    c1, c2 = st.columns([2, 1])
    query = c1.text_input("Filter by place name", placeholder="e.g. Alaska, Chile")
    classes = c2.multiselect("Classes", [c[2] for c in MAG_CLASSES], default=None,
                             placeholder="All classes")
    tdf = df.copy()
    if query:
        tdf = tdf[tdf["Place"].str.contains(query, case=False, na=False)]
    if classes:
        tdf = tdf[tdf["Class"].isin(classes)]

    st.caption(f"Showing {len(tdf):,} of {len(df):,} rows. Click a column header to sort.")
    st.dataframe(
        tdf.drop(columns=["lat", "lon"]),
        width="stretch", hide_index=True, height=420,
        column_config={
            "Time (UTC)": st.column_config.DatetimeColumn(format="MMM D, YYYY HH:mm"),
            "Magnitude": st.column_config.ProgressColumn(min_value=0, max_value=9, format="%.1f"),
            "USGS page": st.column_config.LinkColumn(display_text="Open"),
            "Tsunami flag": st.column_config.CheckboxColumn(),
        },
    )
    st.download_button("Download CSV", tdf.to_csv(index=False).encode(), "quakewatch.csv", "text/csv")

# ---------------------------------------------------------------- learn
with tab_learn:
    st.markdown("### If the ground starts shaking")
    a, b, c = st.columns(3)
    a.info("**Drop** to your hands and knees.")
    b.info("**Cover** your head and neck under a sturdy table.")
    c.info("**Hold on** until the shaking stops.")
    with st.expander("Magnitude scale in plain words"):
        st.table(pd.DataFrame([(f"{lo}–{hi}", n, d) for lo, hi, n, d in MAG_CLASSES],
                              columns=["Magnitude", "Class", "What you'd notice"]))
    with st.expander("About the data"):
        st.markdown(
            "- Earthquakes: [USGS Earthquake Catalog API](https://earthquake.usgs.gov/fdsnws/event/1/) (GeoJSON).\n"
            "- Place lookup: [Open-Meteo Geocoding API](https://open-meteo.com/en/docs/geocoding-api) (JSON).\n"
            "- Recent data may be revised by USGS. This app is for learning, **not** emergency alerts — "
            "for warnings follow your local authorities.")
