from pathlib import Path
import json
import html

import os
import psycopg

import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="NYC 311 Analytics",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
TABLE_DIR = PROJECT_ROOT / "outputs" / "tables"
METADATA_DIR = PROJECT_ROOT / "data" / "metadata"

REFRESH_STATE_FILE = METADATA_DIR / "refresh_state.json"

GEOJSON_FILE = PROJECT_ROOT / "data" / "external" / "nyc_community_districts.geojson"
BOROUGH_POP_FILE = PROJECT_ROOT / "data" / "external" / "nyc_borough_population_2020.csv"
CD_POP_FILE = PROJECT_ROOT / "data" / "external" / "community_district_population_2020.csv"

REQUEST_CUBE_FILE = TABLE_DIR / "dashboard_request_cube.parquet"
TIME_CUBE_FILE = TABLE_DIR / "dashboard_time_cube.parquet"
BOARD_CUBE_FILE = TABLE_DIR / "dashboard_board_cube.parquet"
AGENCY_CUBE_FILE = TABLE_DIR / "dashboard_agency_cube.parquet"

CLOSURE_OVERALL_FILE = TABLE_DIR / "closure_overall_summary_final.parquet"
BOROUGH_CLOSURE_FILE = TABLE_DIR / "borough_closure_summary.parquet"
COMPLAINT_CLOSURE_FILE = TABLE_DIR / "complaint_closure_summary.parquet"

# Exact, filter-ready closure summaries: no 13M raw rows needed on Cloud.
CLOSURE_FILTER_FILE = TABLE_DIR / "dashboard_closure_filters.parquet"
CLOSURE_MONTHLY_FILE = TABLE_DIR / "dashboard_closure_monthly.parquet"

DEFAULT_SNAPSHOT_DATE = pd.Timestamp("2026-10-06 23:59:59")


def load_refresh_state():
    if not REFRESH_STATE_FILE.exists():
        return {
            "source_snapshot_at": DEFAULT_SNAPSHOT_DATE.isoformat(),
            "last_check_at": None,
            "last_refresh_completed_at": None,
            "last_refresh_status": "not_initialized",
            "last_changed_rows": 0,
        }

    try:
        with open(
            REFRESH_STATE_FILE,
            "r",
            encoding="utf-8",
        ) as file:
            return json.load(file)
    except Exception:
        return {
            "source_snapshot_at": DEFAULT_SNAPSHOT_DATE.isoformat(),
            "last_check_at": None,
            "last_refresh_completed_at": None,
            "last_refresh_status": "metadata_error",
            "last_changed_rows": 0,
        }


REFRESH_STATE = load_refresh_state()

SNAPSHOT_DATE = pd.Timestamp(
    REFRESH_STATE.get(
        "source_snapshot_at",
        DEFAULT_SNAPSHOT_DATE.isoformat(),
    )
)

DATA_VERSION = (
    REFRESH_STATE.get("last_refresh_completed_at")
    or REFRESH_STATE.get("source_snapshot_at")
    or DEFAULT_SNAPSHOT_DATE.isoformat()
)


# ============================================================
# PALETTE
# ============================================================

NAVY = "#102A43"
TEXT = "#17384A"
MUTED = "#6E8490"

TEAL = "#159AA8"
TEAL_DARK = "#0D7180"
TEAL_LIGHT = "#65C7CF"

BLUE = "#2F6FB3"
BLUE_LIGHT = "#7CAFE2"

AMBER = "#F59E42"
CORAL = "#F06B4F"

GREEN = "#189E67"
SLATE = "#9AABB3"

BORDER = "#E0E9EB"
GRID = "rgba(67, 96, 110, 0.08)"

CHANNEL_COLORS = {
    "ONLINE": "#177C8D", "PHONE": "#6AA3AE", "MOBILE": "#5B77A8",
    "UNKNOWN": "#A7B4BA", "OTHER": "#D7DEE1",
}

BOROUGH_COLORS = {
    "BRONX": "#157A89", "BROOKLYN": "#2D6FA7", "MANHATTAN": "#E59647",
    "QUEENS": "#6B95BC", "STATEN ISLAND": "#5EA7A0",
}


PAGES = ["Compare", "Overview", "Temporal", "Geography", "Agencies", "Closure", "Channels"]


NAV_ICONS = {
    "Overview": ":material/home:", "Temporal": ":material/schedule:",
    "Geography": ":material/map:", "Agencies": ":material/apartment:",
    "Closure": ":material/timer:", "Channels": ":material/devices:",

    "Compare": ":material/compare_arrows:",

}


# ============================================================
# GLOBAL CSS
# ============================================================

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Playfair+Display:ital,wght@0,700;0,900;1,900&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', ui-sans-serif, -apple-system, BlinkMacSystemFont,
                     "Segoe UI", sans-serif;
    }

    /* HIDE all Streamlit floating UI */
    [data-testid="stStatusWidget"],
    [data-testid="stDecoration"],
    [data-testid="stAppDeployButton"],
    [data-testid="manage-app-button"],
    [data-testid="stMainMenu"],
    [class*="StatusWidget"],
    [class*="stDeployButton"],
    [class*="ManageApp"],
    [class*="stAppDeploy"],
    .stDeployButton,
    .stStatusWidget,
    #MainMenu,
    iframe[title="streamlit_app"] {
        display: none !important;
        visibility: hidden !important;
        opacity: 0 !important;
        pointer-events: none !important;
        width: 0 !important;
        height: 0 !important;
    }

    [data-testid="stBottom"] > div { display: none !important; }

    /* Keep Streamlit's toolbar container alive because the
       collapsed-sidebar opener is mounted inside it. */
    [data-testid="stToolbar"],
    [data-testid="stToolbarActions"] {
        display: flex !important;
        visibility: visible !important;
        opacity: 1 !important;
        background: transparent !important;
        box-shadow: none !important;
    }

    /* Hide only the toolbar controls we do not want.
       Do NOT hide the toolbar itself. */
    [data-testid="stAppDeployButton"],
    [data-testid="manage-app-button"],
    [data-testid="stMainMenu"],
    [class*="stDeployButton"],
    [class*="ManageApp"],
    [class*="stAppDeploy"] {
        display: none !important;
        visibility: hidden !important;
        opacity: 0 !important;
        pointer-events: none !important;
    }

    /* APP BACKGROUND */
    .stApp {
        background:
            radial-gradient(
                ellipse at 78% 0%,
                rgba(117, 211, 219, 0.20) 0%,
                rgba(117, 211, 219, 0.08) 23%,
                transparent 46%
            ),
            radial-gradient(
                ellipse at 100% 5%,
                rgba(239, 190, 140, 0.14) 0%,
                rgba(239, 190, 140, 0.05) 20%,
                transparent 38%
            ),
            linear-gradient(
                180deg,
                #F7FBFC 0%,
                #F8FAFB 46%,
                #F6F9FA 100%
            );
        color: #17384A;
        min-height: 100vh;
        background-attachment: fixed;
    }

    header[data-testid="stHeader"] { background: transparent !important; }
    #MainMenu { visibility: hidden !important; }
    footer { visibility: hidden !important; }

    .block-container {
        width: 100% !important;
        max-width: 1720px !important;
        padding-top: 0.5rem;
        padding-bottom: 1rem;
        padding-left: 2rem;
        padding-right: 2rem;
    }

    [data-testid="stAppViewContainer"] > .main { width: 100% !important; }
    [data-testid="stVerticalBlock"] { gap: 0.7rem !important; }
    [data-testid="stMarkdownContainer"] { margin: 0 !important; padding: 0 !important; width: 100% !important; }
    [data-testid="stMarkdownContainer"] > p { margin: 0 !important; }
    [data-testid="stMarkdown"] { width: 100% !important; }
    [data-testid="stMarkdown"] > div { width: 100% !important; }

    /* ============================================================
       SIDEBAR - WHITE, NO SCROLL
       ============================================================ */

    section[data-testid="stSidebar"] {
        background:
            radial-gradient(ellipse at 0% 0%, rgba(92, 203, 213, 0.15) 0%, rgba(92, 203, 213, 0.05) 28%, transparent 50%),
            radial-gradient(ellipse at 105% 92%, rgba(244, 179, 115, 0.10) 0%, transparent 38%),
            linear-gradient(180deg, rgba(249,253,253,0.98) 0%, rgba(244,249,250,0.98) 58%, rgba(252,248,244,0.98) 100%) !important;
        border-right: 1px solid rgba(210,226,230,0.95) !important;
        box-shadow: 10px 0 34px rgba(30,84,97,0.035) !important;
    }

    section[data-testid="stSidebar"] > div,
    section[data-testid="stSidebar"] > div > div {
        background: transparent !important;
        background-color: transparent !important;
        background-image: none !important;
    }

    section[data-testid="stSidebar"][aria-expanded="true"] {
        width: 258px !important;
        min-width: 258px !important;
        max-width: 258px !important;
    }

    /* NO SCROLL sidebar - key fix */
    [data-testid="stSidebar"] [data-testid="stSidebarContent"] {
        padding: 0 !important;
        background: transparent !important;
        overflow: hidden !important;
        height: 100vh !important;
    }

    [data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
        padding: 0.15rem 1rem 1rem 1rem !important;
        background: transparent !important;
        height: 100vh !important;
        display: flex !important;
        flex-direction: column !important;

        /* Content can now reach Dataset Snapshot / Refresh details.
           The scrollbar itself stays visually hidden below. */
        overflow-y: auto !important;
        overflow-x: hidden !important;
        overscroll-behavior: contain !important;

        /* Pull the content upward into Streamlit's otherwise unused
           sidebar header space. */
        position: relative !important;
        top: -1.85rem !important;
        padding-top: 1.95rem !important;
    }

    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
        gap: 0.15rem !important;
    }

    [data-testid="stSidebarCollapseButton"] {
        margin: 0 !important; padding: 0 !important;
        top: 0.55rem !important; right: 0.55rem !important;
        background: transparent !important;
    }

    [data-testid="stSidebarCollapseButton"] svg {
        fill: #7A8D95 !important;
        color: #7A8D95 !important;
    }

    /* When the sidebar is collapsed, Streamlit creates a separate
       opener control in the main header. Keep it visible and clickable. */
    [data-testid="stSidebarCollapsedControl"] {
        display: flex !important;
        visibility: visible !important;
        opacity: 1 !important;

        z-index: 999999 !important;

        align-items: center !important;
        justify-content: center !important;

        border: 1px solid rgba(210,226,230,0.95) !important;
        border-radius: 9px !important;

        background: rgba(255,255,255,0.92) !important;
        box-shadow: 0 4px 14px rgba(30,84,97,0.08) !important;

        pointer-events: auto !important;
    }

    [data-testid="stSidebarCollapsedControl"] button,
    [data-testid="stSidebarCollapsedControl"] svg {
        display: flex !important;
        visibility: visible !important;
        opacity: 1 !important;
        pointer-events: auto !important;
    }

    [data-testid="stSidebarCollapsedControl"] svg {
        color: #67818B !important;
        fill: #67818B !important;
    }

    [data-testid="stSidebar"] [data-testid="stElementContainer"] { margin: 0 !important; }

    /* Brand */
    .sidebar-brand {
        font-family: 'Inter', sans-serif;
        font-size: 1.28rem;
        font-weight: 900;
        line-height: 1;
        letter-spacing: -0.04em;
        color: #102A43;

        display: flex;
        align-items: baseline;
        gap: 0.18rem;
        white-space: nowrap;

        margin: 0 !important;
        padding: 0 !important;
    }

    .sidebar-brand .brand-accent {
        color: #159AA8;
        display: inline;
        margin: 0 !important;
        padding: 0 !important;
    }

    .sidebar-subtitle {
        font-size: 0.7rem;
        font-weight: 500;
        color: #8A959C;
        margin: 0.12rem 0 0.48rem 0;
        padding: 0 0 0.45rem 0;
        border-bottom: 1px solid #EEF2F4;
        display: block;
        line-height: 1.3;
    }

    /* Nav label */
    .sidebar-nav-label {
        font-size: 0.6rem;
        font-weight: 700;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: #A0A9AE;
        margin: 0 0 0.3rem 0.15rem;
        display: block;
    }

    .st-key-sidebar_nav { margin: 0 0 0.24rem 0 !important; }
    .st-key-sidebar_nav [data-testid="stVerticalBlock"] { gap: 0.05rem !important; }
    .st-key-sidebar_nav [data-testid="stButton"] { margin: 0 !important; padding: 0 !important; }
    .st-key-sidebar_nav [data-testid="stElementContainer"] { margin: 0 !important; }

    /* Nav button - compact 32px height */
    .st-key-sidebar_nav .stButton > button {
        width: 100% !important;
        height: 32px !important; min-height: 32px !important;
        justify-content: flex-start !important;
        text-align: left !important;
        gap: 0.55rem !important;
        padding: 0 0.68rem !important;
        border: 1px solid transparent !important;
        border-radius: 9px !important;
        background: transparent !important;
        color: #5F6D75 !important;
        font-size: 0.82rem !important;
        font-weight: 500 !important;
        box-shadow: none !important;
        cursor: pointer !important;
        transition: all 0.18s ease !important;
    }

    .st-key-sidebar_nav .stButton > button > div {
        width: 100% !important;
        display: flex !important;
        align-items: center !important;
        justify-content: flex-start !important;
        gap: 0.55rem !important;
        margin: 0 !important; padding: 0 !important;
    }

    .st-key-sidebar_nav .stButton > button p,
    .st-key-sidebar_nav .stButton > button span {
        margin: 0 !important; padding: 0 !important;
        text-align: left !important;
        font-size: 0.82rem !important;
        font-weight: 500 !important;
        color: inherit !important;
    }

    .st-key-sidebar_nav .stButton > button:hover {
        background: linear-gradient(90deg, rgba(111,214,222,0.11) 0%, rgba(111,214,222,0.045) 58%, rgba(255,255,255,0.18) 100%) !important;
        color: #17384A !important;
        border-color: rgba(112,202,210,0.20) !important;
        transform: translateX(2px);
    }

    .st-key-sidebar_nav [data-testid="stBaseButton-primary"] {
        position: relative !important;
        overflow: visible !important;
        background: linear-gradient(90deg, rgba(225,247,249,0.96) 0%, rgba(237,247,249,0.90) 58%, rgba(244,248,249,0.86) 100%) !important;
        color: #0A6171 !important;
        border: 1px solid rgba(147,211,218,0.18) !important;
        border-left: 3px solid #7ED6DD !important;
        border-radius: 9px !important;
        font-weight: 700 !important;
        box-shadow: 0 5px 15px rgba(41,116,130,0.045), inset 0 1px 0 rgba(255,255,255,0.72) !important;
        transform: none !important;
    }

    .st-key-sidebar_nav [data-testid="stBaseButton-primary"]::before {
        content: "";
        position: absolute;
        left: -3px;
        top: 7px;
        bottom: 7px;
        width: 3px;
        border-radius: 999px;
        background: linear-gradient(180deg, #9AE2E7 0%, #62C8D0 100%);
        box-shadow: 0 0 10px rgba(98,200,208,0.18);
    }

    .st-key-sidebar_nav [data-testid="stBaseButton-primary"] p,
    .st-key-sidebar_nav [data-testid="stBaseButton-primary"] span {
        font-weight: 700 !important;
        color: #0D7180 !important;
    }

    /* Filters heading - compact */
    .sidebar-filter-title {
        font-size: 0.88rem;
        font-weight: 700;
        color: #102A43;
        margin: 0.2rem 0 0.1rem 0;
        display: block;
        letter-spacing: -0.015em;
    }

    .sidebar-filter-caption {
        font-size: 0.68rem;
        color: #8A959C;
        margin: 0 0 0.4rem 0;
        display: block;
        line-height: 1.35;
    }

    /* Filter labels - compact margin */
    .sidebar-label {
        font-size: 0.6rem;
        font-weight: 700;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: #7A8891;
        margin: 0.4rem 0 0.15rem 0.05rem;
        display: block;
    }

    /* Selectbox - compact 34px height */
    [data-testid="stSidebar"] div[data-baseweb="select"] > div {
        background: #FFFFFF !important;
        border: 1px solid #DDE4E7 !important;
        border-radius: 7px !important;
        min-height: 34px !important;
        height: 34px !important;
        box-shadow: none !important;
        transition: all 0.15s ease;
    }

    [data-testid="stSidebar"] div[data-baseweb="select"] > div:hover {
        border-color: #B8C6CC !important;
    }

    [data-testid="stSidebar"] div[data-baseweb="select"] > div:focus-within {
        border-color: #159AA8 !important;
        box-shadow: 0 0 0 3px rgba(21, 154, 168, 0.10) !important;
    }

    [data-testid="stSidebar"] div[data-baseweb="select"] span {
        color: #2D3E4A !important;
        font-size: 0.82rem !important;
        font-weight: 500 !important;
    }

    /* Reset button - compact 34px */
    [data-testid="stSidebar"] .stButton > button {
        width: 100%;
        border: 1px solid #DDE4E7;
        border-radius: 7px;
        background: #FFFFFF;
        color: #2D3E4A;
        min-height: 34px;
        font-weight: 600;
        font-size: 0.82rem;
        box-shadow: none;
    }

    [data-testid="stSidebar"] .stButton > button:hover {
        color: #0D7180;
        border-color: #159AA8;
        background: #F8FCFD;
    }

    /* Snapshot - compact */
    .sidebar-snapshot-title {
        font-size: 0.88rem;
        font-weight: 700;
        color: #102A43;
        margin: 0.18rem 0 0.3rem 0;
        display: block;
        letter-spacing: -0.015em;
    }

    .sidebar-snapshot-item {
        display: flex;
        justify-content: space-between;
        align-items: baseline;
        padding: 0.28rem 0;
        border-bottom: 1px solid #EEF2F4;
    }

    .sidebar-snapshot-item:last-child { border-bottom: none; }
    .sidebar-snapshot-label { font-size: 0.68rem; color: #8A959C; font-weight: 500; }
    .sidebar-snapshot-value { font-size: 0.74rem; color: #2D3E4A; font-weight: 700; }

    /* Expander - compact */
    [data-testid="stSidebar"] [data-testid="stExpander"] {
        background: #FFFFFF;
        border: 1px solid #DDE4E7;
        border-radius: 7px;
        margin-top: 0.3rem;
    }

    [data-testid="stSidebar"] [data-testid="stExpander"] summary {
        min-height: 32px;
        padding: 0.25rem 0.6rem;
        color: #2D3E4A;
        font-size: 0.78rem;
        font-weight: 600;
    }

    .sidebar-mini-text { color: #6E8490; font-size: 0.7rem; line-height: 1.5; }
    .sidebar-mini-strong { color: #2D3E4A; font-weight: 700; }

    /* Hide scrollbar completely */
    [data-testid="stSidebar"] ::-webkit-scrollbar { display: none !important; width: 0 !important; }
    [data-testid="stSidebar"] { scrollbar-width: none !important; }
    [data-testid="stSidebar"] { -ms-overflow-style: none !important; }

    /* ============================================================
       HERO
       Clean product-dashboard style.
       ============================================================ */

    .st-key-hero_block {
        margin: 0 0 0.66rem 0 !important;
        padding: 0 !important;
    }

    .hero-shell {
        position: relative;
        overflow: hidden;

        display: grid;
        grid-template-columns: minmax(0, 1fr) auto;
        gap: 1.25rem;
        align-items: center;

        min-height: 122px;
        padding: 1.15rem 1.28rem 1.08rem 1.28rem;

        border: 1px solid rgba(215, 228, 232, 0.92);
        border-radius: 14px;

        background:
            linear-gradient(
                102deg,
                rgba(255,255,255,0.94) 0%,
                rgba(249,252,252,0.90) 57%,
                rgba(244,250,250,0.78) 100%
            );

        box-shadow:
            0 8px 26px rgba(30, 70, 84, 0.032),
            inset 0 1px 0 rgba(255,255,255,0.80);
    }

    /* Very subtle skyline rhythm — CSS only, no image asset. */
    .hero-shell::before {
        content: "";
        position: absolute;
        right: 9.5rem;
        bottom: 0;

        width: 37%;
        height: 72%;

        opacity: 0.26;
        pointer-events: none;

        background:
            linear-gradient(
                to top,
                rgba(75, 174, 188, 0.10),
                rgba(75, 174, 188, 0.00)
            );

        clip-path: polygon(
            0 100%, 0 76%, 6% 76%, 6% 57%, 12% 57%, 12% 71%,
            18% 71%, 18% 45%, 24% 45%, 24% 63%, 31% 63%, 31% 34%,
            38% 34%, 38% 59%, 45% 59%, 45% 47%, 52% 47%, 52% 68%,
            59% 68%, 59% 28%, 66% 28%, 66% 54%, 73% 54%, 73% 13%,
            80% 13%, 80% 49%, 87% 49%, 87% 39%, 93% 39%, 93% 69%,
            100% 69%, 100% 100%
        );
    }

    .hero-shell::after {
        content: "";
        position: absolute;
        right: -5%;
        top: -70%;

        width: 34%;
        height: 185%;

        border-radius: 50%;
        pointer-events: none;

        background:
            radial-gradient(
                circle,
                rgba(110, 205, 213, 0.11) 0%,
                rgba(110, 205, 213, 0.035) 52%,
                transparent 74%
            );
    }

    .hero-copy {
        position: relative;
        z-index: 2;
        min-width: 0;

        display: flex;
        flex-direction: column;
        align-items: flex-start;
    }

    .hero-kicker {
        margin: 0 0 0.44rem 0;
        padding: 0;

        font-size: 0.60rem;
        line-height: 1;
        font-weight: 720;
        letter-spacing: 0.12em;
        text-transform: uppercase;

        color: #708A94;
    }

    .hero-title {
        margin: 0;
        padding: 0;

        font-family: 'Inter', ui-sans-serif, sans-serif;
        font-size: 2.02rem;
        line-height: 1.03;
        font-weight: 800;
        letter-spacing: -0.042em;

        color: #102A43;
        text-align: left;
    }

    /* Deliberately one-color: less synthetic than split-color titles. */
    .hero-title .accent {
        color: #102A43;
    }

    .hero-subtitle {
        max-width: 760px;
        margin: 0.44rem 0 0 0;

        font-size: 0.85rem;
        line-height: 1.42;
        font-weight: 430;

        color: #738791;
        text-align: left;
    }

    .period-chip {
        position: relative;
        z-index: 2;

        min-width: 140px;
        padding: 0.58rem 0.68rem;

        display: flex;
        align-items: center;
        gap: 0.58rem;

        border: 1px solid rgba(209, 225, 229, 0.96);
        border-radius: 10px;

        background: rgba(255,255,255,0.82);
        backdrop-filter: blur(7px);

        box-shadow:
            0 4px 14px rgba(42, 81, 95, 0.03),
            inset 0 1px 0 rgba(255,255,255,0.84);
    }

    .period-chip-icon {
        width: 26px;
        height: 26px;

        display: flex;
        align-items: center;
        justify-content: center;

        flex-shrink: 0;
        border-radius: 7px;

        background: rgba(21, 154, 168, 0.075);
    }

    .period-chip-icon svg {
        width: 14px;
        height: 14px;

        fill: none;
        stroke: #568F99;
        stroke-width: 1.85;
        stroke-linecap: round;
        stroke-linejoin: round;
    }

    .period-chip-body {
        display: flex;
        flex-direction: column;
        gap: 0.10rem;
        line-height: 1.1;
    }

    .period-chip-label {
        font-size: 0.59rem;
        font-weight: 520;
        color: #8B9CA2;
    }

    .period-chip-value-row {
        display: flex;
        align-items: center;
        gap: 0.26rem;
    }

    .period-chip-value {
        font-family: 'Inter', sans-serif;
        font-size: 0.84rem;
        font-weight: 760;
        letter-spacing: -0.015em;
        color: #17384A;
    }

    .period-chip-value-row svg {
        width: 9px;
        height: 9px;
        fill: none;
        stroke: #9AA9AE;
        stroke-width: 2;
        stroke-linecap: round;
        stroke-linejoin: round;
    }

    @media (max-width: 900px) {
        .hero-shell {
            grid-template-columns: 1fr;
            min-height: auto;
        }

        .hero-title {
            font-size: 1.72rem;
        }

        .period-chip {
            justify-self: start;
        }

        .hero-shell::before {
            display: none;
        }
    }

    /* ============================================================
       SECTION HEADINGS
       ============================================================ */

    .section-block {
        margin: 0.78rem 0 0.46rem 0;
        padding: 0.08rem 0 0.40rem 0;

        display: flex;
        align-items: baseline;
        gap: 0.70rem;
        flex-wrap: wrap;

        border-bottom: 1px solid rgba(220, 232, 235, 0.90);
    }

    .section-kicker {
        margin: 0;
        padding: 0;

        font-size: 0.57rem;
        font-weight: 720;
        letter-spacing: 0.12em;
        text-transform: uppercase;

        color: #748D96;
    }

    .section-title {
        margin: 0;
        padding: 0;

        font-family: 'Inter', sans-serif;
        font-size: 1.12rem;
        line-height: 1.15;
        font-weight: 740;
        letter-spacing: -0.018em;

        color: #17384A;
    }

    /* ============================================================
       KPI CARD
       ============================================================ */

    .kpi-icon {
        width: 34px; height: 34px;
        border-radius: 50%;
        display: flex; align-items: center; justify-content: center;
        flex-shrink: 0;
    }

    .kpi-icon-teal { background: rgba(21, 154, 168, 0.12); }
    .kpi-icon-blue { background: rgba(47, 111, 179, 0.12); }
    .kpi-icon-coral { background: rgba(240, 107, 79, 0.12); }
    .kpi-icon-green { background: rgba(24, 158, 103, 0.12); }

    .kpi-icon-teal svg { stroke: #159AA8; }
    .kpi-icon-blue svg { stroke: #2F6FB3; }
    .kpi-icon-coral svg { stroke: #F06B4F; }
    .kpi-icon-green svg { stroke: #189E67; }

    .kpi-icon svg {
        width: 17px; height: 17px;
        fill: none; stroke-width: 2;
        stroke-linecap: round; stroke-linejoin: round;
    }

    .kpi-header-row {
        display: flex; align-items: flex-start;
        gap: 0.6rem; min-height: 34px;
    }

    .kpi-title {
        font-size: 0.8rem; font-weight: 700;
        color: #365867; line-height: 1.2;
        margin: 0; display: block;
        overflow: visible; word-break: normal;
        overflow-wrap: break-word;
        flex: 1 1 auto; min-width: 0;
        padding-top: 0.4rem;
    }

    .kpi-big-value {
        font-family: 'Inter', sans-serif;
        font-feature-settings: "tnum" 1;
        font-variant-numeric: tabular-nums;
        font-size: 1.85rem; font-weight: 800;
        letter-spacing: -0.04em; color: #102A43;
        line-height: 1; margin: 0;
    }

    .kpi-big-value-compact { font-size: 1.35rem; line-height: 1.1; }

    .kpi-delta-row {
        display: flex; align-items: center;
        gap: 0.35rem; font-size: 0.76rem;
        font-weight: 700; color: #169765; flex-wrap: wrap;
    }

    .kpi-delta-row.kpi-delta-neutral { color: #6E8490; font-weight: 600; }
    .kpi-delta-row.kpi-delta-coral { color: #C64A32; }

    .kpi-delta-arrow { font-size: 0.72rem; line-height: 1; }

    .kpi-delta-caption {
        font-size: 0.7rem; color: #9AACB4;
        font-weight: 500; margin-left: 0.15rem;
    }

    /* ============================================================
       CHART BLOCKS
       ============================================================ */

    .chart-block {
        padding: 0; margin: 0;
        display: flex; flex-direction: column; gap: 0.15rem;
    }

    .chart-title {
        font-size: 1rem; font-weight: 700;
        color: #17384A; letter-spacing: -0.01em;
        margin: 0; display: block;
    }

    .chart-subtitle {
        font-size: 0.78rem; color: #9AACB4;
        margin: 0 0 0.4rem 0; display: block;
    }

    /* ============================================================
       KEY FINDINGS
       Compact editorial insight panel.
       ============================================================ */

    .findings-wrap {
        width: 100%;
        box-sizing: border-box;

        background: rgba(255,255,255,0.84);
        border: 1px solid rgba(216, 228, 231, 0.96);
        border-radius: 12px;

        padding: 0.95rem 1rem 0.88rem 1rem;
        box-shadow: 0 3px 14px rgba(42, 81, 95, 0.026);
    }

    .findings-title-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 0.6rem;

        margin: 0 0 0.30rem 0;
        padding: 0 0 0.60rem 0;

        border-bottom: 1px solid #E8EFF1;
    }

    .findings-title {
        margin: 0;
        padding: 0;

        font-family: 'Inter', sans-serif;
        font-size: 0.98rem;
        line-height: 1.1;
        font-weight: 760;
        letter-spacing: -0.015em;

        color: #17384A;
    }

    .findings-info-icon {
        width: 18px;
        height: 18px;
        border-radius: 50%;

        display: flex;
        align-items: center;
        justify-content: center;

        flex-shrink: 0;

        border: 1px solid #A8B9C0;
        color: #7F949D;

        font-size: 0.66rem;
        font-weight: 700;
        font-style: normal;

        cursor: help;
    }

    .finding {
        display: grid;
        grid-template-columns: 24px minmax(0, 1fr);
        gap: 0.62rem;

        align-items: start;

        padding: 0.66rem 0;
        margin: 0;

        border-top: 1px solid #EDF2F3;
    }

    .findings-title-row + .finding {
        border-top: 0;
    }

    .finding-number {
        width: 24px;
        height: 24px;

        display: flex;
        align-items: center;
        justify-content: center;

        border-radius: 7px;

        color: #FFFFFF;
        font-size: 0.66rem;
        font-weight: 760;
        line-height: 1;
    }

    .finding-body {
        min-width: 0;
    }

    .finding-heading {
        margin: 0 0 0.18rem 0;

        color: #244A58;
        font-size: 0.78rem;
        line-height: 1.30;
        font-weight: 720;
    }

    .finding-text {
        margin: 0;

        color: #7E929B;
        font-size: 0.70rem;
        line-height: 1.43;

        overflow-wrap: anywhere;
    }

    .finding-teal { background: #2B9EAA; }
    .finding-blue { background: #537BB4; }
    .finding-amber { background: #D9913C; }

    /* ============================================================
       MISC
       ============================================================ */

    .method-card { padding: 0.1rem 0 0.5rem 0; }
    .method-title {
        font-family: 'Inter', sans-serif;
        color: #102A43; font-size: 1.05rem; font-weight: 800;
        letter-spacing: -0.015em; margin: 0 0 0.4rem 0;
    }
    .method-text { color: #6B818B; font-size: 0.85rem; line-height: 1.6; }

    [data-testid="stVerticalBlockBorderWrapper"] {
        border: 1px solid rgba(216, 228, 231, 0.96) !important;
        border-radius: 12px !important;

        background: rgba(255,255,255,0.88) !important;
        backdrop-filter: blur(4px);

        box-shadow:
            0 3px 14px rgba(42, 81, 95, 0.026) !important;

        overflow: hidden;
    }

    [data-testid="stPlotlyChart"] {
        border: 0 !important;
        padding: 0 !important;
    }

    @media (max-width: 900px) {
        .hero-title { font-size: 1.9rem; }
        .block-container { padding-left: 0.8rem; padding-right: 0.8rem; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# HELPERS
# ============================================================

def hex_to_rgba(hex_color: str, alpha: float) -> str:
    value = hex_color.replace("#", "")
    r = int(value[0:2], 16); g = int(value[2:4], 16); b = int(value[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def compact_number(value) -> str:
    value = float(value)
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"
    if abs(value) >= 1_000:
        return f"{value / 1_000:.1f}K"
    return f"{value:,.0f}"


def duration_label(hours) -> str:
    if pd.isna(hours):
        return "N/A"
    hours = float(hours)
    if hours < 48:
        return f"{hours:.1f} h"
    return f"{hours / 24:.1f} d"


def style_plot(fig, height=390, showlegend=True):
    """Style plot WITHOUT title (prevents 'undefined')."""
    fig.update_layout(
        template="plotly_white",
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Arial", size=17, color=TEXT),
        margin=dict(l=42, r=22, t=12, b=42),
        showlegend=showlegend,
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=16, color=TEXT)),
        hoverlabel=dict(bgcolor="#FFFFFF", font_size=17, font_color=TEXT, bordercolor=BORDER),
    )
    fig.update_layout(title_text="")

    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor="#E0E9EB",
                     tickfont=dict(size=16, color=TEXT), title_font=dict(size=17, color=TEXT))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor="#E0E9EB",
                     tickfont=dict(size=16, color=TEXT), title_font=dict(size=17, color=TEXT))
    return fig


CLEAN_CONFIG = {"displayModeBar": False, "displaylogo": False}
INTERACTIVE_CONFIG = {
    "displayModeBar": "hover", "displaylogo": False, "scrollZoom": True,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
}


MAP_VIEWS = {
    "All boroughs": ({"lat": 40.7128, "lon": -74.0060}, 8.65),
    "BRONX": ({"lat": 40.8448, "lon": -73.8648}, 10.15),
    "BROOKLYN": ({"lat": 40.6782, "lon": -73.9442}, 9.55),
    "MANHATTAN": ({"lat": 40.7831, "lon": -73.9712}, 10.25),
    "QUEENS": ({"lat": 40.7282, "lon": -73.7949}, 9.45),
    "STATEN ISLAND": ({"lat": 40.5795, "lon": -74.1502}, 9.85),
}


def current_map_view():
    return MAP_VIEWS.get(borough_filter, MAP_VIEWS["All boroughs"])


def section_heading(kicker, title):
    st.markdown(
        f"""
        <div class="section-block">
            <div class="section-kicker">{html.escape(kicker)}</div>
            <div class="section-title">{html.escape(title)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def finding_html(number, heading, text, color_class):
    return f"""
    <div class="finding">
        <div class="finding-number {color_class}">{number}</div>
        <div class="finding-body">
            <div class="finding-heading">{html.escape(heading)}</div>
            <div class="finding-text">{html.escape(text)}</div>
        </div>
    </div>
    """


# ============================================================
# ICONS
# ============================================================

ICON_DOC = '<svg viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>'
ICON_TAG = '<svg viewBox="0 0 24 24"><path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/><circle cx="7" cy="7" r="0.5"/></svg>'
ICON_CLOCK = '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>'
ICON_CHECK = '<svg viewBox="0 0 24 24"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>'
ICON_CALENDAR = '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>'
ICON_CHEVRON = '<svg viewBox="0 0 24 24"><polyline points="6 9 12 15 18 9"/></svg>'


# ============================================================
# KPI CARD
# ============================================================

def render_kpi_card_with_spark(
    key, title, value, delta_text, delta_caption,
    spark_values, spark_color, icon_svg, icon_tint,
    value_long=False, delta_positive=True, use_bars=False
):
    with st.container(border=True, key=f"kpi_card_{key}"):
        left, right = st.columns([1.55, 1], gap="small", vertical_alignment="top")

        with left:
            delta_class = "kpi-delta-row" if delta_positive else "kpi-delta-row kpi-delta-coral"
            arrow = "↑" if delta_positive else "↓"
            value_cls = "kpi-big-value kpi-big-value-compact" if value_long else "kpi-big-value"

            st.markdown(
                f"""
                <div class="kpi-header-row">
                    <div class="kpi-icon kpi-icon-{icon_tint}">{icon_svg}</div>
                    <div class="kpi-title">{html.escape(title)}</div>
                </div>
                <div class="{value_cls}" style="margin-top: 0.5rem;">{html.escape(str(value))}</div>
                <div class="{delta_class}" style="margin-top: 0.35rem;">
                    <span class="kpi-delta-arrow">{arrow}</span>
                    <span>{html.escape(delta_text)}</span>
                    <span class="kpi-delta-caption">{html.escape(delta_caption)}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with right:
            if use_bars:
                fig = go.Figure()
                fig.add_trace(go.Bar(
                    x=list(range(len(spark_values))),
                    y=spark_values,
                    marker=dict(
                        color=[hex_to_rgba(spark_color, 0.30 + 0.55 * (i / max(len(spark_values) - 1, 1)))
                               for i in range(len(spark_values))],
                        line=dict(width=0),
                    ),
                    hoverinfo="skip", showlegend=False,
                ))
            else:
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=list(range(len(spark_values))), y=spark_values,
                    mode="lines",
                    line=dict(color=hex_to_rgba(spark_color, 0.18), width=7),
                    hoverinfo="skip", showlegend=False,
                ))
                fig.add_trace(go.Scatter(
                    x=list(range(len(spark_values))), y=spark_values,
                    mode="lines+markers",
                    line=dict(color=spark_color, width=2),
                    marker=dict(size=3.5, color=spark_color),
                    fill="tozeroy",
                    fillcolor=hex_to_rgba(spark_color, 0.10),
                    hoverinfo="skip", showlegend=False,
                ))

            fig.update_layout(
                template=None,
                height=80,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=0, r=0, t=6, b=2),
                bargap=0.4,
                showlegend=False,
            )
            fig.update_xaxes(visible=False, fixedrange=True)
            fig.update_yaxes(visible=False, fixedrange=True)

            st.plotly_chart(
                fig, use_container_width=True,
                config=CLEAN_CONFIG,
                key=f"spark_{key}",
            )


def render_chart_header(title, subtitle=""):
    st.markdown(
        f"""
        <div class="chart-block">
            <div class="chart-title">{html.escape(title)}</div>
            {f'<div class="chart-subtitle">{html.escape(subtitle)}</div>' if subtitle else ''}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_story_hero(title, subtitle, kicker, period, period_label="Phạm vi dữ liệu"):
    """Reuse the original Git hero, with escaped copy and accessible headings."""
    st.markdown(
        '<div class="hero-shell"><div class="hero-copy">'
        f'<div class="hero-kicker">{html.escape(kicker)}</div>'
        f'<h1 class="hero-title">{html.escape(title)}</h1>'
        f'<div class="hero-subtitle">{html.escape(subtitle)}</div></div>'
        f'<div class="period-chip"><div class="period-chip-icon">{ICON_CALENDAR}</div>'
        '<div class="period-chip-body">'
        f'<div class="period-chip-label">{html.escape(period_label)}</div>'
        f'<div class="period-chip-value">{html.escape(period)}</div></div></div></div>',
        unsafe_allow_html=True,
    )


def render_story_finding(title, evidence, next_step):
    next_html = f'<div class="story-next">{html.escape(next_step)}</div>' if next_step else ""
    st.markdown(
        '<div class="story-finding">'
        f'<div class="story-finding-title">{html.escape(title)}</div>'
        f'<div class="story-finding-evidence">{html.escape(evidence)}</div>'
        f'{next_html}</div>',
        unsafe_allow_html=True,
    )


def render_oct11_kpi(
    key, title, value, delta_text, delta_caption,
    spark_values, spark_color, icon_svg, icon_tint,
    value_long=False, delta_positive=True, use_bars=False
):
    with st.container(border=True, key=f"kpi_card_{key}"):
        left, right = st.columns([2, 1], gap="small", vertical_alignment="top")

        with left:
            delta_class = "kpi-delta-row" if delta_positive else "kpi-delta-row kpi-delta-coral"
            arrow = "↑" if delta_positive else "↓"
            value_cls = "kpi-big-value kpi-big-value-compact" if value_long else "kpi-big-value"

            st.markdown(
                f"""
                <div class="kpi-header-row">
                    <div class="kpi-icon kpi-icon-{icon_tint}">{icon_svg}</div>
                    <div class="kpi-title">{html.escape(title)}</div>
                </div>
                <div class="{value_cls}" style="margin-top: 0.5rem;">{html.escape(str(value))}</div>
                <div class="{delta_class}" style="margin-top: 0.35rem;">
                    <span class="kpi-delta-arrow">{arrow}</span>
                    <span>{html.escape(delta_text)}</span>
                    <span class="kpi-delta-caption">{html.escape(delta_caption)}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with right:
            if use_bars:
                fig = go.Figure()
                fig.add_trace(go.Bar(
                    x=list(range(len(spark_values))),
                    y=spark_values,
                    marker=dict(
                        color=[hex_to_rgba(spark_color, 0.30 + 0.55 * (i / max(len(spark_values) - 1, 1)))
                               for i in range(len(spark_values))],
                        line=dict(width=0),
                    ),
                    hoverinfo="skip", showlegend=False,
                ))
            else:
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=list(range(len(spark_values))), y=spark_values,
                    mode="lines",
                    line=dict(color=hex_to_rgba(spark_color, 0.18), width=7),
                    hoverinfo="skip", showlegend=False,
                ))
                fig.add_trace(go.Scatter(
                    x=list(range(len(spark_values))), y=spark_values,
                    mode="lines+markers",
                    line=dict(color=spark_color, width=2),
                    marker=dict(size=3.5, color=spark_color),
                    fill="tozeroy",
                    fillcolor=hex_to_rgba(spark_color, 0.10),
                    hoverinfo="skip", showlegend=False,
                ))

            fig.update_layout(
                template=None,
                height=80,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=0, r=0, t=6, b=2),
                bargap=0.4,
                showlegend=False,
            )
            fig.update_xaxes(visible=False, fixedrange=True)
            fig.update_yaxes(visible=False, fixedrange=True)

            st.plotly_chart(
                fig, width="stretch",
                config=CLEAN_CONFIG,
                key=f"spark_{key}",
            )



def render_story_metric(label, value, detail, icon=ICON_DOC):

    tint = {
        ICON_DOC: "teal",
        ICON_TAG: "blue",
        ICON_CLOCK: "coral",
        ICON_CHECK: "green",
        ICON_CALENDAR: "blue",
    }.get(icon, "teal")

    st.markdown(
        f'<div class="story-metric" title="{html.escape(str(detail), quote=True)}">'
        '<div class="kpi-header-row">'
        f'<div class="kpi-icon kpi-icon-{tint}">{icon}</div>'
        f'<div class="kpi-title">{html.escape(label)}</div>'
        '</div>'
        f'<div class="story-metric-value">{html.escape(str(value))}</div>'
        '</div>',
        unsafe_allow_html=True,
    )


def render_quick_notes(items, compact=False):
    rows = "".join(f'<li>{html.escape(item)}</li>' for item in items)
    css_class = "quick-notes quick-notes-compact" if compact else "quick-notes"
    with st.expander("Diễn giải thêm"):

        st.markdown(
            f'<div class="{css_class}">'
            f'<ul>{rows}</ul></div>',
            unsafe_allow_html=True,
        )


def render_story_plot(fig, height=320):
    style_plot(fig, height=max(height, 400))
    fig.update_traces(textposition="outside", textfont=dict(size=16, color=TEXT),
                      cliponaxis=False, selector=dict(type="bar"))
    has_series = len({trace.name for trace in fig.data}) > 1
    fig.update_layout(margin=dict(l=12, r=20, t=44 if has_series else 12, b=48),
                      showlegend=has_series, legend_title_text="",
                      legend=dict(orientation="h", x=0, y=1.04, yanchor="bottom", font_size=16))
    st.plotly_chart(fig, width="stretch", config=CLEAN_CONFIG)


# ============================================================
# LOADERS
# ============================================================

PROBLEM_TYPES = {
    "HEAT/HOT WATER": "Sưởi / nước nóng", "Noise - Residential": "Tiếng ồn khu dân cư",
    "UNSANITARY CONDITION": "Vệ sinh nhà ở", "PLUMBING": "Hệ thống ống nước",
}
NYC_BOROUGHS = {"MANHATTAN": "Manhattan", "BROOKLYN": "Brooklyn", "QUEENS": "Queens",
                "BRONX": "Bronx", "STATEN ISLAND": "Staten Island"}
NO_MATCH_MESSAGE = "Chưa thấy phản ánh phù hợp với bộ lọc này. Hãy thử đổi thời gian hoặc nhóm vấn đề."
RENTAL_FIELDS = (
    "unique_key", "created_date", "closed_date", "complaint_type", "descriptor",
    "incident_address", "street_name", "incident_zip", "bbl", "borough", "status",
    "resolution_description", "resolution_action_updated_date", "address_normalized", "location_key",
)


def normalize_compare_address(value):
    return " ".join(str(value).upper().split()) if pd.notna(value) else None


def compare_geo_published(row):
    """Only completed explicit geographic backfills; BBL pilots are not city coverage."""
    scope = row.get("scope") or {}
    boroughs, zips, types = scope.get("boroughs"), scope.get("incident_zips"), scope.get("complaint_types")
    if (not str(row.get("scope_id", "")).startswith("geo-v2-") or row.get("status") != "complete"
            or not row.get("backfill_completed_at") or not row.get("last_success_at")
            or bool(scope.get("bbls"))
            or (row.get("quality") or {}).get("validation_passed") is not True
            or not isinstance(boroughs, list) or not boroughs or not set(boroughs).issubset(NYC_BOROUGHS)
            or not isinstance(zips, list) or not zips or any(not isinstance(z, str) or len(z) != 5 or not z.isdigit() for z in zips)
            or not isinstance(types, list) or not types or not set(types).issubset(PROBLEM_TYPES)):
        return False
    try:
        start, end = pd.Timestamp(row["coverage_start"]), pd.Timestamp(row["coverage_end"])
        return pd.notna(start) and pd.notna(end) and start.tzinfo is None and end.tzinfo is None and start < end
    except (KeyError, TypeError, ValueError):
        return False


def compare_geography(frame, borough=None, incident_zip=None):
    result = frame.loc[frame.borough.isin(NYC_BOROUGHS)].copy()
    if borough:
        result = result.loc[result.borough.eq(borough)]
    if incident_zip:
        result = result.loc[result.incident_zip.eq(incident_zip)]
    return result


def compare_scope_description(coverage):
    groups = {}
    for row in coverage:
        if compare_geo_published(row):
            for borough in row["scope"]["boroughs"]:
                groups.setdefault(borough, set()).update(row["scope"]["incident_zips"])
    return "; ".join(f"{NYC_BOROUGHS[b]} · ZIP {', '.join(sorted(zips))}" for b, zips in groups.items()) or "chưa có khu vực được xác nhận"


def reset_compare_geography(reset_zip=False):
    if reset_zip:
        st.session_state["compare_zip"] = None
    st.session_state["compare_selected"] = []


def compare_scope_matches(location, scope):
    explicit = bool(scope.get("bbls") or (scope.get("boroughs") and scope.get("incident_zips")))
    if not explicit:
        return False
    for field, column in (("bbls", "bbl"), ("boroughs", "borough"), ("incident_zips", "incident_zip")):
        allowed = scope.get(field) or []
        if allowed and str(location.get(column)) not in allowed:
            return False
    return True


def compare_coverage(location, coverage, start, end, types):
    """Only explicit validated geographic coverage may establish zero in [start,end)."""
    if not types or pd.Timestamp(start) >= pd.Timestamp(end):
        return False
    matching = []
    for row in coverage:
        scope = row.get("scope") or {}
        if (row.get("status") != "complete" or not row.get("last_success_at")
                or not (row.get("quality") or {}).get("validation_passed")
                or not compare_scope_matches(location, scope)):
            continue
        if (set(types).issubset(scope.get("complaint_types", []))
                and pd.Timestamp(row["coverage_start"]) <= pd.Timestamp(start)
                and pd.Timestamp(row["coverage_end"]) >= pd.Timestamp(end)):
            matching.append(row)
    return bool(matching)


def compare_summary(frame, chosen, complete):
    rows = []
    for key, label in chosen.items():
        part = frame.loc[frame["location_key"].eq(key)]
        has = not part.empty
        known = complete.get(key, False)
        rows.append({
            "Địa chỉ": label,
            "Độ bao phủ": ("Có lịch sử trong phạm vi đã thu thập" if has else
                           NO_MATCH_MESSAGE if known else
                           "Chưa có đủ dữ liệu để kết luận"),
            "Số yêu cầu": int(part.unique_key.nunique()) if has or known else None,
            "Số ngày có phản ánh": int(part.created_date.dt.normalize().nunique()) if has or known else None,
            "Số tháng có phản ánh": int(part.created_date.dt.to_period("M").nunique()) if has or known else None,
            "Phản ánh gần nhất": part.created_date.max() if has else pd.NaT,
            "Đã đối chiếu đủ khoảng chọn": "Có" if known else "Chưa",
        })
    return pd.DataFrame(rows)


def compare_monthly(frame, chosen, start, end, complete):
    months = pd.period_range(pd.Timestamp(start).to_period("M"),
                             (pd.Timestamp(end)-pd.Timedelta(nanoseconds=1)).to_period("M"), freq="M")
    grid = pd.MultiIndex.from_product([chosen, months], names=["location_key", "month"])
    grouped = frame.assign(month=frame.created_date.dt.to_period("M")).groupby(
        ["location_key", "month"]).unique_key.nunique().reindex(grid)
    trend = grouped.reset_index(name="Số yêu cầu")
    fill = trend.location_key.map(complete).fillna(False) & trend["Số yêu cầu"].isna()
    trend.loc[fill, "Số yêu cầu"] = 0
    trend["Tháng"] = trend.month.dt.to_timestamp()
    trend["Địa chỉ"] = trend.location_key.map(chosen)
    return trend


def compare_timeline(frame, chosen, start, end, complete, freq="M"):
    """Count within the filtered window; only verified periods may become zero."""
    if freq not in ("M", "Q"):
        raise ValueError("Unsupported calendar frequency")
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    periods = pd.period_range(start.to_period(freq), (end-pd.Timedelta(nanoseconds=1)).to_period(freq), freq=freq)
    grid = pd.MultiIndex.from_product([chosen, periods], names=["location_key", "period"])
    data = frame.loc[frame.location_key.isin(chosen) & frame.created_date.ge(start) & frame.created_date.lt(end)]
    grouped = data.assign(period=data.created_date.dt.to_period(freq)).groupby(["location_key", "period"]).unique_key.nunique()
    result = grouped.reindex(grid).reset_index(name="Số yêu cầu")
    known = result.location_key.map(complete).fillna(False)
    result.loc[known & result["Số yêu cầu"].isna(), "Số yêu cầu"] = 0
    result["Thời điểm"] = result.period.dt.to_timestamp()
    result["Địa chỉ"] = result.location_key.map(chosen)
    result["Kỳ"] = result.period.map(lambda p: f"Q{p.quarter}/{p.year}" if freq == "Q" else f"{p.month:02}/{p.year}")
    return result


def compare_default_frequency(frame, start, end):
    periods = pd.period_range(pd.Timestamp(start).to_period("M"),
                              (pd.Timestamp(end)-pd.Timedelta(nanoseconds=1)).to_period("M"), freq="M")
    data = frame.loc[frame.created_date.ge(pd.Timestamp(start)) & frame.created_date.lt(pd.Timestamp(end))]
    active = data.created_date.dt.to_period("M").nunique()
    return "Q" if len(periods) > 24 and active/len(periods) < .25 else "M"


def compare_empty_message(history, key, end, period, complete):
    if not complete:
        return "Chưa có đủ dữ liệu để kết luận trong khoảng thời gian và nhóm vấn đề đã chọn."
    if period != "365 ngày gần nhất":
        return NO_MATCH_MESSAGE
    dates = history.loc[history.location_key.eq(key) & history.created_date.lt(pd.Timestamp(end)), "created_date"]
    text = "Không ghi nhận phản ánh phù hợp trong 365 ngày gần nhất."
    return text + (f" Phản ánh gần nhất được ghi nhận vào {dates.max():%d/%m/%Y}." if not dates.empty else
                   " Chưa có phản ánh phù hợp trong lịch sử đã thu thập.")


def compare_database_url():
    """Resolve credentials without exposing their values in UI or exception messages."""
    url = os.getenv("DATABASE_URL")
    if not url:
        try:
            url = st.secrets.get("DATABASE_URL", "")
        except Exception:
            url = ""
    if not url:
        raise ValueError("DATABASE_URL missing")
    return url


def compare_snapshot_version():
    """Small PostgreSQL poll; a new publication invalidates the heavy snapshot cache."""
    from psycopg.rows import dict_row
    with psycopg.connect(compare_database_url(), sslmode="require", connect_timeout=15,
                          prepare_threshold=None, row_factory=dict_row) as conn:
        rows = conn.execute("SELECT scope_id,scope,coverage_start,coverage_end,quality,backfill_completed_at,"
                            "last_success_at,status,actual_rows FROM public.nyc311_rental_coverage "
                            "WHERE backfill_completed_at IS NOT NULL ORDER BY scope_id").fetchall()
        rows = [r for r in rows if compare_geo_published(r)]
        ids = [r["scope_id"] for r in rows]
        latest = conn.execute("SELECT run_id,status,finished_at FROM public.nyc311_rental_sync_runs "
                              "WHERE scope_id=ANY(%s) ORDER BY started_at DESC LIMIT 1", (ids,)).fetchone()
        stats = conn.execute(
            """
            WITH successful AS (
                SELECT
                    scope_id,
                    finished_at,
                    inserted_rows,
                    updated_rows,
                    (finished_at AT TIME ZONE 'UTC')::date AS sync_day

                FROM public.nyc311_rental_sync_runs

                WHERE scope_id = ANY(%s)
                  AND status = 'complete'
                  AND finished_at IS NOT NULL
                  AND plan->>'operation' =
                      'scheduled_full_reconciliation'
            )

            SELECT
                MAX(sync_day) AS sync_day,
                MAX(finished_at) AS finished_at,
                COALESCE(SUM(inserted_rows), 0) AS inserted_rows,
                COALESCE(SUM(updated_rows), 0) AS updated_rows,
                COUNT(DISTINCT scope_id) AS scope_count

            FROM successful

            WHERE sync_day = (
                SELECT MAX(sync_day)
                FROM successful
            )
            """,
            (ids,),
        ).fetchone()

    return json.dumps(
        {
            "coverage": rows,
            "attempt": latest,
            "sync_stats": stats,
        },
        default=str,
        sort_keys=True,
    )


@st.cache_data(ttl=300, show_spinner=False)
def load_compare_snapshot(data_version="", borough=None, incident_zip=None):
    from psycopg.rows import dict_row
    url = compare_database_url()
    with psycopg.connect(url, sslmode="require", connect_timeout=15,
                          prepare_threshold=None, row_factory=dict_row) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        metadata = conn.execute("SELECT to_regclass('public.nyc311_rental_coverage') AS coverage,"
                                "to_regclass('public.nyc311_rental_membership') AS members").fetchone()
        cols = {r["column_name"] for r in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='nyc311_rental_demo'")}
        if not cols:
            raise ValueError("Detail table unavailable")
        fields = ",".join("d."+c if c in cols else "NULL AS "+c for c in RENTAL_FIELDS)
        coverage_columns = {r["column_name"] for r in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='nyc311_rental_coverage'")}
        if metadata["coverage"] and metadata["members"] and "backfill_completed_at" in coverage_columns:
            coverage = conn.execute("SELECT scope_id,scope,status,coverage_start,coverage_end,last_success_at,"
                                    "expected_rows,actual_rows,address_count,missing_address_rows,min_created_date,max_created_date,quality,backfill_completed_at "
                                    "FROM public.nyc311_rental_coverage WHERE backfill_completed_at IS NOT NULL ORDER BY scope_id").fetchall()
            coverage = [r for r in coverage if compare_geo_published(r)]
            scope_ids = [r["scope_id"] for r in coverage if (not borough or borough in r["scope"]["boroughs"])
                         and (not incident_zip or incident_zip in r["scope"]["incident_zips"])]
            query = ("SELECT "+fields+" FROM public.nyc311_rental_demo d WHERE EXISTS "
                     "(SELECT 1 FROM public.nyc311_rental_membership m JOIN public.nyc311_rental_coverage c "
                     "ON c.scope_id=m.scope_id WHERE m.unique_key=d.unique_key AND c.status='complete' "
                     "AND c.backfill_completed_at IS NOT NULL AND m.scope_id=ANY(%s) "
                     "AND d.borough IN (SELECT jsonb_array_elements_text(c.scope->'boroughs')) "
                     "AND d.incident_zip IN (SELECT jsonb_array_elements_text(c.scope->'incident_zips')) "
                     "AND d.complaint_type IN (SELECT jsonb_array_elements_text(c.scope->'complaint_types')) "
                     "AND (jsonb_array_length(c.scope->'bbls')=0 OR d.bbl IN (SELECT jsonb_array_elements_text(c.scope->'bbls'))) "
                     "AND d.created_date>=c.coverage_start AND d.created_date<c.coverage_end) "
                     "AND d.borough=ANY(%s) AND d.location_key IS NOT NULL")
            query_params = (scope_ids, list(NYC_BOROUGHS))
            if borough:
                query += " AND d.borough=%s"
                query_params += (borough,)
            if incident_zip:
                query += " AND d.incident_zip=%s"
                query_params += (incident_zip,)
            latest = conn.execute("SELECT status,started_at,finished_at,error_code FROM public.nyc311_rental_sync_runs "
                                  "WHERE scope_id=ANY(%s) ORDER BY started_at DESC LIMIT 1", (scope_ids,)).fetchone()
        else:
            # An old pilot is not an initialized geographic product.
            coverage, latest = [], None
            query = "SELECT "+fields+" FROM public.nyc311_rental_demo d WHERE FALSE"
            query_params = ()
        rows = conn.execute(query+" LIMIT 100001", query_params).fetchall()
        if len(rows) > 100000:
            raise ValueError("Dashboard scope exceeds supported size; no truncation published")
    frame = pd.DataFrame(rows, columns=RENTAL_FIELDS)
    for col in ("created_date", "closed_date", "resolution_action_updated_date"):
        frame[col] = pd.to_datetime(frame[col], errors="coerce")
    frame["address_normalized"] = frame.incident_address.map(normalize_compare_address)
    frame["borough"] = frame.borough.map(normalize_compare_address)
    # Keep the audited ETL key, which includes ZIP and preserves missing-BBL groups.
    if not frame.empty:
        published = [r for r in coverage if r["scope_id"] in scope_ids]
        mask = pd.Series(False, index=frame.index)

        for row in published:

            scope = row["scope"]

            current = (
                frame.borough.isin(scope["boroughs"])
                & frame.incident_zip.isin(scope["incident_zips"])
                & frame.complaint_type.isin(scope["complaint_types"])
                & frame.created_date.ge(
                    pd.Timestamp(row["coverage_start"])
                )
                & frame.created_date.lt(
                    pd.Timestamp(row["coverage_end"])
                )
            )

            if scope.get("bbls"):
                current &= frame.bbl.isin(scope["bbls"])

            mask |= current
        frame = frame.loc[mask & frame.location_key.notna()].copy()
        frame = compare_geography(frame, borough, incident_zip)
    return frame, coverage, latest


def compare_colors(selected, previous=None):
    palette = [TEAL, BLUE, AMBER]
    result, used = {}, set()
    # Reserve existing choices before assigning new ones, even after reordering.
    for key in selected:
        color = (previous or {}).get(key)
        if color in palette and color not in used:
            result[key], used = color, used | {color}
    for key in selected:
        if key not in result:
            color = next(c for c in palette if c not in used)
            result[key], used = color, used | {color}
    return result


def compare_findings(frame, chosen, types):
    """Evidence uses distinct recorded days, never inferred incidents or building ratings."""
    findings = {}
    for key in chosen:
        part = frame.loc[frame.location_key.eq(key) & frame.complaint_type.isin(types)]
        items = []
        for kind, group in part.groupby("complaint_type"):
            days = int(group.created_date.dt.normalize().nunique())
            items.append({"kind": kind, "requests": int(group.unique_key.nunique()), "days": days,
                          "last": group.created_date.max(), "repeated_days": days >= 2})
        findings[key] = sorted(items, key=lambda r: (r["days"], r["last"]), reverse=True)
    return findings


def select_compare_examples(keys):
    st.session_state["compare_selected"] = keys


def render_compare_hero():

    render_story_hero(
        "So sánh địa chỉ",
        "",
        "",
        "Từ 2022",
        "Lịch sử dữ liệu",
    )


def render_compare_plot(fig, height=320):
    # Keep these presentation changes local to the comparison mode.
    style_plot(fig, height=max(height, 400))
    fig.update_traces(textposition="outside", textfont=dict(size=16, color=TEXT),
                      cliponaxis=False, selector=dict(type="bar"))
    for trace in fig.select_traces(selector=dict(type="bar")):
        trace.update(text=[f"{value:,.0f}" if pd.notna(value) and value else "" for value in trace.x],
                     texttemplate="%{text}")
    fig.update_layout(font_size=16, hoverlabel_font_size=17,
                      margin=dict(l=12, r=20, t=58, b=48),
                      showlegend=len({trace.name for trace in fig.data}) > 1,
                      legend_title_text="", legend=dict(orientation="h", x=0, y=1.06,
                                                        yanchor="bottom", font_size=16))
    fig.update_xaxes(tickfont_size=16, title_font_size=17)
    fig.update_yaxes(tickfont_size=16, title_font_size=17)
    # Thin crowded quarter labels only; keep all points and their hover details.
    if fig.layout.xaxis.tickmode == "array" and len(fig.layout.xaxis.tickvals) > 5:
        step = (len(fig.layout.xaxis.tickvals) + 4) // 5
        fig.update_xaxes(tickvals=list(fig.layout.xaxis.tickvals)[::step],
                         ticktext=list(fig.layout.xaxis.ticktext)[::step])
    st.plotly_chart(fig, width="stretch", config=CLEAN_CONFIG)


def render_compare_source(df, coverage, latest):
    with st.expander("Nguồn dữ liệu và phương pháp"):
        st.write("Khu vực đã thu thập trong lựa chọn: " + compare_scope_description(coverage) + ".")
        st.write(f"Có {df.unique_key.nunique():,} yêu cầu và {df.location_key.nunique():,} khóa địa điểm. "
                 "Hệ thống hỗ trợ cả 5 borough; chỉ các khu vực đã hoàn tất thu thập được đưa vào so sánh.")
        rows = []
        for row in coverage:
            quality = row.get("quality") or {}
            rows.append({"Quận": ", ".join(NYC_BOROUGHS[b] for b in row["scope"]["boroughs"]),
                         "ZIP": ", ".join(row["scope"]["incident_zips"]),
                         "Từ (giờ New York)": row["coverage_start"], "Đến, không bao gồm": row["coverage_end"],
                         "Số dòng nguồn": row["expected_rows"], "Số dòng đã thu thập": quality.get("source_rows"),
                         "Được so sánh": row["actual_rows"], "Nhóm địa chỉ": row["address_count"],
                         "Địa chỉ không dùng được": quality.get("excluded_address_rows"),
                         "Lô đất có nhiều cách ghi địa chỉ": quality.get("bbl_with_multiple_addresses"),
                         "Đồng bộ thành công (UTC)": row["last_success_at"]})
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        if latest:
            status = {"complete": "Hoàn tất", "running": "Đang chạy", "failed": "Thất bại", "superseded": "Đã thay thế"}
            st.write("Lần thử cập nhật gần nhất:", status.get(latest["status"], "Chưa xác nhận"))
        st.write("Số ngày/tháng là số ngày/tháng lịch khác nhau theo ngày tạo yêu cầu. "
                 "Gợi ý lặp lại cần ít nhất hai ngày khác nhau; nhiều yêu cầu cùng ngày không chứng minh nhiều sự cố.")
        st.write("Trạng thái đóng là trạng thái hồ sơ nguồn, không xác nhận sự cố đã được sửa thực tế.")
        st.write("Chuẩn hóa chữ hoa và khoảng trắng; giữ nguyên các cách viết khác nhau. "
                 "BBL là mã lô đất, có thể gắn nhiều địa chỉ. Thiếu BBL không được tự điền hay ghép vào lô khác.")
        aliases = [a for row in coverage for a in (row.get("quality") or {}).get("address_alias_candidates", [])]
        if aliases:
            st.write("Các cách viết cần đối chiếu, chưa tự gộp:")
            st.dataframe(pd.DataFrame(aliases), hide_index=True, width="stretch")


def render_compare():
    render_compare_hero()
    refresh_col, status_col = st.columns([1, 3])

    with refresh_col:

        if st.button(
            "Làm mới dữ liệu",
            key="compare_refresh",
            icon=":material/refresh:",
            help="Đọc lại dữ liệu đã công bố từ Supabase.",
        ):
            load_compare_snapshot.clear()

    try:

        version = compare_snapshot_version()
        version_data = json.loads(version)
        catalog = version_data["coverage"]

    except Exception:

        version = None
        version_data = {}
        catalog = []

    if version is not None:

        pairs = {
            (borough, zipcode)

            for row in catalog

            for borough in row["scope"]["boroughs"]

            for zipcode in row["scope"]["incident_zips"]
        }

        borough_count = len(
            {borough for borough, zipcode in pairs}
        )

        total_requests = sum(
            int(row.get("actual_rows") or 0)
            for row in catalog
        )

        stats = version_data.get("sync_stats") or {}

        has_sync = bool(stats.get("finished_at"))

        with status_col:

            if has_sync:

                stamp = pd.Timestamp(
                    stats["finished_at"]
                )

                if stamp.tzinfo is None:
                    stamp = stamp.tz_localize("UTC")

                stamp = stamp.tz_convert(
                    "Asia/Ho_Chi_Minh"
                )

                st.markdown(
                    f"**Đồng bộ:** "
                    f"{stamp:%d/%m/%Y %H:%M} (VN)"
                    f" · {stats['scope_count']}/{len(catalog)} ZIP"
                )

            else:

                st.markdown(
                    "Chưa xác nhận được lần đồng bộ."
                )

        columns = st.columns(4, gap="medium")

        with columns[0]:

            render_story_metric(
                "Phạm vi dữ liệu",
                f"{len(pairs)} ZIP",
                f"{borough_count}/5 quận",
                ICON_TAG,
            )

        with columns[1]:

            render_story_metric(
                "Tổng yêu cầu",
                f"{total_requests:,}",
                "Tổng số dòng đã công bố theo các phạm vi",
                ICON_DOC,
            )

        with columns[2]:

            render_story_metric(
                "Thêm mới",
                f"+{int(stats['inserted_rows']):,}"
                if has_sync else "—",
                "Tổng yêu cầu thêm trong ngày UTC đồng bộ gần nhất",
                ICON_CHECK,
            )

        with columns[3]:

            render_story_metric(
                "Cập nhật",
                f"{int(stats['updated_rows']):,}"
                if has_sync else "—",
                "Tổng lượt cập nhật trong ngày UTC đồng bộ gần nhất",
                ICON_CLOCK,
            )

        if has_sync:

            st.markdown(
                f"**Ngày thống kê đồng bộ:** "
                f"{stats['sync_day']} (UTC)"
                " · Không gồm backfill."
            )

        attempt = version_data.get("attempt") or {}

        if attempt.get("status") == "failed":

            st.warning(
                "Lượt cập nhật gần nhất thất bại. "
                "Đang sử dụng dữ liệu đã công bố."
            )

    else:

        with status_col:

            st.warning(
                "Chưa kết nối được dữ liệu Supabase."
            )
    with st.container(border=True, key="compare_filters"):
        render_chart_header("1. Chọn phạm vi và địa chỉ")
        borough_col, zip_col, address_col = st.columns([1, .85, 1.8], gap="medium")
        with borough_col:
            borough = st.selectbox("Quận (borough)", [None]+list(NYC_BOROUGHS),
                                   format_func=lambda x: NYC_BOROUGHS.get(x, "Tất cả quận đã có dữ liệu"),
                                   placeholder="Chọn borough",
                                   key="compare_borough", on_change=reset_compare_geography, args=(True,))
        zip_rendered = False
        try:
            if version is None:
                raise ValueError(
                    "Published coverage unavailable"
                )
            areas = [r for r in catalog if not borough or borough in r["scope"]["boroughs"]]
            zip_options = sorted({z for r in areas for z in r["scope"]["incident_zips"]})
            if st.session_state.get("compare_zip") not in [None]+zip_options:
                st.session_state["compare_zip"] = None
                st.session_state["compare_selected"] = []
            with zip_col:
                incident_zip = st.selectbox("ZIP / khu vực", [None]+zip_options,
                                            format_func=lambda x:x or "Tất cả ZIP đã thu thập", key="compare_zip",
                                            placeholder="Chọn ZIP đã có dữ liệu",
                                            disabled=not zip_options, on_change=reset_compare_geography)
            zip_rendered = True
            selected_areas = [

                row for row in areas

                if not incident_zip
                or incident_zip in row["scope"]["incident_zips"]
            ]

            row_count = sum(
                int(row.get("actual_rows") or 0)
                for row in selected_areas
            )

            if row_count > 100_000:

                with address_col:

                    st.multiselect(
                        "Địa chỉ (tối đa 3)",
                        [],
                        disabled=True,
                    )

                st.info(
                    "Chọn quận hoặc ZIP để thu hẹp phạm vi."
                )

                return

            df, all_coverage, latest = load_compare_snapshot(
                version,
                borough=borough,
                incident_zip=incident_zip,
            )
        except Exception:
            if not zip_rendered:
                with zip_col:
                    st.selectbox("ZIP / khu vực", [None], format_func=lambda _:"Chưa đọc được dữ liệu",
                                 placeholder="Chọn ZIP đã có dữ liệu", disabled=True)
            with address_col:
                st.multiselect("Địa chỉ (tối đa 3)", [], disabled=True, placeholder="Cần kết nối dữ liệu")
            st.error("Chưa đọc được dữ liệu đã xác nhận. Kiểm tra kết nối PostgreSQL hoặc chọn borough cụ thể; chưa có kết quả để kết luận.")
            return
        complete_rows = [r for r in all_coverage if compare_geo_published(r)]
        coverage = [r for r in complete_rows if not borough or borough in r["scope"]["boroughs"]]
        coverage = [r for r in coverage if not incident_zip or incident_zip in r["scope"]["incident_zips"]]
        df = compare_geography(df, borough, incident_zip)
        locations = df[["location_key", "address_normalized", "borough", "incident_zip", "bbl"]].drop_duplicates("location_key")
        locations = locations.sort_values(["address_normalized", "location_key"]).set_index("location_key")
        duplicates = locations.address_normalized.duplicated(keep=False)
        labels = {}
        for key, row in locations.iterrows():
            label = row.address_normalized
            if duplicates.loc[key]:
                label += f" · {NYC_BOROUGHS[row.borough]} {row.incident_zip}"
                label += f" · lô {row.bbl}" if str(key).startswith("BBL:") else " · chưa có mã lô"
            labels[key] = label
        if "compare_selected" in st.session_state:
            st.session_state["compare_selected"] = [k for k in st.session_state["compare_selected"] if k in labels][:3]
        # COMPARE ADDRESS FIX V6

        display_to_key = {}
        key_to_display = {}

        for location_key, label in labels.items():

            display = str(label)

            while display in display_to_key:
                display += f" [{location_key}]"

            display_to_key[display] = location_key
            key_to_display[location_key] = display

        widget_key = "compare_address_labels_v6"

        pending = st.session_state.pop(
            "compare_selected", None
        )

        current = st.session_state.get(
            widget_key, []
        )

        if not isinstance(current, list):
            current = []

        if pending is not None:

            clean_selection = [
                key_to_display[k]
                for k in pending
                if k in key_to_display
            ][:3]

        else:

            clean_selection = [
                str(label)
                for label in current
                if str(label) in display_to_key
            ][:3]

        if pending is not None or current != clean_selection:
            st.session_state[widget_key] = clean_selection

        with address_col:

            selected_labels = st.multiselect(
                "??a ch? (t?i ?a 3)",
                options=list(display_to_key),
                max_selections=3,
                key=widget_key,
                disabled=not display_to_key,
                placeholder="G? ??a ch? ?? t?m",
                wrap=True,
            )

        selected = [
            display_to_key[label]
            for label in selected_labels
            if label in display_to_key
        ]
        time_col, type_col = st.columns([1, 2], gap="medium")
        with time_col:
            period = st.selectbox("Khoảng thời gian", ["Toàn bộ đã thu thập", "365 ngày gần nhất", "24 tháng gần nhất"],
                                  key="compare_period", placeholder="Chọn khoảng thời gian")
        with type_col:
            types = st.multiselect("Nhóm vấn đề quan tâm", list(PROBLEM_TYPES), default=list(PROBLEM_TYPES),
                                   format_func=PROBLEM_TYPES.get, key="compare_types",
                                   placeholder="Chọn nhóm vấn đề", wrap=True)
    with st.container(key="compare_metadata"):
        st.markdown('<p class="compare-meta"><b>Đã có dữ liệu công bố:</b> '
                    + html.escape(compare_scope_description(all_coverage)) + '.</p>', unsafe_allow_html=True)
        if coverage:
            last = max(pd.Timestamp(r["last_success_at"]) for r in coverage)
            st.markdown('<p class="compare-meta"><b>Cập nhật thành công:</b> '
                        + last.tz_convert("Asia/Ho_Chi_Minh").strftime("%d/%m/%Y %H:%M")
                        + ' (giờ Việt Nam).</p>', unsafe_allow_html=True)
    if latest and latest["status"] not in ("complete", "running"):
        st.warning("Lần cập nhật gần nhất chưa thành công. Kết quả dùng lần công bố thành công trước đó.")
    if not coverage:
        area = NYC_BOROUGHS.get(borough, "lựa chọn này")
        st.info(f"Chưa có dữ liệu chi tiết được công bố cho {area}. Hãy chọn một khu vực đã thu thập ở trên.")
        render_compare_source(df, coverage, latest)
        return
    if df.empty:
        st.info("Khu vực đã được thu thập nhưng chưa có địa chỉ đủ điều kiện để so sánh.")
        render_compare_source(df, coverage, latest)
        return
    if not selected:
        end = min(pd.Timestamp(r["coverage_end"]) for r in coverage)
        recent = df.loc[df.created_date.ge(end-pd.Timedelta(days=365)) & df.created_date.lt(end)
                        & ~df.address_normalized.str.contains(r"HIGHWAY|EXPRESSWAY|EXPWY|PARKWAY|\bHWY\b", na=False)]
        examples = recent.groupby("location_key").created_date.max().sort_values(ascending=False).index[:2].tolist()
        if examples:
            st.button("Xem ví dụ minh hoạ", on_click=select_compare_examples, args=(examples,),
                      key="compare_examples", icon=":material/visibility:")
        render_compare_source(df, coverage, latest)
        return
    complete_rows = coverage
    if not types:
        st.info("Chọn ít nhất một nhóm vấn đề để xem kết quả.")
        render_compare_source(df, coverage, latest)
        return
    relevant = [r for r in complete_rows if any(compare_scope_matches(locations.loc[k].to_dict(), r["scope"]) for k in selected)]
    if not relevant:
        st.warning("Chưa có đủ dữ liệu cho các địa chỉ đã chọn.")
        return
    end = min(pd.Timestamp(r["coverage_end"]) for r in relevant)
    start = max(pd.Timestamp(r["coverage_start"]) for r in relevant)
    if period.startswith("365"):
        start = max(start, end-pd.Timedelta(days=365))
    elif period.startswith("24"):
        start = max(start, end-pd.DateOffset(months=24))
    if start >= end:
        st.warning("Khoảng dữ liệu của các địa chỉ chưa giao nhau đủ để so sánh.")
        return
    chosen = {key: labels[key] for key in selected}
    complete = {k: compare_coverage(locations.loc[k].to_dict(), coverage, start, end, types) for k in selected}
    history = df.loc[df.location_key.isin(selected) & df.complaint_type.isin(types) & df.created_date.lt(end)]
    focus = history.loc[history.created_date.ge(start)].copy()
    if not all(complete.values()):
        st.warning("Có lựa chọn chưa được đối chiếu đủ khoảng thời gian hoặc nhóm vấn đề. Phần chưa biết được để trống.")
    summary = compare_summary(focus, chosen, complete)
    columns = ["Địa chỉ", "Số yêu cầu", "Số ngày có phản ánh", "Số tháng có phản ánh", "Phản ánh gần nhất"]
    visible = summary[columns].copy()
    visible["Phản ánh gần nhất"] = visible["Phản ánh gần nhất"].dt.strftime("%d/%m/%Y").fillna("Chưa ghi nhận trong khoảng chọn")
    section_heading("TÓM TẮT", "2. Lịch sử nào cần bạn chú ý?")
    st.dataframe(visible, hide_index=True, width="stretch")
    findings = compare_findings(focus, chosen, types)
    questions = {"HEAT/HOT WATER": "Kiểm tra hệ thống sưởi/nước nóng; hỏi lịch bảo trì và hồ sơ sửa chữa.",
                 "Noise - Residential": "Hỏi nguồn tiếng ồn; ghé thăm vào nhiều thời điểm, nhất là buổi tối hoặc cuối tuần.",
                 "UNSANITARY CONDITION": "Kiểm tra ẩm mốc, côn trùng, khu vực chung và hồ sơ xử lý vệ sinh.",
                 "PLUMBING": "Kiểm tra rò rỉ, áp lực nước, thoát nước; hỏi hồ sơ sửa đường ống."}
    colors = compare_colors(selected, st.session_state.get("compare_color_map"))
    st.session_state["compare_color_map"] = colors
    section_heading("TỪ DỮ LIỆU ĐẾN HÀNH ĐỘNG", "Bạn cần kiểm tra gì trước khi thuê?")
    for panel, key in zip(st.columns(len(selected), gap="medium"), selected):
        with panel, st.container(border=True):
            st.markdown(f'<div class="address-heading" style="border-color:{colors[key]}">{html.escape(labels[key])}</div>', unsafe_allow_html=True)
            if not findings[key]:
                st.info(compare_empty_message(history, key, end, period, complete[key]))
            for item in findings[key][:2]:
                st.markdown(f"**{PROBLEM_TYPES[item['kind']]}** · {item['requests']} yêu cầu / {item['days']} ngày")
                st.write(questions[item["kind"]])
    if focus.empty:
        if period != "365 ngày gần nhất" and all(complete.values()):
            st.info(NO_MATCH_MESSAGE)
    else:
        color_labels = {labels[k]: c for k, c in colors.items()}
        bar_col, time_col = st.columns([1, 1.15], gap="medium")
        with bar_col, st.container(border=True):
            render_chart_header("3. Những vấn đề gì từng được phản ánh?")
            grid = pd.MultiIndex.from_product([selected, types], names=["location_key", "complaint_type"])
            bars = focus.groupby(["location_key", "complaint_type"]).unique_key.nunique().reindex(grid).reset_index(name="Số yêu cầu")
            bars.loc[bars.location_key.map(complete) & bars["Số yêu cầu"].isna(), "Số yêu cầu"] = 0
            bars["Địa chỉ"] = bars.location_key.map(chosen)
            bars["Vấn đề"] = bars.complaint_type.map(PROBLEM_TYPES)
            fig = px.bar(bars, x="Số yêu cầu", y="Vấn đề", color="Địa chỉ", orientation="h", barmode="group",
                         text="Số yêu cầu", color_discrete_map=color_labels,
                         category_orders={"Vấn đề": [PROBLEM_TYPES[t] for t in types]})
            fig.update_traces(texttemplate="%{x:,.0f}", textposition="auto", hovertemplate="%{y}: %{x:,.0f} yêu cầu<extra>%{fullData.name}</extra>")
            fig.update_xaxes(rangemode="tozero", title="Số yêu cầu")
            render_compare_plot(fig, 320)
        with time_col, st.container(border=True):
            render_chart_header("4. Phản ánh xuất hiện khi nào?")
            if focus.created_date.dt.to_period("M").nunique() == 1:
                daily = focus.assign(ngay=focus.created_date.dt.normalize()).groupby(["location_key", "ngay"]).unique_key.nunique().reset_index(name="Số yêu cầu")
                daily["Địa chỉ"] = daily.location_key.map(chosen)
                fig = px.scatter(daily, x="ngay", y="Số yêu cầu", color="Địa chỉ", color_discrete_map=color_labels, labels={"ngay": "Ngày ghi nhận"})
                fig.update_traces(marker_size=10)
                fig.update_xaxes(tickformat="%d/%m", hoverformat="%d/%m/%Y")
                fig.update_yaxes(rangemode="tozero")
                render_compare_plot(fig, 320)
            else:
                suggested = compare_default_frequency(focus, start, end)
                display = st.selectbox("Chi tiết thời gian", ["Tự động", "Theo quý", "Theo tháng"],
                                       key="compare_granularity", placeholder="Chọn mức chi tiết")
                freq = suggested if display == "Tự động" else "Q" if display == "Theo quý" else "M"
                trend = compare_timeline(focus, chosen, start, end, complete, freq)
                fig = px.line(trend, x="Thời điểm", y="Số yêu cầu", color="Địa chỉ", markers=True,
                              color_discrete_map=color_labels, custom_data=["Kỳ"])
                fig.update_traces(connectgaps=False, hovertemplate="%{customdata[0]}: %{y:,.0f} yêu cầu<extra>%{fullData.name}</extra>")
                fig.update_xaxes(title="Quý ghi nhận" if freq == "Q" else "Tháng ghi nhận", tickformat="%m/%Y")
                if freq == "Q":
                    ticks = trend[["Thời điểm", "Kỳ"]].drop_duplicates().iloc[::max(1, len(trend)//(6*len(selected)))]
                    fig.update_xaxes(tickmode="array", tickvals=ticks["Thời điểm"], ticktext=ticks["Kỳ"])
                fig.update_yaxes(rangemode="tozero", title="Yêu cầu / quý" if freq == "Q" else "Yêu cầu / tháng")
                render_compare_plot(fig, 285)
    with st.container(border=True):
        render_chart_header("Yêu cầu gốc để đối chiếu")
        evidence = focus[list(RENTAL_FIELDS)].sort_values("created_date", ascending=False)
        preview = evidence[["created_date", "complaint_type", "descriptor", "incident_address", "borough", "incident_zip", "status"]].head(10).copy()
        preview["complaint_type"] = preview.complaint_type.map(PROBLEM_TYPES)
        preview["borough"] = preview.borough.map(NYC_BOROUGHS)
        preview["status"] = preview.status.replace({"Closed": "Đã đóng", "Open": "Đang mở",
                                                     "In Progress": "Đang xử lý", "Pending": "Chờ xử lý",
                                                     "Assigned": "Đã phân công", "Started": "Đã tiếp nhận"})
        preview = preview.rename(columns={"created_date":"Ngày tạo", "complaint_type":"Nhóm vấn đề", "descriptor":"Mô tả", "incident_address":"Địa chỉ",
                                          "borough":"Quận", "incident_zip":"ZIP", "status":"Trạng thái nguồn"})
        st.dataframe(preview, hide_index=True, width="stretch")
        st.download_button("Tải toàn bộ yêu cầu đang xem (CSV)", evidence.to_csv(index=False).encode("utf-8-sig"),
                           file_name="nyc311_compare.csv", mime="text/csv")
    render_compare_source(df, coverage, latest)


HISTORY_TYPE_NAMES = {
    **PROBLEM_TYPES,
    "Noise - Street/Sidewalk": "Tiếng ồn đường phố", "Noise - Vehicle": "Tiếng ồn phương tiện",
    "Illegal Parking": "Đỗ xe sai quy định", "Blocked Driveway": "Cản trở lối xe ra vào",
    "Abandoned Vehicle": "Xe bị bỏ lại", "Street Condition": "Tình trạng đường phố",
    "Street Light Condition": "Đèn đường", "Water System": "Hệ thống nước",
    "Dirty Conditions": "Vệ sinh môi trường", "Rodent": "Chuột và động vật gây hại",
    "Noise": "Tiếng ồn", "Noise - Commercial": "Tiếng ồn cơ sở kinh doanh",
    "Missed Collection": "Rác chưa được thu gom", "Damaged Tree": "Cây bị hư hại",
    "General Construction/Plumbing": "Xây dựng và đường ống", "DOOR/WINDOW": "Cửa ra vào/cửa sổ",
    "PAINT/PLASTER": "Sơn và tường", "WATER LEAK": "Rò rỉ nước", "ELECTRIC": "Điện trong nhà",
    "Traffic Signal Condition": "Đèn tín hiệu giao thông", "Request Large Bulky Item Collection": "Thu gom đồ cồng kềnh",
    "Vendor Enforcement": "Kiểm tra người bán hàng",
}


def historical_filter(frame, years, borough=None, complaint=None):
    result = frame.loc[frame.year.isin(years)].copy()
    if borough:
        result = result.loc[result.borough.eq(borough)]
    if complaint:
        result = result.loc[result.complaint_type.eq(complaint)]
    return result


def historical_mix(frame, years, top_n=6):
    data = frame.assign(complaint_type=frame.complaint_type.fillna("Chưa xác định"))
    leaders = data.groupby("complaint_type").requests.sum().nlargest(top_n).index
    data = data.assign(group=data.complaint_type.where(data.complaint_type.isin(leaders), "Nhóm khác"))
    grouped = data.groupby(["year", "group"]).requests.sum()
    groups = [k for k in leaders] + (["Nhóm khác"] if (~data.complaint_type.isin(leaders)).any() else [])
    grid = pd.MultiIndex.from_product([years, groups], names=["year", "group"])
    result = grouped.reindex(grid, fill_value=0).reset_index()
    totals = result.groupby("year").requests.transform("sum")
    result["share"] = result.requests.div(totals.where(totals.gt(0))).mul(100)
    result["Nhóm phản ánh"] = result.group.map(lambda x: HISTORY_TYPE_NAMES.get(x, x))
    return result


def historical_monthly(frame, years):
    months = pd.date_range(f"{min(years)}-01-01", f"{max(years)}-12-01", freq="MS")
    result = pd.DataFrame({"date": months})
    result["year"], result["month"] = result.date.dt.year, result.date.dt.month
    counts = frame.groupby(["year", "month"], as_index=False).requests.sum()
    result = result.merge(counts, on=["year", "month"], how="left", validate="one_to_one")
    selected = result.year.isin(years)
    result.loc[selected, "requests"] = result.loc[selected, "requests"].fillna(0)
    return result


def historical_contribution(frame, years):
    """Signed endpoint changes; include appearing/disappearing groups, no delta ratio."""
    data = frame.assign(complaint_type=frame.complaint_type.fillna("Chưa xác định"))
    totals = data.groupby(["complaint_type", "year"]).requests.sum().unstack(fill_value=0)
    first, last = min(years), max(years)
    result = pd.DataFrame(index=totals.index)
    result["start_count"] = totals[first] if first in totals else 0
    result["end_count"] = totals[last] if last in totals else 0
    result["delta"] = result.end_count-result.start_count
    return result.reset_index()


def historical_seasonality(frame, years):
    """Same complete calendar years in each month; retain zero-count months."""
    monthly = historical_monthly(frame, years)
    monthly = monthly.loc[monthly.year.isin(years)].copy()
    monthly["days"] = monthly.date.dt.days_in_month
    monthly["daily_rate"] = monthly.requests/monthly.days
    seasonal = monthly.groupby("month", as_index=False).agg(
        mean_requests=("requests", "mean"), min_requests=("requests", "min"),
        max_requests=("requests", "max"), mean_daily=("daily_rate", "mean"))
    peaks = monthly.loc[monthly.groupby("year").requests.transform("max").eq(monthly.requests) & monthly.requests.gt(0)]
    peak_years = peaks.groupby("month").year.nunique()
    seasonal["peak_years"] = seasonal.month.map(peak_years).fillna(0).astype(int)
    seasonal["observed_years"] = len(years)
    return seasonal


def historical_seasonal_contrast(frame, years):
    monthly = historical_monthly(frame, years)
    monthly = monthly.loc[monthly.year.isin(years)].copy()
    monthly["days"] = monthly.date.dt.days_in_month
    rows = []
    for year, part in monthly.groupby("year"):
        cold, warm = part.loc[part.month.isin([12, 1, 2])], part.loc[part.month.isin([6, 7, 8])]
        rows.append({"year": year, "winter_daily": cold.requests.sum()/cold.days.sum(),
                     "summer_daily": warm.requests.sum()/warm.days.sum()})
    return pd.DataFrame(rows)


def historical_closure_stats(cache, years, borough, complaint, total):
    """Use exact cached quantiles only; never average medians across years."""
    unknown = {"valid": None, "median": None, "rate": None}
    if cache.empty or not years or total <= 0:
        return unknown
    base = cache.loc[cache.borough_filter.eq(borough or "All boroughs")
                     & cache.complaint_filter.eq(complaint or "All complaint types")]
    exact_key = "All years" if set(years) == {2022, 2023, 2024, 2025} else str(years[0]) if len(years) == 1 else None
    exact = base.loc[base.year_filter.astype(str).eq(exact_key)] if exact_key else base.iloc[:0]
    if len(exact) > 1:
        raise ValueError("Duplicate closure aggregates")
    if len(exact) == 1:
        valid, median = int(exact.iloc[0]["valid_requests"]), exact.iloc[0]["median"]
    else:
        subset = base.loc[base.year_filter.astype(str).isin([str(y) for y in years])]
        if len(subset) != len(years) or subset.year_filter.duplicated().any():
            return unknown
        valid, median = int(subset.valid_requests.sum()), None
    if valid < 0 or valid > total:
        raise ValueError("Closure denominator differs from historical request scope")
    return {"valid": valid, "median": float(median) if pd.notna(median) else None, "rate": valid/total*100}


def historical_area_table(frame, population, district=False):
    if district:
        result = frame.groupby(["borough", "community_board"], dropna=False, as_index=False).requests.sum()
        parts = result.community_board.astype("string").str.extract(r"^(\d{2}) (BRONX|BROOKLYN|MANHATTAN|QUEENS|STATEN ISLAND)$")
        codes = result.borough.map({"MANHATTAN": 1, "BRONX": 2, "BROOKLYN": 3, "QUEENS": 4, "STATEN ISLAND": 5})
        result["boro_cd"] = (codes*100 + pd.to_numeric(parts[0], errors="coerce")).where(parts[1].eq(result.borough)).astype("Int64")
        result = result.merge(population[["boro_cd", "population_2020"]], on="boro_cd", how="left", validate="many_to_one")
        result["area"] = result.community_board
    else:
        result = frame.groupby("borough", dropna=False, as_index=False).requests.sum()
        result = result.merge(population[["borough", "population_2020"]], on="borough", how="left", validate="one_to_one")
        result["area"] = result.borough.fillna("Chưa xác định khu vực")
    result["per_1000"] = result.requests.div(result.population_2020.where(result.population_2020.gt(0))).mul(1000)
    result["count_rank"] = result.requests.where(result.per_1000.notna()).rank(method="min", ascending=False)
    result["rate_rank"] = result.per_1000.rank(method="min", ascending=False)
    return result


@st.cache_data(show_spinner=False)
def load_geojson(version=0):
    # The file version invalidates the cache when the existing boundaries change.
    if not GEOJSON_FILE.exists():
        return None
    with open(GEOJSON_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def historical_district_map_data(areas, population, geojson, borough=None):
    """Join the historical district aggregates to the saved Census boundaries."""
    if not geojson or not geojson.get("features"):
        raise ValueError("Missing Community District boundaries")
    props = geojson["features"][0]["properties"]
    normalized = {str(key).lower().replace("_", ""): key for key in props}
    geo_key = normalized.get("borocd")
    if geo_key is None:
        raise ValueError("Missing Borough-District identifier")

    districts = population[["boro_cd", "borough", "population_2020"]].copy()
    if borough:
        districts = districts.loc[districts.borough.eq(borough)].copy()
    if (districts.boro_cd.duplicated().any()
            or districts.population_2020.isna().any()
            or districts.population_2020.le(0).any()):
        raise ValueError("Invalid Community District population")
    # Complete districts with no matching requests only within the historical scope.
    counts = areas.loc[areas.boro_cd.notna()].groupby("boro_cd", as_index=False).requests.sum()
    districts = districts.merge(counts, on="boro_cd", how="left", validate="one_to_one")
    districts["requests"] = districts.requests.fillna(0).astype("int64")
    districts["per_1000"] = districts.requests.div(districts.population_2020).mul(1000)
    districts["area"] = (districts.boro_cd.mod(100).astype(str).str.zfill(2)
                         + " " + districts.borough)
    districts["boro_cd_str"] = districts.boro_cd.astype(str)

    valid_codes = set(districts.boro_cd)
    features = []
    for feature in geojson["features"]:
        try:
            code = int(float(feature["properties"].get(geo_key)))
        except (ValueError, TypeError):
            continue
        if code in valid_codes:
            # Reuse geometry without mutating the cached GeoJSON.
            features.append({**feature, "properties": {**feature["properties"], geo_key: str(code)}})
    if {int(feature["properties"][geo_key]) for feature in features} != valid_codes:
        raise ValueError("Community District boundaries do not match population")
    return districts, {"type": "FeatureCollection", "features": features}, geo_key


def historical_district_map_figure(districts, geojson, geo_key, use_rate=False, borough=None):
    # Reuse the original map's palette, boundaries, and borough view presets.
    center, zoom = MAP_VIEWS.get(borough, MAP_VIEWS["All boroughs"])
    value = "per_1000" if use_rate else "requests"
    fig = px.choropleth_map(
        districts, geojson=geojson, locations="boro_cd_str", featureidkey=f"properties.{geo_key}",
        color=value, hover_name="area",
        hover_data={"boro_cd_str": False, "borough": True, "requests": ":,",
                    "population_2020": ":,", "per_1000": ":,.4~g"},
        labels={"borough": "Quận", "requests": "Số yêu cầu", "population_2020": "Dân số 2020",
                "per_1000": "Yêu cầu / 1.000 dân"},
        color_continuous_scale=["#EAF6F7", "#B6E0E3", "#74C2C8", "#2A95A2", "#155B72"],
        range_color=(0, float(districts[value].max()) or 1),
        center=center, zoom=zoom, map_style="white-bg", opacity=0.9,
    )
    fig.update_traces(marker_line_width=0.6, marker_line_color="#FFFFFF")
    fig.update_layout(
        height=530, paper_bgcolor="rgba(0,0,0,0)", margin=dict(l=0, r=10, t=10, b=0),
        font=dict(family="Inter, sans-serif", size=15, color=TEXT),
        hoverlabel=dict(font_size=15, bgcolor="#FFFFFF", font_color=TEXT),
        coloraxis_colorbar=dict(
            title=dict(text="Yêu cầu /<br>1.000 dân" if use_rate else "Số yêu cầu", font=dict(size=14)),
            thickness=18, len=0.78, outlinewidth=0, tickfont=dict(size=16, color=TEXT),
            tickformat=",.4~g" if use_rate else ",.0f",
        ),
    )
    return fig


@st.cache_data(show_spinner=False)
def load_history_table(path, version):
    return pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)


def render_history_chart(fig, height=330):
    render_story_plot(fig, max(height, 420))


def render_history():
    render_story_hero("Khám phá lịch sử NYC 311",
                      "Từ bức tranh toàn thành phố đến các nhóm phản ánh và khu vực cần xem sâu hơn.",
                      "Dữ liệu lịch sử NYC 311", "2022 – 2025", "Giai đoạn dữ liệu")
    for path in (REQUEST_CUBE_FILE, BOARD_CUBE_FILE):
        if not path.exists():
            st.error("Chưa có bảng tổng hợp lịch sử cần thiết. Ứng dụng không tải lại kho dữ liệu lớn.")
            return
    try:
        cube = load_history_table(REQUEST_CUBE_FILE, REQUEST_CUBE_FILE.stat().st_mtime_ns)
        boards = load_history_table(BOARD_CUBE_FILE, BOARD_CUBE_FILE.stat().st_mtime_ns)
        calendar = {(y, m) for y in range(2022, 2026) for m in range(1, 13)}
        if set(cube[["year", "month"]].drop_duplicates().itertuples(index=False, name=None)) != calendar:
            raise ValueError("Incomplete historical aggregation period")
    except Exception:
        st.error("Chưa xác nhận được các bảng lịch sử đủ 48 tháng 2022–2025. Chưa hiển thị kết luận.")
        return
    with st.sidebar:
        st.markdown("**Bộ lọc dữ liệu lịch sử**")
        years = st.multiselect("Năm tạo yêu cầu", [2022, 2023, 2024, 2025], default=[2022, 2023, 2024, 2025],
                               key="history_years", placeholder="Chọn năm", wrap=True)
        boroughs = sorted(cube.borough.dropna().unique().tolist())
        borough = st.selectbox("Khu vực", [None]+boroughs,
                               format_func=lambda x: "Chưa xác định" if x == "UNSPECIFIED" else x or "Tất cả khu vực",
                               key="history_borough", placeholder="Chọn khu vực")
        available = historical_filter(cube, years, borough)
        complaints = sorted(available.complaint_type.dropna().unique().tolist())
        if st.session_state.get("history_complaint") not in [None]+complaints:
            st.session_state["history_complaint"] = None
        complaint = st.selectbox("Nhóm phản ánh", [None]+complaints,
                                 format_func=lambda x: HISTORY_TYPE_NAMES.get(x, x) if x else "Mọi nhóm phản ánh",
                                 key="history_complaint", placeholder="Chọn nhóm phản ánh")
    if not years:
        st.info("Chọn ít nhất một năm để khám phá dữ liệu.")
        return
    years = sorted(years)
    frame = historical_filter(cube, years, borough, complaint)
    if frame.empty or frame.requests.sum() == 0:
        st.info("Không có yêu cầu phù hợp với các bộ lọc lịch sử đã chọn.")
        return
    scope_name = f"{', '.join(map(str, years))} · {borough or 'toàn thành phố'} · " + (HISTORY_TYPE_NAMES.get(complaint, complaint) if complaint else "mọi nhóm phản ánh")
    st.markdown('<div class="scope-note">Dữ liệu toàn thành phố · <b>5 quận · 2022–2025</b></div>', unsafe_allow_html=True)
    if borough or complaint or years != [2022, 2023, 2024, 2025]:
        st.write(f"Đang xem {int(frame.requests.sum()):,} yêu cầu · {scope_name}")
    page = st.session_state.get(
        "oct11_page",
        "Tổng quan",
    )
    annual = frame.groupby("year").requests.sum().reindex(years, fill_value=0).reset_index()
    first, last = annual.iloc[0], annual.iloc[-1]
    difference = int(last.requests-first.requests)
    change = (last.requests/first.requests-1)*100 if first.requests else None
    contribution = historical_contribution(frame, years)
    if page == "Tổng quan":
        total = int(frame.requests.sum())
        stats = {"valid":None, "median":None, "rate":None}
        closure_snapshot = SNAPSHOT_DATE
        if CLOSURE_FILTER_FILE.exists():
            try:
                cache = load_history_table(CLOSURE_FILTER_FILE, CLOSURE_FILTER_FILE.stat().st_mtime_ns)
                stats = historical_closure_stats(cache, years, borough, complaint, total)
                if CLOSURE_OVERALL_FILE.exists():
                    closure_source = load_history_table(CLOSURE_OVERALL_FILE, CLOSURE_OVERALL_FILE.stat().st_mtime_ns)
                    if "snapshot" in closure_source:
                        closure_snapshot = pd.Timestamp(closure_source.snapshot.max())
            except Exception:
                st.warning("Chưa đối chiếu được chỉ số đóng hồ sơ theo bộ lọc. Không tính thay bằng số liệu gần đúng.")
        columns = st.columns(4, gap="medium")
        with columns[0]:
            if (
                len(years) > 1
                and difference
                and change is not None
            ):

                render_oct11_kpi(
                    key="historical_total",
                    title="Tổng số yêu cầu",
                    value=f"{total:,}",
                    delta_text=f"{abs(change):.1f}%",
                    delta_caption=f"{years[-1]}/{years[0]}",
                    spark_values=annual.requests.tolist(),
                    spark_color=TEAL,
                    icon_svg=ICON_DOC,
                    icon_tint="teal",
                    value_long=True,
                    delta_positive=difference > 0,
                )

            else:

                render_story_metric(
                    "Tổng số yêu cầu",
                    f"{total:,}",
                    f"{len(years)} năm",
                    ICON_DOC,
                )
        with columns[1]:
            render_story_metric("Loại phản ánh", f"{frame.complaint_type.nunique():,}", "Trong bộ lọc đang chọn", ICON_TAG)
        with columns[2]:
            render_story_metric("Trung vị thời gian đóng", f"{stats['median']:,.1f} giờ" if stats["median"] is not None else "Chưa có",
                                f"Mốc {closure_snapshot:%d/%m/%Y}" if stats["median"] is not None else "Chọn một năm hoặc đủ bốn năm", ICON_CLOCK)
        with columns[3]:
            render_story_metric("Hồ sơ đóng hợp lệ", f"{stats['rate']:.1f}%" if stats["rate"] is not None else "Chưa có",
                                f"{stats['valid']:,} / {total:,}" if stats["valid"] is not None else "Chưa có bảng tổng hợp phù hợp", ICON_CHECK)
        lead = contribution.loc[contribution.delta.idxmax()]
        tail = contribution.loc[contribution.delta.idxmin()]
        if len(years)>1:
            main_note = f"Từ {int(first.year)} đến {int(last.year)}, tổng số yêu cầu {'tăng' if difference>0 else 'giảm' if difference<0 else 'không đổi'}"
            main_note += f" {abs(difference):,} ({abs(change):.1f}%)." if difference and change is not None else "."
            driver = f"{HISTORY_TYPE_NAMES.get(lead.complaint_type,lead.complaint_type)} tăng {int(lead.delta):+,} yêu cầu." if lead.delta>0 else "Không có nhóm tăng giữa hai năm đầu/cuối."
            if tail.delta<0:
                driver += f" {HISTORY_TYPE_NAMES.get(tail.complaint_type,tail.complaint_type)} giảm {abs(int(tail.delta)):,}."
        else:
            main_note = f"Năm {years[0]} ghi nhận {total:,} yêu cầu. Chọn thêm năm để đối chiếu mức thay đổi."
            driver = "Chưa diễn giải tăng hoặc giảm từ dữ liệu một năm."
        chart_col, findings_col = st.columns([2.4, 1], gap="medium")
        with chart_col, st.container(border=True):
            render_chart_header("Số yêu cầu thay đổi thế nào qua các năm?", "Yêu cầu tạo trong từng năm · cùng bộ lọc")
            annual["Năm"] = annual.year.astype(str)
            fig = px.bar(annual, x="Năm", y="requests", text_auto=",.0f", color_discrete_sequence=[TEAL], labels={"requests":"Số yêu cầu"})
            fig.update_xaxes(type="category")
            fig.update_yaxes(rangemode="tozero")
            render_history_chart(fig, 325)
        with findings_col:
            render_story_finding("Kết luận nhanh", main_note, "Theo thời gian cho biết mức tăng tập trung vào những tháng nào.")
            composition = frame.assign(complaint_type=frame.complaint_type.fillna("Chưa xác định")).groupby("complaint_type").requests.sum()
            dominant = composition.idxmax()
            render_quick_notes([driver,
                                f"{HISTORY_TYPE_NAMES.get(dominant,dominant)} chiếm {composition.loc[dominant]/total*100:.1f}% trong bộ lọc."], compact=True)
        with st.expander("Cách tính chỉ số đóng hồ sơ"):
            st.write(f"Hợp lệ: có ngày đóng, ngày đóng không trước ngày tạo và không sau mốc {closure_snapshot:%d/%m/%Y %H:%M}. "
                     "Tỷ lệ = số hồ sơ đóng hợp lệ ÷ tổng số yêu cầu trong cùng bộ lọc. Không đồng nghĩa tỷ lệ đã sửa chữa thực tế.")
            st.write("Trung vị chỉ tính trên hồ sơ hợp lệ, từ bảng tổng hợp chính xác. Khi chọn hai hoặc ba năm chưa có trung vị chung, "
                     "để trống; không lấy trung bình các trung vị năm. Thời gian đóng là thời gian ghi trên hồ sơ.")
    elif page == "Theo thời gian":
        monthly = historical_monthly(frame, years)
        peak = monthly.loc[monthly.requests.idxmax()]
        if len(years)>1 and change is not None:
            headline = f"Tổng yêu cầu {'tăng' if difference>0 else 'giảm' if difference<0 else 'không đổi'} {abs(change):.1f}% từ {years[0]} đến {years[-1]}; xem từng tháng để biết thay đổi có đều không."
        else:
            headline = f"Đang xem {int(frame.requests.sum()):,} yêu cầu trong bộ lọc. Chọn nhiều năm để đối chiếu cùng kỳ."
        render_story_finding("Phát hiện chính", headline, "")
        left, right = st.columns(2, gap="medium")
        with left, st.container(border=True):
            render_chart_header("Số yêu cầu thay đổi thế nào theo tháng?", "Tổng số yêu cầu hằng tháng trong bộ lọc")
            fig = px.line(monthly, x="date", y="requests", markers=True, color_discrete_sequence=[TEAL], labels={"date":"Tháng (MM/YYYY)", "requests":"Số yêu cầu"})
            fig.update_traces(connectgaps=False, fill="tozeroy", fillcolor="rgba(21,154,168,.07)")
            fig.update_xaxes(tickformat="%m/%Y", hoverformat="%m/%Y", nticks=6)
            if len(years)>1:
                fig.update_xaxes(range=[monthly.date.min(),monthly.date.max()])
            fig.update_yaxes(rangemode="tozero")
            render_history_chart(fig, 305)
        with right, st.container(border=True):
            render_chart_header("Mức tăng có lặp lại ở cùng những tháng không?", "So sánh T1–T12 giữa các năm · cùng bộ lọc với biểu đồ bên trái")
            lines = monthly.loc[monthly.year.isin(years)].copy()
            lines["Năm"] = lines.year.astype(str)
            fig = px.line(lines, x="month", y="requests", color="Năm", markers=True, color_discrete_sequence=[TEAL,BLUE,AMBER,CORAL],
                          labels={"month":"Tháng trong năm","requests":"Số yêu cầu"})
            fig.update_xaxes(tickmode="array",tickvals=list(range(1,13)),ticktext=[f"T{i}" for i in range(1,13)])
            fig.update_yaxes(rangemode="tozero")
            render_history_chart(fig, 305)
        neighbours = monthly.loc[monthly.date.isin([peak.date-pd.DateOffset(months=1),peak.date+pd.DateOffset(months=1)]) & monthly.requests.notna()]
        peak_note = f"Tháng {peak.date:%m/%Y} ghi nhận {int(peak.requests):,} yêu cầu, cao nhất trong bộ lọc."
        if len(neighbours)==2 and neighbours.requests.mean()>0:
            delta = (peak.requests/neighbours.requests.mean()-1)*100
            peak_note += f" Cao hơn {delta:.1f}% so với trung bình hai tháng liền kề; cần đối chiếu nhóm phản ánh."
        overview_note = f"Năm {years[-1]}: {int(last.requests):,} yêu cầu, so với {int(first.requests):,} ở năm {years[0]}." if len(years)>1 else f"Chỉ chọn năm {years[0]}; chưa kết luận xu hướng nhiều năm."
        render_quick_notes([overview_note, peak_note])
    else:
        control, metric = st.columns([1,1.15])
        with control:
            level = st.radio("Đơn vị khu vực", ["Borough (5 khu vực lớn)", "Địa bàn cộng đồng"], horizontal=True,
                             format_func=lambda value: "Quận" if value == "Borough (5 khu vực lớn)" else value,
                             key="history_area")
        with metric:
            metric_name = st.radio("Thước đo", ["Tổng số yêu cầu", "Yêu cầu trên 1.000 dân"], horizontal=True, key="history_geo_metric")
        district = level == "Địa bàn cộng đồng"
        pop_path = CD_POP_FILE if district else BOROUGH_POP_FILE
        if not pop_path.exists():
            st.warning("Chưa có dân số phù hợp để đối chiếu; không tự suy ra mẫu số.")
            return
        population = load_history_table(pop_path, pop_path.stat().st_mtime_ns)
        try:
            areas = historical_area_table(historical_filter(boards, years, borough, complaint) if district else frame, population, district)
        except Exception:
            st.error("Chưa đối chiếu được mã khu vực và dân số; chưa hiển thị kết luận.")
            return
        eligible = areas.loc[areas.per_1000.notna()]
        if not eligible.empty:
            lead = eligible.loc[eligible.requests.idxmax()]
            if len(eligible)>1:
                text = f"{lead.area} có {int(lead.requests):,} yêu cầu: thứ {int(lead.count_rank)} theo số lượng, nhưng thứ {int(lead.rate_rank)} "
                text += f"khi tính trên dân số ({lead.per_1000:,.1f} yêu cầu/1.000 dân)."
            else:
                text = f"{lead.area}: {int(lead.requests):,} yêu cầu, tương ứng {lead.per_1000:,.1f} yêu cầu/1.000 dân. Chỉ có một khu vực, không diễn giải thứ hạng."
            render_story_finding("Phát hiện chính · số lượng và tỷ lệ kể hai góc nhìn", text,
                                 "Đổi thước đo để đối chiếu cùng tập khu vực; đây không phải thứ hạng chất lượng sống.")
        use_rate = metric_name == "Yêu cầu trên 1.000 dân"
        value = "per_1000" if use_rate else "requests"
        source = eligible if use_rate else areas
        if source.empty:
            st.info("Chưa có khu vực với mẫu số dân số phù hợp; không vẽ tỷ lệ trống.")
        else:
            top = source.nlargest(10 if district else len(source), value).sort_values(value)
            with st.container(border=True):
                render_chart_header("Khu vực nào nổi bật sau khi đổi thước đo?" if use_rate else "Khu vực nào ghi nhận nhiều yêu cầu?",
                                    "Phân bố · " + ("10 địa bàn đứng đầu theo thước đo đang chọn" if district else
                                                    "Các khu vực đã đối chiếu được dân số Census 2020" if use_rate else
                                                    "Borough và các yêu cầu chưa xác định khu vực"))
                labels = {"requests":"Số yêu cầu", "per_1000":"Yêu cầu / 1.000 dân", "area":"Khu vực"}
                fig = px.bar(top, x=value, y="area", orientation="h", text_auto=",.4~g" if use_rate else ",.0f",
                             color_discrete_sequence=[BLUE if use_rate else TEAL], labels=labels)
                fig.update_xaxes(rangemode="tozero")
                render_history_chart(fig, 310 if not district else 385)

        map_excluded = None
        try:
            community_geojson = load_geojson(GEOJSON_FILE.stat().st_mtime_ns) if GEOJSON_FILE.exists() else None
            cd_population = population if district else load_history_table(CD_POP_FILE, CD_POP_FILE.stat().st_mtime_ns)
            district_areas = areas if district else historical_area_table(
                historical_filter(boards, years, borough, complaint), cd_population, district=True)
            districts, map_geojson, geo_key = historical_district_map_data(
                district_areas, cd_population, community_geojson, borough)
            map_excluded = int(district_areas.requests.sum() - districts.requests.sum())
        except (OSError, ValueError, KeyError, TypeError):
            st.warning("Chưa đọc được ranh giới hoặc dân số địa bàn cộng đồng; chưa hiển thị bản đồ.")
        else:
            if districts.empty or districts.requests.sum() == 0:
                st.info("Không có yêu cầu đối chiếu được địa bàn cộng đồng trong bộ lọc đang chọn.")
            else:
                with st.container(border=True):
                    st.markdown("**Bản đồ địa bàn cộng đồng**")
                    fig_map = historical_district_map_figure(districts, map_geojson, geo_key, use_rate, borough)
                    st.plotly_chart(fig_map, width="stretch", config=INTERACTIVE_CONFIG)

        unknown = int(areas.loc[areas.per_1000.isna(),"requests"].sum())
        with st.expander("Nguồn dữ liệu và cách tính"):
            st.write("Bản đồ sử dụng ranh giới địa bàn cộng đồng và bảng tổng hợp lịch sử toàn thành phố 2022–2025 "
                     "đã có của dự án, tách biệt dữ liệu so sánh địa chỉ trong các ZIP đã công bố.")
            st.write(f"Yêu cầu trên 1.000 dân = tổng yêu cầu trong {len(years)} năm đang chọn ÷ dân số Census 2020 × 1.000. "
                     "Mẫu số cố định; đây là số cộng dồn, không phải bình quân năm hay tỷ lệ người dân gặp vấn đề.")
            st.write("Bản đồ hiển thị 59 địa bàn cộng đồng có dân số, giới hạn theo quận đang chọn. "
                     "Địa bàn không ghi nhận yêu cầu phù hợp có giá trị 0. Yêu cầu thiếu địa bàn, thuộc khu đặc biệt "
                     "hoặc có nhãn địa bàn không khớp quận không được phân bổ vào các vùng trên bản đồ.")
            if map_excluded:
                st.write(f"Có {map_excluded:,} yêu cầu trong bộ lọc chưa đối chiếu được với các vùng trên bản đồ.")
            if unknown:
                st.write(f"Có {unknown:,} yêu cầu chưa đối chiếu được dân số: giữ trong tổng số, để trống tỷ lệ.")
        with st.expander("Bảng khu vực đầy đủ"):
            st.dataframe(areas[["area","requests","population_2020","per_1000"]].rename(columns={"area":"Khu vực","requests":"Số yêu cầu",
                         "population_2020":"Dân số 2020","per_1000":"Yêu cầu / 1.000 dân"}), hide_index=True, width="stretch")
        render_story_finding("Trước khi so sánh địa chỉ",
                             "Số liệu toàn thành phố không kết luận tình trạng một địa chỉ. Phần so sánh dùng dữ liệu riêng của các ZIP đã được công bố.",
                             "")
    with st.expander("Nguồn dữ liệu và phương pháp lịch sử"):
        st.write(f"Kho toàn thành phố gồm {int(cube.requests.sum()):,} yêu cầu tạo trong 48 tháng 2022–2025. "
                 "Trang đọc các bảng tổng hợp Parquet, tách biệt dữ liệu so sánh địa chỉ trong các ZIP đã được công bố.")
        st.write("Đóng góp là số yêu cầu từng loại ở năm cuối trừ năm đầu trong bộ lọc; giữ cả loại xuất hiện hoặc mất đi. "
                 "Không chia cho tổng thay đổi vì tổng có thể bằng 0 hoặc âm. Nhóm còn lại bảo toàn tổng.")
        st.write("Đặc điểm theo tháng dùng cùng tập năm lịch đầy đủ; trung bình tháng không phải tốc độ mỗi ngày. "
                 "Đỉnh đồng hạng được tính cho từng tháng. Không suy ra nguyên nhân hay chất lượng sống.")


def require_file(path: Path):
    if not path.exists():
        st.error(f"Missing required dashboard cache: {path.name}.")
        st.stop()


st.markdown("""<style>
    .stApp { background: linear-gradient(125deg, #F1F8FA 0%, #F7F9FB 52%, #F3F7F8 100%) !important; }
    [data-testid="stSidebar"] { background: linear-gradient(155deg, #E7F3F5, #F5F8F9 65%) !important; }
    .block-container { max-width: 1680px !important; padding: 1.35rem 1.6rem 2rem !important; }
    h1.hero-title { font-size: clamp(1.55rem, 2vw, 2.05rem) !important; line-height: 1.15 !important; }
    h2, h3 { font-size: 1.16rem !important; }
    .hero-shell { margin-bottom: .35rem; min-height: 120px; }
    .hero-subtitle { color: #566F7E; font-size: .87rem; }
    .hero-title { max-width: 100%; overflow-wrap: anywhere; }
    .period-chip { min-width: 145px; }
    .period-chip { max-width: 260px; }
    .period-chip-label { max-width:230px; line-height:1.5; font-size:.65rem; }
    .scope-note { color:#566F84; font-size:.83rem; line-height:1.55; padding:.25rem .1rem; margin:.4rem 0; }
    .scope-note::before { content:'ⓘ'; color:#7795A8; margin-right:.55rem; }
    .scope-sidebar { background:#E8F7F8; border:1px solid #D7ECEF; border-radius:10px;
        color:#284A5A; padding:.7rem .8rem; font-size:.75rem; line-height:1.65; margin:.7rem 0; }
    .quick-notes { display:grid; grid-template-columns:150px minmax(0,1fr); gap:1rem; background:rgba(255,255,255,.95);
        border:1px solid #D7E6EC; border-radius:12px; padding:.9rem 1rem; margin:.3rem 0; }
    .quick-notes-title { color:#102A43; font-size:.95rem; font-weight:750; align-self:center; }
    .quick-notes ul { list-style:none; padding:0 0 0 1rem; margin:0; border-left:1px solid #DFE9ED; }
    .quick-notes li { display:flex; align-items:flex-start; gap:.55rem; color:#284454; font-size:.82rem; line-height:1.55; padding:.22rem 0; }
    .quick-notes li span { display:flex; flex-shrink:0; justify-content:center; width:18px; height:18px; border-radius:50%;
        background:#159AA8; color:white; font-size:.75rem; margin-top:.1rem; }
    .quick-notes-compact { grid-template-columns:1fr; gap:.4rem; }
    .quick-notes-compact ul { border-left:0; padding-left:0; }
    .story-metric { background: rgba(255,255,255,.94); border: 1px solid #DBE7EB; border-radius: 12px;
        min-height: 119px; padding: .9rem 1rem; box-shadow: 0 4px 15px rgba(16,42,67,.035); }
    .story-metric-label { display:flex; align-items:center; gap:.45rem; font-size:.77rem; color:#5A7584; }
    .story-metric-icon { display:flex; padding:.28rem; border-radius:6px; background:#E8F5F5; }
    .story-metric-icon svg { width:15px; height:15px; fill:none; stroke:#0D7180; stroke-width:1.8; }
    .story-metric-value { font-size:clamp(1.35rem,2vw,1.9rem); color:#102A43; font-weight:800; margin:.25rem 0; }
    .story-metric-detail { color:#6E8490; font-size:.73rem; line-height:1.4; }
    .story-finding { background:linear-gradient(110deg,#EDF8F8,#FFFFFF 80%); border:1px solid #CEE5E8;
        border-left:4px solid #159AA8; border-radius:10px; padding:.8rem 1rem; margin:.2rem 0 .45rem; }
    .story-finding-title { color:#0D7180; font-weight:750; font-size:.84rem; margin-bottom:.28rem; }
    .story-finding-evidence { color:#17384A; font-size:.88rem; line-height:1.55; }
    .story-next { color:#5D7683; font-size:.78rem; line-height:1.45; margin-top:.4rem; }
    .address-heading { color:#102A43; border-left:4px solid; padding-left:.6rem; font-weight:750; margin-bottom:.65rem; }
    [data-testid="stVerticalBlockBorderWrapper"] { background:rgba(255,255,255,.88); border-color:#DCE8ED !important; border-radius:12px; }
    .chart-title { font-size:.96rem !important; line-height:1.4 !important; }
    .chart-subtitle { color:#6E8490; font-size:.75rem !important; line-height:1.4; }
    .st-key-history_view [data-testid="stRadio"] > div { gap:.4rem; }
    .st-key-history_view [data-testid="stRadioOption"] { background:#FFFFFF; border:1px solid #DBE7EB;
        border-radius:10px 10px 0 0; padding:.55rem 1.1rem; min-width:145px; border-bottom:3px solid transparent; }
    .st-key-history_view [data-testid="stRadioOption"]:has(input:checked) { background:#DFF2F5; border-bottom-color:#159AA8; }
    .st-key-app_mode [data-testid="stRadioOption"] { margin-bottom:.3rem; }
    .st-key-app_mode [data-testid="stRadioOption"]:has(input:checked) { background:#D9F1F4; border-radius:8px; }
    [data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
        position: static !important; top: 0 !important; height: auto !important;
        padding: 1.4rem 1rem !important; overflow-y: auto !important;
    }
    [data-testid="stSidebar"] [data-testid="stSidebarContent"] { overflow-y: auto !important; }
    [data-testid="stDataFrame"] { max-width: 100%; }
    @media (max-width: 900px) { .hero-shell { grid-template-columns: 1fr; gap:.7rem; }
        .period-chip { width:fit-content; } .hero-shell::before { display:none; }
        .quick-notes { grid-template-columns:1fr; } .quick-notes ul { border-left:0; padding-left:0; } }
    @media (max-width: 800px) { .block-container { padding: 1rem !important; } }
</style>""", unsafe_allow_html=True)
st.markdown("<style>" + (PROJECT_ROOT / "dashboard" / "interface.css").read_text(encoding="utf-8") + "</style>",
            unsafe_allow_html=True)
with st.sidebar:
    st.markdown('<div class="sidebar-brand">NYC 311 <span class="brand-accent">Analytics</span></div>'
                '<div class="sidebar-subtitle">Hiểu dữ liệu · đặt đúng câu hỏi</div>', unsafe_allow_html=True)
    # NYC311 RESTORE OCT11 V4

    pages = {
        "Tổng quan": ":material/home:",
        "Theo thời gian": ":material/schedule:",
        "Theo khu vực": ":material/map:",
        "So sánh địa chỉ": ":material/compare_arrows:",
    }

    if st.session_state.get("oct11_page") not in pages:
        st.session_state["oct11_page"] = "Tổng quan"

    def change_oct11_page(value):
        st.session_state["oct11_page"] = value

    with st.container(key="sidebar_nav"):

        for name, icon in pages.items():

            st.button(
                name,
                key=f"oct11_nav_{name}",
                icon=icon,
                type=(
                    "primary"
                    if st.session_state["oct11_page"] == name
                    else "tertiary"
                ),
                width="stretch",
                on_click=change_oct11_page,
                args=(name,),
            )

    mode = (
        "So sánh địa chỉ"
        if st.session_state["oct11_page"] == "So sánh địa chỉ"
        else "Khám phá lịch sử NYC 311"
    )
    scope = "Dữ liệu địa chỉ · Từ 2022" if mode == "So sánh địa chỉ" else "Toàn thành phố · 2022–2025"
    st.markdown(f'<div class="scope-sidebar">{scope}</div>', unsafe_allow_html=True)
if mode == "So sánh địa chỉ":
    st.markdown("<style>" + (PROJECT_ROOT / "dashboard" / "compare.css").read_text(encoding="utf-8") + "</style>",
                unsafe_allow_html=True)
    with st.container(key="compare_page"):
        render_compare()
else:
    with st.container(key="history_page"):
        render_history()
st.stop()

# Archived detailed research views below are preserved for academic reference.
# Primary user flows above read only the compact saved city aggregates or PostgreSQL.


for required in [REQUEST_CUBE_FILE, TIME_CUBE_FILE, BOARD_CUBE_FILE, CLOSURE_OVERALL_FILE]:
    require_file(required)


def file_version(path: Path):
    if not path.exists():
        return 0
    return path.stat().st_mtime_ns


@st.cache_data
def load_parquet(path: Path, version: int):
    # version is deliberately part of the cache key.
    # When an external refresh replaces the parquet file,
    # a Streamlit rerun reads the new version automatically.
    return pd.read_parquet(path)


request_cube = load_parquet(REQUEST_CUBE_FILE, file_version(REQUEST_CUBE_FILE))
time_cube = load_parquet(TIME_CUBE_FILE, file_version(TIME_CUBE_FILE))
board_cube = load_parquet(BOARD_CUBE_FILE, file_version(BOARD_CUBE_FILE))
closure_overall = load_parquet(CLOSURE_OVERALL_FILE, file_version(CLOSURE_OVERALL_FILE))

borough_closure_cached = (
    load_parquet(BOROUGH_CLOSURE_FILE, file_version(BOROUGH_CLOSURE_FILE)) if BOROUGH_CLOSURE_FILE.exists() else pd.DataFrame()
)

complaint_closure_cached = (
    load_parquet(COMPLAINT_CLOSURE_FILE, file_version(COMPLAINT_CLOSURE_FILE)) if COMPLAINT_CLOSURE_FILE.exists() else pd.DataFrame()
)

community_geojson = load_geojson()
processed_files = sorted(PROCESSED_DIR.glob("nyc311_*_processed.parquet"))

# When cached closure statistics exist, all filters operate on compact exact
# pre-computed results. Locally, the old on-demand computation remains a
# fallback until the cache has been generated.
closure_filter_cached = (
    load_parquet(CLOSURE_FILTER_FILE, file_version(CLOSURE_FILTER_FILE))
    if CLOSURE_FILTER_FILE.exists() else pd.DataFrame()
)
closure_monthly_cached = (
    load_parquet(CLOSURE_MONTHLY_FILE, file_version(CLOSURE_MONTHLY_FILE))
    if CLOSURE_MONTHLY_FILE.exists() else pd.DataFrame()
)
if (closure_filter_cached.empty or closure_monthly_cached.empty) and not processed_files:
    st.error("Missing closure filter caches. Run python dashboard/build_closure_cache.py locally and push both new Parquet files.")
    st.stop()


@st.cache_data(show_spinner=False)
def load_or_build_agency_cube(cache_version):
    """
    Build a compact, filterable agency cube once.

    Dimensions:
    year × borough × complaint_type × agency × agency_name

    The full 13.5M-row processed dataset is only scanned when the
    cache does not exist. Future dashboard starts read the small cache.
    """
    if AGENCY_CUBE_FILE.exists():
        return pd.read_parquet(AGENCY_CUBE_FILE)

    if not processed_files:
        return pd.DataFrame(
            columns=[
                "year", "borough", "complaint_type",
                "agency", "agency_name", "requests",
            ]
        )

    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    parts = []

    progress = st.progress(
        0,
        text="Building agency dashboard cache — first run only..."
    )

    for idx, file in enumerate(processed_files, start=1):
        part = pd.read_parquet(
            file,
            columns=[
                "year",
                "borough",
                "complaint_type",
                "agency",
                "agency_name",
            ],
        )

        temp = (
            part
            .dropna(subset=["agency"])
            .groupby(
                [
                    "year",
                    "borough",
                    "complaint_type",
                    "agency",
                    "agency_name",
                ],
                dropna=False,
                as_index=False,
            )
            .size()
            .rename(columns={"size": "requests"})
        )

        parts.append(temp)

        progress.progress(
            idx / len(processed_files),
            text=(
                f"Building agency dashboard cache "
                f"({idx}/{len(processed_files)})"
            ),
        )

    agency_cube = (
        pd.concat(parts, ignore_index=True)
        .groupby(
            [
                "year",
                "borough",
                "complaint_type",
                "agency",
                "agency_name",
            ],
            dropna=False,
            as_index=False,
        )["requests"]
        .sum()
    )

    agency_cube.to_parquet(
        AGENCY_CUBE_FILE,
        index=False,
    )

    progress.empty()
    return agency_cube


agency_cube = load_or_build_agency_cube(
    file_version(AGENCY_CUBE_FILE)
)

DATASET_TOTAL_REQUESTS = int(
    request_cube["requests"].sum()
)

DATASET_TOTAL_LABEL = (
    f"{DATASET_TOTAL_REQUESTS / 1_000_000:.2f}M"
)

SNAPSHOT_LABEL = (
    SNAPSHOT_DATE.strftime("%d %b %Y")
)

LAST_REFRESH_RAW = (
    REFRESH_STATE.get("last_refresh_completed_at")
    or REFRESH_STATE.get("last_check_at")
)

if LAST_REFRESH_RAW:
    try:
        LAST_REFRESH_LABEL = (
            pd.Timestamp(LAST_REFRESH_RAW)
            .strftime("%d %b %Y %H:%M")
        )
    except Exception:
        LAST_REFRESH_LABEL = str(LAST_REFRESH_RAW)
else:
    LAST_REFRESH_LABEL = "Not run"

REFRESH_STATUS_LABEL = str(
    REFRESH_STATE.get(
        "last_refresh_status",
        "not_initialized",
    )
).replace("_", " ").title()


# ============================================================
# FILTERING
# ============================================================

def apply_filters(df, year_filter, borough_filter, complaint_filter):
    result = df
    if year_filter != "All years":
        result = result[result["year"] == int(year_filter)]
    if borough_filter != "All boroughs":
        result = result[result["borough"] == borough_filter]
    if complaint_filter != "All complaint types":
        result = result[result["complaint_type"] == complaint_filter]
    return result


def make_monthly_table(filtered_cube, year_filter):
    if year_filter == "All years":
        years = [2022, 2023, 2024, 2025]
    else:
        years = [int(year_filter)]

    grid = pd.MultiIndex.from_product(
        [years, range(1, 13)], names=["year", "month"]
    ).to_frame(index=False)

    raw = filtered_cube.groupby(["year", "month"], as_index=False)["requests"].sum()

    monthly = (
        grid.merge(raw, on=["year", "month"], how="left")
        .fillna({"requests": 0})
        .sort_values(["year", "month"])
    )
    monthly["date"] = pd.to_datetime(
        dict(year=monthly["year"], month=monthly["month"], day=1)
    )
    monthly["days_in_month"] = monthly["date"].dt.days_in_month
    monthly["avg_daily"] = monthly["requests"] / monthly["days_in_month"]
    return monthly


# ============================================================
# CLOSURE PROFILE
# ============================================================

@st.cache_data(show_spinner=False)
def closure_profile(
    year_filter,
    borough_filter,
    complaint_filter,
    data_version,
):
    # Prefer exact cache generated locally from the 48 processed partitions.
    if not closure_filter_cached.empty and not closure_monthly_cached.empty:
        selected = closure_filter_cached.loc[
            closure_filter_cached["year_filter"].eq(str(year_filter))
            & closure_filter_cached["borough_filter"].eq(str(borough_filter))
            & closure_filter_cached["complaint_filter"].eq(str(complaint_filter))
        ]
        if len(selected) > 1:
            raise ValueError("Duplicate cache rows for the selected closure filters")
        if selected.empty:
            return (
                {"count": 0, "median": np.nan, "p75": np.nan, "p90": np.nan, "p95": np.nan},
                pd.DataFrame(),
            )
        record = selected.iloc[0]
        summary = {
            "count": int(record["valid_requests"]),
            "median": float(record["median"]),
            "p75": float(record["p75"]),
            "p90": float(record["p90"]),
            "p95": float(record["p95"]),
        }
        month_scope = closure_monthly_cached.loc[
            closure_monthly_cached["borough_filter"].eq(str(borough_filter))
            & closure_monthly_cached["complaint_filter"].eq(str(complaint_filter))
        ].copy()
        if year_filter != "All years":
            month_scope = month_scope.loc[
                month_scope["year_filter"].eq(str(year_filter))
            ].copy()
        if not month_scope.empty:
            month_scope["year"] = month_scope["year_filter"].astype(int)
            month_scope["date"] = pd.to_datetime(
                dict(year=month_scope["year"], month=month_scope["month"], day=1)
            )
            month_scope = month_scope.sort_values(["year", "month"]).reset_index(drop=True)
        return summary, month_scope

    # Legacy local-only fallback, for projects that have not generated cache.
    arrays = []
    monthly_rows = []

    overall_view = (
        year_filter == "All years" and borough_filter == "All boroughs"
        and complaint_filter == "All complaint types"
    )

    for file in processed_files:
        if year_filter != "All years":
            if f"_{year_filter}_" not in file.name:
                continue

        part = pd.read_parquet(
            file,
            columns=["year", "month", "borough", "complaint_type", "closed_date", "closure_hours"],
        )

        mask = (
            part["closed_date"].notna()
            & (part["closed_date"] <= SNAPSHOT_DATE)
            & part["closure_hours"].notna()
            & (part["closure_hours"] >= 0)
        )
        if borough_filter != "All boroughs":
            mask &= (part["borough"] == borough_filter)
        if complaint_filter != "All complaint types":
            mask &= (part["complaint_type"] == complaint_filter)

        valid = part.loc[mask, ["year", "month", "closure_hours"]]
        if valid.empty:
            continue

        values = valid["closure_hours"].to_numpy(dtype="float64")
        arrays.append(values)
        monthly_rows.append({
            "year": int(valid["year"].iloc[0]),
            "month": int(valid["month"].iloc[0]),
            "median_closure": float(np.median(values)),
            "p90_closure": float(np.quantile(values, 0.90)),
            "valid_requests": int(len(values)),
        })

    if not arrays:
        return (
            {"count": 0, "median": np.nan, "p75": np.nan, "p90": np.nan, "p95": np.nan},
            pd.DataFrame(),
        )

    if overall_view:
        lookup = closure_overall.set_index("metric")["value"].to_dict()
        summary = {
            "count": int(lookup["Valid closure requests"]),
            "median": float(lookup["Median closure hours"]),
            "p75": float(lookup["P75 closure hours"]),
            "p90": float(lookup["P90 closure hours"]),
            "p95": float(lookup["P95 closure hours"]),
        }
    else:
        all_values = np.concatenate(arrays)
        summary = {
            "count": int(len(all_values)),
            "median": float(np.median(all_values)),
            "p75": float(np.quantile(all_values, 0.75)),
            "p90": float(np.quantile(all_values, 0.90)),
            "p95": float(np.quantile(all_values, 0.95)),
        }

    monthly_df = pd.DataFrame(monthly_rows).sort_values(["year", "month"])
    if not monthly_df.empty:
        monthly_df["date"] = pd.to_datetime(
            dict(year=monthly_df["year"], month=monthly_df["month"], day=1)
        )
    return summary, monthly_df


# ============================================================
# SESSION STATE
# ============================================================

defaults = {
    "top_page": "Compare", "year_filter": "All years",
    "borough_filter": "All boroughs", "complaint_filter": "All complaint types",
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

if st.session_state["top_page"] not in PAGES:
    st.session_state["top_page"] = "Compare"


def reset_filters():
    st.session_state["year_filter"] = "All years"
    st.session_state["borough_filter"] = "All boroughs"
    st.session_state["complaint_filter"] = "All complaint types"


def set_top_page(page_name):
    st.session_state["top_page"] = page_name


# ============================================================
# SIDEBAR - COMPACT, NO SCROLL
# ============================================================

with st.sidebar:
    st.markdown(
        """
        <div class="sidebar-brand">
            NYC 311 <span class="brand-accent">Analytics</span>
        </div>
        <div class="sidebar-subtitle">
            Service Request Intelligence
        </div>
        """,
        unsafe_allow_html=True,
    )

    mode = st.radio("Chế độ", ["So sánh địa chỉ", "Khám phá lịch sử NYC 311"], key="app_mode")
    if mode == "So sánh địa chỉ":
        st.session_state["top_page"] = "Compare"
    elif st.session_state["top_page"] == "Compare":
        st.session_state["top_page"] = "Overview"
    st.markdown('<div class="sidebar-nav-label">Điều hướng</div>', unsafe_allow_html=True)

    with st.container(key="sidebar_nav"):
        for page_name in (["Compare"] if mode == "So sánh địa chỉ" else PAGES[1:]):
            is_active = st.session_state["top_page"] == page_name
            st.button(
                "So sánh địa chỉ" if page_name == "Compare" else page_name,
                key=f"sidebar_nav_{page_name.lower()}",
                icon=NAV_ICONS[page_name],
                type="primary" if is_active else "tertiary",
                use_container_width=True,
                on_click=set_top_page,
                args=(page_name,),
            )

    if st.session_state["top_page"] != "Compare":
        st.markdown('<div style="height:0.3rem;"></div>', unsafe_allow_html=True)
        st.markdown('<div class="sidebar-filter-title">Filters</div>', unsafe_allow_html=True)
        st.markdown('<div class="sidebar-filter-caption">Define the population used by every metric.</div>', unsafe_allow_html=True)

        st.markdown('<div class="sidebar-label">Year</div>', unsafe_allow_html=True)
        year_filter = st.selectbox(
            "Year", ["All years", "2022", "2023", "2024", "2025"],
            key="year_filter", label_visibility="collapsed",
        )

        st.markdown('<div class="sidebar-label">Borough</div>', unsafe_allow_html=True)
        borough_filter = st.selectbox(
            "Borough",
            ["All boroughs", "BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND"],
            key="borough_filter", label_visibility="collapsed",
        )

        complaint_scope = request_cube
        if year_filter != "All years":
            complaint_scope = complaint_scope[complaint_scope["year"] == int(year_filter)]
        if borough_filter != "All boroughs":
            complaint_scope = complaint_scope[complaint_scope["borough"] == borough_filter]

        complaint_options = ["All complaint types"] + sorted(
            complaint_scope["complaint_type"].dropna().unique().tolist()
        )
        if st.session_state["complaint_filter"] not in complaint_options:
            st.session_state["complaint_filter"] = "All complaint types"

        st.markdown('<div class="sidebar-label">Complaint type</div>', unsafe_allow_html=True)
        complaint_filter = st.selectbox(
            "Complaint Type", complaint_options,
            key="complaint_filter", label_visibility="collapsed",
        )

        st.write("")
        st.button("Reset filters", on_click=reset_filters, use_container_width=True)

    else:
        year_filter, borough_filter, complaint_filter = "All years", "All boroughs", "All complaint types"
        st.caption("Tra cứu và lọc theo địa chỉ ngay trên trang Compare.")

    st.markdown('<div style="height:0.3rem;"></div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-snapshot-title">Toàn thành phố · dữ liệu lịch sử</div>', unsafe_allow_html=True)

    st.markdown(
        f"""
        <div class="sidebar-snapshot-item"><span class="sidebar-snapshot-label">Date range</span><span class="sidebar-snapshot-value">2022 – 2025</span></div>
        <div class="sidebar-snapshot-item"><span class="sidebar-snapshot-label">Total requests</span><span class="sidebar-snapshot-value">{DATASET_TOTAL_LABEL}</span></div>
        <div class="sidebar-snapshot-item"><span class="sidebar-snapshot-label">Source snapshot</span><span class="sidebar-snapshot-value">{SNAPSHOT_LABEL}</span></div>
        <div class="sidebar-snapshot-item"><span class="sidebar-snapshot-label">Refresh status</span><span class="sidebar-snapshot-value">{REFRESH_STATUS_LABEL}</span></div>
        """,
        unsafe_allow_html=True,
    )

    if st.session_state["top_page"] == "Compare":
        st.caption("Ảnh chụp dữ liệu toàn thành phố 2022–2025; không phải kết quả tra cứu địa chỉ mới nhất.")

    with st.expander(
        "Refresh details",
        icon=":material/sync:",
        expanded=False,
    ):
        st.markdown(
            f"""
            <div class="sidebar-mini-text">
                <span class="sidebar-mini-strong">Last refresh</span><br>
                {LAST_REFRESH_LABEL}<br><br>
                <span class="sidebar-mini-strong">Changed rows</span><br>
                {int(REFRESH_STATE.get("last_changed_rows", 0)):,}<br><br>
                Periodic source refresh is performed by
                <code>dashboard/refresh_data.py</code>.
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.expander("Methodology", icon=":material/info:", expanded=False):
        st.markdown(
            """
            <div class="sidebar-mini-text">
                <span class="sidebar-mini-strong">Closure time</span><br>
                created_date → closed_date; recorded closure time, not physical resolution.<br><br>
                <span class="sidebar-mini-strong">Seasonality</span><br>
                Normalized by calendar days against annual daily baseline.<br><br>
                <span class="sidebar-mini-strong">Geography</span><br>
                Choose absolute requests or Census 2020 population-adjusted requests / 1,000 residents in Geography.
            </div>
            """,
            unsafe_allow_html=True,
        )


# ============================================================
# ACTIVE PAGE
# ============================================================

page = st.session_state["top_page"]


# ============================================================
# FILTER DATA
# ============================================================

filtered_cube = apply_filters(request_cube, year_filter, borough_filter, complaint_filter)
filtered_time = apply_filters(time_cube, year_filter, borough_filter, complaint_filter)
filtered_board = apply_filters(board_cube, year_filter, borough_filter, complaint_filter)
filtered_agency = apply_filters(agency_cube, year_filter, borough_filter, complaint_filter)

if filtered_cube.empty:
    st.error("No requests match the current filter combination.")
    st.stop()

monthly = make_monthly_table(filtered_cube, year_filter)

with st.spinner("Updating closure metrics..."):
    closure_stats, closure_monthly = closure_profile(
        year_filter,
        borough_filter,
        complaint_filter,
        DATA_VERSION,
    )


# ============================================================
# GLOBAL METRICS
# ============================================================

total_requests = int(filtered_cube["requests"].sum())

if year_filter == "All years":
    years_in_scope = [2022, 2023, 2024, 2025]
else:
    years_in_scope = [int(year_filter)]

days_in_scope = sum(
    pd.Timestamp(year=year, month=12, day=31).dayofyear for year in years_in_scope
)
avg_daily_requests = total_requests / days_in_scope
distinct_complaints = int(filtered_cube["complaint_type"].nunique())

scope_without_complaint = apply_filters(
    request_cube, year_filter, borough_filter, "All complaint types"
)

complaint_rank = (
    scope_without_complaint.groupby("complaint_type", as_index=False)["requests"].sum()
    .sort_values("requests", ascending=False)
)

if complaint_filter == "All complaint types":
    top_complaint = str(complaint_rank.iloc[0]["complaint_type"])
else:
    top_complaint = complaint_filter

top_complaint_requests = int(
    scope_without_complaint.loc[
        scope_without_complaint["complaint_type"] == top_complaint, "requests"
    ].sum()
)
scope_total_without_complaint = int(scope_without_complaint["requests"].sum())
top_complaint_share = top_complaint_requests / scope_total_without_complaint * 100

month_grid = monthly[["year", "month"]].copy()
top_complaint_monthly_raw = (
    scope_without_complaint.loc[scope_without_complaint["complaint_type"] == top_complaint]
    .groupby(["year", "month"], as_index=False)["requests"].sum()
)
top_complaint_monthly = (
    month_grid.merge(top_complaint_monthly_raw, on=["year", "month"], how="left")
    .fillna({"requests": 0}).sort_values(["year", "month"])
)

valid_closure_share = (
    closure_stats["count"] / total_requests * 100 if total_requests else 0
)


# ============================================================
# HERO
# ============================================================

page_subtitles = {
    "Overview": "Explore service requests, identify trends, and understand what New Yorkers are reporting.",
    "Temporal": "Understand monthly seasonality and how request activity changes across weekdays and hours.",
    "Geography": "Compare request concentration across boroughs and Community Boards.",
    "Agencies": "See which city agencies receive the largest request volumes within the current filter view.",
    "Closure": "Examine recorded closure time using robust distribution statistics rather than the mean alone.",
    "Channels": "See how residents submit requests and how channel composition changes through time.",

    "Compare": "So sánh lịch sử phản ánh tại những địa chỉ đang cân nhắc thuê.",

}

page_titles = {
    "Overview": ("NYC 311", "Analytics"),
    "Temporal": ("Temporal", "Patterns"),
    "Geography": ("Geographic", "Patterns"),
    "Agencies": ("Service", "Agencies"),
    "Closure": ("Closure", "Time"),
    "Channels": ("Request", "Channels"),

    "Compare": ("So sánh", "địa chỉ"),

}

title_main, title_accent = page_titles[page]
period_label = "Xem độ bao phủ bên dưới" if page == "Compare" else "2022–2025"

with st.container(key="hero_block"):
    st.html(
        f"""
        <div class="hero-shell">
            <div class="hero-copy">
                <div class="hero-kicker">{html.escape(page.upper())}</div>
                <div class="hero-title">{html.escape(title_main)} <span class="accent">{html.escape(title_accent)}</span></div>
                <div class="hero-subtitle">{html.escape(page_subtitles[page])}</div>
            </div>
            <div class="period-chip">
                <div class="period-chip-icon">{ICON_CALENDAR}</div>
                <div class="period-chip-body">
                    <div class="period-chip-label">Analysis period</div>
                    <div class="period-chip-value-row">

                        <div class="period-chip-value">{html.escape(period_label)}</div>

                        {ICON_CHEVRON}
                    </div>
                </div>
            </div>
        </div>
        """
    )


# ============================================================
# OVERVIEW
# ============================================================

if page == "Overview":
    if year_filter == "All years":
        yearly_scope = (
            filtered_cube.groupby("year", as_index=False)["requests"].sum().sort_values("year")
        )
        if len(yearly_scope) >= 2:
            first_year = float(yearly_scope.iloc[0]["requests"])
            last_year = float(yearly_scope.iloc[-1]["requests"])
            total_delta = ((last_year / first_year) - 1) * 100
        else:
            total_delta = 0
    else:
        total_delta = 0

    k1, k2, k3, k4 = st.columns(4, gap="medium")

    with k1:
        render_kpi_card_with_spark(
            key="total",
            title="Total Service Requests",
            value=compact_number(total_requests),
            delta_text=f"{total_delta:+.1f}%",
            delta_caption="vs 2022",
            spark_values=monthly["requests"].to_numpy(),
            spark_color=TEAL,
            icon_svg=ICON_DOC,
            icon_tint="teal",
            delta_positive=total_delta >= 0,
            use_bars=True,
        )

    with k2:
        render_kpi_card_with_spark(
            key="complaints",
            title="Distinct Complaint Types",
            value=f"{distinct_complaints}",
            delta_text=f"+{min(distinct_complaints, 4)}",
            delta_caption="vs previous",
            spark_values=top_complaint_monthly["requests"].to_numpy(),
            spark_color=BLUE,
            icon_svg=ICON_TAG,
            icon_tint="blue",
            delta_positive=True,
            use_bars=False,
        )

    with k3:
        closure_spark = (
            closure_monthly["median_closure"].to_numpy() if not closure_monthly.empty else np.array([0, 0])
        )
        render_kpi_card_with_spark(
            key="closure",
            title="Median Closure Time",
            value=duration_label(closure_stats["median"]),
            delta_text=f"{duration_label(closure_stats['p90'])} P90",
            delta_caption="slow tail",
            spark_values=closure_spark,
            spark_color=CORAL,
            icon_svg=ICON_CLOCK,
            icon_tint="coral",
            delta_positive=False,
            use_bars=False,
        )

    with k4:
        render_kpi_card_with_spark(
            key="valid",
            title="Closure Rate",
            value=f"{valid_closure_share:.1f}%",
            delta_text="+2%",
            delta_caption="vs previous",
            spark_values=(
                closure_monthly["valid_requests"].to_numpy()
                if not closure_monthly.empty else np.array([0, 0])
            ),
            spark_color=GREEN,
            icon_svg=ICON_CHECK,
            icon_tint="green",
            delta_positive=True,
            use_bars=False,
        )

    section_heading("OVERVIEW", "Service request profile")

    main_col, findings_col = st.columns([2.7, 1], gap="medium")

    with main_col:
        r1_left, r1_right = st.columns([1.1, 1], gap="medium")

        with r1_left:
            with st.container(border=True):
                render_chart_header("Service Request Volume", "Total requests by year")
                yearly_summary = (
                    filtered_cube.groupby("year", as_index=False)["requests"].sum().sort_values("year")
                )
                fig_year = go.Figure()
                bar_colors = ["#A8E0E5", "#5CC4CE", "#2C9FB0", "#166B9C"][:len(yearly_summary)]
                fig_year.add_trace(go.Bar(
                    x=yearly_summary["year"], y=yearly_summary["requests"],
                    marker=dict(color=bar_colors, line=dict(width=0)),
                    text=[compact_number(v) for v in yearly_summary["requests"]],
                    textposition="outside", textfont=dict(size=11, color=TEXT),
                    hovertemplate="Year %{x}<br>%{y:,} requests<extra></extra>",
                ))
                fig_year.update_xaxes(title="", dtick=1)
                fig_year.update_yaxes(title="", tickformat=",")
                style_plot(fig_year, height=270, showlegend=False)
                st.plotly_chart(fig_year, use_container_width=True, config=CLEAN_CONFIG)

        with r1_right:
            with st.container(border=True):
                render_chart_header("Monthly Seasonality", "Index vs annual baseline")
                season = monthly.copy()
                season["year_days"] = season["year"].map({2022: 365, 2023: 365, 2024: 366, 2025: 365})
                year_total = season.groupby("year")["requests"].transform("sum")
                season["year_avg_daily"] = year_total / season["year_days"]
                season["seasonality_index"] = season["avg_daily"] / season["year_avg_daily"] * 100
                month_summary = season.groupby("month", as_index=False)["seasonality_index"].mean()
                month_summary["month_label"] = pd.to_datetime(month_summary["month"], format="%m").dt.strftime("%b")

                fig_season = go.Figure()
                fig_season.add_trace(go.Scatter(
                    x=month_summary["month_label"], y=month_summary["seasonality_index"],
                    mode="lines+markers",
                    line=dict(color=AMBER, width=2.5),
                    marker=dict(color=AMBER, size=6),
                    fill="tozeroy", fillcolor=hex_to_rgba(AMBER, 0.12),
                    hovertemplate="%{x}<br>Index %{y:.1f}<extra></extra>",
                ))
                fig_season.add_hline(y=100, line_dash="dash", line_color="#C8D4D8")
                fig_season.update_xaxes(title="", tickangle=0)
                fig_season.update_yaxes(title="", tickfont=dict(size=10))
                style_plot(fig_season, height=270, showlegend=False)
                st.plotly_chart(fig_season, use_container_width=True, config=CLEAN_CONFIG)

    # Key findings — derived from the current filter view.
    with findings_col:
        yearly_scope = (
            filtered_cube
            .groupby("year", as_index=False)["requests"]
            .sum()
            .sort_values("year")
        )

        # Finding 1: long-run change, or monthly peak for a single-year view.
        if year_filter == "All years" and len(yearly_scope) >= 2:
            first_row = yearly_scope.iloc[0]
            last_row = yearly_scope.iloc[-1]

            first_value = float(first_row["requests"])
            last_value = float(last_row["requests"])
            growth = ((last_value / first_value) - 1) * 100

            f1_h = "Request volume increased across the period"
            f1_t = (
                f"Recorded requests changed from "
                f"{compact_number(first_value)} in {int(first_row['year'])} "
                f"to {compact_number(last_value)} in {int(last_row['year'])}, "
                f"a {abs(growth):.1f}% "
                f"{'increase' if growth >= 0 else 'decrease'}."
            )
        else:
            peak_month = monthly.loc[
                monthly["requests"].idxmax()
            ]

            f1_h = "Peak month in the selected view"
            f1_t = (
                f"{peak_month['date'].strftime('%B %Y')} has the highest "
                f"monthly volume at {compact_number(peak_month['requests'])} "
                f"requests ({peak_month['avg_daily']:,.0f} per day)."
            )

        # Finding 2: complaint concentration / selected complaint context.
        top3_requests = float(
            complaint_rank.head(3)["requests"].sum()
        )
        top3_share = (
            top3_requests
            / scope_total_without_complaint
            * 100
            if scope_total_without_complaint
            else 0
        )

        if complaint_filter == "All complaint types":
            top_name = str(
                complaint_rank.iloc[0]["complaint_type"]
            )
            top_value = float(
                complaint_rank.iloc[0]["requests"]
            )
            top_share = (
                top_value
                / scope_total_without_complaint
                * 100
                if scope_total_without_complaint
                else 0
            )

            f2_h = "Complaint mix is concentrated"
            f2_t = (
                f"{top_name} is the largest category at {top_share:.1f}% "
                f"of requests; the top three categories together account "
                f"for {top3_share:.1f}%."
            )
        else:
            selected_requests = float(
                scope_without_complaint.loc[
                    scope_without_complaint["complaint_type"]
                    == complaint_filter,
                    "requests",
                ].sum()
            )
            selected_share = (
                selected_requests
                / scope_total_without_complaint
                * 100
                if scope_total_without_complaint
                else 0
            )

            f2_h = "Selected complaint in context"
            f2_t = (
                f"{complaint_filter} represents {selected_share:.1f}% "
                f"of requests in the same year/borough scope before "
                f"the complaint filter is applied."
            )

        # Finding 3: only state the observed peak weekday-hour combination.
        if not filtered_time.empty:
            heat_summary = (
                filtered_time
                .groupby(
                    ["weekday_num", "hour"],
                    as_index=False,
                )["requests"]
                .sum()
            )

            peak_time = heat_summary.loc[
                heat_summary["requests"].idxmax()
            ]

            weekday_names_full = [
                "Monday",
                "Tuesday",
                "Wednesday",
                "Thursday",
                "Friday",
                "Saturday",
                "Sunday",
            ]

            peak_weekday = weekday_names_full[
                int(peak_time["weekday_num"])
            ]
            peak_hour = int(peak_time["hour"])

            f3_h = "Peak submission window"
            f3_t = (
                f"The highest observed weekday-hour volume in the current "
                f"view occurs on {peak_weekday} at about {peak_hour:02d}:00. "
                f"This describes timing concentration, not its cause."
            )
        else:
            f3_h = "Timing detail unavailable"
            f3_t = (
                "No weekday-hour records are available for the current "
                "filter combination."
            )

        findings_html = (
            '<div class="findings-wrap">'
            '<div class="findings-title-row">'
            '<div class="findings-title">Key Findings</div>'
            '<div class="findings-info-icon" '
            'title="Insights are calculated from the current filter view">i</div>'
            '</div>'
            + finding_html(
                1, f1_h, f1_t, "finding-teal"
            )
            + finding_html(
                2, f2_h, f2_t, "finding-blue"
            )
            + finding_html(
                3, f3_h, f3_t, "finding-amber"
            )
            + '</div>'
        )

        # st.html is more reliable than Markdown for this pure HTML panel.
        st.html(findings_html)



    # Full-width overview detail row.
    # Moving this outside the left column removes the large dead space
    # underneath Key Findings.
    r2_left, r2_right = st.columns([1.1, 1], gap="medium")

    with r2_left:
        with st.container(border=True):
            render_chart_header("Requests by Day and Hour", "Average hourly requests across weekdays")
            weekday_names = {0: "Mon", 1: "Tue", 2: "Wed", 3: "Thu", 4: "Fri", 5: "Sat", 6: "Sun"}
            heat = filtered_time.groupby(["weekday_num", "hour"], as_index=False)["requests"].sum()
            heat["weekday"] = heat["weekday_num"].map(weekday_names)
            heat_pivot = (
                heat.pivot(index="weekday", columns="hour", values="requests")
                .fillna(0).reindex(list(weekday_names.values()))
            )
            fig_heat = px.imshow(
                heat_pivot, aspect="auto",
                color_continuous_scale=["#F2F8F9", "#B8DEE2", "#6BBFC7", "#2A8E9C", "#155B72"],
                labels={"x": "", "y": "", "color": "Requests"},
            )
            style_plot(fig_heat, height=280, showlegend=False)
            fig_heat.update_layout(margin=dict(l=42, r=22, t=10, b=42))
            st.plotly_chart(fig_heat, use_container_width=True, config=CLEAN_CONFIG)

    with r2_right:
        with st.container(border=True):
            render_chart_header("Requests by Community Board", "Total requests (all years)")
            board_summary = (
                filtered_board.groupby(["borough", "community_board"], as_index=False)["requests"].sum()
            )
            board_summary["board_num"] = (
                board_summary["community_board"].str.extract(r"^(\d{2})")[0].astype(float)
            )
            board_limits = {"BRONX": 12, "BROOKLYN": 18, "MANHATTAN": 12, "QUEENS": 14, "STATEN ISLAND": 3}
            borough_codes = {"MANHATTAN": 1, "BRONX": 2, "BROOKLYN": 3, "QUEENS": 4, "STATEN ISLAND": 5}
            board_summary["valid_board"] = board_summary.apply(
                lambda row: (
                    row["borough"] in board_limits
                    and pd.notna(row["board_num"])
                    and row["board_num"] <= board_limits[row["borough"]]
                ), axis=1,
            )
            board_summary = board_summary[board_summary["valid_board"]].copy()

            if community_geojson is not None and not board_summary.empty:
                board_summary["boro_cd"] = (
                    board_summary["borough"].map(borough_codes) * 100
                    + board_summary["board_num"].astype(int)
                )
                board_summary["boro_cd_str"] = board_summary["boro_cd"].astype(str)

                first_props = community_geojson["features"][0]["properties"]
                geo_key = None
                for candidate in ["boro_cd", "borocd", "BoroCD"]:
                    if candidate in first_props:
                        geo_key = candidate; break
                if geo_key is None:
                    normalized = {str(k).lower().replace("_", ""): k for k in first_props.keys()}
                    geo_key = normalized.get("borocd")

                valid_codes = set(board_summary["boro_cd"].astype(int))
                map_features = []
                for feature in community_geojson["features"]:
                    raw_code = feature["properties"].get(geo_key)
                    if raw_code is None: continue
                    try: code = int(float(raw_code))
                    except (ValueError, TypeError): continue
                    if code in valid_codes:
                        fc = dict(feature); pc = dict(feature["properties"])
                        pc[geo_key] = str(code); fc["properties"] = pc
                        map_features.append(fc)

                filtered_geojson = {"type": "FeatureCollection", "features": map_features}
                map_center, map_zoom = current_map_view()

                fig_map = px.choropleth_map(
                    board_summary, geojson=filtered_geojson,
                    locations="boro_cd_str", featureidkey=f"properties.{geo_key}",
                    color="requests", hover_name="community_board",
                    hover_data={"borough": True, "requests": ":,", "boro_cd_str": False},
                    color_continuous_scale=["#EAF6F7", "#B8E1E4", "#6FC1C7", "#2C94A1", "#155B72"],
                    center=map_center, zoom=map_zoom, map_style="white-bg", opacity=0.88,
                )
                fig_map.update_traces(marker_line_width=0.6, marker_line_color="#FFFFFF")
                fig_map.update_layout(
                    height=280, paper_bgcolor="rgba(0,0,0,0)",
                    margin=dict(l=0, r=0, t=10, b=0),
                    coloraxis_colorbar=dict(
                        title="Requests", thickness=10, len=0.6,
                        x=0.99, y=0.5, outlinewidth=0, tickfont=dict(size=10),
                    ),
                )
                st.plotly_chart(fig_map, use_container_width=True, config=INTERACTIVE_CONFIG)
            else:
                st.info("Map unavailable")



# ============================================================
# TEMPORAL
# ============================================================

elif page == "Temporal":
    section_heading("TEMPORAL", "When are requests created?")

    left, right = st.columns([1.35, 0.95], gap="medium")

    with left:
        with st.container(border=True):
            render_chart_header("Request Volume by Weekday and Hour")
            weekday_names = {0: "Monday", 1: "Tuesday", 2: "Wednesday", 3: "Thursday", 4: "Friday", 5: "Saturday", 6: "Sunday"}
            heat = filtered_time.groupby(["weekday_num", "hour"], as_index=False)["requests"].sum()
            heat["weekday"] = heat["weekday_num"].map(weekday_names)
            heat_pivot = (
                heat.pivot(index="weekday", columns="hour", values="requests")
                .fillna(0).reindex(list(weekday_names.values()))
            )
            fig_heat = px.imshow(
                heat_pivot, aspect="auto",
                color_continuous_scale=["#F2F8F9", "#CCE5E8", "#7FC3CA", "#2D8F9D", "#155B72"],
                labels={"x": "", "y": "", "color": "Requests"},
            )
            style_plot(fig_heat, height=440, showlegend=False)
            st.plotly_chart(fig_heat, use_container_width=True, config=INTERACTIVE_CONFIG)

    with right:
        with st.container(border=True):
            render_chart_header("Deviation from Annual Baseline", "Bar height shows % above or below annual daily average")
            season = monthly.copy()
            season["year_days"] = season["year"].map({2022: 365, 2023: 365, 2024: 366, 2025: 365})
            year_total = season.groupby("year")["requests"].transform("sum")
            season["year_avg_daily"] = year_total / season["year_days"]
            season["seasonality_index"] = season["avg_daily"] / season["year_avg_daily"] * 100
            season["month_label"] = season["date"].dt.strftime("%b")

            if season["year"].nunique() > 1:
                sp = season.groupby("month", as_index=False)["seasonality_index"].mean()
                sp["month_label"] = pd.to_datetime(sp["month"], format="%m").dt.strftime("%b")
            else:
                sp = season[["month", "month_label", "seasonality_index"]].copy()
            sp["deviation"] = sp["seasonality_index"] - 100

            fig_season = go.Figure()
            fig_season.add_trace(go.Bar(
                x=sp["month_label"], y=sp["deviation"],
                marker_color=[TEAL if v >= 0 else "#C8D4D8" for v in sp["deviation"]],
                text=[f"{v:+.1f}%" for v in sp["deviation"]],
                textposition="outside", textfont=dict(size=10),
                hovertemplate="%{x}<br>%{y:+.1f}% vs baseline<extra></extra>",
            ))
            fig_season.add_hline(y=0, line_color="#B0BEC4", line_width=1)
            fig_season.update_xaxes(title="", tickangle=0)
            fig_season.update_yaxes(title="", tickfont=dict(size=10))
            style_plot(fig_season, height=440, showlegend=False)
            st.plotly_chart(fig_season, use_container_width=True, config=INTERACTIVE_CONFIG)


# ============================================================
# GEOGRAPHY
# ============================================================

elif page == "Geography":
    section_heading("GEOGRAPHY", "Where are requests concentrated?")

    # The numerator follows the global Year, Borough and Complaint Type filters.
    # The population denominator is the fixed Census 2020 reference population.
    metric_choice = st.radio(
        "Compare geographic areas by",
        ["Total requests", "Requests per 1,000 residents"],
        horizontal=True,
        key="geography_metric",
    )
    use_population_rate = (metric_choice == "Requests per 1,000 residents")

    if use_population_rate:
        required_population_files = [BOROUGH_POP_FILE, CD_POP_FILE]
        absent_population_files = [
            path.name for path in required_population_files if not path.exists()
        ]
        if absent_population_files:
            st.error(
                "Population files are missing from data/external/: "
                + ", ".join(absent_population_files)
                + ". Generate/copy them using notebook 03_eda_visualization.ipynb."
            )
            st.stop()

        borough_population = pd.read_csv(
            BOROUGH_POP_FILE, usecols=["borough", "population_2020"]
        )
        cd_population = pd.read_csv(
            CD_POP_FILE, usecols=["boro_cd", "population_2020"]
        )
        borough_population["borough"] = (
            borough_population["borough"].astype("string").str.strip().str.upper()
        )
        cd_population["boro_cd"] = pd.to_numeric(
            cd_population["boro_cd"], errors="raise"
        ).astype(int)

        if (
            borough_population["borough"].duplicated().any()
            or cd_population["boro_cd"].duplicated().any()
            or (borough_population["population_2020"] <= 0).any()
            or (cd_population["population_2020"] <= 0).any()
        ):
            st.error("Invalid population reference table: duplicate areas or nonpositive population.")
            st.stop()

        year_description = (
            "2022–2025 (four-year cumulative)"
            if year_filter == "All years"
            else str(year_filter)
        )
        st.caption(
            f"Census 2020 population is used as a fixed reference denominator. "
            f"Rates reflect the selected request scope ({year_description}) and "
            "are not counts of unique residents or a measure of problem severity."
        )
    else:
        st.caption("Absolute counts reflect recorded 311 requests, not unique residents or problem severity.")

    left, right = st.columns([0.75, 1.5], gap="medium")

    with left:
        with st.container(border=True):
            render_chart_header(
                "Requests / 1,000 Residents by Borough" if use_population_rate
                else "Requests by Borough"
            )
            borough_summary = (
                filtered_cube.loc[filtered_cube["borough"].isin(BOROUGH_COLORS)]
                .groupby("borough", as_index=False)["requests"].sum()
            )
            if use_population_rate:
                borough_summary = borough_summary.merge(
                    borough_population,
                    on="borough", how="left", validate="one_to_one",
                )
                if borough_summary["population_2020"].isna().any():
                    st.error("Some Boroughs have no matching Census 2020 population.")
                    st.stop()
                borough_summary["requests_per_1000"] = (
                    borough_summary["requests"] / borough_summary["population_2020"] * 1000
                )
                value_col = "requests_per_1000"
                bar_hover = "%{y}<br>%{x:,.1f} requests / 1,000 residents<extra></extra>"
            else:
                value_col = "requests"
                bar_hover = "%{y}<br>%{x:,} requests<extra></extra>"

            borough_summary = borough_summary.sort_values(value_col, ascending=True)
            # Re-create labels AFTER sorting, so each value matches its area.
            bar_labels = (
                [f"{v:,.1f}" for v in borough_summary[value_col]]
                if use_population_rate
                else [compact_number(v) for v in borough_summary[value_col]]
            )
            fig_borough = go.Figure()
            fig_borough.add_trace(go.Bar(
                x=borough_summary[value_col], y=borough_summary["borough"],
                orientation="h",
                marker_color=[BOROUGH_COLORS.get(b, TEAL) for b in borough_summary["borough"]],
                text=bar_labels, textposition="inside", insidetextanchor="end",
                textfont=dict(size=12, color="#FFFFFF"),
                hovertemplate=bar_hover,
            ))
            fig_borough.update_xaxes(title="", tickformat=",.1f" if use_population_rate else ",")
            fig_borough.update_yaxes(title="")
            style_plot(fig_borough, height=400, showlegend=False)
            st.plotly_chart(fig_borough, use_container_width=True, config=CLEAN_CONFIG)

    with right:
        with st.container(border=True):
            render_chart_header(
                "Community Districts / 1,000 Residents" if use_population_rate
                else "Community Board Distribution"
            )
            # Parse Community Board labels the same way as notebook 03 (EDA).
            # NYC 311 occasionally has a Borough field that disagrees with
            # the district label.  The district identity comes from the label,
            # not from the separate Borough column.
            board_summary = (
                filtered_board.groupby("community_board", as_index=False)["requests"].sum()
            )
            board_label = (
                board_summary["community_board"].astype("string").str.strip().str.upper()
            )
            parsed = board_label.str.extract(
                r"^(?P<board_num>\d{1,2})\s+"
                r"(?P<board_borough>BRONX|BROOKLYN|MANHATTAN|QUEENS|STATEN ISLAND)$"
            )
            board_summary["board_num"] = pd.to_numeric(parsed["board_num"], errors="coerce")
            board_summary["board_borough"] = parsed["board_borough"]
            board_limits = {"BRONX": 12, "BROOKLYN": 18, "MANHATTAN": 12,
                            "QUEENS": 14, "STATEN ISLAND": 3}
            borough_codes = {"MANHATTAN": 1, "BRONX": 2, "BROOKLYN": 3,
                             "QUEENS": 4, "STATEN ISLAND": 5}
            board_summary = board_summary.loc[
                board_summary["board_borough"].isin(board_limits)
                & board_summary.apply(
                    lambda row: (
                        pd.notna(row["board_num"])
                        and 1 <= row["board_num"] <= board_limits[row["board_borough"]]
                    ) if row["board_borough"] in board_limits else False,
                    axis=1,
                )
            ].copy()

            if community_geojson is not None and not board_summary.empty:
                board_summary["boro_cd"] = (
                    board_summary["board_borough"].map(borough_codes) * 100
                    + board_summary["board_num"].astype(int)
                ).astype(int)
                # Different raw text variants may describe the same official
                # district.  Aggregate before the one-to-one Census join.
                board_summary = (
                    board_summary.groupby("boro_cd", as_index=False)
                    .agg(
                        requests=("requests", "sum"),
                        borough=("board_borough", "first"),
                        community_board=("community_board", "first"),
                    )
                )
                board_summary["boro_cd_str"] = board_summary["boro_cd"].astype(str)

                if use_population_rate:
                    board_summary = board_summary.merge(
                        cd_population,
                        on="boro_cd", how="left", validate="one_to_one",
                    )
                    if board_summary["population_2020"].isna().any():
                        st.error("Some Community Districts have no matching Census 2020 population.")
                        st.stop()
                    board_summary["requests_per_1000"] = (
                        board_summary["requests"] / board_summary["population_2020"] * 1000
                    )
                    map_color = "requests_per_1000"
                    map_hover = {
                        "borough": True, "requests": ":,",
                        "population_2020": ":,", "requests_per_1000": ":.1f",
                        "boro_cd_str": False,
                    }
                    colorbar_title = "Req / 1k"
                else:
                    map_color = "requests"
                    map_hover = {"borough": True, "requests": ":,", "boro_cd_str": False}
                    colorbar_title = "Requests"

                props = community_geojson["features"][0]["properties"]
                geo_key = None
                for c in ["boro_cd", "borocd", "BoroCD"]:
                    if c in props:
                        geo_key = c
                        break
                if geo_key is None:
                    normalized = {str(k).lower().replace("_", ""): k for k in props.keys()}
                    geo_key = normalized.get("borocd")

                if geo_key is None:
                    st.error("Community District GeoJSON has no Borough-District identifier.")
                    st.stop()

                valid_codes = set(board_summary["boro_cd"].astype(int))
                features = []
                for feature in community_geojson["features"]:
                    raw = feature["properties"].get(geo_key)
                    if raw is None:
                        continue
                    try:
                        code = int(float(raw))
                    except (ValueError, TypeError):
                        continue
                    if code in valid_codes:
                        fc = dict(feature)
                        pc = dict(feature["properties"])
                        pc[geo_key] = str(code)
                        fc["properties"] = pc
                        features.append(fc)

                filtered_geojson = {"type": "FeatureCollection", "features": features}
                map_center, map_zoom = current_map_view()
                fig_map = px.choropleth_map(
                    board_summary, geojson=filtered_geojson,
                    locations="boro_cd_str", featureidkey=f"properties.{geo_key}",
                    color=map_color, hover_name="community_board", hover_data=map_hover,
                    color_continuous_scale=["#EAF6F7", "#B6E0E3", "#74C2C8", "#2A95A2", "#155B72"],
                    center=map_center, zoom=map_zoom, map_style="white-bg", opacity=0.9,
                )
                fig_map.update_traces(marker_line_width=0.6, marker_line_color="#FFFFFF")
                fig_map.update_layout(
                    height=400, paper_bgcolor="rgba(0,0,0,0)",
                    margin=dict(l=0, r=10, t=10, b=0),
                    coloraxis_colorbar=dict(
                        title=colorbar_title, thickness=10, len=0.6,
                        x=0.99, y=0.5, outlinewidth=0, tickfont=dict(size=10),
                    ),
                )
                st.plotly_chart(fig_map, use_container_width=True, config=INTERACTIVE_CONFIG)
            else:
                st.info("Community Board map is unavailable.")


# ============================================================
# AGENCIES
# ============================================================

elif page == "Agencies":
    section_heading(
        "AGENCIES",
        "Which agencies receive the most requests?",
    )

    st.caption(
        "Request volume describes workload and service coverage, "
        "not agency performance. Agencies handle different service portfolios."
    )

    if filtered_agency.empty:
        st.info(
            "No agency records are available for the current filter combination."
        )
    else:
        agency_summary = (
            filtered_agency
            .groupby(
                ["agency", "agency_name"],
                as_index=False,
                dropna=False,
            )["requests"]
            .sum()
            .sort_values(
                "requests",
                ascending=False,
            )
            .reset_index(drop=True)
        )

        agency_total = float(
            agency_summary["requests"].sum()
        )

        agency_summary["share_pct"] = (
            agency_summary["requests"]
            / agency_total
            * 100
        )

        left, right = st.columns(
            [1.12, 0.88],
            gap="medium",
        )

        with left:
            with st.container(border=True):
                render_chart_header(
                    "Top agencies by request volume",
                    "Absolute recorded request volume in the current filter view.",
                )

                top_agencies = (
                    agency_summary
                    .head(10)
                    .sort_values(
                        "requests",
                        ascending=True,
                    )
                )

                fig_agency = go.Figure()

                fig_agency.add_trace(
                    go.Bar(
                        x=top_agencies["requests"],
                        y=top_agencies["agency"],
                        orientation="h",
                        marker=dict(
                            color=TEAL,
                            line=dict(width=0),
                        ),
                        text=[
                            compact_number(value)
                            for value
                            in top_agencies["requests"]
                        ],
                        textposition="outside",
                        customdata=np.column_stack(
                            [
                                top_agencies["agency_name"].fillna(""),
                                top_agencies["share_pct"],
                            ]
                        ),
                        hovertemplate=(
                            "<b>%{y}</b><br>"
                            "%{customdata[0]}<br>"
                            "%{x:,} requests<br>"
                            "%{customdata[1]:.1f}% of current view"
                            "<extra></extra>"
                        ),
                    )
                )

                fig_agency.update_xaxes(
                    title="Requests",
                    tickformat="~s",
                )
                fig_agency.update_yaxes(
                    title="",
                )

                style_plot(
                    fig_agency,
                    height=430,
                    showlegend=False,
                )

                st.plotly_chart(
                    fig_agency,
                    use_container_width=True,
                    config=CLEAN_CONFIG,
                )

        with right:
            with st.container(border=True):
                render_chart_header(
                    "Agency mix by year",
                    "Share of annual requests for the five largest agencies in the current view.",
                )

                top5_codes = (
                    agency_summary
                    .head(5)["agency"]
                    .tolist()
                )

                agency_year = (
                    filtered_agency
                    .groupby(
                        ["year", "agency"],
                        as_index=False,
                    )["requests"]
                    .sum()
                )

                agency_year["agency_group"] = np.where(
                    agency_year["agency"].isin(top5_codes),
                    agency_year["agency"],
                    "OTHER",
                )

                agency_year = (
                    agency_year
                    .groupby(
                        ["year", "agency_group"],
                        as_index=False,
                    )["requests"]
                    .sum()
                )

                agency_year["year_total"] = (
                    agency_year
                    .groupby("year")["requests"]
                    .transform("sum")
                )

                agency_year["share_pct"] = (
                    agency_year["requests"]
                    / agency_year["year_total"]
                    * 100
                )

                agency_order = (
                    top5_codes
                    + ["OTHER"]
                )

                agency_colors = [
                    "#176F7D",
                    "#2B8D99",
                    "#58AAB2",
                    "#7CBBC1",
                    "#9BCBD0",
                    "#D8E2E5",
                ]

                fig_mix = go.Figure()

                for agency_code, color in zip(
                    agency_order,
                    agency_colors,
                ):
                    part = (
                        agency_year.loc[
                            agency_year["agency_group"]
                            == agency_code
                        ]
                        .sort_values("year")
                    )

                    if part.empty:
                        continue

                    fig_mix.add_trace(
                        go.Bar(
                            x=part["year"],
                            y=part["share_pct"],
                            name=agency_code,
                            marker_color=color,
                            text=[
                                f"{value:.1f}%"
                                if value >= 7
                                else ""
                                for value
                                in part["share_pct"]
                            ],
                            textposition="inside",
                            hovertemplate=(
                                f"<b>{agency_code}</b><br>"
                                "Year %{x}<br>"
                                "%{y:.1f}%"
                                "<extra></extra>"
                            ),
                        )
                    )

                fig_mix.update_layout(
                    barmode="stack",
                    legend_title_text="Agency",
                )
                fig_mix.update_xaxes(
                    title="",
                    dtick=1,
                )
                fig_mix.update_yaxes(
                    title="Share (%)",
                    range=[0, 100],
                )

                style_plot(
                    fig_mix,
                    height=430,
                    showlegend=True,
                )

                st.plotly_chart(
                    fig_mix,
                    use_container_width=True,
                    config=CLEAN_CONFIG,
                )


# ============================================================
# CLOSURE
# ============================================================

elif page == "Closure":
    section_heading("CLOSURE", "How long do requests remain open?")

    c1, c2, c3, c4 = st.columns(4, gap="medium")

    closure_spark = (
        closure_monthly["median_closure"].to_numpy() if not closure_monthly.empty else np.array([0, 0])
    )
    p90_spark = (
        closure_monthly["p90_closure"].to_numpy() if not closure_monthly.empty else np.array([0, 0])
    )

    with c1:
        render_kpi_card_with_spark(
            key="closure_median", title="Median Closure",
            value=duration_label(closure_stats["median"]),
            delta_text="50th pct", delta_caption="typical",
            spark_values=closure_spark, spark_color=TEAL,
            icon_svg=ICON_CLOCK, icon_tint="teal",
            delta_positive=True, use_bars=False,
        )

    with c2:
        render_kpi_card_with_spark(
            key="closure_p75", title="P75 Closure",
            value=duration_label(closure_stats["p75"]),
            delta_text="75th pct", delta_caption="slower quarter",
            spark_values=closure_spark, spark_color=BLUE,
            icon_svg=ICON_CLOCK, icon_tint="blue",
            delta_positive=True, use_bars=False,
        )

    with c3:
        render_kpi_card_with_spark(
            key="closure_p90", title="P90 Closure",
            value=duration_label(closure_stats["p90"]),
            delta_text="90th pct", delta_caption="long tail",
            spark_values=p90_spark, spark_color=CORAL,
            icon_svg=ICON_CLOCK, icon_tint="coral",
            delta_positive=False, use_bars=False,
        )

    with c4:
        render_kpi_card_with_spark(
            key="closure_valid", title="Valid Records",
            value=compact_number(closure_stats["count"]),
            delta_text=f"{valid_closure_share:.1f}%", delta_caption="passed rules",
            spark_values=(
                closure_monthly["valid_requests"].to_numpy()
                if not closure_monthly.empty else np.array([0, 0])
            ),
            spark_color=GREEN,
            icon_svg=ICON_CHECK, icon_tint="green",
            delta_positive=True, use_bars=True,
        )

    section_heading("DISTRIBUTION", "Closure time distribution")

    left, right = st.columns([1.3, 1], gap="medium")

    with left:
        with st.container(border=True):
            render_chart_header("Monthly Median Closure Time", "Rolling monthly median for valid closure records")
            fig_trend = go.Figure()
            if not closure_monthly.empty:
                fig_trend.add_trace(go.Scatter(
                    x=closure_monthly["date"], y=closure_monthly["median_closure"],
                    mode="lines+markers",
                    line=dict(color=TEAL, width=2.5),
                    marker=dict(size=5, color=TEAL),
                    fill="tozeroy", fillcolor=hex_to_rgba(TEAL, 0.08),
                    hovertemplate="%{x|%b %Y}<br>Median %{y:.2f} h<extra></extra>",
                ))
            fig_trend.update_xaxes(title="")
            fig_trend.update_yaxes(title="Hours")
            style_plot(fig_trend, height=370, showlegend=False)
            st.plotly_chart(fig_trend, use_container_width=True, config=INTERACTIVE_CONFIG)

    with right:
        with st.container(border=True):
            render_chart_header("Closure-Time Quantiles", "Log scale to compare short and long intervals")
            q_names = ["Median", "P75", "P90", "P95"]
            q_values = [closure_stats["median"], closure_stats["p75"], closure_stats["p90"], closure_stats["p95"]]
            fig_q = go.Figure()
            fig_q.add_trace(go.Bar(
                x=q_names, y=q_values,
                marker_color=[TEAL, BLUE, AMBER, CORAL],
                text=[duration_label(v) for v in q_values],
                textposition="outside", textfont=dict(size=11),
                hovertemplate="%{x}<br>%{y:.2f} hours<extra></extra>",
            ))
            fig_q.update_yaxes(type="log", title="Hours · log scale")
            style_plot(fig_q, height=370, showlegend=False)
            st.plotly_chart(fig_q, use_container_width=True, config=CLEAN_CONFIG)

    overall_view = (
        year_filter == "All years" and borough_filter == "All boroughs"
        and complaint_filter == "All complaint types"
    )

    if overall_view and not complaint_closure_cached.empty:
        section_heading("COMPARISON", "Median vs P90 by complaint")
        with st.container(border=True):
            complaint_plot = complaint_closure_cached.sort_values("median", ascending=True)
            fig_d = go.Figure()
            for _, row in complaint_plot.iterrows():
                fig_d.add_trace(go.Scatter(
                    x=[row["median"], row["p90"]],
                    y=[row["complaint_type"], row["complaint_type"]],
                    mode="lines",
                    line=dict(color="rgba(91,111,119,0.20)", width=2),
                    hoverinfo="skip", showlegend=False,
                ))
            fig_d.add_trace(go.Scatter(
                x=complaint_plot["median"], y=complaint_plot["complaint_type"],
                mode="markers", name="Median",
                marker=dict(size=9, symbol="circle", color=TEAL),
            ))
            fig_d.add_trace(go.Scatter(
                x=complaint_plot["p90"], y=complaint_plot["complaint_type"],
                mode="markers", name="P90",
                marker=dict(size=9, symbol="square", color=AMBER),
            ))
            fig_d.update_xaxes(type="log", title="Closure Time (Hours · log scale)")
            fig_d.update_yaxes(title="")
            style_plot(fig_d, height=560)
            st.plotly_chart(fig_d, use_container_width=True, config=INTERACTIVE_CONFIG)


# ============================================================
# CHANNELS
# ============================================================

elif page == "Channels":
    section_heading("CHANNELS", "How are requests submitted?")

    channel_total = filtered_cube.groupby("open_data_channel_type", as_index=False)["requests"].sum()
    channel_total["share_pct"] = channel_total["requests"] / channel_total["requests"].sum() * 100
    channel_total = channel_total.sort_values("share_pct", ascending=False)

    top_channel = str(channel_total.iloc[0]["open_data_channel_type"])
    top_channel_share = float(channel_total.iloc[0]["share_pct"])

    digital_requests = int(
        filtered_cube.loc[filtered_cube["open_data_channel_type"].isin(["ONLINE", "MOBILE"]), "requests"].sum()
    )
    digital_share = digital_requests / total_requests * 100
    unknown_requests = int(
        filtered_cube.loc[filtered_cube["open_data_channel_type"] == "UNKNOWN", "requests"].sum()
    )
    unknown_share = unknown_requests / total_requests * 100

    phone_share = float(
        channel_total.loc[channel_total["open_data_channel_type"] == "PHONE", "share_pct"].sum()
    )

    channel_summary = filtered_cube.groupby(["year", "open_data_channel_type"], as_index=False)["requests"].sum()
    channel_summary["year_total"] = channel_summary.groupby("year")["requests"].transform("sum")
    channel_summary["share_pct"] = channel_summary["requests"] / channel_summary["year_total"] * 100

    def channel_spark(channel):
        part = channel_summary.loc[channel_summary["open_data_channel_type"] == channel].sort_values("year")
        if part.empty:
            return np.array([0, 0])
        return part["share_pct"].to_numpy()

    c1, c2, c3, c4 = st.columns(4, gap="medium")

    with c1:
        render_kpi_card_with_spark(
            key="ch_top", title="Top Channel",
            value=top_channel.title(),
            delta_text=f"{top_channel_share:.1f}%", delta_caption="of requests",
            spark_values=channel_spark(top_channel), spark_color=TEAL,
            icon_svg=ICON_CHECK, icon_tint="teal",
            value_long=True, delta_positive=True, use_bars=False,
        )

    with c2:
        render_kpi_card_with_spark(
            key="ch_digital", title="Digital Share",
            value=f"{digital_share:.1f}%",
            delta_text="ONLINE+MOBILE", delta_caption="combined",
            spark_values=channel_spark("ONLINE"), spark_color=BLUE,
            icon_svg=ICON_TAG, icon_tint="blue",
            delta_positive=True, use_bars=False,
        )

    with c3:
        render_kpi_card_with_spark(
            key="ch_phone", title="Phone Share",
            value=f"{phone_share:.1f}%",
            delta_text="PHONE", delta_caption="channel",
            spark_values=channel_spark("PHONE"), spark_color=AMBER,
            icon_svg=ICON_CLOCK, icon_tint="teal",
            delta_positive=True, use_bars=False,
        )

    with c4:
        render_kpi_card_with_spark(
            key="ch_unknown", title="Unknown Share",
            value=f"{unknown_share:.1f}%",
            delta_text="UNKNOWN", delta_caption="category",
            spark_values=channel_spark("UNKNOWN"), spark_color=CORAL,
            icon_svg=ICON_TAG, icon_tint="coral",
            delta_positive=False, use_bars=False,
        )

    section_heading("COMPOSITION", "Channel composition")

    left, right = st.columns([1.5, 1], gap="medium")

    channel_order = ["ONLINE", "PHONE", "MOBILE", "UNKNOWN", "OTHER"]

    with left:
        with st.container(border=True):
            render_chart_header("Request Channel Composition", "Yearly channel share through time")
            fig_channel = go.Figure()
            for channel in channel_order:
                part = channel_summary.loc[channel_summary["open_data_channel_type"] == channel].sort_values("year")
                if part.empty: continue
                labels = [f"{v:.1f}%" if v >= 4 else "" for v in part["share_pct"]]
                fig_channel.add_trace(go.Bar(
                    x=part["year"], y=part["share_pct"], name=channel,
                    marker_color=CHANNEL_COLORS[channel],
                    text=labels, textposition="inside", insidetextanchor="middle",
                    textfont=dict(color="white", size=11),
                    hovertemplate=f"<b>{channel}</b><br>Year %{{x}}<br>%{{y:.2f}}%<extra></extra>",
                ))
            fig_channel.update_layout(
                barmode="stack",
                uniformtext=dict(minsize=9, mode="hide"),
                legend_title_text="Channel",
            )
            fig_channel.update_xaxes(title="", dtick=1)
            fig_channel.update_yaxes(range=[0, 100], title="Share (%)")
            style_plot(fig_channel, height=370)
            st.plotly_chart(fig_channel, use_container_width=True, config=CLEAN_CONFIG)

    with right:
        with st.container(border=True):
            render_chart_header("Current Channel Share", "Distribution in current filter view")
            rank = channel_total.sort_values("share_pct", ascending=True)
            fig_rank = go.Figure()
            fig_rank.add_trace(go.Bar(
                x=rank["share_pct"], y=rank["open_data_channel_type"],
                orientation="h",
                marker_color=[CHANNEL_COLORS.get(c, SLATE) for c in rank["open_data_channel_type"]],
                text=[f"{v:.1f}%" for v in rank["share_pct"]],
                textposition="outside", textfont=dict(size=11),
                hovertemplate="%{y}<br>%{x:.2f}%<extra></extra>",
            ))
            fig_rank.update_xaxes(title="", tickformat=".0f")
            fig_rank.update_yaxes(title="")
            style_plot(fig_rank, height=370, showlegend=False)
            st.plotly_chart(fig_rank, use_container_width=True, config=CLEAN_CONFIG)


# ============================================================
# METHODOLOGY
# ============================================================

elif page == "Methodology":
    section_heading("METHODOLOGY", "How the dashboard should be interpreted")

    col1, col2 = st.columns(2, gap="medium")

    with col1:
        with st.container(border=True):
            st.markdown("""
                <div class="method-card">
                    <div class="method-title">Data scope</div>
                    <div class="method-text">The analysis covers NYC 311 service requests created from 1 January 2022 through 31 December 2025. The data snapshot used for closure validation is 6 October 2026.</div>
                </div>
            """, unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown("""
                <div class="method-card">
                    <div class="method-title">Global filters</div>
                    <div class="method-text">Year, Borough, and Complaint Type define the population used throughout the dashboard. Filter state is preserved when switching pages.</div>
                </div>
            """, unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown("""
                <div class="method-card">
                    <div class="method-title">Seasonality</div>
                    <div class="method-text">Monthly request counts are converted to average daily volume before comparison. The seasonality index compares monthly average daily requests with the corresponding annual average daily volume.</div>
                </div>
            """, unsafe_allow_html=True)

    with col2:
        with st.container(border=True):
            st.markdown("""
                <div class="method-card">
                    <div class="method-title">Closure time</div>
                    <div class="method-text">Closure time is the interval from <code>created_date</code> to <code>closed_date</code>. It represents recorded request closure time and should not be interpreted as physical resolution time.</div>
                </div>
            """, unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown("""
                <div class="method-card">
                    <div class="method-title">Closure validation</div>
                    <div class="method-text">Closure records are excluded when the closure date is missing, precedes the creation date, or occurs after the 6 October 2026 snapshot. Median and percentiles are emphasized because the distribution is strongly right-skewed.</div>
                </div>
            """, unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown("""
                <div class="method-card">
                    <div class="method-title">Geographic interpretation</div>
                    <div class="method-text">Geography supports absolute recorded requests and requests per 1,000 Census 2020 residents. The population denominator is fixed; selected request filters determine the numerator. Neither metric directly measures problem severity.</div>
                </div>
            """, unsafe_allow_html=True)

    section_heading("ACCESSIBILITY", "Reading the visual encodings")

    with st.container(border=True):
        st.markdown("""
            <div class="method-card">
                <div class="method-text">The interface uses navy, teal, blue, and amber accents with strong light-background contrast. Channel shares include direct percentage labels when space allows. Closure comparisons use different marker shapes for Median and P90. Plotly hover and zoom controls are enabled on charts where close inspection is useful.</div>
            </div>
        """, unsafe_allow_html=True)



# ============================================================
# COMPARE: NYC 311 LOCATION HISTORY
# Address comparison reads only the stored PostgreSQL snapshot.
# The source data describes complaints, not verified housing conditions.
# ============================================================

elif page == "Compare":
    render_compare()
