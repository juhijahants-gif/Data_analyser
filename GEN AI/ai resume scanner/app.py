import streamlit as st
import json
import re
import os
from io import BytesIO

import PyPDF2
from groq import Groq
from dotenv import load_dotenv

from firebase_config import auth as firebase_auth

load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# ----------------------------------------------------------------------------
# PAGE CONFIG
# ----------------------------------------------------------------------------
st.set_page_config(
    page_title="AI Resume Scanner",
    page_icon="📄",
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
    .score-card {
        background: linear-gradient(135deg, #1e293b, #0f172a);
        border-radius: 16px;
        padding: 1.5rem;
        text-align: center;
        border: 1px solid #334155;
    }
    .metric-card {
        background: #1e293b;
        border-radius: 12px;
        padding: 1rem 1.2rem;
        border: 1px solid #334155;
        margin-bottom: 0.6rem;
    }
    .pill {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 999px;
        margin: 3px;
        font-size: 0.85rem;
        font-weight: 600;
    }
    .pill-green { background: #064e3b; color: #34d399; }
    .pill-red { background: #4c0519; color: #fb7185; }
    .tip-box {
        background: #1e293b;
        border-left: 4px solid #6366f1;
        border-radius: 8px;
        padding: 0.8rem 1rem;
        margin-bottom: 0.6rem;
        color: #e2e8f0 !important;
        font-size: 0.95rem;
        line-height: 1.5;
    }
    .tip-box * {
        color: #e2e8f0 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown('<p class="main-header">📄 AI Resume Scanner</p>', unsafe_allow_html=True)
st.markdown(
    '<p class="sub-header">ATS scoring, keyword analysis & improvement tips — powered by Groq</p>',
    unsafe_allow_html=True,
)

# ----------------------------------------------------------------------------
# SESSION STATE
# ----------------------------------------------------------------------------
if "user" not in st.session_state:
    st.session_state["user"] = None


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


def parse_firebase_error(e: Exception) -> str:
    msg = str(e)
    try:
        start = msg.find("{")
        payload = json.loads(msg[start:])
        return payload.get("error", {}).get("message", "Authentication failed.").replace("_", " ").title()
    except Exception:
        return "Authentication failed. Please check your credentials."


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
        st.session_state.pop("result", None)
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
        "1. Upload your resume (PDF)\n"
        "2. Paste the target job description\n"
        "3. Click *Analyze Resume*\n"
        "4. Review your ATS score, keywords & tips"
    )
    st.markdown("---")
    st.caption("Built with Streamlit + Groq + Firebase · Your data is not stored")

# ----------------------------------------------------------------------------
# HELPERS
# ----------------------------------------------------------------------------
def extract_text_from_pdf(file) -> str:
    reader = PyPDF2.PdfReader(BytesIO(file.read()))
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"
    return text.strip()


def build_prompt(resume_text: str, job_description: str) -> str:
    return f"""You are an expert ATS (Applicant Tracking System) and senior technical recruiter.
Analyze the RESUME against the JOB DESCRIPTION and return ONLY valid JSON (no markdown, no commentary)
with EXACTLY this structure:

{{
  "ats_score": <integer 0-100>,
  "score_breakdown": {{
    "keyword_match": <integer 0-100>,
    "formatting": <integer 0-100>,
    "experience_relevance": <integer 0-100>,
    "skills_alignment": <integer 0-100>
  }},
  "matched_keywords": [<list of strings found in both resume and job description>],
  "missing_keywords": [<list of important keywords from job description missing in resume>],
  "strengths": [<list of 3-5 short strings>],
  "weaknesses": [<list of 3-5 short strings>],
  "tips": [<list of 5-8 short, specific, actionable improvement tips>],
  "summary": "<2-3 sentence overall verdict>"
}}

RESUME:
\"\"\"{resume_text[:6000]}\"\"\"

JOB DESCRIPTION:
\"\"\"{job_description[:3000] if job_description else "No job description provided. Evaluate general resume quality and ATS-friendliness."}\"\"\"

Return ONLY the JSON object."""


def call_groq(api_key: str, model: str, prompt: str) -> dict:
    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a precise JSON-only API. Always respond with valid JSON only."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=2000,
    )
    content = response.choices[0].message.content.strip()
    content = re.sub(r"^```json\s*|\s*```$", "", content.strip(), flags=re.MULTILINE)
    match = re.search(r"\{.*\}", content, re.DOTALL)
    if match:
        content = match.group(0)
    return json.loads(content)


def score_color(score: int) -> str:
    if score >= 75:
        return "#34d399"
    elif score >= 50:
        return "#fbbf24"
    return "#fb7185"


# ----------------------------------------------------------------------------
# MAIN LAYOUT
# ----------------------------------------------------------------------------
col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("📤 Upload Resume")
    resume_file = st.file_uploader("Upload your resume (PDF only)", type=["pdf"])
    if resume_file:
        st.success(f"Uploaded: {resume_file.name}")

with col2:
    st.subheader("🎯 Job Description")
    job_description = st.text_area(
        "Paste the job description here",
        height=200,
        placeholder="Paste the full job description for the most accurate ATS analysis...",
    )

analyze_btn = st.button("🔍 Analyze Resume", type="primary", use_container_width=True)

st.markdown("---")

# ----------------------------------------------------------------------------
# ANALYSIS
# ----------------------------------------------------------------------------
if analyze_btn:
    if not api_key:
        st.error("No Groq API key configured. Add GROQ_API_KEY to your .env file or enter one in the sidebar.")
    elif not resume_file:
        st.error("Please upload a resume PDF.")
    else:
        with st.spinner("Extracting resume text..."):
            resume_text = extract_text_from_pdf(resume_file)

        if not resume_text:
            st.error("Could not extract text from this PDF. Try a different file (avoid scanned images).")
        else:
            with st.spinner("Analyzing resume with Groq AI..."):
                try:
                    prompt = build_prompt(resume_text, job_description)
                    result = call_groq(api_key, model, prompt)
                except Exception as e:
                    st.error(f"Analysis failed: {e}")
                    result = None

            if result:
                st.session_state["result"] = result
                st.session_state["resume_text"] = resume_text

# ----------------------------------------------------------------------------
# RESULTS
# ----------------------------------------------------------------------------
if "result" in st.session_state:
    result = st.session_state["result"]
    score = int(result.get("ats_score", 0))
    breakdown = result.get("score_breakdown", {})

    st.subheader("📊 Results")

    res_col1, res_col2 = st.columns([1, 2])

    with res_col1:
        st.markdown(
            f"""
            <div class="score-card">
                <div style="font-size:0.95rem;color:#94a3b8;">Overall ATS Score</div>
                <div style="font-size:3.2rem;font-weight:800;color:{score_color(score)};">{score}</div>
                <div style="color:#94a3b8;">out of 100</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.progress(min(max(score, 0), 100) / 100)
        st.info(result.get("summary", ""))

    with res_col2:
        st.markdown("**Score Breakdown**")
        labels = {
            "keyword_match": "Keyword Match",
            "formatting": "Formatting",
            "experience_relevance": "Experience Relevance",
            "skills_alignment": "Skills Alignment",
        }
        bcols = st.columns(2)
        for i, (key, label) in enumerate(labels.items()):
            val = int(breakdown.get(key, 0))
            with bcols[i % 2]:
                st.markdown(f"<div class='metric-card'><b>{label}</b>", unsafe_allow_html=True)
                st.progress(min(max(val, 0), 100) / 100)
                st.caption(f"{val}/100")
                st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("---")

    # Keywords
    kcol1, kcol2 = st.columns(2)
    with kcol1:
        st.markdown("### ✅ Matched Keywords")
        matched = result.get("matched_keywords", [])
        if matched:
            st.markdown(
                " ".join(f"<span class='pill pill-green'>{k}</span>" for k in matched),
                unsafe_allow_html=True,
            )
        else:
            st.caption("No matched keywords found.")

    with kcol2:
        st.markdown("### ❌ Missing Keywords")
        missing = result.get("missing_keywords", [])
        if missing:
            st.markdown(
                " ".join(f"<span class='pill pill-red'>{k}</span>" for k in missing),
                unsafe_allow_html=True,
            )
        else:
            st.caption("No major missing keywords detected.")

    st.markdown("---")

    # Strengths / Weaknesses
    swcol1, swcol2 = st.columns(2)
    with swcol1:
        st.markdown("### 💪 Strengths")
        for s in result.get("strengths", []):
            st.markdown(f"- {s}")
    with swcol2:
        st.markdown("### ⚠️ Areas to Improve")
        for w in result.get("weaknesses", []):
            st.markdown(f"- {w}")

    st.markdown("---")

    # Tips
    st.markdown("### 💡 Actionable Tips")
    for tip in result.get("tips", []):
        st.markdown(f"<div class='tip-box'>🔹 {tip}</div>", unsafe_allow_html=True)

    st.markdown("---")
    st.download_button(
        "⬇️ Download Full Report (JSON)",
        data=json.dumps(result, indent=2),
        file_name="resume_analysis_report.json",
        mime="application/json",
    )
else:
    st.caption("Upload a resume and click **Analyze Resume** to get started.")