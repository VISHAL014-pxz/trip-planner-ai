"""SmartTrip AI — Main Streamlit application entrypoint."""

from __future__ import annotations

import streamlit as st

from components.dashboard import render_dashboard
from components.history_view import render_history_view
from components.landing import render_landing_page
from components.planner_form import render_planner_form
from components.styles import inject_global_css
from config import SUPPORTED_GEMINI_MODELS, load_config
from database.db import TripDatabase
from services.gemini_service import GeminiService

PAGES = ["Home", "Plan Trip", "Trip Dashboard", "Trip History"]


def main() -> None:
    st.set_page_config(
        page_title="SmartTrip AI — Agentic Travel Planner",
        page_icon="🧭",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_global_css()

    if "current_page" not in st.session_state or st.session_state["current_page"] not in PAGES:
        st.session_state["current_page"] = "Home"

    base_config = load_config()
    if "session_gemini_model" not in st.session_state:
        st.session_state["session_gemini_model"] = base_config.gemini_model

    with st.sidebar:
        st.markdown(
            """
            <div style="padding:0.25rem 0 0.65rem 0;">
                <div style="font-size:1.25rem;font-weight:700;letter-spacing:-0.01em;color:#FFFFFF;">
                    SmartTrip <span style="color:#2DD4BF;">AI</span>
                </div>
                <div style="font-size:0.75rem;color:#94A3B8;margin-top:0.15rem;">
                    Travel Intelligence Workspace
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("### Workspace")
        for page in PAGES:
            is_active = st.session_state["current_page"] == page
            if st.button(
                page,
                key=f"nav_{page}",
                type="primary" if is_active else "secondary",
                width="stretch",
            ):
                st.session_state["current_page"] = page
                st.rerun()

        st.divider()
        st.markdown("### Gemini API Settings")

        discovered_models: list[str] = st.session_state.get("discovered_gemini_models", [])
        model_choices = list(
            dict.fromkeys(
                [
                    st.session_state["session_gemini_model"],
                    *discovered_models,
                    base_config.gemini_model,
                    *SUPPORTED_GEMINI_MODELS,
                ]
            )
        )
        selected_model = st.selectbox(
            "Gemini Model",
            options=model_choices,
            index=model_choices.index(st.session_state["session_gemini_model"])
            if st.session_state["session_gemini_model"] in model_choices
            else 0,
        )
        st.session_state["session_gemini_model"] = selected_model

        override_key = st.text_input(
            "Session API Key Override (Optional)",
            value=st.session_state.get("session_gemini_key", ""),
            type="password",
            help="Recommended: set GEMINI_API_KEY in `.env`. Use this field only for a temporary session override.",
        )
        st.session_state["session_gemini_key"] = override_key.strip()

        active_config = load_config(
            override_api_key=st.session_state["session_gemini_key"] or None,
            override_model=selected_model,
        )

        if st.session_state["session_gemini_key"]:
            st.success("API Key: Session override active", icon="🔑")
        elif active_config.has_valid_api_key_format:
            st.success("API Key: Loaded from `.env`", icon="✅")
        else:
            st.warning("API Key: Missing in `.env`", icon="⚠️")

        if st.button("Test Gemini Connection", width="stretch", icon="🔌"):
            svc = GeminiService(api_key=active_config.gemini_api_key, model=active_config.gemini_model)
            with st.spinner("Testing Gemini API & checking available models..."):
                ok, msg, resolved_model, available = svc.test_connection_detailed()
            if available:
                st.session_state["discovered_gemini_models"] = available
            if ok and resolved_model and resolved_model != selected_model:
                st.session_state["session_gemini_model"] = resolved_model
                st.session_state["last_connection_status"] = (True, msg)
                st.rerun()
            elif ok:
                st.session_state["last_connection_status"] = (True, msg)
                if available and available != discovered_models:
                    st.rerun()
            else:
                st.session_state["last_connection_status"] = (False, msg)

        last_status = st.session_state.get("last_connection_status")
        if last_status:
            ok_flag, status_msg = last_status
            if ok_flag:
                st.success(status_msg)
            else:
                st.error(status_msg)

        st.divider()
        st.caption("All prices shown in SmartTrip AI are AI-generated INR estimates for planning purposes only.")

    db = TripDatabase(active_config.database_path)

    current = st.session_state["current_page"]
    if current == "Home":
        render_landing_page(db)
    elif current == "Plan Trip":
        render_planner_form(active_config, db)
    elif current == "Trip Dashboard":
        render_dashboard(db)
    elif current == "Trip History":
        render_history_view(db)


if __name__ == "__main__":
    main()
