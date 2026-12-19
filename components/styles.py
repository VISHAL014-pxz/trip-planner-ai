"""Reusable formatting helpers and enterprise-grade UI styling for SmartTrip AI."""

from __future__ import annotations

import html

import streamlit as st


def format_inr(amount: float) -> str:
    """Format currency in authentic Indian numbering with rupee symbol (e.g., ₹1,25,000)."""
    rounded = int(round(amount))
    negative = rounded < 0
    s = str(abs(rounded))
    if len(s) <= 3:
        formatted = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        groups: list[str] = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted = ",".join(groups) + "," + last3
    return f"{'-' if negative else ''}₹{formatted}"


def esc(text: str) -> str:
    """HTML-escape text before embedding inside custom HTML blocks."""
    return html.escape(str(text or ""), quote=True)


def status_badge_html(status: str) -> str:
    """Return an understated corporate pill badge for coordinator/budget statuses."""
    lower = status.lower()
    if "optimized" in lower:
        bg, fg, border = "#F0FDFA", "#0F766E", "#99F6E4"
    elif "approved" in lower or "completed" in lower:
        bg, fg, border = "#ECFDF5", "#047857", "#A7F3D0"
    elif "advisory" in lower or "warning" in lower or "revision" in lower:
        bg, fg, border = "#FFFBEB", "#B45309", "#FDE68A"
    else:
        bg, fg, border = "#FEF2F2", "#B91C1C", "#FECACA"

    return (
        f'<span style="display:inline-block;padding:0.22rem 0.65rem;border-radius:6px;'
        f'font-size:0.76rem;font-weight:600;letter-spacing:0.01em;background:{bg};color:{fg};'
        f'border:1px solid {border};">{esc(status)}</span>'
    )


def period_style(period: str) -> tuple[str, str, str]:
    """Return restrained `(accent_border, pill_bg, pill_fg)` per time block."""
    lower = period.strip().lower()
    if "morning" in lower:
        return "#0F766E", "#F0FDFA", "#0F766E"
    if "afternoon" in lower:
        return "#1E40AF", "#EFF6FF", "#1E40AF"
    if "evening" in lower or "night" in lower:
        return "#334155", "#F1F5F9", "#334155"
    return "#0284C7", "#F0F9FF", "#0369A1"


def inject_global_css() -> None:
    """Inject crisp, executive SaaS styling for SmartTrip AI."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }

        /* Clean Enterprise Canvas */
        [data-testid="stAppViewContainer"] {
            background-color: #F8FAFC;
        }

        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            max-width: 1240px;
        }

        /* Executive Slate Sidebar */
        [data-testid="stSidebar"] {
            background-color: #0F172A;
            border-right: 1px solid #1E293B;
        }
        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3,
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
            color: #CBD5E1 !important;
        }
        [data-testid="stSidebar"] hr {
            border-color: #1E293B !important;
        }
        [data-testid="stSidebar"] input,
        [data-testid="stSidebar"] [data-baseweb="select"] > div {
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            border-radius: 8px !important;
            border: 1px solid #334155 !important;
        }
        [data-testid="stSidebar"] [data-testid="stAlert"] p {
            color: inherit !important;
        }
        [data-testid="stSidebar"] button[kind="secondary"] {
            background-color: transparent !important;
            color: #CBD5E1 !important;
            border: 1px solid #334155 !important;
            border-radius: 8px !important;
            font-weight: 500 !important;
            transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;
        }
        [data-testid="stSidebar"] button[kind="secondary"]:hover {
            background-color: #1E293B !important;
            border-color: #475569 !important;
            color: #FFFFFF !important;
        }
        [data-testid="stSidebar"] button[kind="primary"] {
            background-color: #0F766E !important;
            border: 1px solid #14B8A6 !important;
            border-radius: 8px !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }

        /* Clean Primary & Secondary Buttons in Main Area */
        [data-testid="stMain"] button[kind="primary"],
        [data-testid="stMain"] [data-testid="stFormSubmitButton"] button {
            background-color: #0F766E !important;
            border: 1px solid #0F766E !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
            border-radius: 8px !important;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
            transition: background-color 0.15s ease, box-shadow 0.15s ease;
        }
        [data-testid="stMain"] button[kind="primary"]:hover,
        [data-testid="stMain"] [data-testid="stFormSubmitButton"] button:hover {
            background-color: #115E59 !important;
            border-color: #115E59 !important;
            box-shadow: 0 4px 10px rgba(15, 118, 110, 0.18);
        }
        [data-testid="stMain"] button[kind="secondary"],
        [data-testid="stMain"] [data-testid="stDownloadButton"] button {
            background-color: #FFFFFF !important;
            border: 1px solid #CBD5E1 !important;
            color: #1E293B !important;
            font-weight: 600 !important;
            border-radius: 8px !important;
            transition: border-color 0.15s ease, background-color 0.15s ease;
        }
        [data-testid="stMain"] button[kind="secondary"]:hover,
        [data-testid="stMain"] [data-testid="stDownloadButton"] button:hover {
            border-color: #0F766E !important;
            color: #0F766E !important;
            background-color: #F0FDFA !important;
        }

        /* Structured Metric Cards */
        [data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.9rem 1.05rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        [data-testid="stMetricLabel"] {
            font-weight: 600 !important;
            color: #64748B !important;
            font-size: 0.78rem !important;
            text-transform: uppercase;
            letter-spacing: 0.03em;
        }
        [data-testid="stMetricValue"] {
            font-weight: 700 !important;
            color: #0F172A !important;
            font-variant-numeric: tabular-nums;
        }

        /* Bordered Containers */
        [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF;
            border-radius: 10px !important;
            border-color: #E2E8F0 !important;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }

        /* Clean Segmented Tabs */
        [data-baseweb="tab-list"] {
            gap: 0.3rem;
            background-color: #FFFFFF;
            padding: 0.3rem;
            border-radius: 10px;
            border: 1px solid #E2E8F0;
        }
        [data-baseweb="tab"] {
            border-radius: 7px !important;
            padding: 0.45rem 0.9rem !important;
            font-weight: 600 !important;
            font-size: 0.88rem !important;
            color: #475569 !important;
        }
        [aria-selected="true"][data-baseweb="tab"] {
            background-color: #0F172A !important;
            color: #FFFFFF !important;
        }

        /* Executive Hero Header */
        .st-hero {
            background: linear-gradient(135deg, #0F172A 0%, #1E293B 65%, #115E59 100%);
            color: #F8FAFC;
            padding: 2rem 2.2rem;
            border-radius: 12px;
            border: 1px solid #334155;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.10);
            margin-bottom: 1.35rem;
        }
        .st-hero-kicker {
            display: inline-block;
            background: rgba(20, 184, 166, 0.14);
            color: #5EEAD4;
            border: 1px solid rgba(94, 234, 212, 0.35);
            padding: 0.22rem 0.65rem;
            border-radius: 6px;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            margin-bottom: 0.75rem;
        }
        .st-hero h1 {
            color: #FFFFFF;
            margin: 0 0 0.5rem 0;
            font-size: 1.95rem;
            line-height: 1.22;
            font-weight: 700;
            letter-spacing: -0.02em;
        }
        .st-hero p {
            color: #CBD5E1;
            font-size: 0.98rem;
            line-height: 1.55;
            margin: 0;
            max-width: 780px;
        }

        /* Architecture Step Cards */
        .st-agent-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-top: 3px solid #0F766E;
            border-radius: 10px;
            padding: 1rem 1.05rem;
            height: 100%;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        .st-agent-step {
            display: inline-block;
            background: #F1F5F9;
            color: #0F172A;
            border: 1px solid #E2E8F0;
            padding: 0.12rem 0.48rem;
            border-radius: 5px;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            margin-bottom: 0.5rem;
        }
        .st-agent-title {
            font-weight: 700;
            font-size: 0.94rem;
            color: #0F172A;
            margin-bottom: 0.35rem;
        }
        .st-agent-desc {
            font-size: 0.82rem;
            color: #475569;
            line-height: 1.48;
        }

        /* Clean Stop Cards */
        .st-stop-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.95rem 1.15rem;
            margin-bottom: 0.7rem;
        }
        .st-stop-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.5rem;
            margin-bottom: 0.4rem;
        }
        .st-stop-time {
            font-size: 0.76rem;
            font-weight: 600;
            padding: 0.18rem 0.55rem;
            border-radius: 6px;
        }
        .st-stop-cost {
            font-size: 0.76rem;
            font-weight: 600;
            color: #334155;
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            padding: 0.18rem 0.55rem;
            border-radius: 6px;
        }

        /* Executive Trip Summary Banner */
        .st-trip-banner {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #0F766E;
            border-radius: 10px;
            padding: 1.25rem 1.45rem;
            margin-bottom: 1rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
        }
        .st-muted {
            color: #64748B;
            font-size: 0.86rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
