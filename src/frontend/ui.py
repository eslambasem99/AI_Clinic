"""Professional Streamlit chat interface for the AI Clinic API."""

import json
import os
import re
from datetime import date, datetime, time
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import requests
import streamlit as st


API_URL = os.getenv(
    "AI_CLINIC_API_URL", "http://127.0.0.1:8000/api/v1/send_message"
)
REQUEST_TIMEOUT_SECONDS = 60


# The booking agent normally returns ``رقم الحجز (ID): 4``.  Keep the parser
# deliberately narrow so ordinary references to an ID do not produce booking
# controls in the conversation.
APPOINTMENT_ID_PATTERNS = (
    re.compile(
        r"(?:رقم\s*(?:الحجز|الموعد)|(?:appointment|booking)[\s_-]*(?:id|number)|appointment_id)"
        r"\s*(?:\(\s*id\s*\))?\s*[:=#]?\s*#?\s*(\d+)",
        re.IGNORECASE,
    ),
    re.compile(
        r"[\"']appointment_id[\"']\s*[:=]\s*[\"']?(\d+)", re.IGNORECASE
    ),
)

APPOINTMENT_STATUS_LABELS = {
    "pending": "في انتظار التأكيد",
    "confirmed": "تم التأكيد",
    "rescheduled": "تم تغيير الموعد — في انتظار التأكيد",
    "cancelled": "تم الإلغاء",
    "completed": "مكتمل",
    "no_show": "لم يتم الحضور",
}

ACTIONABLE_APPOINTMENT_STATUSES = {"pending", "confirmed", "rescheduled"}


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
    st.session_state.interaction_ids = {}
    st.session_state.messages = []


def initialize_session() -> None:
    if "interaction_id" not in st.session_state:
        st.session_state.interaction_id = None
    if "interaction_ids" not in st.session_state:
        st.session_state.interaction_ids = {}
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "current_view" not in st.session_state:
        st.session_state.current_view = "chat"
    if "appointment_actions" not in st.session_state:
        st.session_state.appointment_actions = {}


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
                direction: rtl;
                text-align: right;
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
                direction: rtl;
                text-align: right;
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
                direction: rtl;
                text-align: right;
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
                direction: rtl;
                text-align: right;
                line-height: 1.8;
            }

            [data-testid="stChatMessageContent"] p,
            [data-testid="stChatMessageContent"] li,
            [data-testid="stChatMessageContent"] h1,
            [data-testid="stChatMessageContent"] h2,
            [data-testid="stChatMessageContent"] h3 {
                direction: rtl;
                text-align: right;
            }

            [data-testid="stChatMessageContent"] ul,
            [data-testid="stChatMessageContent"] ol {
                padding-right: 1.35rem;
                padding-left: 0;
            }

            [data-testid="stChatMessageContent"] code {
                direction: ltr;
                unicode-bidi: embed;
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
                direction: rtl;
                text-align: right;
            }

            .appointment-action-panel {
                margin-top: 0.9rem;
                padding: 0.95rem 1rem;
                direction: rtl;
                text-align: right;
                background: linear-gradient(135deg, #effbf9 0%, #f7fcff 100%);
                border: 1px solid #c9e9e5;
                border-radius: 12px;
            }

            .appointment-action-title {
                color: var(--clinic-navy);
                font-size: 0.92rem;
                font-weight: 800;
            }

            .appointment-action-status {
                display: block;
                margin-top: 0.2rem;
                color: #4f687d;
                font-size: 0.8rem;
            }

            [data-testid="stChatMessageContent"] .stButton > button {
                min-height: 2.35rem;
                border-radius: 9px;
                font-weight: 700;
            }

            [data-testid="stChatMessageContent"] [data-testid="stDateInput"],
            [data-testid="stChatMessageContent"] [data-testid="stSelectbox"] {
                direction: rtl;
                text-align: right;
            }

            .sidebar-brand {
                padding: 0.7rem 0 1.25rem;
                direction: rtl;
                text-align: right;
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
                direction: rtl;
                text-align: right;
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
                direction: rtl;
                text-align: right;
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
    if st.session_state.interaction_ids:
        params["interaction_ids"] = json.dumps(st.session_state.interaction_ids)
    elif st.session_state.interaction_id:
        # Backward compatibility with an API response from before named
        # interaction IDs were introduced.
        params["interaction_id"] = st.session_state.interaction_id

    response = requests.post(
        API_URL,
        params=params,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    payload = response.json()
    returned_interaction_ids = payload.get("interaction_ids")
    if isinstance(returned_interaction_ids, dict):
        st.session_state.interaction_ids = returned_interaction_ids

    returned_interaction_id = payload.get("interaction_id")
    if returned_interaction_id:
        st.session_state.interaction_id = returned_interaction_id

    return payload.get("response", "I couldn't generate a response just now.")


def extract_appointment_id(response: str) -> int | None:
    """Return a booking ID only when the assistant explicitly labels one."""
    if not isinstance(response, str):
        return None

    for pattern in APPOINTMENT_ID_PATTERNS:
        match = pattern.search(response)
        if match:
            return int(match.group(1))
    return None


def get_appointments_api_url() -> str:
    """Derive the appointment API base from the existing chat API setting."""
    configured_url = os.getenv("AI_CLINIC_APPOINTMENTS_API_URL")
    if configured_url:
        return configured_url.rstrip("/")
    return API_URL.rsplit("/", 1)[0]


def _api_error_message(response: requests.Response) -> str:
    """Extract FastAPI's useful error detail without exposing raw HTML errors."""
    try:
        payload = response.json()
    except ValueError:
        return "تعذر تنفيذ الطلب الآن. يرجى المحاولة مرة أخرى."

    detail = payload.get("detail") if isinstance(payload, dict) else None
    if isinstance(detail, str) and detail:
        return detail
    return "تعذر تنفيذ الطلب الآن. يرجى المحاولة مرة أخرى."


def call_appointment_api(
    appointment_id: int, action: str, *, preferred_date_time: str | None = None
) -> tuple[dict | None, str | None]:
    """Call one of the existing appointment actions and return a friendly result."""
    params = (
        {"preferred_date_time": preferred_date_time}
        if preferred_date_time is not None
        else None
    )
    endpoint = f"{get_appointments_api_url()}/appointments/{appointment_id}/{action}"

    try:
        response = requests.post(endpoint, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
    except requests.RequestException:
        return None, "تعذر الاتصال بخدمة المواعيد. يرجى المحاولة بعد قليل."

    if not response.ok:
        return None, _api_error_message(response)

    try:
        payload = response.json()
    except ValueError:
        return None, "وصل رد غير صالح من خدمة المواعيد. يرجى المحاولة مرة أخرى."

    if not isinstance(payload, dict):
        return None, "وصل رد غير صالح من خدمة المواعيد. يرجى المحاولة مرة أخرى."
    return payload, None


def get_appointment_action_state(appointment_id: int) -> dict:
    """Get the UI-only state for an appointment's inline controls."""
    return st.session_state.appointment_actions.setdefault(
        appointment_id,
        {
            "status": "pending",
            "feedback": None,
            "feedback_type": "success",
            "show_reschedule": False,
        },
    )


def format_appointment_datetime(value: str) -> str:
    """Format an ISO timestamp for a clear Arabic appointment confirmation."""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return str(value)

    hour = parsed.hour % 12 or 12
    period = "ص" if parsed.hour < 12 else "م"
    return f"{parsed:%d/%m/%Y}، {hour}:{parsed:%M} {period}"


def _save_appointment_action_result(
    state: dict,
    payload: dict | None,
    error: str | None,
    *,
    success_message: str,
) -> None:
    """Persist an API result so it remains visible after Streamlit reruns."""
    if error:
        state["feedback"] = error
        state["feedback_type"] = "error"
        return

    state["status"] = payload.get("status", state["status"])
    state["feedback"] = success_message
    state["feedback_type"] = "success"
    state["show_reschedule"] = False


def render_appointment_controls(appointment_id: int, message_index: int) -> None:
    """Render confirmation, cancellation, and rescheduling controls for a booking."""
    state = get_appointment_action_state(appointment_id)
    status = state.get("status", "pending")
    status_label = APPOINTMENT_STATUS_LABELS.get(status, "قيد المتابعة")

    st.markdown(
        f"""
        <div class="appointment-action-panel">
            <div class="appointment-action-title">الموعد رقم #{appointment_id}</div>
            <span class="appointment-action-status">حالة الموعد: {status_label}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if state.get("feedback"):
        feedback_renderer = st.error if state["feedback_type"] == "error" else st.success
        feedback_renderer(state["feedback"])

    if status not in ACTIONABLE_APPOINTMENT_STATUSES:
        return

    if status == "confirmed":
        cancel_column, reschedule_column = st.columns(2)
        confirm_column = None
    else:
        confirm_column, reschedule_column, cancel_column = st.columns(3)

    if confirm_column is not None and confirm_column.button(
        "تأكيد الموعد", key=f"confirm-appointment-{appointment_id}-{message_index}"
    ):
        with st.spinner("جارٍ تأكيد الموعد…"):
            payload, error = call_appointment_api(appointment_id, "confirm")
        _save_appointment_action_result(
            state,
            payload,
            error,
            success_message="تم تأكيد الموعد بنجاح.",
        )
        st.rerun()

    if reschedule_column.button(
        "تغيير الموعد", key=f"reschedule-appointment-{appointment_id}-{message_index}"
    ):
        state["show_reschedule"] = not state.get("show_reschedule", False)
        st.rerun()

    if cancel_column.button(
        "إلغاء الموعد", key=f"cancel-appointment-{appointment_id}-{message_index}"
    ):
        with st.spinner("جارٍ إلغاء الموعد…"):
            payload, error = call_appointment_api(appointment_id, "cancel")
        _save_appointment_action_result(
            state,
            payload,
            error,
            success_message="تم إلغاء الموعد وإتاحة الوقت للحجز مرة أخرى.",
        )
        st.rerun()

    if not state.get("show_reschedule"):
        return

    with st.form(key=f"reschedule-form-{appointment_id}-{message_index}"):
        st.caption("اختر وقتًا جديدًا، وسيتم التحقق من توفره قبل تثبيت التغيير.")
        date_column, time_column = st.columns(2)
        with date_column:
            selected_date = st.date_input(
                "التاريخ الجديد",
                value=date.today(),
                min_value=date.today(),
                key=f"reschedule-date-{appointment_id}-{message_index}",
            )
        with time_column:
            selected_hour = st.selectbox(
                "الوقت الجديد",
                options=list(range(9, 17)),
                format_func=lambda hour: f"{hour:02d}:00",
                key=f"reschedule-hour-{appointment_id}-{message_index}",
            )

        save_column, dismiss_column = st.columns(2)
        with save_column:
            submit_reschedule = st.form_submit_button(
                "حفظ الموعد الجديد", use_container_width=True
            )
        with dismiss_column:
            dismiss_form = st.form_submit_button("إغلاق", use_container_width=True)

    if dismiss_form:
        state["show_reschedule"] = False
        st.rerun()

    if submit_reschedule:
        preferred_date_time = datetime.combine(
            selected_date, time(hour=selected_hour)
        ).isoformat(timespec="minutes")
        with st.spinner("جارٍ التحقق من الموعد الجديد…"):
            payload, error = call_appointment_api(
                appointment_id,
                "reschedule",
                preferred_date_time=preferred_date_time,
            )
        selected_time_label = format_appointment_datetime(
            payload.get("preferred_date_time", preferred_date_time)
        ) if payload else ""
        _save_appointment_action_result(
            state,
            payload,
            error,
            success_message=(
                f"تم تغيير الموعد إلى {selected_time_label}. يرجى تأكيد الحضور."
            ),
        )
        st.rerun()


def get_session_label() -> str:
    """Display a compact session reference without exposing the full identifier."""
    interaction_id = st.session_state.interaction_id
    if not interaction_id:
        return "محادثة جديدة"
    return f"محادثة نشطة · {interaction_id[:8]}…{interaction_id[-4:]}"


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown(
            """
            <div class="sidebar-brand">
                <div class="sidebar-brand-mark">✚</div>
                <h2>مساعد العيادة</h2>
                <p>عيادة د. محمد السنيطي</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            f"""
            <div class="sidebar-session">
                <div class="sidebar-session-label">المحادثة الحالية</div>
                <div class="sidebar-session-value">{get_session_label()}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button("فتح لوحة المتابعة", use_container_width=True):
            st.session_state.current_view = "dashboard"
            st.rerun()
        st.button("بدء محادثة جديدة", on_click=start_new_chat, use_container_width=True)

        st.markdown(
            """
            <div class="sidebar-help">
                في الحالات الطارئة، تواصل مع خدمة الطوارئ مباشرةً.
                هذا المساعد لا يغني عن استشارة الطبيب.
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_welcome() -> None:
    st.markdown(
        """
        <div class="clinic-welcome">
            <h2>كيف يمكننا مساعدتك اليوم؟</h2>
            <p>اسأل عن العيادة أو المواعيد المتاحة أو التحضير لزيارتك.</p>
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
                <strong>معلومات العيادة</strong>
                <span>مواعيد العمل والموقع والخدمات وسياسات العيادة.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with second:
        st.markdown(
            """
            <div class="clinic-feature">
                <div class="clinic-feature-icon">▣</div>
                <strong>حجز موعد</strong>
                <span>تحقق من التوفر وحدد الموعد المناسب لك.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with third:
        st.markdown(
            """
            <div class="clinic-feature">
                <div class="clinic-feature-icon">✦</div>
                <strong>إرشادات مفيدة</strong>
                <span>احصل على إجابات واضحة قبل زيارة العيادة.</span>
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
                <div class="clinic-eyebrow">عيادة د. محمد السنيطي</div>
                <h1>مساعدك الذكي للعيادة</h1>
                <p>مساعدة بسيطة وخاصة للاستفسارات وحجز المواعيد.</p>
            </div>
            <div class="clinic-online">المساعد متاح الآن</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not st.session_state.messages:
        render_welcome()

    rendered_appointment_controls: set[int] = set()
    for message_index, chat_message in enumerate(st.session_state.messages):
        avatar = "👤" if chat_message["role"] == "user" else "🤖"
        with st.chat_message(chat_message["role"], avatar=avatar):
            st.markdown(chat_message["content"])

            appointment_id = chat_message.get("appointment_id")
            if appointment_id is None:
                appointment_id = extract_appointment_id(chat_message["content"])
            if (
                chat_message["role"] == "assistant"
                and appointment_id is not None
                and appointment_id not in rendered_appointment_controls
            ):
                render_appointment_controls(appointment_id, message_index)
                rendered_appointment_controls.add(appointment_id)

    if prompt := st.chat_input("اكتب رسالتك هنا…"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="👤"):
            st.markdown(prompt)

        with st.chat_message("assistant", avatar="🤖"):
            with st.spinner("جارٍ تجهيز الرد…"):
                try:
                    assistant_response = get_clinic_response(prompt)
                except requests.RequestException:
                    assistant_response = (
                        "تعذر الاتصال بخدمة العيادة الآن. يرجى المحاولة بعد قليل."
                    )
            st.markdown(assistant_response)

            appointment_id = extract_appointment_id(assistant_response)
            if appointment_id is not None:
                render_appointment_controls(
                    appointment_id, len(st.session_state.messages)
                )

        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": assistant_response,
                "appointment_id": appointment_id,
            }
        )


st.set_page_config(page_title="AI Clinic", page_icon="✚", layout="centered")
initialize_session()
inject_styles()

if st.session_state.current_view == "dashboard":
    render_dashboard_view()
else:
    render_chat()
