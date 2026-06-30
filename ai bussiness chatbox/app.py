"""
AI Business Dashboard
----------------------
Streamlit app with email/password sign-in via Firebase Authentication.

HOW THE LOGIN WORKS
Login/signup forms call Firebase's Identity Toolkit REST API directly from
Python (no browser JS involved). Firebase returns a verified ID token plus
user info, which is stored in session state for the rest of the app.

SETUP (one-time)
1. pip install -r requirements.txt
2. Firebase Console -> Project Settings -> Service accounts -> Generate new
   private key. Save the downloaded JSON file next to this script as:
       firebase-service-account.json
3. Firebase Console -> Authentication -> Sign-in method -> enable
   "Email/Password".
4. Run: streamlit run app.py
"""

import json
import os

import requests
import streamlit as st
from dotenv import load_dotenv
from groq import Groq
import firebase_admin
from firebase_admin import credentials

load_dotenv()

# --------------------------------------------------------------------------
# CONFIG
# --------------------------------------------------------------------------

st.set_page_config(
    page_title="AI Business Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# This is your public web config (safe to expose client-side — Firebase web
# API keys are not secret, they just identify the project).
FIREBASE_WEB_CONFIG = {
    "apiKey": "AIzaSyDH-ouIzb-e1YojkeIlV0F_K70UhG5jq-c",
    "authDomain": "buissness-dashboard.firebaseapp.com",
    "projectId": "buissness-dashboard",
    "storageBucket": "buissness-dashboard.firebasestorage.app",
    "messagingSenderId": "585476077237",
    "appId": "1:585476077237:web:1db168cafb9149292670fc",
}

# Path to the private service account key (downloaded from Firebase Console).
# This file must NEVER be committed to a public repo.
SERVICE_ACCOUNT_PATH = os.path.join(
    os.path.dirname(__file__), "firebase-service-account.json"
)


# --------------------------------------------------------------------------
# FIREBASE ADMIN (server-side token verification)
# --------------------------------------------------------------------------

@st.cache_resource
def init_firebase_admin():
    if not firebase_admin._apps:
        if not os.path.exists(SERVICE_ACCOUNT_PATH):
            st.error(
                "Missing service account key.\n\n"
                f"Expected it at:\n`{SERVICE_ACCOUNT_PATH}`\n\n"
                "Download it from Firebase Console → Project Settings → "
                "Service accounts → Generate new private key, rename the "
                "downloaded file to `firebase-service-account.json`, and "
                "place it in the same folder as app.py."
            )
            st.stop()
        cred = credentials.Certificate(SERVICE_ACCOUNT_PATH)
        firebase_admin.initialize_app(cred)
    return True


# --------------------------------------------------------------------------
# LOGIN UI
# --------------------------------------------------------------------------

IDENTITY_TOOLKIT_BASE = "https://identitytoolkit.googleapis.com/v1/accounts"


def firebase_rest_sign_in(email: str, password: str):
    """Sign in with email/password via Firebase's REST API (server-side,
    no browser JS involved — avoids the iframe/popup restrictions)."""
    url = f"{IDENTITY_TOOLKIT_BASE}:signInWithPassword?key={FIREBASE_WEB_CONFIG['apiKey']}"
    resp = requests.post(
        url,
        json={"email": email, "password": password, "returnSecureToken": True},
        timeout=10,
    )
    data = resp.json()
    if resp.status_code != 200:
        message = data.get("error", {}).get("message", "Login failed")
        return None, message
    return data, None


def firebase_rest_sign_up(email: str, password: str):
    """Create a new email/password account via Firebase's REST API."""
    url = f"{IDENTITY_TOOLKIT_BASE}:signUp?key={FIREBASE_WEB_CONFIG['apiKey']}"
    resp = requests.post(
        url,
        json={"email": email, "password": password, "returnSecureToken": True},
        timeout=10,
    )
    data = resp.json()
    if resp.status_code != 200:
        message = data.get("error", {}).get("message", "Sign up failed")
        return None, message
    return data, None


def render_email_password_login():
    tab_login, tab_signup = st.tabs(["Log in", "Create account"])

    with tab_login:
        with st.form("login_form"):
            email = st.text_input("Email", key="login_email")
            password = st.text_input("Password", type="password", key="login_pw")
            submitted = st.form_submit_button("Log in", use_container_width=True)
        if submitted:
            if not email or not password:
                st.warning("Enter both email and password.")
            else:
                data, error = firebase_rest_sign_in(email, password)
                if error:
                    st.error(error.replace("_", " ").title())
                else:
                    set_logged_in_user_from_rest(data)
                    st.rerun()

    with tab_signup:
        with st.form("signup_form"):
            new_email = st.text_input("Email", key="signup_email")
            new_password = st.text_input(
                "Password (min 6 characters)", type="password", key="signup_pw"
            )
            signed_up = st.form_submit_button("Create account", use_container_width=True)
        if signed_up:
            if not new_email or not new_password:
                st.warning("Enter both email and password.")
            elif len(new_password) < 6:
                st.warning("Password must be at least 6 characters.")
            else:
                data, error = firebase_rest_sign_up(new_email, new_password)
                if error:
                    st.error(error.replace("_", " ").title())
                else:
                    set_logged_in_user_from_rest(data)
                    st.rerun()


def set_logged_in_user_from_rest(data: dict):
    st.session_state.user = {
        "uid": data.get("localId"),
        "email": data.get("email"),
        "name": data.get("displayName") or data.get("email"),
        "picture": None,
    }


def show_login_page():
    st.markdown(
        "<h1 style='text-align:center;margin-top:40px;'>📊 AI Business Dashboard</h1>"
        "<p style='text-align:center;color:#888;'>Sign in to continue</p>",
        unsafe_allow_html=True,
    )
    col_l, col_mid, col_r = st.columns([1, 2, 1])
    with col_mid:
        render_email_password_login()


# --------------------------------------------------------------------------
# DASHBOARD (shown after login)
# --------------------------------------------------------------------------

def show_sidebar(user):
    with st.sidebar:
        if user.get("picture"):
            st.image(user["picture"], width=64)
        st.markdown(f"**{user.get('name') or user.get('email')}**")
        st.caption(user.get("email", ""))
        st.divider()
        st.radio(
            "Navigate",
            ["Overview", "Sales", "AI Insights", "AI Assistant", "Settings"],
            key="nav_section",
        )
        st.divider()
        if st.button("Log out", use_container_width=True):
            st.session_state.user = None
            st.rerun()


def show_overview():
    st.subheader("Overview")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Revenue (MTD)", "₹12.4L", "+8.2%")
    col2.metric("New Customers", "1,284", "+4.1%")
    col3.metric("Active Orders", "342", "-1.3%")
    col4.metric("Churn Rate", "2.1%", "-0.4%", delta_color="inverse")

    st.markdown("##### Revenue trend (sample data)")
    import pandas as pd
    import numpy as np

    dates = pd.date_range(end=pd.Timestamp.today(), periods=30)
    sample = pd.DataFrame(
        {"Revenue": np.cumsum(np.random.randn(30) * 1000 + 2000) + 50000},
        index=dates,
    )
    st.line_chart(sample)


def show_sales():
    st.subheader("Sales")
    st.info("Connect your sales data source here (e.g. database, CSV upload, API).")
    uploaded = st.file_uploader("Upload sales CSV", type=["csv"])
    if uploaded:
        import pandas as pd

        df = pd.read_csv(uploaded)
        st.dataframe(df, use_container_width=True)


# --------------------------------------------------------------------------
# AI CHAT (Groq)
# --------------------------------------------------------------------------

GROQ_MODEL = "llama-3.3-70b-versatile"


@st.cache_resource
def get_groq_client():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        st.error(
            "Missing `GROQ_API_KEY` in your .env file. Add a line like:\n\n"
            "`GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxx`\n\n"
            "to a `.env` file next to app.py, then restart the app."
        )
        st.stop()
    return Groq(api_key=api_key)


def get_ai_reply(messages):
    client = get_groq_client()
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=0.4,
    )
    return response.choices[0].message.content


SYSTEM_PROMPT = (
    "You are a helpful, knowledgeable business assistant embedded in a "
    "company's AI Business Dashboard. Help the user with business strategy, "
    "data interpretation, planning, and general questions. Be concise and "
    "practical."
)


def show_ai_chat():
    st.subheader("AI Assistant")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]

    for msg in st.session_state.chat_history:
        if msg["role"] == "system":
            continue
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    prompt = st.chat_input("Ask your business assistant anything...")
    if prompt:
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    reply = get_ai_reply(st.session_state.chat_history)
                except Exception as exc:  # noqa: BLE001
                    reply = f"Sorry, something went wrong: {exc}"
            st.markdown(reply)

        st.session_state.chat_history.append(
            {"role": "assistant", "content": reply}
        )

    if st.session_state.chat_history[1:]:
        if st.button("Clear conversation"):
            st.session_state.chat_history = [
                {"role": "system", "content": SYSTEM_PROMPT}
            ]
            st.rerun()


def show_ai_insights():
    st.subheader("AI Insights")
    st.info(
        "This section is reserved for AI-generated business insights "
        "(e.g. forecasts, anomaly detection, summaries). Let me know what "
        "you'd like here and I'll wire it up next."
    )


def show_settings(user):
    st.subheader("Settings")
    st.write("Signed in as:", user.get("email"))
    st.write("Account UID:", user.get("uid"))


def show_dashboard(user):
    show_sidebar(user)
    section = st.session_state.get("nav_section", "Overview")
    st.title("AI Business Dashboard")

    if section == "Overview":
        show_overview()
    elif section == "Sales":
        show_sales()
    elif section == "AI Insights":
        show_ai_insights()
    elif section == "AI Assistant":
        show_ai_chat()
    elif section == "Settings":
        show_settings(user)


# --------------------------------------------------------------------------
# MAIN
# --------------------------------------------------------------------------

def main():
    init_firebase_admin()

    if "user" not in st.session_state:
        st.session_state.user = None

    if st.session_state.user is None:
        show_login_page()
    else:
        show_dashboard(st.session_state.user)


if __name__ == "__main__":
    main()
