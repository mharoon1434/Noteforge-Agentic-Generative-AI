"""
NoteForge AI - AI-powered study assistant built with Streamlit and Google Gemini.

Run locally:
    streamlit run app.py

The entire application lives in this single file.
"""

# ============================================================
# 1. IMPORTS AND CONFIGURATION
# ============================================================
import html
import io
import json
import os
import re
import sqlite3
import tempfile
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

import docx  # python-docx: Word document reading
import fitz  # PyMuPDF: PDF reading
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types as genai_types
from gtts import gTTS
from PIL import Image, ImageOps
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from werkzeug.security import check_password_hash, generate_password_hash

try:  # Optional: needed only for correct Urdu glyph shaping in PDFs
    import arabic_reshaper
    from bidi.algorithm import get_display
except ImportError:  # pragma: no cover
    arabic_reshaper = None
    get_display = None

load_dotenv()


# ============================================================
# 2. APPLICATION CONSTANTS AND THEMES
# ============================================================
APP_NAME = "NoteForge AI"
APP_ICON = "🧠"
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "noteforge.db"

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
URDU_FONT_PATH = os.getenv("URDU_FONT_PATH", "")
AI_CALL_LIMIT_PER_SESSION = int(os.getenv("AI_CALL_LIMIT_PER_SESSION", "150"))

MAX_CONTEXT_CHARS = 120_000
MAX_IMAGE_DIM = 2048
MAX_IMAGE_MB = 10
MAX_AUDIO_MB = 20
MAX_DOC_MB = 20

SETUP_MESSAGE = (
    "Gemini API key not found. Copy `.env.example` to `.env`, set "
    "`GEMINI_API_KEY=your_key`, then restart the app."
)

ALLOWED_IMAGE_EXT = {"jpg", "jpeg", "png", "webp"}
ALLOWED_AUDIO_EXT = {"mp3": "audio/mp3", "wav": "audio/wav", "aac": "audio/aac",
                     "ogg": "audio/ogg", "flac": "audio/flac", "aiff": "audio/aiff"}
ALLOWED_DOC_EXT = {"pdf", "docx", "txt"}
FILE_MAGIC = {"pdf": b"%PDF", "docx": b"PK\x03\x04"}

LANGUAGES = ["English", "Urdu", "English and Urdu"]
DIFFICULTIES = ["Easy", "Medium", "Hard"]
DIFFICULTY_HINTS = {
    "Easy": "recall of definitions and basic facts",
    "Medium": "application of concepts to simple problems",
    "Hard": "multi-step reasoning and analysis of relationships between ideas",
}
PROCESSING_MODES = {
    "Mode A: Image to Notes": "image",
    "Mode B: Audio to Notes": "audio",
    "Mode C: Combined Lecture Processing": "combined",
    "Mode D: Documents Only (PDF, DOCX, TXT)": "document",
}
ARABIC_RE = re.compile(r"[\u0600-\u06FF]")

NAV_ITEMS = [
    ("Dashboard", "🏠"), ("My Subjects", "📚"), ("Lecture Studio", "🎙️"),
    ("AI Notes", "📝"), ("Quiz Center", "✅"), ("Flashcards", "🃏"),
    ("AI Study Assistant", "💬"), ("Exam Revision", "🎯"),
    ("Study Analytics", "📊"), ("Settings", "⚙️"),
]
NAV_ICONS = dict(NAV_ITEMS)

CUSTOM_CSS = """
<style>
:root { --nf-purple: #6D28D9; --nf-blue: #2563EB; --nf-ink: #0F172A; --nf-muted: #64748B;
        --nf-border: #E2E8F0; --nf-soft: #F5F3FF; }
.block-container { padding-top: 1.6rem; max-width: 1280px; }
[data-testid="stSidebar"] { background: linear-gradient(180deg, #0F1B3D 0%, #14213D 100%); }
[data-testid="stSidebar"] * { color: #E2E8F0; }
[data-testid="stSidebar"] .stRadio label p { font-size: 0.95rem; }
.nf-brand { font-size: 1.35rem; font-weight: 700; color: #fff; margin-bottom: 0.1rem; }
.nf-brand-sub { font-size: 0.8rem; color: #94A3B8; margin-bottom: 1.2rem; }
.nf-hero { background: linear-gradient(120deg, #6D28D9 0%, #2563EB 100%); color: #fff;
           border-radius: 18px; padding: 1.5rem 1.8rem; margin-bottom: 1.2rem; }
.nf-hero h2 { color: #fff; margin: 0 0 0.25rem 0; }
.nf-hero p { color: #E0E7FF; margin: 0; }
.nf-card { background: #fff; border: 1px solid var(--nf-border); border-radius: 16px;
           padding: 1.1rem 1.2rem; box-shadow: 0 4px 18px rgba(15, 23, 42, 0.06); margin-bottom: 1rem; }
.nf-stat-value { font-size: 1.85rem; font-weight: 700; color: var(--nf-ink); line-height: 1.1; }
.nf-stat-label { color: var(--nf-muted); font-size: 0.85rem; margin-top: 0.25rem; }
.nf-pill { display: inline-block; padding: 0.12rem 0.6rem; border-radius: 999px; background: var(--nf-soft);
           color: #5B21B6; font-size: 0.75rem; font-weight: 600; margin-right: 0.3rem; }
.nf-flashcard { min-height: 180px; display: flex; align-items: center; justify-content: center;
                text-align: center; padding: 2rem; border-radius: 18px; font-size: 1.2rem;
                background: linear-gradient(135deg, #F5F3FF 0%, #EFF6FF 100%);
                border: 1px solid #DDD6FE; color: var(--nf-ink); animation: nfFlip 0.45s ease-out; }
@keyframes nfFlip { from { transform: rotateX(-12deg); opacity: 0.4; } to { transform: none; opacity: 1; } }
.stButton > button { border-radius: 10px; font-weight: 600; }
.stButton > button[kind="primary"] { background: linear-gradient(120deg, #6D28D9, #2563EB); border: none; }
</style>
"""

DB_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lectures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS uploaded_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lecture_id INTEGER REFERENCES lectures(id) ON DELETE CASCADE,
    original_name TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    kind TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    lecture_id INTEGER REFERENCES lectures(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    language TEXT NOT NULL,
    source_mode TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    note_id INTEGER REFERENCES notes(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    question TEXT NOT NULL,
    option_a TEXT NOT NULL,
    option_b TEXT NOT NULL,
    option_c TEXT NOT NULL,
    option_d TEXT NOT NULL,
    answer_index INTEGER NOT NULL,
    explanation TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS quiz_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    quiz_id INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    score INTEGER NOT NULL,
    total INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS flashcards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    note_id INTEGER REFERENCES notes(id) ON DELETE CASCADE,
    front TEXT NOT NULL,
    back TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS study_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    activity_type TEXT NOT NULL,
    description TEXT NOT NULL,
    subject_id INTEGER REFERENCES subjects(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    note_id INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


# ============================================================
# 3. DATABASE INITIALIZATION
# ============================================================
@st.cache_resource(show_spinner=False)
def get_connection():
    """Open (once per server process) the SQLite database and create missing tables."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(DB_SCHEMA)
    lecture_columns = {row["name"] for row in conn.execute("PRAGMA table_info(lectures)").fetchall()}
    if "updated_at" not in lecture_columns:  # migrate databases created before this column existed
        conn.execute("ALTER TABLE lectures ADD COLUMN updated_at TEXT")
        conn.execute("UPDATE lectures SET updated_at = created_at WHERE updated_at IS NULL")
    conn.commit()
    return conn


# ============================================================
# 4. DATABASE OPERATIONS (parameterized queries only)
# ============================================================
def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def db_execute(sql, params=()):
    conn = get_connection()
    cur = conn.execute(sql, params)
    conn.commit()
    return cur.lastrowid


def db_query(sql, params=()):
    return [dict(row) for row in get_connection().execute(sql, params).fetchall()]


def db_one(sql, params=()):
    rows = db_query(sql, params)
    return rows[0] if rows else None


def db_count(sql, params=()):
    row = db_one(sql, params)
    return row["n"] if row else 0


# -- Users ----------------------------------------------------
def create_user(username, display_name, password_hash):
    return db_execute(
        "INSERT INTO users (username, display_name, password_hash, created_at) VALUES (?, ?, ?, ?)",
        (username, display_name, password_hash, now_iso()),
    )


def get_user_by_username(username):
    return db_one("SELECT * FROM users WHERE username = ?", (username,))


def update_user_profile(user_id, display_name):
    db_execute("UPDATE users SET display_name = ? WHERE id = ?", (display_name, user_id))


def update_user_password(user_id, password_hash):
    db_execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))


# -- Subjects and lectures -----------------------------------
def create_subject(user_id, name, description):
    return db_execute(
        "INSERT INTO subjects (user_id, name, description, created_at) VALUES (?, ?, ?, ?)",
        (user_id, name, description, now_iso()),
    )


def update_subject(user_id, subject_id, name, description):
    db_execute(
        "UPDATE subjects SET name = ?, description = ? WHERE id = ? AND user_id = ?",
        (name, description, subject_id, user_id),
    )


def delete_subject(user_id, subject_id):
    db_execute("DELETE FROM subjects WHERE id = ? AND user_id = ?", (subject_id, user_id))


def list_subjects(user_id):
    return db_query("SELECT * FROM subjects WHERE user_id = ? ORDER BY name", (user_id,))


def subject_summaries(user_id):
    """Subjects with lecture, note and progress figures computed in SQL."""
    return db_query(
        """
        SELECT s.id, s.name, s.description, s.created_at,
            (SELECT COUNT(*) FROM lectures l WHERE l.subject_id = s.id) AS lecture_count,
            (SELECT COUNT(*) FROM notes n WHERE n.subject_id = s.id) AS note_count,
            (SELECT COUNT(DISTINCT n.lecture_id) FROM notes n
                WHERE n.subject_id = s.id AND n.lecture_id IS NOT NULL) AS covered_lectures
        FROM subjects s WHERE s.user_id = ? ORDER BY s.name
        """,
        (user_id,),
    )


def create_lecture(user_id, subject_id, title):
    stamp = now_iso()
    return db_execute(
        "INSERT INTO lectures (user_id, subject_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, subject_id, title, stamp, stamp),
    )


def list_lectures(user_id, subject_id=None):
    sql = "SELECT * FROM lectures WHERE user_id = ?"
    params = [user_id]
    if subject_id:
        sql += " AND subject_id = ?"
        params.append(subject_id)
    return db_query(sql + " ORDER BY created_at DESC", tuple(params))


# -- Uploaded files ------------------------------------------
def save_uploaded_file(user_id, lecture_id, original_name, stored_path, mime_type, size_bytes, kind):
    db_execute(
        """INSERT INTO uploaded_files (user_id, lecture_id, original_name, stored_path,
           mime_type, size_bytes, kind, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (user_id, lecture_id, original_name, stored_path, mime_type, size_bytes, kind, now_iso()),
    )


def list_lecture_files(user_id, lecture_id):
    return db_query(
        "SELECT * FROM uploaded_files WHERE user_id = ? AND lecture_id = ? ORDER BY id",
        (user_id, lecture_id),
    )


# -- Notes ----------------------------------------------------
def save_note(user_id, subject_id, lecture_id, title, content, language, source_mode):
    stamp = now_iso()
    return db_execute(
        """INSERT INTO notes (user_id, subject_id, lecture_id, title, content, language,
           source_mode, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (user_id, subject_id, lecture_id, title, content, language, source_mode, stamp, stamp),
    )


def list_notes(user_id, subject_id=None):
    sql = """SELECT n.*, s.name AS subject_name FROM notes n
             JOIN subjects s ON s.id = n.subject_id WHERE n.user_id = ?"""
    params = [user_id]
    if subject_id:
        sql += " AND n.subject_id = ?"
        params.append(subject_id)
    return db_query(sql + " ORDER BY n.created_at DESC", tuple(params))


def get_note(user_id, note_id):
    return db_one(
        """SELECT n.*, s.name AS subject_name FROM notes n
           JOIN subjects s ON s.id = n.subject_id WHERE n.id = ? AND n.user_id = ?""",
        (note_id, user_id),
    )


def update_note(user_id, note_id, title, content):
    db_execute(
        "UPDATE notes SET title = ?, content = ?, updated_at = ? WHERE id = ? AND user_id = ?",
        (title, content, now_iso(), note_id, user_id),
    )


def delete_note(user_id, note_id):
    db_execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id))


# -- Quizzes --------------------------------------------------
def create_quiz(user_id, note_id, title, difficulty):
    return db_execute(
        "INSERT INTO quizzes (user_id, note_id, title, difficulty, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, note_id, title, difficulty, now_iso()),
    )


def add_quiz_question(quiz_id, position, item):
    db_execute(
        """INSERT INTO quiz_questions (quiz_id, position, question, option_a, option_b, option_c,
           option_d, answer_index, explanation) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (quiz_id, position, item["question"], *item["options"], item["answer_index"], item["explanation"]),
    )


def get_quiz_questions(quiz_id):
    rows = db_query("SELECT * FROM quiz_questions WHERE quiz_id = ? ORDER BY position", (quiz_id,))
    for row in rows:
        row["options"] = [row.pop("option_a"), row.pop("option_b"), row.pop("option_c"), row.pop("option_d")]
    return rows


def save_quiz_attempt(user_id, quiz_id, score, total):
    db_execute(
        "INSERT INTO quiz_attempts (user_id, quiz_id, score, total, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, quiz_id, score, total, now_iso()),
    )


def list_quiz_attempts(user_id):
    return db_query(
        """SELECT a.*, q.title, q.difficulty FROM quiz_attempts a
           JOIN quizzes q ON q.id = a.quiz_id WHERE a.user_id = ? ORDER BY a.created_at""",
        (user_id,),
    )


def get_quiz_for_user(user_id, quiz_id):
    return db_one("SELECT * FROM quizzes WHERE id = ? AND user_id = ?", (quiz_id, user_id))


# -- Flashcards -----------------------------------------------
def save_flashcards(user_id, note_id, cards):
    for card in cards:
        db_execute(
            "INSERT INTO flashcards (user_id, note_id, front, back, status, created_at) VALUES (?, ?, ?, ?, 'new', ?)",
            (user_id, note_id, card["front"], card["back"], now_iso()),
        )


def list_flashcards(user_id, note_id=None, status=None):
    sql = """SELECT f.*, n.title AS note_title FROM flashcards f
             LEFT JOIN notes n ON n.id = f.note_id WHERE f.user_id = ?"""
    params = [user_id]
    if note_id:
        sql += " AND f.note_id = ?"
        params.append(note_id)
    if status:
        sql += " AND f.status = ?"
        params.append(status)
    return db_query(sql + " ORDER BY f.id", tuple(params))


def set_flashcard_status(user_id, card_id, status):
    db_execute("UPDATE flashcards SET status = ? WHERE id = ? AND user_id = ?", (status, card_id, user_id))


# -- Activity, chat and analytics -----------------------------
def log_activity(user_id, activity_type, description, subject_id=None):
    db_execute(
        "INSERT INTO study_sessions (user_id, activity_type, description, subject_id, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, activity_type, description, subject_id, now_iso()),
    )


def recent_activity(user_id, limit=8):
    return db_query(
        "SELECT * FROM study_sessions WHERE user_id = ? ORDER BY id DESC LIMIT ?", (user_id, limit)
    )


def weekly_activity(user_id):
    """Session counts for each of the last seven days, including zero-activity days."""
    today = date.today()
    days = [(today - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    rows = db_query(
        """SELECT substr(created_at, 1, 10) AS day, COUNT(*) AS n FROM study_sessions
           WHERE user_id = ? AND substr(created_at, 1, 10) >= ? GROUP BY day""",
        (user_id, days[0]),
    )
    counts = {r["day"]: r["n"] for r in rows}
    return pd.DataFrame({"day": days, "sessions": [counts.get(d, 0) for d in days]})


def save_chat_message(user_id, note_id, role, content):
    db_execute(
        "INSERT INTO chat_history (user_id, note_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, note_id, role, content, now_iso()),
    )


def list_chat(user_id, note_id):
    return db_query(
        "SELECT * FROM chat_history WHERE user_id = ? AND note_id = ? ORDER BY id", (user_id, note_id)
    )


def clear_chat(user_id, note_id):
    db_execute("DELETE FROM chat_history WHERE user_id = ? AND note_id = ?", (user_id, note_id))


# ============================================================
# 5. AUTHENTICATION SYSTEM
# ============================================================
# NOTE: This local authentication is suitable for a prototype or a single-user
# deployment. It is NOT sufficient for a production multi-user service without
# additional measures (HTTPS, rate limiting, account recovery, audit logging).
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,32}$")


def register_user(username, display_name, password):
    username = username.strip().lower()
    if not USERNAME_RE.match(username):
        return False, "Username must be 3 to 32 characters: letters, numbers or underscores."
    if len(password) < 8:
        return False, "Password must be at least 8 characters."
    if get_user_by_username(username):
        return False, "That username is already taken. Choose another."
    create_user(username, display_name.strip() or username, generate_password_hash(password))
    return True, "Account created. You can log in now."


def authenticate_user(username, password):
    user = get_user_by_username(username.strip().lower())
    if user and check_password_hash(user["password_hash"], password):
        return user
    return None


def render_auth_page():
    st.markdown(
        f"""<div class="nf-hero"><h2>{APP_ICON} Welcome to {APP_NAME}</h2>
        <p>Turn whiteboard photos and lecture audio into structured notes, quizzes and flashcards.</p></div>""",
        unsafe_allow_html=True,
    )
    login_tab, register_tab = st.tabs(["Log in", "Create account"])
    with login_tab:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Log in", type="primary", use_container_width=True):
                user = authenticate_user(username, password)
                if user:
                    st.session_state.user = {"id": user["id"], "username": user["username"],
                                             "display_name": user["display_name"]}
                    st.rerun()
                else:
                    st.error("Incorrect username or password.")
    with register_tab:
        with st.form("register_form"):
            display_name = st.text_input("Display name")
            username = st.text_input("Username", help="3 to 32 letters, numbers or underscores")
            password = st.text_input("Password", type="password", help="At least 8 characters")
            if st.form_submit_button("Create account", use_container_width=True):
                ok, message = register_user(username, display_name, password)
                (st.success if ok else st.error)(message)


# ============================================================
# 6. SESSION MANAGEMENT
# ============================================================
def init_session_state():
    defaults = {
        "user": None,
        "nav": "Dashboard",
        "ai_calls": 0,
        "draft": None,
        "active_quiz": None,
        "quiz_result": None,
        "flash_index": 0,
        "flash_flipped": False,
        "revision_sheet": None,
        "revision_title": "",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def go_to(page_name):
    st.session_state.nav = page_name


def logout():
    st.session_state.clear()
    st.rerun()


def current_user_id():
    return st.session_state.user["id"]


# ============================================================
# 7. GEMINI API INTEGRATION
# ============================================================
class AIServiceError(Exception):
    """Raised for any user-facing AI, file or service failure."""


def gemini_configured():
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def ai_ready_notice():
    """Show a setup message on AI pages when no API key is configured."""
    if not gemini_configured():
        st.warning(SETUP_MESSAGE, icon="🔑")
        return False
    return True


def enforce_usage_limit():
    used = st.session_state.get("ai_calls", 0)
    if used >= AI_CALL_LIMIT_PER_SESSION:
        raise AIServiceError(
            f"This session has reached its limit of {AI_CALL_LIMIT_PER_SESSION} AI requests. "
            "Refresh the page to start a new session."
        )
    st.session_state.ai_calls = used + 1


def call_gemini(contents, system_instruction=None, json_output=False, temperature=0.4, retries=5):
    """Send contents to Gemini with retries for transient failures. Returns response text."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise AIServiceError(SETUP_MESSAGE)
    enforce_usage_limit()

    client = genai.Client(api_key=api_key)
    config_args = {"temperature": temperature}
    if system_instruction:
        config_args["system_instruction"] = system_instruction
    if json_output:
        config_args["response_mime_type"] = "application/json"
    config = genai_types.GenerateContentConfig(**config_args)

    last_error = None
    for attempt in range(1, retries + 1):
        try:
            response = client.models.generate_content(model=GEMINI_MODEL, contents=contents, config=config)
            text = (response.text or "").strip()
            if not text:
                raise AIServiceError("Gemini returned an empty response. Please try again.")
            return text
        except AIServiceError:
            raise
        except Exception as exc:  # SDK, network or API errors
            last_error = exc
            message = str(exc).lower()
            transient = any(k in message for k in ("429", "503", "500", "unavailable", "resource_exhausted",
                                                   "deadline", "timeout", "internal"))
            if not transient or attempt == retries:
                break
            time.sleep(min(30, 5 * attempt))
    raise AIServiceError(busy_message(last_error))


def is_transient_gemini_error(exc):
    message = str(exc).lower()
    return any(k in message for k in ("429", "503", "500", "unavailable", "resource_exhausted",
                                      "high demand", "deadline", "timeout", "internal"))


def busy_message(exc):
    if is_transient_gemini_error(exc):
        return ("Gemini is busy right now because of high demand. Your material is safe. "
                "Wait a minute and press Try again.")
    return f"Gemini request failed: {exc}. Check your API key, model name and connection."


def stream_gemini(contents, system_instruction=None, temperature=0.4, retries=5):
    """Yield text chunks from Gemini. Temporary errors are retried, but only before any text has been shown."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise AIServiceError(SETUP_MESSAGE)
    enforce_usage_limit()
    client = genai.Client(api_key=api_key)
    config = genai_types.GenerateContentConfig(temperature=temperature, system_instruction=system_instruction)

    for attempt in range(1, retries + 1):
        started = False
        try:
            for chunk in client.models.generate_content_stream(model=GEMINI_MODEL, contents=contents, config=config):
                if chunk.text:
                    started = True
                    yield chunk.text
            return
        except Exception as exc:
            # Retrying after text was already shown would duplicate it, so only retry before output starts.
            if started or not is_transient_gemini_error(exc) or attempt == retries:
                raise AIServiceError(busy_message(exc)) from exc
            time.sleep(min(30, 5 * attempt))


def parse_json_output(text):
    """Parse a JSON response, tolerating Markdown code fences."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        cleaned = cleaned.rsplit("```", 1)[0]
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AIServiceError("The AI response was not valid JSON. Please try again.") from exc


def truncate_context(text):
    if len(text) <= MAX_CONTEXT_CHARS:
        return text
    return text[:MAX_CONTEXT_CHARS] + "\n\n[Material truncated to fit the model context.]"


# ============================================================
# 8. IMAGE PROCESSING
# ============================================================
def validate_upload(uploaded_file, allowed_exts, max_mb, magic=None):
    """Check extension, size and (where known) file signature. Returns (extension, bytes)."""
    name = uploaded_file.name
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in allowed_exts:
        raise AIServiceError(f"'{name}' is not a supported type. Allowed: {', '.join(sorted(allowed_exts))}.")
    data = uploaded_file.getvalue()
    if not data:
        raise AIServiceError(f"'{name}' is empty.")
    if len(data) > max_mb * 1024 * 1024:
        raise AIServiceError(f"'{name}' is larger than {max_mb} MB.")
    if magic and ext in magic and not data.startswith(magic[ext]):
        raise AIServiceError(f"'{name}' does not appear to be a valid .{ext} file.")
    return ext, data


def prepare_image(data):
    """Validate, orient, downscale and convert an image to JPEG for Gemini."""
    try:
        Image.open(io.BytesIO(data)).verify()
        image = Image.open(io.BytesIO(data))
    except Exception as exc:
        raise AIServiceError("One of the images could not be read. Use a JPG, PNG or WEBP file.") from exc
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((MAX_IMAGE_DIM, MAX_IMAGE_DIM))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=90)
    return buffer.getvalue()


# ============================================================
# 9. AUDIO PROCESSING
# ============================================================
def audio_mime_for(name):
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return ALLOWED_AUDIO_EXT.get(ext)


# ============================================================
# 10. PDF AND DOCUMENT PROCESSING
# ============================================================
def extract_document_text(data, ext):
    try:
        if ext == "pdf":
            with fitz.open(stream=data, filetype="pdf") as pdf:
                return "\n".join(page.get_text() for page in pdf)
        if ext == "docx":
            document = docx.Document(io.BytesIO(data))
            return "\n".join(p.text for p in document.paragraphs)
        if ext == "txt":
            return data.decode("utf-8", errors="replace")
    except Exception as exc:
        raise AIServiceError(f"Could not read the .{ext} document: {exc}") from exc
    raise AIServiceError(f"Unsupported document type: .{ext}")


def store_upload(user_id, lecture_id, original_name, data, mime_type, kind):
    """Write an upload to the local uploads directory and record it in SQLite."""
    folder = UPLOAD_DIR / str(user_id)
    folder.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", original_name)
    path = folder / f"{uuid.uuid4().hex}_{safe_name}"
    path.write_bytes(data)
    save_uploaded_file(user_id, lecture_id, original_name, str(path), mime_type, len(data), kind)
    return path


def detect_mode(images, audio, has_documents=False):
    if images and audio:
        return "combined"
    if audio:
        return "audio"
    if images:
        return "image"
    return "document" if has_documents else "image"


def load_sources_for_lecture(user_id, lecture_id):
    """Reload stored lecture files for reprocessing. Returns (images, audio, document_text, pdfs)."""
    images, audio, doc_texts, pdfs = [], None, [], []
    for item in list_lecture_files(user_id, lecture_id):
        path = Path(item["stored_path"])
        if not path.exists():
            continue
        data = path.read_bytes()
        if item["kind"] == "image":
            images.append(prepare_image(data))
        elif item["kind"] == "audio":
            audio = (data, item["mime_type"])
        elif item["kind"] == "document":
            if path.suffix.lower() == ".pdf":
                pdfs.append(data)
            else:
                doc_texts.append(extract_document_text(data, path.suffix.lstrip(".").lower()))
    return images, audio, "\n\n".join(doc_texts), pdfs


# ============================================================
# 11. AI NOTE GENERATION
# ============================================================
NOTES_SYSTEM = (
    "You are an expert teacher who writes accurate, well-structured study notes. "
    "You never invent facts that are not supported by the provided material."
)

NOTES_PROMPT = """Create structured study notes for the lecture "{title}" in the subject "{subject}".
Source material: {source}.
Language: {language_instruction}

Use this Markdown structure. Omit a section only if the source truly contains nothing for it:
## Lecture Title
## Introduction
## Learning Objectives
## Main Headings (use ### sub-headings for each main topic)
## Definitions
## Detailed Explanations
## Examples
## Mathematical Formulas (write formulas in LaTeX inside $...$ or $$...$$)
## Important Points
## Summary
## Possible Examination Questions

Rules:
- Use only information present in the source material. Do not invent facts.
- Where handwriting or speech is unclear or missing, write [UNCLEAR: short description] instead of guessing.
- Preserve every equation and technical term exactly.
- When the teacher writes something on the board and explains it verbally, merge both into one coherent explanation.
- If you add explanation to make a difficult concept clearer, place it under a sub-heading named "Clarification" so it can be distinguished from the source.
- List any information that seems to be missing from the lecture under "Important Points" as "Possibly missing:".
- Formatting: use ## for main sections and ### for sub-topics. Never write headings as bold text or with extra symbols.
- Use numbered lists (1. 2. 3.) for steps and hyphen bullets (- item) for points. Do not put a number or symbol in front of a heading.
- Write every formula with $...$ inline or $$...$$ on its own line. Never use \\( \\) or \\[ \\].
"""

REVISION_PROMPT = """Create a compact examination revision sheet from the study notes below.
Language: {language_instruction}
Focus topics requested by the student: {focus}

Use this Markdown structure, keeping the total length to roughly two printed pages (about 900 to 1,100 words):
## Important Definitions
## Key Concepts
## Short Questions (with brief answers)
## Long Questions (outline answers)
## Multiple Choice Questions (question, options A to D, and the answer)
## Formula Sheet
## Quick Revision Summary
## Study Priorities

Under "Study Priorities", explain that these are study priorities based on the available material and are not guaranteed examination questions.
Use only information from the notes. Preserve formulas and technical terms exactly.

STUDY NOTES:
{notes}
"""


def language_instruction(language):
    if language == "Urdu":
        return "Write all explanations in Urdu script. Keep standard technical terms and formulas in English."
    if language == "English and Urdu":
        return "For each main section, write the English explanation followed by a concise Urdu explanation in Urdu script."
    return "Write in English."


def build_lecture_contents(mode, title, subject_name, language, images, audio, document_text, pdfs=None):
    """Build the multimodal contents (images, audio, documents and prompt) for Gemini."""
    source_descriptions = {
        "image": "classroom board photographs, in the order given",
        "audio": "a recorded lecture audio file",
        "document": "supplementary documents (PDF, DOCX or TXT) that contain the lecture material",
        "combined": ("classroom board photographs and a recorded lecture audio file. Analyse both together: "
                     "link what the teacher wrote with what was said"),
    }
    contents = [genai_types.Part.from_bytes(data=img, mime_type="image/jpeg") for img in images]
    if audio:
        contents.append(genai_types.Part.from_bytes(data=audio[0], mime_type=audio[1]))
    for pdf_data in pdfs or []:
        contents.append(genai_types.Part.from_bytes(data=pdf_data, mime_type="application/pdf"))
    if document_text:
        contents.append("Supplementary document material:\n" + truncate_context(document_text))
    contents.append(NOTES_PROMPT.format(
        title=title, subject=subject_name, source=source_descriptions[mode],
        language_instruction=language_instruction(language),
    ))
    return contents


def generate_lecture_notes(mode, title, subject_name, language, images, audio, document_text, pdfs=None):
    """Request structured notes from Gemini in one response."""
    contents = build_lecture_contents(mode, title, subject_name, language, images, audio, document_text, pdfs)
    return call_gemini(contents, system_instruction=NOTES_SYSTEM, temperature=0.3)


def stream_lecture_notes(mode, title, subject_name, language, images, audio, document_text, pdfs=None):
    """Yield notes as Gemini writes them, so the page can show live progress."""
    contents = build_lecture_contents(mode, title, subject_name, language, images, audio, document_text, pdfs)
    yield from stream_gemini(contents, system_instruction=NOTES_SYSTEM, temperature=0.3)


def extract_section(markdown, heading):
    """Return the body of a '## heading' section, or an empty string."""
    pattern = rf"^##\s+{re.escape(heading)}\s*$(.*?)(?=^##\s|\Z)"
    match = re.search(pattern, markdown, re.M | re.S | re.I)
    return match.group(1).strip() if match else ""


def extract_topics(markdown):
    return [m.group(2).strip() for m in re.finditer(r"^(#{2,4})\s+(.*)$", markdown, re.M)]


# ============================================================
# 12. QUIZ GENERATION
# ============================================================
QUIZ_PROMPT = """Using ONLY the lecture notes below, write {count} multiple-choice questions at {difficulty} difficulty{topic_clause}.
Difficulty focus: {hint}.
Each question must have exactly four options, one correct answer, and a short explanation of why it is correct.
Return JSON only, in this exact shape:
{{"questions": [{{"question": "...", "options": ["...", "...", "...", "..."], "answer_index": 0, "explanation": "..."}}]}}
answer_index is the zero-based index of the correct option.

LECTURE NOTES:
{notes}
"""


def validate_quiz_payload(payload):
    items = payload.get("questions") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        raise AIServiceError("The AI response did not contain a quiz. Please try again.")
    clean = []
    for item in items:
        try:
            question = str(item["question"]).strip()
            options = [str(o).strip() for o in item["options"]]
            answer_index = int(item["answer_index"])
            explanation = str(item.get("explanation", "")).strip()
        except (KeyError, TypeError, ValueError):
            continue
        if question and len(options) == 4 and all(options) and 0 <= answer_index <= 3:
            clean.append({"question": question, "options": options,
                          "answer_index": answer_index, "explanation": explanation})
    if not clean:
        raise AIServiceError("No valid quiz questions were returned. Please try again.")
    return clean


def generate_quiz_questions(notes_text, difficulty, topic, count):
    topic_clause = "" if topic == "All topics" else f", focused only on the topic '{topic}'"
    prompt = QUIZ_PROMPT.format(count=count, difficulty=difficulty, topic_clause=topic_clause,
                                hint=DIFFICULTY_HINTS[difficulty], notes=truncate_context(notes_text))
    raw = call_gemini([prompt], system_instruction="You write accurate exam questions.",
                      json_output=True, temperature=0.5)
    return validate_quiz_payload(parse_json_output(raw))


# ============================================================
# 13. FLASHCARD GENERATION
# ============================================================
FLASHCARD_PROMPT = """Create {count} study flashcards from the lecture notes below.
Each card has a short question or concept on the front and a clear, concise answer on the back.
Use only the notes. Return JSON only, in this exact shape:
{{"cards": [{{"front": "...", "back": "..."}}]}}

LECTURE NOTES:
{notes}
"""


def generate_flashcards(notes_text, count=12):
    prompt = FLASHCARD_PROMPT.format(count=count, notes=truncate_context(notes_text))
    raw = call_gemini([prompt], system_instruction="You create effective study flashcards.",
                      json_output=True, temperature=0.4)
    payload = parse_json_output(raw)
    cards = payload.get("cards") if isinstance(payload, dict) else None
    if not isinstance(cards, list):
        raise AIServiceError("The AI response did not contain flashcards. Please try again.")
    clean = [{"front": str(c["front"]).strip(), "back": str(c["back"]).strip()}
             for c in cards if isinstance(c, dict) and c.get("front") and c.get("back")]
    if not clean:
        raise AIServiceError("No valid flashcards were returned. Please try again.")
    return clean


# ============================================================
# 14. AI STUDY ASSISTANT
# ============================================================
CHAT_SYSTEM = (
    "You are NoteForge AI's study assistant. Use the selected lecture notes as your primary source. "
    "If the notes do not cover the question, say clearly: 'This is not covered in the selected lecture material.' "
    "You may then give general guidance, clearly labelled as general knowledge and not from the notes. "
    "Never say that something comes from the notes unless it does. Explain formulas step by step. "
)


def answer_study_question(notes_text, history, question, language):
    transcript = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in history[-10:])
    prompt = (
        f"LANGUAGE: {language_instruction(language)}\n\n"
        f"SELECTED LECTURE NOTES:\n{truncate_context(notes_text)}\n\n"
        f"CONVERSATION SO FAR:\n{transcript or '(none)'}\n\n"
        f"STUDENT QUESTION: {question}"
    )
    return call_gemini([prompt], system_instruction=CHAT_SYSTEM, temperature=0.3)


ASSISTANT_QUICK_ACTIONS = {
    "💡 Explain simply": "Explain the main ideas of this lecture in simple terms.",
    "🧮 Explain formulas": "Explain every mathematical formula in these notes step by step.",
    "📝 Summarise": "Give a short summary of this lecture.",
    "🇵🇰 Translate to Urdu": "Translate the key explanations of this lecture into Urdu.",
}


# ============================================================
# 15. REVISION SYSTEM
# ============================================================
def generate_revision_sheet(notes_text, language, focus):
    prompt = REVISION_PROMPT.format(
        language_instruction=language_instruction(language),
        focus=focus or "none specified",
        notes=truncate_context(notes_text),
    )
    return call_gemini([prompt], system_instruction=NOTES_SYSTEM, temperature=0.3)


# ============================================================
# 16. PDF EXPORT (ReportLab)
# ============================================================
def ensure_pdf_fonts():
    """Register the Urdu-capable TTF font if configured. Returns True if available."""
    if "UrduFont" in pdfmetrics.getRegisteredFontNames():
        return True
    if URDU_FONT_PATH and Path(URDU_FONT_PATH).is_file():
        pdfmetrics.registerFont(TTFont("UrduFont", URDU_FONT_PATH))
        return True
    return False


def contains_urdu(text):
    return bool(ARABIC_RE.search(text))


def pdf_markup(text):
    """Convert plain text into safe ReportLab markup, shaping Urdu text when possible."""
    text = str(text)
    urdu = contains_urdu(text)
    if urdu and arabic_reshaper and get_display:
        text = get_display(arabic_reshaper.reshape(text))
    escaped = xml_escape(text)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
    if urdu and "UrduFont" in pdfmetrics.getRegisteredFontNames():
        escaped = f'<font name="UrduFont">{escaped}</font>'
    return escaped


def build_pdf(title, subject, markdown_text):
    """Create a formatted PDF with headings, page numbers, subject and lecture title."""
    ensure_pdf_fonts()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("NFTitle", parent=styles["Title"], fontSize=20, leading=24,
                                 textColor=colors.HexColor("#4C1D95"), spaceAfter=4)
    subtitle_style = ParagraphStyle("NFSub", parent=styles["Normal"], fontSize=10,
                                    textColor=colors.HexColor("#475569"), spaceAfter=10)
    h2 = ParagraphStyle("NFH2", parent=styles["Heading2"], fontSize=14, leading=18,
                        textColor=colors.HexColor("#1E3A8A"), spaceBefore=10, spaceAfter=4)
    h3 = ParagraphStyle("NFH3", parent=styles["Heading3"], fontSize=12, leading=16,
                        textColor=colors.HexColor("#5B21B6"), spaceBefore=8, spaceAfter=3)
    body = ParagraphStyle("NFBody", parent=styles["BodyText"], fontSize=10, leading=14, spaceAfter=4)
    bullet = ParagraphStyle("NFBullet", parent=body, leftIndent=12)

    story = [Paragraph(pdf_markup(title), title_style),
             Paragraph(pdf_markup(f"Subject: {subject}"), subtitle_style)]
    for raw_line in markdown_text.splitlines():
        line = raw_line.rstrip()
        if not line.strip():
            story.append(Spacer(1, 4))
            continue
        if line.lstrip().startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            text = line.lstrip("#").strip()
            story.append(Paragraph(pdf_markup(text), h2 if level <= 2 else h3))
            continue
        bullet_match = re.match(r"^\s*[-*+]\s+(.*)", line)
        if bullet_match:
            story.append(Paragraph("&bull;&nbsp;" + pdf_markup(bullet_match.group(1)), bullet))
            continue
        story.append(Paragraph(pdf_markup(line.strip()), body))

    footer_label = re.sub(r"[^\x20-\x7E]", "?", f"{subject}  |  {title}")[:110]
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=18 * mm, title=title, author=APP_NAME)

    def draw_footer(canvas, _document):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(18 * mm, 10 * mm, footer_label)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()

    doc.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    return buffer.getvalue()


# ============================================================
# 17. TEXT-TO-SPEECH
# ============================================================
def synthesize_speech(text, lang_code):
    """Convert text to MP3 bytes with gTTS. Temporary files are always removed."""
    cleaned = re.sub(r"[#*_`$\\|>]+", " ", text)
    cleaned = " ".join(cleaned.split())[:4500]
    if not cleaned:
        raise AIServiceError("There is no text to read aloud.")
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            tmp_path = tmp.name
        gTTS(text=cleaned, lang=lang_code).save(tmp_path)
        return Path(tmp_path).read_bytes()
    except Exception as exc:
        raise AIServiceError(
            "Audio generation failed. Check your internet connection, or choose a language "
            f"supported by the speech service. Details: {exc}"
        ) from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


# ============================================================
# 18. DASHBOARD
# ============================================================
def dashboard_stats(user_id):
    return {
        "subjects": db_count("SELECT COUNT(*) AS n FROM subjects WHERE user_id = ?", (user_id,)),
        "lectures": db_count("SELECT COUNT(*) AS n FROM lectures WHERE user_id = ?", (user_id,)),
        "notes": db_count("SELECT COUNT(*) AS n FROM notes WHERE user_id = ?", (user_id,)),
        "quizzes": db_count("SELECT COUNT(DISTINCT quiz_id) AS n FROM quiz_attempts WHERE user_id = ?", (user_id,)),
    }


def overall_progress(summaries):
    lectures = sum(s["lecture_count"] for s in summaries)
    covered = sum(s["covered_lectures"] for s in summaries)
    return round(covered / lectures * 100) if lectures else 0


def stat_card(value, label):
    st.markdown(
        f'<div class="nf-card"><div class="nf-stat-value">{value}</div>'
        f'<div class="nf-stat-label">{label}</div></div>',
        unsafe_allow_html=True,
    )


def page_dashboard(user):
    uid = user["id"]
    st.markdown(
        f'<div class="nf-hero"><h2>Good to see you, {html.escape(user["display_name"])}</h2>'
        "<p>Here is where your study material stands today.</p></div>",
        unsafe_allow_html=True,
    )
    ai_ready_notice()
    stats = dashboard_stats(uid)
    summaries = subject_summaries(uid)
    cols = st.columns(5)
    with cols[0]:
        stat_card(stats["subjects"], "Subjects")
    with cols[1]:
        stat_card(stats["lectures"], "Lectures")
    with cols[2]:
        stat_card(stats["notes"], "Notes generated")
    with cols[3]:
        stat_card(stats["quizzes"], "Quizzes completed")
    with cols[4]:
        stat_card(f"{overall_progress(summaries)}%", "Study progress")

    left, right = st.columns([3, 2])
    with left:
        st.subheader("Weekly study activity")
        weekly = weekly_activity(uid)
        fig = px.bar(weekly, x="day", y="sessions", color_discrete_sequence=["#6D28D9"])
        fig.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=260, xaxis_title=None,
                          yaxis_title="Activities", plot_bgcolor="white")
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Subject progress")
        if not summaries:
            st.info("No subjects yet. Create one under My Subjects to get started.")
        for s in summaries:
            pct = round(s["covered_lectures"] / s["lecture_count"] * 100) if s["lecture_count"] else 0
            st.markdown(f"**{html.escape(s['name'])}** · {s['note_count']} notes · {pct}% of lectures covered")
            st.progress(pct / 100)

    with right:
        st.subheader("Quick actions")
        st.button("🎙️ Process a new lecture", use_container_width=True,
                  on_click=go_to, args=("Lecture Studio",))
        st.button("✅ Take a quiz", use_container_width=True, on_click=go_to, args=("Quiz Center",))
        st.button("🃏 Review flashcards", use_container_width=True, on_click=go_to, args=("Flashcards",))
        st.button("🎯 Prepare for exams", use_container_width=True, on_click=go_to, args=("Exam Revision",))

        st.subheader("Recent activity")
        activities = recent_activity(uid)
        if not activities:
            st.caption("Your recent study activity will appear here.")
        for item in activities:
            st.markdown(f"- {html.escape(item['description'])}  \n  <span style='color:#64748B;font-size:0.8rem'>"
                        f"{item['created_at'][:16].replace('T', ' ')}</span>", unsafe_allow_html=True)

        st.subheader("Recently generated notes")
        for note in list_notes(uid)[:4]:
            st.markdown(f"**{html.escape(note['title'])}**  \n<span class='nf-pill'>{html.escape(note['subject_name'])}</span>",
                        unsafe_allow_html=True)


# ============================================================
# 19. SUBJECT MANAGEMENT
# ============================================================
def page_subjects(user):
    uid = user["id"]
    st.header("📚 My Subjects")

    with st.expander("➕ Create a subject", expanded=not list_subjects(uid)):
        with st.form("create_subject_form", clear_on_submit=True):
            name = st.text_input("Subject name", placeholder="e.g. Applied Physics")
            description = st.text_area("Description", placeholder="Optional short description")
            if st.form_submit_button("Create subject", type="primary"):
                if not name.strip():
                    st.error("Enter a subject name.")
                else:
                    create_subject(uid, name.strip(), description.strip())
                    log_activity(uid, "subject", f"Created subject: {name.strip()}")
                    st.toast("Subject created.", icon="✅")
                    st.rerun()

    summaries = subject_summaries(uid)
    if not summaries:
        st.info("You have no subjects yet.")
        return

    for s in summaries:
        pct = round(s["covered_lectures"] / s["lecture_count"] * 100) if s["lecture_count"] else 0
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
            c1.markdown(f"**{html.escape(s['name'])}**  \n{html.escape(s['description'] or 'No description')}")
            c2.metric("Lectures", s["lecture_count"])
            c3.metric("Notes", s["note_count"])
            c4.metric("Progress", f"{pct}%")
            with st.expander("Details, lectures and edits"):
                lectures = list_lectures(uid, s["id"])
                st.markdown("**Lectures**")
                all_subjects = list_subjects(uid)
                if not lectures:
                    st.caption("No lectures yet.")
                for lec in lectures:
                    lec_id = lec["id"]
                    last_changed = (lec.get("updated_at") or lec["created_at"])[:10]
                    with st.container(border=True):
                        info_col, manage_col = st.columns([4, 1])
                        info_col.markdown(f"**{html.escape(lec['title'])}**  \n"
                                          f"Added {lec['created_at'][:10]} · Last changed {last_changed}")
                        managing = manage_col.toggle("Manage", key=f"manage_lec_{lec_id}")
                        if managing:
                            current_index = next((i for i, sub in enumerate(all_subjects)
                                                  if sub["id"] == lec["subject_id"]), 0)
                            with st.form(f"edit_lecture_{lec_id}"):
                                new_title = st.text_input("Lecture title", value=lec["title"])
                                new_subject = st.selectbox("Subject", all_subjects, index=current_index,
                                                           format_func=lambda sub: sub["name"])
                                if st.form_submit_button("Save lecture", type="primary"):
                                    clean_title = new_title.strip()
                                    if not clean_title:
                                        st.error("Enter a lecture title.")
                                    else:
                                        refresh_lecture(uid, lec_id, clean_title, new_subject["id"])
                                        log_activity(uid, "lecture", f"Updated lecture: {clean_title}",
                                                     new_subject["id"])
                                        st.toast("Lecture updated.", icon="✅")
                                        st.rerun()

                            st.markdown("**Delete this lecture**")
                            confirm_lec = st.checkbox(
                                "I understand this deletes the lecture and its uploaded files. "
                                "Its notes are kept but no longer linked to a lecture.",
                                key=f"confirm_lec_{lec_id}")
                            if st.button("Delete lecture", key=f"del_lec_{lec_id}", disabled=not confirm_lec):
                                log_activity(uid, "lecture", f"Deleted lecture: {lec['title']}", lec["subject_id"])
                                delete_lecture(uid, lec_id)
                                if st.session_state.draft and st.session_state.draft.get("lecture_id") == lec_id:
                                    st.session_state.draft = None
                                st.toast("Lecture deleted.", icon="🗑️")
                                st.rerun()
                with st.form(f"lecture_form_{s['id']}", clear_on_submit=True):
                    lecture_title = st.text_input("Add a lecture", key=f"lt_{s['id']}",
                                                  placeholder="Lecture title")
                    if st.form_submit_button("Add lecture"):
                        if lecture_title.strip():
                            create_lecture(uid, s["id"], lecture_title.strip())
                            st.rerun()
                        else:
                            st.error("Enter a lecture title.")
                st.markdown("**Edit subject**")
                with st.form(f"edit_subject_{s['id']}"):
                    new_name = st.text_input("Name", value=s["name"])
                    new_desc = st.text_area("Description", value=s["description"] or "")
                    if st.form_submit_button("Save changes"):
                        update_subject(uid, s["id"], new_name.strip() or s["name"], new_desc.strip())
                        st.toast("Subject updated.", icon="✅")
                        st.rerun()
                confirm = st.checkbox("I understand deleting this subject removes its lectures, notes and flashcards.",
                                      key=f"confirm_del_{s['id']}")
                if st.button("Delete subject", key=f"del_{s['id']}", disabled=not confirm):
                    delete_subject(uid, s["id"])
                    st.toast("Subject deleted.", icon="🗑️")
                    st.rerun()


# ============================================================
# 20. LECTURE MANAGEMENT AND LECTURE STUDIO
# ============================================================
def normalize_markdown(text):
    """Prepare AI output for st.markdown: convert \\( \\) and \\[ \\] math to $ and $$, and tidy headings."""
    text = re.sub(r"\\\[(.*?)\\\]", lambda m: "$$" + m.group(1).strip() + "$$", text, flags=re.S)
    text = re.sub(r"\\\((.*?)\\\)", lambda m: "$" + m.group(1).strip() + "$", text, flags=re.S)
    text = re.sub(r"[ \t]+\n", "\n", text)              # trailing spaces
    text = re.sub(r"\n(#{1,6} )", r"\n\n\1", text)      # blank line before each heading
    return text.strip()


def get_lecture(user_id, lecture_id):
    return db_one("SELECT * FROM lectures WHERE id = ? AND user_id = ?", (lecture_id, user_id))


def refresh_lecture(user_id, lecture_id, title, subject_id):
    """Rename a lecture and/or move it to another subject, recording when it was changed."""
    db_execute("UPDATE lectures SET title = ?, subject_id = ?, updated_at = ? WHERE id = ? AND user_id = ?",
               (title, subject_id, now_iso(), lecture_id, user_id))
    # Keep the lecture's notes in the same subject so subject counts stay correct.
    db_execute("UPDATE notes SET subject_id = ? WHERE lecture_id = ? AND user_id = ?",
               (subject_id, lecture_id, user_id))


def delete_lecture(user_id, lecture_id):
    """Delete a lecture and its uploaded files. Its notes are kept but unlinked from the lecture."""
    clear_lecture_sources(user_id, lecture_id)
    db_execute("DELETE FROM lectures WHERE id = ? AND user_id = ?", (lecture_id, user_id))


def clear_lecture_sources(user_id, lecture_id):
    """Remove a lecture's stored upload files (disk and database) before they are replaced."""
    for item in list_lecture_files(user_id, lecture_id):
        try:
            Path(item["stored_path"]).unlink(missing_ok=True)
        except OSError:
            pass
    db_execute("DELETE FROM uploaded_files WHERE lecture_id = ? AND user_id = ?", (lecture_id, user_id))


def discard_draft_lecture(user_id, draft):
    """Delete the unsaved lecture created for a draft so discarding leaves no empty copy behind."""
    if draft and draft.get("lecture_id"):
        clear_lecture_sources(user_id, draft["lecture_id"])
        db_execute("DELETE FROM lectures WHERE id = ? AND user_id = ?", (draft["lecture_id"], user_id))


def run_lecture_generation(uid, subject, title, language, mode, images, audio, documents):
    """Check the uploads, stream the notes with a visible progress bar, then save them as a draft."""
    progress = st.progress(0, text="Step 1 of 4: Checking your files")
    live_box = st.empty()
    try:
        image_payloads = []
        for img in images or []:
            _, data = validate_upload(img, ALLOWED_IMAGE_EXT, MAX_IMAGE_MB)
            image_payloads.append(prepare_image(data))
        audio_payload = None
        if audio:
            _, data = validate_upload(audio, set(ALLOWED_AUDIO_EXT), MAX_AUDIO_MB)
            audio_payload = (data, audio_mime_for(audio.name))
        doc_texts, pdf_payloads = [], []
        for doc in documents or []:
            ext, data = validate_upload(doc, ALLOWED_DOC_EXT, MAX_DOC_MB, FILE_MAGIC)
            if ext == "pdf":
                pdf_payloads.append(data)  # sent to Gemini as the PDF itself, so diagrams and scans are read
            else:
                doc_texts.append(extract_document_text(data, ext))

        progress.progress(15, text="Step 2 of 4: Sending your material to Gemini (this can take up to a minute)")
        pieces = []
        for chunk in stream_lecture_notes(mode, title, subject["name"], language,
                                          image_payloads, audio_payload, "\n\n".join(doc_texts),
                                          pdfs=pdf_payloads):
            pieces.append(chunk)
            so_far = "".join(pieces)
            progress.progress(min(90, 15 + len(so_far) // 100),
                              text=f"Step 3 of 4: Writing your notes ({len(so_far.split())} words so far)")
            live_box.markdown(so_far + " ▌")

        notes = "".join(pieces).strip()
        if not notes:
            raise AIServiceError("Gemini returned an empty response. Please try again.")
        live_box.empty()

        progress.progress(95, text="Step 4 of 4: Saving the lecture and your uploads")
        existing = st.session_state.draft
        if existing and existing.get("lecture_id"):
            # Try again: reuse the same lecture and replace its files, so no copy is created
            lecture_id = existing["lecture_id"]
            refresh_lecture(uid, lecture_id, title, subject["id"])
            clear_lecture_sources(uid, lecture_id)
        else:
            lecture_id = create_lecture(uid, subject["id"], title)  # created only after notes succeed
        for img in images or []:
            store_upload(uid, lecture_id, img.name, img.getvalue(), "image/jpeg", "image")
        if audio:
            store_upload(uid, lecture_id, audio.name, audio.getvalue(), audio_payload[1], "audio")
        for doc in documents or []:
            store_upload(uid, lecture_id, doc.name, doc.getvalue(), "application/octet-stream", "document")

        st.session_state.draft = {
            "title": title, "subject_id": subject["id"], "lecture_id": lecture_id,
            "language": language, "mode": mode, "content": notes,
        }
        st.session_state.pop("draft_text", None)
        progress.progress(100, text="Done: your notes are ready to review below.")
    except AIServiceError as exc:
        live_box.empty()
        progress.empty()
        st.error(str(exc))
    except Exception as exc:  # unexpected failures must not crash the app
        live_box.empty()
        progress.empty()
        st.error(f"Unexpected error while processing the lecture: {exc}")


def page_lecture_studio(user):
    uid = user["id"]
    st.header("🎙️ Lecture Studio")
    st.caption("Upload board photographs, lecture audio and supporting documents. "
               "NoteForge AI turns them into structured notes.")
    ai_ready_notice()

    subjects = list_subjects(uid)
    if not subjects:
        st.info("Create a subject under My Subjects before processing a lecture.")
        return

    col_a, col_b = st.columns([1, 1])
    with col_a:
        subject = st.selectbox("Subject", subjects, format_func=lambda s: s["name"])
        title = st.text_input("Lecture title", placeholder="e.g. Newton's Second Law")
    with col_b:
        language = st.selectbox("Output language", LANGUAGES)
        mode_label = st.radio("Processing mode", list(PROCESSING_MODES), index=2)
    mode = PROCESSING_MODES[mode_label]

    st.markdown("##### Upload sources")
    images = st.file_uploader("Board or whiteboard photographs (JPG, PNG, WEBP)",
                              type=sorted(ALLOWED_IMAGE_EXT), accept_multiple_files=True, key="up_images")
    audio = st.file_uploader("Lecture audio recording", type=list(ALLOWED_AUDIO_EXT), key="up_audio")
    documents = st.file_uploader("Supporting documents (PDF, DOCX, TXT)", type=sorted(ALLOWED_DOC_EXT),
                                 accept_multiple_files=True, key="up_docs")

    if images:
        st.markdown("**Image preview**")
        st.image([img.getvalue() for img in images], width=170, caption=[i.name for i in images])
    if audio:
        st.markdown("**Audio preview**")
        st.audio(audio.getvalue(), format=audio_mime_for(audio.name) or "audio/mp3")
    if documents:
        st.markdown("**Documents:** " + ", ".join(d.name for d in documents))

    requirements_ok = {
        "image": bool(images),
        "audio": bool(audio),
        "combined": bool(images) and bool(audio),
        "document": bool(documents),
    }[mode]
    requirement_text = {
        "image": "Mode A needs at least one board photograph.",
        "audio": "Mode B needs a lecture audio recording.",
        "combined": "Mode C needs at least one board photograph and one lecture audio recording.",
        "document": "Mode D needs at least one PDF, DOCX or TXT document.",
    }[mode]
    if not requirements_ok:
        st.info(requirement_text)

    if not requirements_ok:
        st.caption("⏳ Waiting for your upload. Add the file(s) above and the Generate button will unlock.")

    button_label = "🔁 Try again" if st.session_state.draft else "✨ Generate study notes"
    if st.button(button_label, type="primary", use_container_width=True,
                 disabled=not (requirements_ok and gemini_configured())):
        if not title.strip():
            st.error("Enter a lecture title before generating notes.")
        else:
            run_lecture_generation(uid, subject, title.strip(), language, mode, images, audio, documents)

    draft = st.session_state.draft
    if draft:
        st.divider()
        st.subheader(f"Review: {draft['title']}")
        st.caption(f"Language: {draft['language']} · Mode: {draft['mode']}")
        tab_preview, tab_edit = st.tabs(["📖 Preview", "✏️ Edit"])
        with tab_edit:
            edited = st.text_area("Generated notes (editable)", value=draft["content"], height=460,
                                  key="draft_text")
        with tab_preview:
            st.markdown(normalize_markdown(edited))
        c1, c2 = st.columns(2)
        if c1.button("💾 Save notes", type="primary", use_container_width=True):
            note_id = save_note(uid, draft["subject_id"], draft["lecture_id"], draft["title"],
                                edited, draft["language"], draft["mode"])
            subject_name = next((s["name"] for s in subjects if s["id"] == draft["subject_id"]), "")
            log_activity(uid, "notes", f"Generated notes: {draft['title']} ({subject_name})", draft["subject_id"])
            st.session_state.draft = None
            st.toast("Notes saved to AI Notes.", icon="✅")
            st.success(f"Saved as note #{note_id}. Find it under AI Notes.")
        if c2.button("🗑️ Discard draft", use_container_width=True):
            discard_draft_lecture(uid, draft)
            st.session_state.draft = None
            st.rerun()


# ============================================================
# 21. AI NOTES
# ============================================================
def page_ai_notes(user):
    uid = user["id"]
    st.header("📝 AI Notes")
    subjects = list_subjects(uid)
    c1, c2 = st.columns([1, 2])
    subject_filter = c1.selectbox("Subject", [None] + subjects,
                                  format_func=lambda s: "All subjects" if s is None else s["name"])
    query = c2.text_input("Search notes", placeholder="Search by title or content")

    notes = list_notes(uid, subject_filter["id"] if subject_filter else None)
    if query.strip():
        needle = query.strip().lower()
        notes = [n for n in notes if needle in n["title"].lower() or needle in n["content"].lower()]
    if not notes:
        st.info("No notes match. Generate notes in Lecture Studio.")
        return

    note = st.selectbox("Note", notes,
                        format_func=lambda n: f"{n['title']}  ·  {n['subject_name']}  ·  {n['created_at'][:10]}")
    st.markdown(f"<span class='nf-pill'>{html.escape(note['subject_name'])}</span>"
                f"<span class='nf-pill'>{html.escape(note['language'])}</span>", unsafe_allow_html=True)

    tab_read, tab_edit, tab_listen, tab_actions = st.tabs(["📖 Read", "✏️ Edit", "🔊 Listen", "⚙️ Actions"])
    with tab_read:
        st.markdown(normalize_markdown(note["content"]))
    with tab_edit:
        new_title = st.text_input("Title", value=note["title"], key=f"title_{note['id']}")
        new_content = st.text_area("Content", value=note["content"], height=480, key=f"edit_{note['id']}")
        if st.button("Save changes", type="primary", key=f"save_{note['id']}"):
            update_note(uid, note["id"], new_title.strip() or note["title"], new_content)
            st.toast("Note saved.", icon="✅")
            st.rerun()
    with tab_listen:
        voice = st.selectbox("Voice language", ["English", "Urdu"], key=f"voice_{note['id']}")
        if st.button("Generate audio", key=f"tts_{note['id']}"):
            try:
                with st.spinner("Generating speech..."):
                    audio_bytes = synthesize_speech(note["content"], {"English": "en", "Urdu": "ur"}[voice])
                st.audio(audio_bytes, format="audio/mp3")
                log_activity(uid, "tts", f"Listened to notes: {note['title']}", note["subject_id"])
            except AIServiceError as exc:
                st.error(str(exc))
    with tab_actions:
        st.markdown("**Copy notes**")
        st.code(note["content"], language="markdown")
        pdf_bytes = build_pdf(note["title"], note["subject_name"], note["content"])
        st.download_button("⬇️ Download as PDF", data=pdf_bytes,
                           file_name=f"{re.sub(r'[^A-Za-z0-9_-]+', '_', note['title'])}.pdf",
                           mime="application/pdf")

        st.markdown("**Reprocess from original sources**")
        if note["lecture_id"]:
            if st.button("🔁 Reprocess notes", key=f"rep_{note['id']}"):
                try:
                    with st.spinner("Reprocessing with Gemini..."):
                        images, audio, doc_text, pdfs = load_sources_for_lecture(uid, note["lecture_id"])
                        mode = detect_mode(images, audio, has_documents=bool(doc_text or pdfs))
                        content = generate_lecture_notes(mode, note["title"], note["subject_name"],
                                                         note["language"], images, audio, doc_text, pdfs=pdfs)
                    update_note(uid, note["id"], note["title"], content)
                    st.toast("Notes reprocessed.", icon="🔁")
                    st.rerun()
                except AIServiceError as exc:
                    st.error(str(exc))
        else:
            st.caption("The original lecture files for this note are not linked, so it cannot be reprocessed.")

        st.markdown("**Delete note**")
        confirm = st.checkbox("I want to delete this note permanently.", key=f"confirm_note_{note['id']}")
        if st.button("🗑️ Delete note", disabled=not confirm, key=f"delnote_{note['id']}"):
            delete_note(uid, note["id"])
            st.toast("Note deleted.", icon="🗑️")
            st.rerun()


# ============================================================
# 22. QUIZ CENTER
# ============================================================
def feedback_message(percentage):
    if percentage >= 80:
        return "Excellent work. You have a strong grasp of this material."
    if percentage >= 50:
        return "Good progress. Review the explanations for the questions you missed."
    return "Keep going. Revisit the notes for this topic, then try the quiz again."


def page_quiz_center(user):
    uid = user["id"]
    st.header("✅ Quiz Center")
    notes = list_notes(uid)
    if not notes:
        st.info("Generate notes first. Quizzes are created from saved notes.")
        return
    ai_ready_notice()

    c1, c2, c3 = st.columns([2, 2, 1])
    note = c1.selectbox("Source note", notes,
                        format_func=lambda n: f"{n['title']} · {n['subject_name']}", key="quiz_note")
    topic = c2.selectbox("Topic", ["All topics"] + extract_topics(note["content"]), key="quiz_topic")
    count = c3.number_input("Questions", min_value=3, max_value=15, value=5, step=1)
    difficulty = st.radio("Difficulty", DIFFICULTIES, index=1, horizontal=True)

    if st.button("🧪 Generate quiz", type="primary", disabled=not gemini_configured()):
        try:
            with st.spinner("Writing questions from your notes..."):
                items = generate_quiz_questions(note["content"], difficulty, topic, int(count))
                quiz_id = create_quiz(uid, note["id"], f"{note['title']} ({difficulty})", difficulty)
                for position, item in enumerate(items, start=1):
                    add_quiz_question(quiz_id, position, item)
            st.session_state.active_quiz = {"id": quiz_id, "title": f"{note['title']} ({difficulty})"}
            st.session_state.quiz_result = None
            log_activity(uid, "quiz", f"Generated {difficulty} quiz: {note['title']}", note["subject_id"])
        except AIServiceError as exc:
            st.error(str(exc))

    active = st.session_state.active_quiz
    if active and st.session_state.quiz_result is None:
        questions = get_quiz_questions(active["id"])
        st.subheader(active["title"])
        with st.form("quiz_form"):
            for i, q in enumerate(questions):
                st.markdown(f"**{i + 1}. {html.escape(q['question'])}**")
                st.radio(
                    f"Answer for question {i + 1}", options=[0, 1, 2, 3], index=None,
                    format_func=lambda idx, opts=q["options"]: f"{'ABCD'[idx]}. {opts[idx]}",
                    key=f"ans_{active['id']}_{i}", label_visibility="collapsed",
                )
            submitted = st.form_submit_button("Submit quiz", type="primary")
        if submitted:
            results, score = [], 0
            for i, q in enumerate(questions):
                selected = st.session_state.get(f"ans_{active['id']}_{i}")
                correct = selected == q["answer_index"]
                score += int(correct)
                results.append({"question": q["question"], "options": q["options"], "selected": selected,
                                "answer_index": q["answer_index"], "explanation": q["explanation"],
                                "correct": correct})
            save_quiz_attempt(uid, active["id"], score, len(questions))
            log_activity(uid, "quiz", f"Completed quiz: {active['title']} ({score}/{len(questions)})")
            st.session_state.quiz_result = {"score": score, "total": len(questions), "items": results}
            st.rerun()

    result = st.session_state.quiz_result
    if result:
        total, correct = result["total"], result["score"]
        pct = round(correct / total * 100) if total else 0
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total questions", total)
        m2.metric("Correct", correct)
        m3.metric("Incorrect", total - correct)
        m4.metric("Score", f"{pct}%")
        st.progress(pct / 100)
        st.info(feedback_message(pct))
        for i, item in enumerate(result["items"], start=1):
            icon = "✅" if item["correct"] else "❌"
            with st.expander(f"{icon} Question {i}: {item['question']}"):
                chosen = "No answer" if item["selected"] is None else item["options"][item["selected"]]
                st.markdown(f"Your answer: **{html.escape(chosen)}**")
                st.markdown(f"Correct answer: **{html.escape(item['options'][item['answer_index']])}**")
                if item["explanation"]:
                    st.markdown(f"Explanation: {html.escape(item['explanation'])}")
        if st.button("Start a new quiz"):
            st.session_state.active_quiz = None
            st.session_state.quiz_result = None
            st.rerun()

    attempts = list_quiz_attempts(uid)
    if attempts:
        st.subheader("Previous attempts")
        history = pd.DataFrame(attempts)
        history["Score"] = history.apply(lambda r: f"{r['score']}/{r['total']}", axis=1)
        st.dataframe(history[["created_at", "title", "Score"]].rename(
            columns={"created_at": "Date", "title": "Quiz"}), use_container_width=True, hide_index=True)


# ============================================================
# 23. FLASHCARDS
# ============================================================
def page_flashcards(user):
    uid = user["id"]
    st.header("🃏 Flashcards")
    notes = list_notes(uid)
    if not notes:
        st.info("Generate notes first. Flashcards are created from saved notes.")
        return
    ai_ready_notice()

    c1, c2, c3 = st.columns([2, 1, 1])
    note = c1.selectbox("Note", notes, format_func=lambda n: f"{n['title']} · {n['subject_name']}",
                        key="flash_note")
    if c2.button("✨ Generate flashcards", type="primary", disabled=not gemini_configured()):
        try:
            with st.spinner("Creating flashcards..."):
                cards = generate_flashcards(note["content"])
                save_flashcards(uid, note["id"], cards)
            log_activity(uid, "flashcards", f"Created {len(cards)} flashcards: {note['title']}", note["subject_id"])
            st.toast(f"{len(cards)} flashcards saved.", icon="🃏")
            st.session_state.flash_index = 0
            st.session_state.flash_flipped = False
        except AIServiceError as exc:
            st.error(str(exc))

    status_label = c3.selectbox("Show", ["All", "New", "Understood", "For revision"])
    status_map = {"All": None, "New": "new", "Understood": "understood", "For revision": "revision"}
    cards = list_flashcards(uid, note["id"], status_map[status_label])
    if not cards:
        st.info("No flashcards match this filter yet.")
        return

    index = min(st.session_state.flash_index, len(cards) - 1)
    card = cards[index]
    st.progress((index + 1) / len(cards), text=f"Card {index + 1} of {len(cards)} · status: {card['status']}")
    face = card["back"] if st.session_state.flash_flipped else card["front"]
    label = "Answer" if st.session_state.flash_flipped else "Question"
    st.markdown(f"<div class='nf-flashcard'><div><div class='nf-stat-label'>{label}</div>"
                f"<div style='margin-top:.6rem'>{html.escape(face)}</div></div></div>", unsafe_allow_html=True)

    def move(step):
        st.session_state.flash_index = max(0, min(len(cards) - 1, index + step))
        st.session_state.flash_flipped = False

    def flip():
        st.session_state.flash_flipped = not st.session_state.flash_flipped

    b1, b2, b3, b4, b5 = st.columns(5)
    b1.button("⬅️ Previous", on_click=move, args=(-1,), disabled=index == 0, use_container_width=True)
    b2.button("🔄 Flip", on_click=flip, use_container_width=True)
    b3.button("✅ Understood", on_click=lambda: (set_flashcard_status(uid, card["id"], "understood"),
                                                  move(1)), use_container_width=True)
    b4.button("🔁 Revise again", on_click=lambda: (set_flashcard_status(uid, card["id"], "revision"),
                                                    move(1)), use_container_width=True)
    b5.button("Next ➡️", on_click=move, args=(1,), disabled=index >= len(cards) - 1, use_container_width=True)

    deck_pdf = build_pdf(f"Flashcards: {note['title']}", note["subject_name"],
                         "\n".join(f"## Card {i}\n**Q:** {c['front']}\n\n**A:** {c['back']}"
                                   for i, c in enumerate(cards, start=1)))
    st.download_button("⬇️ Download flashcards as PDF", data=deck_pdf, file_name="flashcards.pdf",
                       mime="application/pdf")


# ============================================================
# 24. AI STUDY ASSISTANT
# ============================================================
def page_assistant(user):
    uid = user["id"]
    st.header("💬 AI Study Assistant")
    notes = list_notes(uid)
    if not notes:
        st.info("Generate notes first. The assistant answers using your saved lecture notes.")
        return
    ai_ready_notice()

    c1, c2 = st.columns([3, 1])
    note = c1.selectbox("Lecture notes to use", notes,
                        format_func=lambda n: f"{n['title']} · {n['subject_name']}", key="chat_note")
    if c2.button("🧹 Clear chat", use_container_width=True):
        clear_chat(uid, note["id"])
        st.rerun()

    st.caption("Answers come from the selected notes. If a topic is not covered, the assistant will say so.")
    quick_cols = st.columns(len(ASSISTANT_QUICK_ACTIONS))
    prompt = None
    for col, (label, text) in zip(quick_cols, ASSISTANT_QUICK_ACTIONS.items()):
        if col.button(label, use_container_width=True, disabled=not gemini_configured()):
            prompt = text
    typed = st.chat_input("Ask about this lecture, e.g. 'Compare kinetic and potential energy'",
                          disabled=not gemini_configured())
    prompt = typed or prompt

    if prompt:
        history = list_chat(uid, note["id"])
        try:
            with st.spinner("Thinking with your notes..."):
                answer = answer_study_question(note["content"], history, prompt, "English")
            save_chat_message(uid, note["id"], "user", prompt)
            save_chat_message(uid, note["id"], "assistant", answer)
            log_activity(uid, "chat", f"Asked assistant about: {note['title']}", note["subject_id"])
        except AIServiceError as exc:
            st.error(str(exc))

    for message in list_chat(uid, note["id"]):
        with st.chat_message("user" if message["role"] == "user" else "assistant", avatar=None):
            st.markdown(message["content"])


# ============================================================
# 25. EXAM REVISION
# ============================================================
def page_exam_revision(user):
    uid = user["id"]
    st.header("🎯 Exam Revision")
    st.caption("Build a compact revision sheet from one or more lectures.")
    subjects = list_subjects(uid)
    if not subjects:
        st.info("Create a subject and generate notes first.")
        return
    ai_ready_notice()

    subject = st.selectbox("Subject", subjects, format_func=lambda s: s["name"])
    subject_notes = list_notes(uid, subject["id"])
    if not subject_notes:
        st.info("This subject has no notes yet. Generate notes in Lecture Studio.")
        return
    selected = st.multiselect("Lectures to revise", subject_notes,
                              default=subject_notes[:1], format_func=lambda n: n["title"])
    c1, c2 = st.columns(2)
    language = c1.selectbox("Revision language", LANGUAGES, key="rev_lang")
    focus = c2.text_input("Focus topics (optional)", placeholder="e.g. energy conservation, pulley systems")

    if st.button("🎯 Generate revision sheet", type="primary", disabled=not (selected and gemini_configured())):
        combined = "\n\n".join(f"# {n['title']}\n{n['content']}" for n in selected)
        try:
            with st.spinner("Preparing your revision sheet..."):
                sheet = generate_revision_sheet(combined, language, focus)
            st.session_state.revision_sheet = sheet
            st.session_state.revision_title = f"Exam Revision: {subject['name']}"
            log_activity(uid, "revision", f"Generated revision sheet: {subject['name']}", subject["id"])
        except AIServiceError as exc:
            st.error(str(exc))

    if st.session_state.revision_sheet:
        st.divider()
        st.markdown(st.session_state.revision_sheet)
        st.caption("These are study priorities based on your material, not guaranteed examination questions.")
        if contains_urdu(st.session_state.revision_sheet) and not ensure_pdf_fonts():
            st.warning("Urdu text needs a font. Set URDU_FONT_PATH in .env to a TTF font with Urdu glyphs "
                       "(for example Noto Naskh Arabic) for correct PDF output.")
        pdf_bytes = build_pdf(st.session_state.revision_title, subject["name"], st.session_state.revision_sheet)
        st.download_button("⬇️ Download revision sheet (PDF)", data=pdf_bytes,
                           file_name="exam_revision_sheet.pdf", mime="application/pdf")


# ============================================================
# 26. STUDY ANALYTICS
# ============================================================
def page_analytics(user):
    uid = user["id"]
    st.header("📊 Study Analytics")
    summaries = subject_summaries(uid)
    attempts = pd.DataFrame(list_quiz_attempts(uid))
    activity = pd.DataFrame(recent_activity(uid, limit=500))
    total_sessions = db_count("SELECT COUNT(*) AS n FROM study_sessions WHERE user_id = ?", (uid,))
    avg_score = round((attempts["score"].sum() / attempts["total"].sum()) * 100) if not attempts.empty else 0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Study sessions", total_sessions)
    m2.metric("Notes generated", dashboard_stats(uid)["notes"])
    m3.metric("Quiz attempts", len(attempts))
    m4.metric("Average quiz score", f"{avg_score}%")

    left, right = st.columns(2)
    with left:
        st.subheader("Subject activity")
        if summaries:
            df = pd.DataFrame(summaries)
            fig = px.bar(df, x="name", y=["lecture_count", "note_count"], barmode="group",
                         labels={"value": "Count", "name": "Subject", "variable": "Metric"},
                         color_discrete_sequence=["#6D28D9", "#2563EB"])
            fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.caption("Create subjects to see subject activity.")

        st.subheader("Weekly activity")
        st.plotly_chart(px.line(weekly_activity(uid), x="day", y="sessions", markers=True,
                                color_discrete_sequence=["#2563EB"]).update_layout(height=300, plot_bgcolor="white",
                                                                                 margin=dict(l=10, r=10, t=10, b=10)),
                        use_container_width=True)

    with right:
        st.subheader("Quiz performance over time")
        if not attempts.empty:
            attempts["percentage"] = (attempts["score"] / attempts["total"] * 100).round(1)
            fig = px.line(attempts, x="created_at", y="percentage", markers=True,
                          hover_data=["title"], labels={"created_at": "Date", "percentage": "Score (%)"},
                          color_discrete_sequence=["#6D28D9"])
            fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.caption("Complete a quiz to see your performance trend.")

        st.subheader("Learning activity mix")
        if not activity.empty:
            mix = activity["activity_type"].value_counts().reset_index()
            mix.columns = ["activity", "count"]
            fig = px.pie(mix, names="activity", values="count", hole=0.5,
                         color_discrete_sequence=px.colors.sequential.Purples_r)
            fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10))
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.caption("Your activity mix appears after you study.")


# ============================================================
# 27. SETTINGS
# ============================================================
def page_settings(user):
    uid = user["id"]
    st.header("⚙️ Settings")

    st.subheader("Profile")
    with st.form("profile_form"):
        display_name = st.text_input("Display name", value=user["display_name"])
        st.text_input("Username", value=user["username"], disabled=True)
        if st.form_submit_button("Save profile"):
            update_user_profile(uid, display_name.strip() or user["username"])
            st.session_state.user["display_name"] = display_name.strip() or user["username"]
            st.toast("Profile updated.", icon="✅")
            st.rerun()

    st.subheader("Change password")
    with st.form("password_form", clear_on_submit=True):
        current = st.text_input("Current password", type="password")
        new_password = st.text_input("New password", type="password", help="At least 8 characters")
        if st.form_submit_button("Update password"):
            row = get_user_by_username(user["username"])
            if not check_password_hash(row["password_hash"], current):
                st.error("Current password is incorrect.")
            elif len(new_password) < 8:
                st.error("New password must be at least 8 characters.")
            else:
                update_user_password(uid, generate_password_hash(new_password))
                st.success("Password updated.")

    st.subheader("AI configuration")
    if gemini_configured():
        st.success("Gemini API key is configured.")
    else:
        st.warning(SETUP_MESSAGE)
    st.caption(f"Model: `{GEMINI_MODEL}` · Session AI request limit: {AI_CALL_LIMIT_PER_SESSION}")
    st.caption("Audio support: MP3, WAV, AAC, OGG, FLAC, AIFF. Images: JPG, PNG, WEBP. Documents: PDF, DOCX, TXT.")


# ============================================================
# 28. MAIN NAVIGATION
# ============================================================
PAGE_RENDERERS = {
    "Dashboard": page_dashboard,
    "My Subjects": page_subjects,
    "Lecture Studio": page_lecture_studio,
    "AI Notes": page_ai_notes,
    "Quiz Center": page_quiz_center,
    "Flashcards": page_flashcards,
    "AI Study Assistant": page_assistant,
    "Exam Revision": page_exam_revision,
    "Study Analytics": page_analytics,
    "Settings": page_settings,
}

SIDEBAR_CSS_NOTE = "Sign out to switch accounts."


def render_sidebar(user):
    with st.sidebar:
        st.markdown(f'<div class="nf-brand">{APP_ICON} {APP_NAME}</div>'
                    '<div class="nf-brand-sub">AI study assistant</div>', unsafe_allow_html=True)
        st.radio("Navigate", [name for name, _ in NAV_ITEMS], key="nav",
                 format_func=lambda name: f"{NAV_ICONS[name]}  {name}", label_visibility="collapsed")
        st.divider()
        st.markdown(f"Signed in as **{html.escape(user['display_name'])}**")
        st.button("Log out", use_container_width=True, on_click=logout)
        st.caption(SIDEBAR_CSS_NOTE)


# ============================================================
# 29. MAIN APPLICATION EXECUTION
# ============================================================
def main():
    st.set_page_config(page_title=APP_NAME, page_icon=APP_ICON, layout="wide",
                       initial_sidebar_state="expanded")
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    get_connection()  # initialise the database and tables on startup
    init_session_state()

    if st.session_state.user is None:
        render_auth_page()
        return

    user = st.session_state.user
    render_sidebar(user)
    try:
        PAGE_RENDERERS[st.session_state.nav](user)
    except Exception as exc:  # keep the app running and show a clear message
        st.error(f"This page encountered an unexpected problem: {exc}")


if __name__ == "__main__":
    main()
else:
    main()
