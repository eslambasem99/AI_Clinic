"""Streamlit chat interface for the AI Clinic API."""

import os

import requests
import streamlit as st

from dashboard import render_dashboard


API_URL = os.getenv(
    "AI_CLINIC_API_URL", "http://127.0.0.1:8000/api/v1/send_message"
)
REQUEST_TIMEOUT_SECONDS = 60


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


def render_chat() -> None:
    st.title("AI Clinic")
    st.caption("For Dr. Mohamed Elsenity Clinic")

    with st.sidebar:
        st.subheader("Chat session")
        if st.session_state.interaction_id:
            st.caption(f"Session ID: `{st.session_state.interaction_id}`")
        else:
            st.caption("New session")
        if st.button("Open dashboard", use_container_width=True):
            st.session_state.current_view = "dashboard"
            st.rerun()
        st.button("Start new chat", on_click=start_new_chat, use_container_width=True)

    for chat_message in st.session_state.messages:
        with st.chat_message(chat_message["role"]):
            st.markdown(chat_message["content"])

    if prompt := st.chat_input("Type your message..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("AI Clinic is responding..."):
                try:
                    assistant_response = get_clinic_response(prompt)
                except requests.RequestException:
                    assistant_response = "I can't reach the clinic service right now."
            st.markdown(assistant_response)

        st.session_state.messages.append(
            {"role": "assistant", "content": assistant_response}
        )


st.set_page_config(page_title="AI Clinic", layout="centered")
initialize_session()

if st.session_state.current_view == "dashboard":
    render_dashboard()
else:
    render_chat()
