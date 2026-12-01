<div align="center">

# 🌍 QuakeWatch

### *Know the ground under your feet.*

Live earthquake data from around the world, explained in plain language.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)
![USGS](https://img.shields.io/badge/Data-USGS-2E7D32?style=for-the-badge)
![No API key](https://img.shields.io/badge/API_key-not_needed-555?style=for-the-badge)

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://quakewatch-azue.streamlit.app)

**👉 [Try it live: quakewatch-azue.streamlit.app](https://quakewatch-azue.streamlit.app)**

<img src="screenshots/results.jpg" alt="QuakeWatch results" width="85%">

</div>

---

## 📑 Contents
- [✨ Features](#-features)
- [⚙️ How it works](#️-how-it-works)
- [🔌 APIs](#-apis)
- [🚀 Run it](#-run-it)
- [🖼️ Screenshots](#️-screenshots)
- [🎓 About](#-about)

---

## ✨ Features

| | Feature | What it does |
|:-:|---|---|
| 📍 | **Where?** | Search near a city (with radius in km) or the whole world |
| 📅 | **When?** | Last 24 h, 7, 30, 90 days, or custom dates |
| 💪 | **How strong?** | Minimum magnitude slider, with plain-language classes (Minor → Extreme) |
| 🗺️ | **Map** | Every dot is a quake — bigger = stronger, hover for details |
| 📈 | **Trends** | Quakes per day, strength classes, strongest per day, depth vs. magnitude |
| 📋 | **Data** | Filter, sort, open the USGS page and **download CSV** |
| 🛟 | **Learn & prepare** | Drop, Cover, Hold on — what to do when it shakes |
| ♿ | **Accessibility** | Pick marker color, scale by magnitude, tsunami-only filter |

---

## ⚙️ How it works

```mermaid
flowchart LR
    U([👤 User types<br/>'Tokyo']) --> G[🌐 Open-Meteo<br/>Geocoding API]
    G -->|lat / lon| Q[🌋 USGS<br/>Earthquake API]
    U -.->|dates + magnitude| Q
    Q -->|GeoJSON| P[🐼 pandas<br/>table]
    P --> M[🗺️ Map]
    P --> T[📈 Trends]
    P --> D[📋 Data + CSV]
```

> 💡 Time ranges count back from **today**, so results change every day. Choosing **Whole world** skips the geocoding step.

---

## 🔌 APIs

Both are **free** and need **no API key**.

| API | Role | Sends | Gets back |
|---|---|---|---|
| 🌐 [Open-Meteo Geocoding](https://open-meteo.com/en/docs/geocoding-api) | **Location** | city name | latitude & longitude |
| 🌋 [USGS Earthquake Catalog](https://earthquake.usgs.gov/fdsnws/event/1/) | **Earthquake info** | dates, min. magnitude, lat/lon + radius | magnitude, place, time, depth, tsunami flag |

---

## 🚀 Run it

**Online:** just open **[quakewatch-azue.streamlit.app](https://quakewatch-azue.streamlit.app)** — nothing to install.

**Locally:**

```bash
git clone https://github.com/PieroEB/quakewatch.git
cd quakewatch
pip install -r requirements.txt
streamlit run app.py
```

Then open **http://localhost:8501** 🎉

---

## 🖼️ Screenshots

<table>
  <tr>
    <td align="center"><b>🗺️ Map</b><br><img src="screenshots/map.jpg" width="100%"></td>
    <td align="center"><b>📈 Trends</b><br><img src="screenshots/trends.jpg" width="100%"></td>
  </tr>
  <tr>
    <td align="center" colspan="2"><b>✏️ Original sketch</b><br><img src="sketch.png" width="60%"></td>
  </tr>
</table>

---

## 🎓 About

Built for **HCI — Project 2**: a data-driven Streamlit web app designed with user research (interviews + usability testing) and HCI principles like plain language, clear steps, and helpful error messages.

<div align="center">

Made with ❤️ by **Piero Espinoza** · Data © [USGS](https://www.usgs.gov/) · Map tiles © OpenStreetMap / CARTO

</div>
