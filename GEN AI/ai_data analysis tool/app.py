import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import json
import os
import re
import markdown as md

from groq import Groq
from dotenv import load_dotenv

from firebase_config import auth as firebase_auth

load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# ----------------------------------------------------------------------------
# PAGE CONFIG
# ----------------------------------------------------------------------------
st.set_page_config(
    page_title="AI Data Analysis Tool",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ----------------------------------------------------------------------------
# STYLING
# ----------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .main-header {
        font-size: 2.6rem;
        font-weight: 800;
        background: linear-gradient(90deg, #6366f1, #06b6d4);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0;
    }
    .sub-header {
        color: #94a3b8;
        font-size: 1.05rem;
        margin-top: 0;
        margin-bottom: 1.5rem;
    }
    .metric-card {
        background: #1e293b;
        border-radius: 12px;
        padding: 1rem 1.2rem;
        border: 1px solid #334155;
        text-align: center;
    }
    .metric-value {
        font-size: 1.7rem;
        font-weight: 800;
        color: #34d399;
    }
    .metric-label {
        color: #94a3b8;
        font-size: 0.85rem;
    }
    .report-box {
        background: #1e293b;
        border-radius: 12px;
        padding: 1.4rem 1.8rem;
        border: 1px solid #334155;
    }
    .report-box h2 {
        color: #818cf8 !important;
        font-size: 1.3rem;
        margin-top: 1.2rem;
        margin-bottom: 0.6rem;
        border-bottom: 1px solid #334155;
        padding-bottom: 0.3rem;
    }
    .report-box h2:first-child {
        margin-top: 0;
    }
    .report-box p, .report-box li {
        color: #e2e8f0 !important;
        font-size: 0.98rem;
        line-height: 1.7;
    }
    .report-box strong {
        color: #34d399 !important;
    }
    .report-box ul {
        margin-bottom: 0.8rem;
    }
    .qa-answer {
        background: #1e293b;
        border-left: 4px solid #06b6d4;
        border-radius: 8px;
        padding: 1rem 1.2rem;
        margin-top: 0.8rem;
        color: #e2e8f0 !important;
    }
    .qa-answer * {
        color: #e2e8f0 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown('<p class="main-header">📊 AI Data Analysis Tool</p>', unsafe_allow_html=True)
st.markdown(
    '<p class="sub-header">Upload a CSV, visualize it, and ask AI for insights — powered by Groq</p>',
    unsafe_allow_html=True,
)

# ----------------------------------------------------------------------------
# SESSION STATE
# ----------------------------------------------------------------------------
if "user" not in st.session_state:
    st.session_state["user"] = None
if "df" not in st.session_state:
    st.session_state["df"] = None
if "report" not in st.session_state:
    st.session_state["report"] = None
if "qa_history" not in st.session_state:
    st.session_state["qa_history"] = []


# ----------------------------------------------------------------------------
# FIREBASE AUTH HELPERS
# ----------------------------------------------------------------------------
def parse_firebase_error(e: Exception) -> str:
    msg = str(e)
    try:
        start = msg.find("{")
        payload = json.loads(msg[start:])
        return payload.get("error", {}).get("message", "Authentication failed.").replace("_", " ").title()
    except Exception:
        return "Authentication failed. Please check your credentials."


def login_user(email: str, password: str):
    try:
        user = firebase_auth.sign_in_with_email_and_password(email, password)
        st.session_state["user"] = user
        st.success("Logged in successfully!")
        st.rerun()
    except Exception as e:
        st.error(parse_firebase_error(e))


def signup_user(email: str, password: str):
    try:
        user = firebase_auth.create_user_with_email_and_password(email, password)
        st.session_state["user"] = user
        st.success("Account created! You're now logged in.")
        st.rerun()
    except Exception as e:
        st.error(parse_firebase_error(e))


def show_login_page():
    st.markdown("### 🔐 Welcome — please sign in to continue")
    tab_login, tab_signup = st.tabs(["Login", "Create Account"])

    with tab_login:
        with st.form("login_form"):
            email = st.text_input("Email", key="login_email")
            password = st.text_input("Password", type="password", key="login_password")
            submitted = st.form_submit_button("Login", type="primary", use_container_width=True)
            if submitted:
                if not email or not password:
                    st.warning("Please enter both email and password.")
                else:
                    login_user(email, password)

    with tab_signup:
        with st.form("signup_form"):
            new_email = st.text_input("Email", key="signup_email")
            new_password = st.text_input(
                "Password (min 6 characters)", type="password", key="signup_password"
            )
            confirm_password = st.text_input("Confirm Password", type="password", key="confirm_password")
            submitted = st.form_submit_button("Create Account", type="primary", use_container_width=True)
            if submitted:
                if not new_email or not new_password:
                    st.warning("Please fill in all fields.")
                elif new_password != confirm_password:
                    st.warning("Passwords do not match.")
                elif len(new_password) < 6:
                    st.warning("Password must be at least 6 characters.")
                else:
                    signup_user(new_email, new_password)


if not st.session_state["user"]:
    show_login_page()
    st.stop()

# ----------------------------------------------------------------------------
# SIDEBAR
# ----------------------------------------------------------------------------
with st.sidebar:
    st.header("👤 Account")
    user_email = st.session_state["user"].get("email", "User")
    st.markdown(f"Signed in as **{user_email}**")
    if st.button("Log out", use_container_width=True):
        st.session_state["user"] = None
        st.session_state["df"] = None
        st.session_state["report"] = None
        st.session_state["qa_history"] = []
        st.rerun()

    st.markdown("---")
    st.header("⚙️ Settings")

    if GROQ_API_KEY:
        api_key = GROQ_API_KEY
        st.success("Groq API key loaded ✅")
    else:
        st.warning("No GROQ_API_KEY found in environment (.env file).")
        api_key = st.text_input(
            "Groq API Key",
            type="password",
            help="Get a free key at https://console.groq.com/keys",
        )

    model = st.selectbox(
        "Model",
        ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"],
        index=0,
    )
    st.markdown("---")
    st.markdown(
        "**How it works**\n"
        "1. Upload a CSV file\n"
        "2. Explore it with 4 chart types\n"
        "3. Generate a full AI report\n"
        "4. Ask custom questions about your data"
    )
    st.markdown("---")
    st.caption("Built with Streamlit + Groq + Firebase")


# ----------------------------------------------------------------------------
# HELPERS
# ----------------------------------------------------------------------------
def get_groq_client(key: str) -> Groq:
    return Groq(api_key=key)


def dataframe_profile(df: pd.DataFrame) -> str:
    buf = []
    buf.append(f"Shape: {df.shape[0]} rows x {df.shape[1]} columns")
    buf.append(f"Columns and dtypes:\n{df.dtypes.to_string()}")
    buf.append(f"Missing values per column:\n{df.isnull().sum().to_string()}")
    numeric_df = df.select_dtypes(include=np.number)
    if not numeric_df.empty:
        buf.append(f"Numeric summary statistics:\n{numeric_df.describe().to_string()}")
    cat_df = df.select_dtypes(exclude=np.number)
    if not cat_df.empty:
        cat_summary = []
        for col in cat_df.columns[:10]:
            top_vals = cat_df[col].value_counts().head(5).to_dict()
            cat_summary.append(f"{col}: {top_vals}")
        buf.append("Top categorical value counts:\n" + "\n".join(cat_summary))
    buf.append(f"Sample rows:\n{df.head(5).to_string()}")
    return "\n\n".join(buf)


def generate_full_report(client: Groq, model: str, profile: str) -> str:
    prompt = f"""You are a senior data analyst. Based on the dataset profile below, write a clear,
well-structured analysis report in Markdown with these sections:

## Overview
## Key Insights
## Data Quality Issues
## Trends & Patterns
## Recommendations

Be specific, reference actual column names and values from the profile, and keep it concise
but information-dense. Use bullet points where appropriate.

DATASET PROFILE:
{profile}
"""
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a precise, insightful data analyst."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.4,
        max_tokens=2000,
    )
    return response.choices[0].message.content.strip()


def answer_question(client: Groq, model: str, profile: str, question: str) -> str:
    prompt = f"""You are a data analyst assistant. Use ONLY the dataset profile below to answer
the user's question as accurately as possible. If the profile doesn't contain enough information
to answer precisely, say so and give your best reasoning based on what is available.

DATASET PROFILE:
{profile}

QUESTION: {question}

Answer clearly and concisely, citing specific numbers or columns where relevant."""
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a helpful, precise data analyst assistant."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1000,
    )
    return response.choices[0].message.content.strip()


# ----------------------------------------------------------------------------
# MAIN TABS
# ----------------------------------------------------------------------------
tab_upload, tab_charts, tab_report, tab_qa = st.tabs(
    ["📤 Upload & Preview", "📈 Visualizations", "🧠 AI Full Report", "💬 Custom Q&A"]
)

# ---- TAB 1: UPLOAD ----------------------------------------------------------
with tab_upload:
    st.subheader("Upload your CSV file")
    uploaded_file = st.file_uploader("Choose a CSV file", type=["csv"])

    if uploaded_file:
        try:
            df = pd.read_csv(uploaded_file)
            st.session_state["df"] = df
            st.session_state["report"] = None
            st.success(f"Loaded `{uploaded_file.name}` successfully!")
        except Exception as e:
            st.error(f"Could not read CSV: {e}")

    df = st.session_state["df"]
    if df is not None:
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.markdown(
                f"<div class='metric-card'><div class='metric-value'>{df.shape[0]}</div>"
                f"<div class='metric-label'>Rows</div></div>",
                unsafe_allow_html=True,
            )
        with c2:
            st.markdown(
                f"<div class='metric-card'><div class='metric-value'>{df.shape[1]}</div>"
                f"<div class='metric-label'>Columns</div></div>",
                unsafe_allow_html=True,
            )
        with c3:
            missing_pct = round(df.isnull().sum().sum() / (df.shape[0] * df.shape[1]) * 100, 1) if df.size else 0
            st.markdown(
                f"<div class='metric-card'><div class='metric-value'>{missing_pct}%</div>"
                f"<div class='metric-label'>Missing Values</div></div>",
                unsafe_allow_html=True,
            )
        with c4:
            numeric_cols = df.select_dtypes(include=np.number).shape[1]
            st.markdown(
                f"<div class='metric-card'><div class='metric-value'>{numeric_cols}</div>"
                f"<div class='metric-label'>Numeric Columns</div></div>",
                unsafe_allow_html=True,
            )

        st.markdown("#### Preview")
        st.dataframe(df.head(50), use_container_width=True)

        with st.expander("📋 Column details"):
            info_df = pd.DataFrame(
                {
                    "Column": df.columns,
                    "Type": df.dtypes.astype(str).values,
                    "Missing": df.isnull().sum().values,
                    "Unique": df.nunique().values,
                }
            )
            st.dataframe(info_df, use_container_width=True)
    else:
        st.info("Upload a CSV file to get started.")

# ---- TAB 2: CHARTS ----------------------------------------------------------
with tab_charts:
    df = st.session_state["df"]
    if df is None:
        st.info("Upload a CSV file in the **Upload & Preview** tab first.")
    else:
        st.subheader("Build a chart")
        all_cols = df.columns.tolist()
        numeric_cols = df.select_dtypes(include=np.number).columns.tolist()

        chart_type = st.selectbox(
            "Chart type", ["Bar Chart", "Line Chart", "Scatter Plot", "Pie Chart"]
        )

        cc1, cc2, cc3 = st.columns(3)

        if chart_type == "Bar Chart":
            with cc1:
                x_col = st.selectbox("X-axis (category)", all_cols, key="bar_x")
            with cc2:
                y_col = st.selectbox("Y-axis (numeric)", numeric_cols if numeric_cols else all_cols, key="bar_y")
            with cc3:
                color_col = st.selectbox("Color by (optional)", [None] + all_cols, key="bar_color")
            if st.button("Generate Bar Chart", type="primary"):
                agg_df = df.groupby(x_col, as_index=False)[y_col].sum() if y_col in numeric_cols else df
                fig = px.bar(agg_df, x=x_col, y=y_col, color=color_col, template="plotly_dark")
                st.plotly_chart(fig, use_container_width=True)

        elif chart_type == "Line Chart":
            with cc1:
                x_col = st.selectbox("X-axis", all_cols, key="line_x")
            with cc2:
                y_col = st.selectbox("Y-axis (numeric)", numeric_cols if numeric_cols else all_cols, key="line_y")
            with cc3:
                color_col = st.selectbox("Color by (optional)", [None] + all_cols, key="line_color")
            if st.button("Generate Line Chart", type="primary"):
                fig = px.line(df.sort_values(x_col), x=x_col, y=y_col, color=color_col, template="plotly_dark")
                st.plotly_chart(fig, use_container_width=True)

        elif chart_type == "Scatter Plot":
            with cc1:
                x_col = st.selectbox("X-axis (numeric)", numeric_cols if numeric_cols else all_cols, key="sc_x")
            with cc2:
                y_col = st.selectbox("Y-axis (numeric)", numeric_cols if numeric_cols else all_cols, key="sc_y")
            with cc3:
                color_col = st.selectbox("Color by (optional)", [None] + all_cols, key="sc_color")
            if st.button("Generate Scatter Plot", type="primary"):
                fig = px.scatter(df, x=x_col, y=y_col, color=color_col, template="plotly_dark")
                st.plotly_chart(fig, use_container_width=True)

        elif chart_type == "Pie Chart":
            with cc1:
                names_col = st.selectbox("Category column", all_cols, key="pie_names")
            with cc2:
                values_col = st.selectbox(
                    "Values (numeric, optional — uses counts if not numeric)",
                    [None] + numeric_cols,
                    key="pie_values",
                )
            if st.button("Generate Pie Chart", type="primary"):
                if values_col:
                    pie_df = df.groupby(names_col, as_index=False)[values_col].sum()
                    fig = px.pie(pie_df, names=names_col, values=values_col, template="plotly_dark")
                else:
                    counts = df[names_col].value_counts().reset_index()
                    counts.columns = [names_col, "count"]
                    fig = px.pie(counts, names=names_col, values="count", template="plotly_dark")
                st.plotly_chart(fig, use_container_width=True)

# ---- TAB 3: AI FULL REPORT --------------------------------------------------
with tab_report:
    df = st.session_state["df"]
    if df is None:
        st.info("Upload a CSV file in the **Upload & Preview** tab first.")
    elif not api_key:
        st.error("No Groq API key configured. Add GROQ_API_KEY to your .env file or enter one in the sidebar.")
    else:
        st.subheader("Generate a full AI analysis report")
        if st.button("🧠 Generate Full Report", type="primary"):
            with st.spinner("Analyzing your dataset with Groq AI..."):
                try:
                    profile = dataframe_profile(df)
                    client = get_groq_client(api_key)
                    report = generate_full_report(client, model, profile)
                    st.session_state["report"] = report
                except Exception as e:
                    st.error(f"Report generation failed: {e}")

        if st.session_state["report"]:
            report_html = md.markdown(st.session_state["report"], extensions=["extra"])
            st.markdown(f"<div class='report-box'>{report_html}</div>", unsafe_allow_html=True)
            st.download_button(
                "⬇️ Download Report (Markdown)",
                data=st.session_state["report"],
                file_name="ai_data_analysis_report.md",
                mime="text/markdown",
            )

# ---- TAB 4: CUSTOM Q&A -------------------------------------------------------
with tab_qa:
    df = st.session_state["df"]
    if df is None:
        st.info("Upload a CSV file in the **Upload & Preview** tab first.")
    elif not api_key:
        st.error("No Groq API key configured. Add GROQ_API_KEY to your .env file or enter one in the sidebar.")
    else:
        st.subheader("Ask a question about your data")
        question = st.text_input(
            "Your question",
            placeholder="e.g. What is the average value of column X grouped by Y?",
        )
        if st.button("Ask AI", type="primary") and question:
            with st.spinner("Thinking..."):
                try:
                    profile = dataframe_profile(df)
                    client = get_groq_client(api_key)
                    answer = answer_question(client, model, profile, question)
                    st.session_state["qa_history"].insert(0, {"q": question, "a": answer})
                except Exception as e:
                    st.error(f"Could not get an answer: {e}")

        if st.session_state["qa_history"]:
            st.markdown("---")
            st.markdown("#### History")
            for item in st.session_state["qa_history"]:
                st.markdown(f"**Q:** {item['q']}")
                answer_html = md.markdown(item["a"], extensions=["extra"])
                st.markdown(f"<div class='qa-answer'>{answer_html}</div>", unsafe_allow_html=True)
                st.markdown("")
