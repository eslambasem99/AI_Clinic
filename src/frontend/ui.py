"""Professional Streamlit chat interface for the AI Clinic API."""

import os
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import requests
import streamlit as st


API_URL = os.getenv(
    "AI_CLINIC_API_URL", "http://127.0.0.1:8000/api/v1/send_message"
)
REQUEST_TIMEOUT_SECONDS = 60


def render_dashboard_view() -> None:
    """Load the local dashboard by path to avoid an import-name collision."""
    dashboard_path = Path(__file__).with_name("dashboard.py")
    module_spec = spec_from_file_location("ai_clinic_dashboard", dashboard_path)
    if module_spec is None or module_spec.loader is None:
        st.error("The clinic dashboard could not be loaded.")
        return

    dashboard_module = module_from_spec(module_spec)
    module_spec.loader.exec_module(dashboard_module)
    dashboard_module.render_dashboard()


def start_new_chat() -> None:
    """Start a conversation without a Gemini interaction history."""
    st.session_state.interaction_id = None
    st.session_state.messages = []


def initialize_session() -> None:
    if "interaction_id" not in st.session_state:
        st.session_state.interaction_id = None
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "current_view" not in st.session_state:
        st.session_state.current_view = "chat"


def inject_styles() -> None:
    """Apply the clinic visual system without changing app functionality."""
    st.markdown(
        """
        <style>
            :root {
                --clinic-navy: #0b2d4d;
                --clinic-blue: #136b9c;
                --clinic-teal: #159a9c;
                --clinic-mint: #e9f8f6;
                --clinic-surface: #ffffff;
                --clinic-background: #f4f8fb;
                --clinic-text: #17324d;
                --clinic-muted: #698096;
                --clinic-border: #dce8f0;
            }

            .stApp {
                background:
                    radial-gradient(circle at top right, #dff5f2 0, transparent 28rem),
                    linear-gradient(180deg, #f8fbfd 0%, var(--clinic-background) 100%);
                color: var(--clinic-text);
            }

            .block-container {
                max-width: 980px;
                padding-top: 2.25rem;
                padding-bottom: 7rem;
            }

            [data-testid="stSidebar"] {
                background: linear-gradient(180deg, #082842 0%, #0d466f 100%);
                border-right: 1px solid rgba(255, 255, 255, 0.08);
            }

            [data-testid="stSidebar"] * {
                color: #eff8ff;
            }

            [data-testid="stSidebar"] .stButton > button {
                background: rgba(255, 255, 255, 0.1);
                border: 1px solid rgba(255, 255, 255, 0.18);
                color: #ffffff;
                border-radius: 10px;
                font-weight: 600;
                transition: all 0.2s ease;
            }

            [data-testid="stSidebar"] .stButton > button:hover {
                background: rgba(255, 255, 255, 0.18);
                border-color: rgba(255, 255, 255, 0.4);
                transform: translateY(-1px);
            }

            .clinic-hero {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 1.5rem;
                padding: 1.65rem 1.8rem;
                margin-bottom: 1.5rem;
                border: 1px solid var(--clinic-border);
                border-radius: 18px;
                background: rgba(255, 255, 255, 0.82);
                box-shadow: 0 14px 36px rgba(23, 69, 101, 0.08);
            }

            .clinic-eyebrow {
                margin: 0 0 0.35rem;
                color: var(--clinic-teal);
                font-size: 0.72rem;
                font-weight: 800;
                letter-spacing: 0.15em;
            }

            .clinic-hero h1 {
                margin: 0;
                color: var(--clinic-navy);
                font-size: 1.9rem;
                font-weight: 750;
                letter-spacing: -0.03em;
            }

            .clinic-hero p {
                margin: 0.45rem 0 0;
                color: var(--clinic-muted);
                font-size: 0.96rem;
            }

            .clinic-online {
                display: inline-flex;
                align-items: center;
                gap: 0.45rem;
                flex-shrink: 0;
                padding: 0.55rem 0.75rem;
                color: #087871;
                background: var(--clinic-mint);
                border: 1px solid #c6ebe5;
                border-radius: 999px;
                font-size: 0.78rem;
                font-weight: 700;
            }

            .clinic-online::before {
                content: "";
                width: 0.5rem;
                height: 0.5rem;
                border-radius: 50%;
                background: #18a38c;
                box-shadow: 0 0 0 3px rgba(24, 163, 140, 0.12);
            }

            .clinic-welcome {
                padding: 1.35rem 1.5rem;
                margin: 0.5rem 0 1rem;
                background: rgba(255, 255, 255, 0.7);
                border: 1px solid var(--clinic-border);
                border-radius: 16px;
            }

            .clinic-welcome h2 {
                margin: 0;
                color: var(--clinic-navy);
                font-size: 1.15rem;
            }

            .clinic-welcome p {
                margin: 0.45rem 0 0;
                color: var(--clinic-muted);
            }

            .clinic-feature {
                min-height: 105px;
                padding: 1rem;
                border: 1px solid var(--clinic-border);
                border-radius: 14px;
                background: rgba(255, 255, 255, 0.8);
            }

            .clinic-feature-icon {
                color: var(--clinic-teal);
                font-size: 1.15rem;
            }

            .clinic-feature strong {
                display: block;
                margin-top: 0.4rem;
                color: var(--clinic-navy);
                font-size: 0.9rem;
            }

            .clinic-feature span {
                display: block;
                margin-top: 0.25rem;
                color: var(--clinic-muted);
                font-size: 0.78rem;
                line-height: 1.45;
            }

            [data-testid="stChatMessage"] {
                padding: 0.2rem 0;
                background: transparent;
            }

            [data-testid="stChatMessageContent"] {
                border: 1px solid var(--clinic-border);
                border-radius: 14px;
                background: rgba(255, 255, 255, 0.92);
                box-shadow: 0 5px 18px rgba(24, 61, 92, 0.05);
            }

            [data-testid="stChatMessage"][data-testid="stChatMessage"]:has(
                [data-testid="chatAvatarIcon-user"]
            ) [data-testid="stChatMessageContent"] {
                background: #eaf5fb;
                border-color: #cde4f1;
            }

            [data-testid="stChatInput"] {
                background: transparent;
            }

            [data-testid="stChatInput"] > div {
                border: 1px solid #cbdde8;
                border-radius: 14px;
                background: #ffffff;
                box-shadow: 0 10px 28px rgba(15, 64, 97, 0.1);
            }

            [data-testid="stChatInput"] textarea {
                color: var(--clinic-text);
            }

            .sidebar-brand {
                padding: 0.7rem 0 1.25rem;
            }

            .sidebar-brand-mark {
                display: inline-flex;
                align-items: center;
                justify-content: center;
                width: 2.25rem;
                height: 2.25rem;
                margin-bottom: 0.8rem;
                color: #ffffff;
                background: linear-gradient(135deg, #20b6ac, #4cc7dd);
                border-radius: 10px;
                font-size: 1.15rem;
                font-weight: 800;
            }

            .sidebar-brand h2 {
                margin: 0;
                color: #ffffff;
                font-size: 1.05rem;
            }

            .sidebar-brand p {
                margin: 0.3rem 0 0;
                color: #b9d2e3;
                font-size: 0.78rem;
            }

            .sidebar-session {
                margin: 0.4rem 0 1rem;
                padding: 0.8rem;
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 11px;
                background: rgba(255, 255, 255, 0.06);
            }

            .sidebar-session-label {
                color: #abc8db;
                font-size: 0.68rem;
                font-weight: 700;
                letter-spacing: 0.08em;
            }

            .sidebar-session-value {
                margin-top: 0.28rem;
                color: #ffffff;
                font-size: 0.82rem;
                font-weight: 600;
            }

            .sidebar-help {
                position: fixed;
                bottom: 1.5rem;
                max-width: 15rem;
                color: #a9c6d9 !important;
                font-size: 0.75rem;
                line-height: 1.5;
            }

            @media (max-width: 640px) {
                .block-container {
                    padding: 1rem 1rem 6.5rem;
                }

                .clinic-hero {
                    align-items: flex-start;
                    flex-direction: column;
                    padding: 1.3rem;
                }
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def get_clinic_response(message: str) -> str:
    """Send a message and, when available, its Gemini interaction ID."""
    params = {"message": message}
    if st.session_state.interaction_id:
        params["interaction_id"] = st.session_state.interaction_id

    response = requests.post(
        API_URL,
        params=params,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    payload = response.json()
    returned_interaction_id = payload.get("interaction_id")
    if returned_interaction_id:
        st.session_state.interaction_id = returned_interaction_id

    return payload.get("response", "I couldn't generate a response just now.")


def get_session_label() -> str:
    """Display a compact session reference without exposing the full identifier."""
    interaction_id = st.session_state.interaction_id
    if not interaction_id:
        return "New conversation"
    return f"Active · {interaction_id[:8]}…{interaction_id[-4:]}"


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown(
            """
            <div class="sidebar-brand">
                <div class="sidebar-brand-mark">✚</div>
                <h2>AI Clinic</h2>
                <p>Dr. Mohamed Elsenity Clinic</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            f"""
            <div class="sidebar-session">
                <div class="sidebar-session-label">CHAT SESSION</div>
                <div class="sidebar-session-value">{get_session_label()}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button("Open dashboard", use_container_width=True):
            st.session_state.current_view = "dashboard"
            st.rerun()
        st.button("Start new chat", on_click=start_new_chat, use_container_width=True)

        st.markdown(
            """
            <div class="sidebar-help">
                For emergencies, contact your local emergency service directly.
                This assistant does not replace medical advice from a doctor.
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_welcome() -> None:
    st.markdown(
        """
        <div class="clinic-welcome">
            <h2>How can we help today?</h2>
            <p>Ask about the clinic, available appointments, or preparation for your visit.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    first, second, third = st.columns(3)
    with first:
        st.markdown(
            """
            <div class="clinic-feature">
                <div class="clinic-feature-icon">◷</div>
                <strong>Clinic information</strong>
                <span>Working hours, location, services, and policies.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with second:
        st.markdown(
            """
            <div class="clinic-feature">
                <div class="clinic-feature-icon">▣</div>
                <strong>Book a visit</strong>
                <span>Check availability and arrange your appointment.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with third:
        st.markdown(
            """
            <div class="clinic-feature">
                <div class="clinic-feature-icon">✦</div>
                <strong>Helpful guidance</strong>
                <span>Get clear answers before you arrive at the clinic.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_chat() -> None:
    render_sidebar()
    st.markdown(
        """
        <div class="clinic-hero">
            <div>
                <div class="clinic-eyebrow">DR. MOHAMED ELSENITY CLINIC</div>
                <h1>Your clinic assistant</h1>
                <p>Private, simple support for your clinic questions and appointments.</p>
            </div>
            <div class="clinic-online">Assistant online</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not st.session_state.messages:
        render_welcome()

    for chat_message in st.session_state.messages:
        avatar = "👤" if chat_message["role"] == "user" else "🤖"
        with st.chat_message(chat_message["role"], avatar=avatar):
            st.markdown(chat_message["content"])

    if prompt := st.chat_input("Write your message here…"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="👤"):
            st.markdown(prompt)

        with st.chat_message("assistant", avatar="🤖"):
            with st.spinner("Preparing your answer…"):
                try:
                    assistant_response = get_clinic_response(prompt)
                except requests.RequestException:
                    assistant_response = (
                        "I can't reach the clinic service right now. Please try again shortly."
                    )
            st.markdown(assistant_response)

        st.session_state.messages.append(
            {"role": "assistant", "content": assistant_response}
        )


st.set_page_config(page_title="AI Clinic", page_icon="✚", layout="centered")
initialize_session()
inject_styles()

if st.session_state.current_view == "dashboard":
    render_dashboard_view()
else:
    render_chat()
