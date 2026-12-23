import os
import re
import sqlite3
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai.errors import ServerError
from streamlit.errors import StreamlitSecretNotFoundError

# -------------------- APP CONFIG --------------------
st.set_page_config(
    page_title="SmartEnergy AI Assistant",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "energy_monitoring.db"
load_dotenv(BASE_DIR / ".env")


def get_config_value(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value:
        return value
    try:
        return st.secrets.get(name, default)
    except StreamlitSecretNotFoundError:
        return default


DEFAULT_MODEL = get_config_value("GEMINI_MODEL", "gemini-3.5-flash-lite")
TABLE_NAME = "energy_readings"

# -------------------- CUSTOM STYLE --------------------
st.markdown("""
<style>
    :root {
        --ink: #172033;
        --muted: #64748b;
        --brand: #2563eb;
        --brand-dark: #1d4ed8;
        --line: #dde7f3;
        --surface: #ffffff;
    }
    .stApp {
        background: #f4f7fb;
        color: var(--ink);
    }
    [data-testid="stSidebar"] {
        background: #edf3fa;
        border-right: 1px solid #dce6f1;
    }
    [data-testid="stSidebar"] * {
        color: var(--ink);
    }
    [data-testid="stSidebar"] hr {
        border-color: #d8e3ef;
    }
    .main-title {
        font-size: 2.2rem;
        line-height: 1.2;
        font-weight: 800;
        color: #172033;
        margin-bottom: 4px;
        letter-spacing: -0.02em;
    }
    .subtitle {
        color: #64748b;
        font-size: 1rem;
        margin: 0 0 18px 0;
    }
    .metric-card {
        background: var(--surface);
        border: 1px solid var(--line);
        border-top: 3px solid #3b82f6;
        border-radius: 12px;
        padding: 16px 18px;
        min-height: 96px;
        box-shadow: 0 5px 18px rgba(30, 64, 175, 0.06);
    }
    .metric-label {
        color: #64748b;
        font-size: 0.82rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .metric-value {
        color: #172033;
        font-size: 1.5rem;
        font-weight: 800;
        margin-top: 7px;
    }
    h3 {
        color: #172033 !important;
        font-weight: 750 !important;
    }
    p, label, span {
        color: inherit;
    }
    div[data-testid="stChatMessage"] {
        border: 1px solid #dce7f2;
        border-radius: 12px;
        padding: 12px 14px;
        margin-bottom: 10px;
        background: #ffffff;
        color: #172033;
        box-shadow: 0 3px 12px rgba(30, 64, 175, 0.04);
    }
    div[data-testid="stChatMessage"] p {
        color: #172033;
        line-height: 1.55;
    }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
        background: #eaf2ff;
        border-color: #bdd3f7;
    }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {
        background: #ffffff;
    }
    .stButton > button {
        border-radius: 10px;
        border: 1px solid #cbdaf0;
        background: #ffffff;
        color: #1e3a5f;
        font-weight: 650;
        min-height: 48px;
        box-shadow: 0 2px 8px rgba(30, 64, 175, 0.04);
    }
    .stButton > button:hover {
        border-color: #93b4df;
        color: var(--brand-dark);
        background: #f8fbff;
    }
    [data-testid="stChatInput"] {
        background: #ffffff;
        border: 1px solid #cfdaea;
        border-radius: 12px;
    }
    [data-testid="stChatInput"] textarea {
        color: #172033;
    }
    [data-testid="stExpander"] {
        border: 1px solid #dce7f2;
        border-radius: 10px;
        background: #ffffff;
    }
    [data-testid="stAlert"] {
        border-radius: 10px;
    }
    code {
        color: #1e3a5f;
    }
</style>
""", unsafe_allow_html=True)

# -------------------- DATABASE HELPERS --------------------
def get_connection():
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH.name}. Keep energy_monitoring.db beside app.py."
        )
    # Open SQLite in read-only mode so chatbot-generated SQL cannot modify the DB.
    conn = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def get_schema_and_summary():
    with get_connection() as conn:
        schema = conn.execute(
            "PRAGMA table_info(energy_readings)"
        ).fetchall()
        count = conn.execute(
            "SELECT COUNT(*) AS n FROM energy_readings"
        ).fetchone()["n"]
        buildings = conn.execute(
            "SELECT COUNT(DISTINCT building_name) AS n FROM energy_readings"
        ).fetchone()["n"]
        total_energy = conn.execute(
            "SELECT COALESCE(SUM(energy_consumption), 0) AS n FROM energy_readings"
        ).fetchone()["n"]
        total_cost = conn.execute(
            "SELECT COALESCE(SUM(electricity_cost), 0) AS n FROM energy_readings"
        ).fetchone()["n"]

    schema_text = "\n".join(
        f"- {row['name']} ({row['type']})" for row in schema
    )
    return schema_text, count, buildings, total_energy, total_cost


def clean_sql(raw_sql: str) -> str:
    sql = raw_sql.strip()
    sql = re.sub(r"^```(?:sql)?\s*", "", sql, flags=re.IGNORECASE)
    sql = re.sub(r"\s*```$", "", sql)
    sql = sql.strip().rstrip(";").strip()

    # Only one read-only SELECT statement is permitted.
    if not re.match(r"^(SELECT|WITH)\b", sql, flags=re.IGNORECASE):
        raise ValueError("Only SELECT queries are allowed.")
    if ";" in sql:
        raise ValueError("Multiple SQL statements are not allowed.")

    blocked = re.compile(
        r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|ATTACH|DETACH|"
        r"PRAGMA|VACUUM|REINDEX|TRIGGER|BEGIN|COMMIT|ROLLBACK)\b",
        re.IGNORECASE,
    )
    if blocked.search(sql):
        raise ValueError("The generated SQL contains a restricted operation.")

    # Keep the assistant limited to the uploaded database table.
    table_refs = re.findall(
        r"\b(?:FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_]*)",
        sql,
        flags=re.IGNORECASE,
    )
    if not table_refs or any(t.lower() != TABLE_NAME for t in table_refs):
        raise ValueError(f"Queries must use only the {TABLE_NAME} table.")
    return sql


def run_readonly_query(sql: str):
    with get_connection() as conn:
        cursor = conn.execute(sql)
        rows = cursor.fetchmany(100)
        columns = [d[0] for d in cursor.description] if cursor.description else []
    return columns, [dict(row) for row in rows]


def gemini_text(client, model, prompt):
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
            )
            return (response.text or "").strip()
        except ServerError as e:
            if e.code != 503 or attempt == 2:
                raise
            time.sleep(2 ** attempt)


def is_database_question(question):
    database_keywords = (
        "energy", "electricity", "cost", "consumption", "building",
        "appliance", "meter", "peak", "demand", "reading", "database",
        "table", "abnormal", "highest", "lowest", "total", "average",
        "compare", "status",
    )
    lowered = question.lower()
    return any(keyword in lowered for keyword in database_keywords)


def answer_general_question(client, model, question):
    prompt = f"""
You are SmartEnergy AI Assistant.
Answer exactly what the user asks, accurately and directly.
Follow the user's requested format and level of detail.
For a simple question, give a concise answer. Do not add an introduction,
unrequested background, suggestions, or follow-up questions.
If the request is ambiguous or cannot be answered reliably, say so briefly.
You may answer general knowledge, explanations, follow-up questions, or casual conversation.
Do not claim that general knowledge comes from the local database.

User question: {question}
"""
    return gemini_text(client, model, prompt)


def answer_database_question(client, model, question):
    schema, _, _, _, _ = get_schema_and_summary()

    sql_prompt = f"""
You are a careful SQLite analyst.
Create ONE read-only SQLite SELECT query for the user's question.

Only table available:
{TABLE_NAME}

Exact columns:
{schema}

Rules:
- Return only SQL. No markdown, no explanation.
- Use only the {TABLE_NAME} table.
- Never invent columns or tables.
- Use SQLite syntax.
- For totals use SUM; for averages use AVG; for counts use COUNT.
- If the question asks for a ranking, use ORDER BY and LIMIT.
- Do not use INSERT, UPDATE, DELETE, DROP, ALTER, PRAGMA, or multiple statements.
- If the question cannot be answered from these columns, return:
  SELECT 'NOT_ANSWERABLE_FROM_DATABASE' AS result

User question: {question}
"""
    raw_sql = gemini_text(client, model, sql_prompt)
    sql = clean_sql(raw_sql)
    columns, rows = run_readonly_query(sql)

    result_prompt = f"""
You are SmartEnergy AI Assistant.
Answer the user's question using ONLY the database query result below.
Do not invent values or claim that the database contains information it does not contain.
Answer exactly what was asked, following the user's requested format and level of detail.
Keep the answer concise and omit introductions, unrelated details, and follow-up questions.
If the result says NOT_ANSWERABLE_FROM_DATABASE, state briefly that the database cannot answer it.
Include units only when the database makes them clear.
If multiple rows directly answer the question, show them in a concise table.

User question:
{question}

SQL used:
{sql}

Result columns:
{columns}

Database result (maximum 100 rows):
{rows}
"""
    answer = gemini_text(client, model, result_prompt)
    return answer


# -------------------- SIDEBAR --------------------
with st.sidebar:
    st.markdown("## ⚡ SmartEnergy")
    st.caption("AI-powered energy monitoring assistant")
    st.divider()

    api_key = st.text_input(
        "Gemini API Key",
        value=get_config_value("GEMINI_API_KEY"),
        type="password",
        help="Get a key from Google AI Studio. Do not share it or upload it to GitHub.",
    )
    model_name = st.text_input("Gemini model", value=DEFAULT_MODEL)

    st.divider()
    st.markdown("### Database")
    if DB_PATH.exists():
        st.success("SQLite database connected")
        try:
            schema_text, row_count, building_count, energy_total, cost_total = get_schema_and_summary()
            st.write(f"**Table:** `{TABLE_NAME}`")
            st.write(f"**Readings:** {row_count}")
            st.write(f"**Buildings:** {building_count}")
        except Exception as e:
            st.error(f"Database check failed: {e}")
    else:
        st.error("Database file missing")

    if st.button("🗑️ Clear chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# -------------------- MAIN PAGE --------------------
st.markdown('<div class="main-title">⚡ SmartEnergy AI Assistant</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="subtitle">Ask questions about building energy consumption, appliances, peak demand and electricity costs.</div>',
    unsafe_allow_html=True,
)

if DB_PATH.exists():
    try:
        schema_text, row_count, building_count, energy_total, cost_total = get_schema_and_summary()
        c1, c2, c3, c4 = st.columns(4)
        metrics = [
            ("Total readings", f"{row_count}"),
            ("Buildings", f"{building_count}"),
            ("Energy consumption", f"{energy_total:,.2f}"),
            ("Electricity cost", f"₹{cost_total:,.2f}"),
        ]
        for col, (label, value) in zip([c1, c2, c3, c4], metrics):
            with col:
                st.markdown(
                    f'<div class="metric-card"><div class="metric-label">{label}</div>'
                    f'<div class="metric-value">{value}</div></div>',
                    unsafe_allow_html=True,
                )
    except Exception as e:
        st.warning(f"Could not load dashboard metrics: {e}")

st.markdown("### 💬 Chat with your energy data")

suggestions = [
    "Which building has the highest energy consumption?",
    "What is the total electricity cost?",
    "Which appliance consumes the most energy?",
    "Show all abnormal energy readings.",
]
cols = st.columns(2)
for i, suggestion in enumerate(suggestions):
    with cols[i % 2]:
        if st.button(suggestion, key=f"suggest_{i}", use_container_width=True):
            st.session_state.pending_question = suggestion

if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_question" not in st.session_state:
    st.session_state.pending_question = ""

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

typed_question = st.chat_input("Ask about your energy monitoring database...")
question = typed_question or st.session_state.pending_question
if question:
    st.session_state.pending_question = ""
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    if not api_key:
        answer = "Please add your Gemini API key in the left sidebar or in your .env file."
    elif not DB_PATH.exists():
        answer = "I could not find energy_monitoring.db. Place it in the same folder as app.py."
    else:
        try:
            client = genai.Client(api_key=api_key)
            with st.chat_message("assistant"):
                if is_database_question(question):
                    with st.spinner("Checking the database..."):
                        answer = answer_database_question(client, model_name, question)
                else:
                    with st.spinner("Thinking..."):
                        answer = answer_general_question(client, model_name, question)
                st.markdown(answer)
            st.session_state.messages.append({"role": "assistant", "content": answer})
            st.stop()
        except ServerError as e:
            if e.code == 503:
                answer = "Gemini is temporarily busy due to high demand. Please try again shortly."
            else:
                answer = f"Sorry, I couldn't complete that request. Check your API key, model name, and database. Details: {e}"
        except Exception as e:
            answer = f"Sorry, I couldn't complete that request. Check your API key, model name, and database. Details: {e}"

    with st.chat_message("assistant"):
        st.markdown(answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})

with st.expander("View database columns"):
    st.code(schema_text if DB_PATH.exists() else "Database not connected")
