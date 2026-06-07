import html
import copy
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml


APP_TITLE = "AI 自动化文献综述系统"
PROJECT_ROOT = Path(__file__).parent
DB_PATH = PROJECT_ROOT / "database" / "papers.db"
CARDS_PATH = PROJECT_ROOT / "data" / "paper_cards.jsonl"
RAW_PATH = PROJECT_ROOT / "data" / "papers_raw.json"
CONFIG_PATH = PROJECT_ROOT / "config.yaml"
LAST_FETCH_PATH = PROJECT_ROOT / "data" / ".last_fetch"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
MODEL_OPTIONS = ["deepseek-v4-flash", "deepseek-v4-pro"]
ARXIV_CATEGORY_OPTIONS = [
    "cs.CL",
    "cs.IR",
    "cs.AI",
    "cs.LG",
    "cs.CV",
    "cs.CR",
    "cs.DB",
    "cs.DS",
    "cs.HC",
    "stat.ML",
]
QUALITY_TIERS = {
    "全部论文": 0.0,
    "稳妥可用 ≥0.80": 0.8,
    "重点阅读 ≥0.85": 0.85,
    "高优先级 ≥0.90": 0.9,
    "近满分 ≥0.95": 0.95,
}


st.set_page_config(page_title=APP_TITLE, layout="wide", page_icon="AS")


def inject_theme():
    st.markdown(
        """
        <style>
        :root {
          color-scheme: light;
          --page: #f7f7f5;
          --panel: #ffffff;
          --ink: #1f1f1d;
          --muted: #787774;
          --line: #e8e5df;
          --soft: #f1efeb;
          --accent: #2f6f5e;
          --accent-soft: #e8f1ed;
          --warn: #946a24;
          --warn-soft: #fbf0d8;
          --danger: #9b3b3b;
          --danger-soft: #f8e7e7;
        }

        html, body {
          background: var(--page) !important;
        }

        html, body, #root, .stApp, [data-testid="stAppViewContainer"],
        [data-testid="stMain"], [data-testid="stMainBlockContainer"],
        [data-testid="stVerticalBlock"] {
          background: var(--page) !important;
          color: var(--ink) !important;
          font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display",
            "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif;
          font-size: 15px;
        }

        [data-testid="stHeader"] { background: rgba(247, 247, 245, 0.9) !important; }
        [data-testid="stSidebar"] {
          background: #f3f2ef !important;
          border-right: 1px solid var(--line) !important;
        }
        [data-testid="stSidebar"] * {
          letter-spacing: 0;
          color: var(--ink);
        }

        .block-container {
          max-width: 1180px;
          padding-top: 1.55rem;
          padding-bottom: 4rem;
        }

        h1, h2, h3, h4, h5, h6 {
          color: var(--ink) !important;
          letter-spacing: 0;
          font-weight: 650;
        }
        h1 { font-size: 1.58rem !important; line-height: 1.32; margin-bottom: .28rem; }
        h2 { font-size: 1.18rem !important; line-height: 1.4; margin-top: .45rem; }
        h3 { font-size: 1rem !important; line-height: 1.45; }
        p, li, .stMarkdown, [data-testid="stMarkdownContainer"] {
          color: var(--ink);
          font-size: .94rem;
          line-height: 1.68;
        }
        [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
          color: var(--muted) !important;
          font-size: .78rem !important;
          line-height: 1.55;
        }

        div[data-testid="stMetric"] {
          background: var(--panel) !important;
          border: 1px solid var(--line) !important;
          border-radius: 8px;
          padding: .82rem .95rem;
          box-shadow: 0 1px 2px rgba(15, 15, 15, .03);
        }
        div[data-testid="stMetricLabel"] p {
          color: var(--muted) !important;
          font-size: .78rem !important;
        }
        div[data-testid="stMetricValue"] {
          color: var(--ink) !important;
          font-size: 1.35rem !important;
          line-height: 1.2;
        }

        .notion-card {
          background: var(--panel) !important;
          border: 1px solid var(--line) !important;
          border-radius: 8px;
          padding: .95rem 1rem;
          box-shadow: 0 1px 2px rgba(15, 15, 15, .03);
        }
        .hero-card {
          background: linear-gradient(180deg, #ffffff 0%, #fbfaf8 100%) !important;
          border: 1px solid var(--line) !important;
          border-radius: 8px;
          padding: 1.18rem 1.25rem;
          box-shadow: 0 10px 28px rgba(15, 15, 15, .05);
        }
        .eyebrow {
          color: var(--muted) !important;
          font-size: .74rem;
          font-weight: 600;
          letter-spacing: 0;
          margin-bottom: .3rem;
        }
        .hero-title {
          color: var(--ink) !important;
          font-size: 1.45rem;
          line-height: 1.35;
          font-weight: 670;
          margin: .08rem 0 .45rem;
        }
        .hero-copy {
          color: #4f4e4b !important;
          font-size: .94rem;
          line-height: 1.72;
          max-width: 760px;
        }
        .section-title {
          display: flex;
          align-items: center;
          gap: .55rem;
          color: var(--ink) !important;
          font-size: .98rem;
          font-weight: 650;
          margin: .2rem 0 .8rem;
        }
        .section-title:before {
          content: "";
          width: .55rem;
          height: .55rem;
          border-radius: 50%;
          background: var(--accent);
        }
        .pill {
          display: inline-flex;
          align-items: center;
          gap: .35rem;
          border-radius: 999px;
          padding: .18rem .55rem;
          margin: .12rem .18rem .12rem 0;
          border: 1px solid var(--line);
          background: var(--soft);
          color: #4f4e4b !important;
          font-size: .73rem;
          line-height: 1.5;
          white-space: normal;
        }
        .pill-good { background: var(--accent-soft) !important; color: #24584c !important; border-color: #d7e7e1; }
        .pill-mid { background: var(--warn-soft) !important; color: var(--warn) !important; border-color: #eeddbb; }
        .pill-low { background: var(--danger-soft) !important; color: var(--danger) !important; border-color: #efcccc; }
        .muted { color: var(--muted) !important; }
        .fineprint { color: var(--muted) !important; font-size: .82rem; line-height: 1.62; }
        .compact-copy {
          color: #4f4e4b !important;
          font-size: .88rem;
          line-height: 1.6;
          margin: 0;
        }
        .status-line {
          background: var(--panel) !important;
          border: 1px solid var(--line) !important;
          border-left: 3px solid var(--accent) !important;
          border-radius: 8px;
          color: #4f4e4b !important;
          font-size: .88rem;
          line-height: 1.58;
          padding: .72rem .9rem;
        }
        .status-line strong {
          color: var(--ink) !important;
          font-weight: 650;
        }
        .review-container {
          background: var(--panel) !important;
          border: 1px solid var(--line) !important;
          border-radius: 8px;
          padding: 1rem 1.15rem;
        }
        .review-container h1 { font-size: 1.28rem !important; }
        .review-container h2 { font-size: 1.08rem !important; margin-top: 1rem; }
        .review-container h3 { font-size: .98rem !important; }
        .review-container p, .review-container li {
          font-size: .9rem !important;
          line-height: 1.72 !important;
        }
        .paper-title {
          font-size: .98rem;
          line-height: 1.5;
          font-weight: 650;
          color: var(--ink) !important;
          margin-bottom: .35rem;
        }
        .paper-meta {
          color: var(--muted) !important;
          font-size: .78rem;
          line-height: 1.6;
          margin-bottom: .45rem;
        }
        .field-label {
          color: var(--muted) !important;
          font-size: .76rem;
          margin-bottom: .16rem;
        }
        .field-value {
          color: var(--ink) !important;
          font-size: .93rem;
          line-height: 1.66;
          margin-bottom: .68rem;
        }
        .gap-card {
          background: #fffdf8 !important;
          border: 1px solid #eee0c7 !important;
          border-radius: 8px;
          padding: .9rem 1rem;
          margin-bottom: .7rem;
        }
        .gap-title {
          color: #5e4820 !important;
          font-weight: 650;
          margin-bottom: .35rem;
        }
        .stButton button, .stDownloadButton button, .stLinkButton a {
          border-radius: 6px;
          border: 1px solid var(--line) !important;
          background: #ffffff !important;
          color: var(--ink) !important;
          font-weight: 560;
          font-size: .86rem;
          min-height: 2.25rem;
        }
        .stButton button:hover, .stDownloadButton button:hover, .stLinkButton a:hover {
          border-color: #d5d0c6 !important;
          color: var(--ink) !important;
          background: #fbfaf8 !important;
        }

        [data-testid="stTextInput"] input,
        [data-testid="stTextArea"] textarea,
        [data-testid="stNumberInput"] input,
        [data-testid="stSelectbox"] div[data-baseweb="select"] > div,
        [data-testid="stMultiSelect"] div[data-baseweb="select"] > div {
          background: #ffffff !important;
          color: var(--ink) !important;
          border-color: var(--line) !important;
          font-size: .92rem !important;
          min-height: 2.35rem;
        }
        [data-testid="stTextInput"] label,
        [data-testid="stTextArea"] label,
        [data-testid="stNumberInput"] label,
        [data-testid="stSelectbox"] label,
        [data-testid="stMultiSelect"] label,
        [data-testid="stSlider"] label {
          color: #4f4e4b !important;
          font-size: .78rem !important;
          font-weight: 560;
        }

        div[data-baseweb="tab-list"] {
          gap: .35rem;
          border-bottom: 1px solid var(--line) !important;
        }
        button[data-baseweb="tab"] {
          border-radius: 6px 6px 0 0;
          padding: .45rem .78rem;
          color: var(--muted) !important;
          font-size: .88rem;
        }
        button[data-baseweb="tab"][aria-selected="true"] {
          color: var(--ink) !important;
          background: #ffffff !important;
        }
        div[data-testid="stExpander"] {
          background: #ffffff !important;
          border: 1px solid var(--line) !important;
          border-radius: 8px !important;
        }
        .streamlit-expanderHeader, div[data-testid="stExpander"] summary {
          font-weight: 600;
          color: var(--ink) !important;
          font-size: .9rem;
        }
        [data-testid="stDataFrame"] {
          border: 1px solid var(--line) !important;
          border-radius: 8px;
          overflow: hidden;
          background: #ffffff !important;
        }
        [data-testid="stCodeBlock"], pre {
          background: #f4f3f0 !important;
          color: var(--ink) !important;
          border-radius: 6px !important;
        }
        [data-testid="stAlert"] {
          background: #ffffff !important;
          color: var(--ink) !important;
          border: 1px solid var(--line) !important;
        }
        [data-testid="stAlert"] * {
          color: var(--ink) !important;
        }
        [data-baseweb="popover"], [data-baseweb="menu"],
        [data-baseweb="select"] ul {
          background: #ffffff !important;
          color: var(--ink) !important;
        }
        div[role="dialog"] {
          background: #ffffff !important;
          color: var(--ink) !important;
        }
        div[role="dialog"] * {
          color: inherit;
        }
        hr {
          border-color: var(--line) !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def safe_text(value, fallback=""):
    if value is None:
        return fallback
    if isinstance(value, float) and pd.isna(value):
        return fallback
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def normalize_title(title):
    return re.sub(r"\s+", " ", safe_text(title)).strip().lower()


def split_tags(value):
    if value is None:
        return []
    if isinstance(value, float) and pd.isna(value):
        return []
    if isinstance(value, list):
        return [safe_text(item).strip() for item in value if safe_text(item).strip()]
    text = safe_text(value).strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [safe_text(item).strip() for item in parsed if safe_text(item).strip()]
        except json.JSONDecodeError:
            pass
    return [item.strip() for item in re.split(r"[,，;；]\s*", text) if item.strip()]


def render_pills(values, kind=""):
    pills = []
    for value in values:
        if value:
            pills.append(
                f'<span class="pill {kind}">{html.escape(safe_text(value))}</span>'
            )
    return "".join(pills) or '<span class="pill">暂无标签</span>'


def quality_label(confidence):
    try:
        score = float(confidence)
    except (TypeError, ValueError):
        score = 0
    if score >= 0.9:
        return "高优先级", "pill-good"
    if score >= 0.8:
        return "稳妥可用", "pill-good"
    if score >= 0.6:
        return "中等置信", "pill-mid"
    return "低置信", "pill-low"


def get_latest_output_dir():
    latest_alias = OUTPUTS_DIR / "latest"
    if latest_alias.exists():
        return latest_alias
    if not OUTPUTS_DIR.exists():
        return None
    dirs = [path for path in OUTPUTS_DIR.iterdir() if path.is_dir()]
    return sorted(dirs)[-1] if dirs else None


def load_jsonl_cards():
    if not CARDS_PATH.exists():
        return pd.DataFrame()
    records = []
    with CARDS_PATH.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return pd.DataFrame(records)


def load_sqlite_cards():
    if not DB_PATH.exists():
        return pd.DataFrame()
    try:
        conn = sqlite3.connect(DB_PATH)
        df = pd.read_sql_query("SELECT * FROM papers", conn)
        conn.close()
        return df
    except Exception:
        return pd.DataFrame()


def load_raw_metadata():
    if not RAW_PATH.exists():
        return pd.DataFrame()
    try:
        with RAW_PATH.open("r", encoding="utf-8") as file:
            raw = json.load(file)
    except json.JSONDecodeError:
        return pd.DataFrame()
    if not isinstance(raw, list):
        return pd.DataFrame()

    rows = []
    for paper in raw:
        title = safe_text(paper.get("title")).strip()
        arxiv_id = safe_text(paper.get("arxiv_id")).strip()
        arxiv_base = re.sub(r"v\d+$", "", arxiv_id)
        rows.append(
            {
                "title_key": normalize_title(title),
                "abstract": paper.get("abstract"),
                "arxiv_id": arxiv_id,
                "arxiv_url": f"https://arxiv.org/abs/{arxiv_base}" if arxiv_base else "",
                "pdf_url": paper.get("pdf_url"),
                "authors": "; ".join(paper.get("authors", []))
                if isinstance(paper.get("authors"), list)
                else paper.get("authors"),
                "published": paper.get("published"),
                "updated": paper.get("updated"),
                "categories": ", ".join(paper.get("categories", []))
                if isinstance(paper.get("categories"), list)
                else paper.get("categories"),
                "primary_category": paper.get("primary_category"),
            }
        )
    return pd.DataFrame(rows)


@st.cache_data(show_spinner=False)
def load_papers():
    df = load_sqlite_cards()
    if df.empty:
        df = load_jsonl_cards()
    if df.empty:
        return df

    df = df.copy()
    df["title"] = df["title"].map(safe_text)
    df["title_key"] = df["title"].map(normalize_title)
    if "confidence_level" in df:
        df["confidence_level"] = pd.to_numeric(df["confidence_level"], errors="coerce").fillna(0.5)
    else:
        df["confidence_level"] = 0.5

    raw_df = load_raw_metadata()
    if not raw_df.empty:
        df = df.merge(raw_df, on="title_key", how="left")

    for column in [
        "problem",
        "key_idea",
        "method",
        "dataset_or_scenario",
        "metrics",
        "results_summary",
        "innovation_type",
        "limitations",
        "best_fit_category",
        "abstract",
        "arxiv_id",
        "arxiv_url",
        "pdf_url",
        "authors",
        "published",
        "updated",
        "categories",
        "primary_category",
    ]:
        if column not in df:
            df[column] = ""
        df[column] = df[column].map(safe_text)

    df["year"] = pd.to_datetime(df["published"], errors="coerce").dt.year
    return df


@st.cache_data(show_spinner=False)
def load_comparison(latest_dir_string):
    if not latest_dir_string:
        return pd.DataFrame()
    path = Path(latest_dir_string) / "comparison.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def load_text(path):
    if path and Path(path).exists():
        return Path(path).read_text(encoding="utf-8")
    return ""


def extract_digest_points(review_text, limit=5):
    points = []
    for line in safe_text(review_text).splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(("- ", "* ", "• ")):
            point = stripped[2:].strip()
        elif re.match(r"^\d+[.、]\s+", stripped):
            point = re.sub(r"^\d+[.、]\s+", "", stripped).strip()
        else:
            continue
        if point and len(point) <= 180:
            points.append(point)
        if len(points) >= limit:
            break
    if points:
        return points

    paragraphs = [
        line.strip()
        for line in safe_text(review_text).splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    return [paragraph[:160] + ("..." if len(paragraph) > 160 else "") for paragraph in paragraphs[:limit]]


def load_future_directions(latest_dir):
    if not latest_dir:
        return {}
    path = latest_dir / "future_directions.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def render_chart(path, caption=None):
    if not path:
        st.info("暂无图表。")
        return
    path = Path(path)
    if not path.exists() or path.stat().st_size == 0:
        st.info("暂无图表。")
        return
    try:
        st.image(str(path.resolve()), caption=caption, width="stretch")
    except Exception as exc:
        st.warning(f"图表暂时无法显示：{exc}")


@st.cache_data(show_spinner=False)
def load_project_config():
    if not CONFIG_PATH.exists():
        return {}
    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as file:
            return yaml.safe_load(file) or {}
    except Exception:
        return {}


def parse_terms(text):
    terms = []
    for line in safe_text(text).splitlines():
        item = line.strip().strip("-•").strip()
        if item:
            terms.append(item)
    return terms


def default_fetch_settings(config):
    arxiv_config = config.get("arxiv", {})
    incremental = config.get("incremental", {})
    terms = arxiv_config.get("search_terms", [])
    categories = arxiv_config.get("categories", [])
    return {
        "topic": safe_text(config.get("topic", "")).strip()
        or "Retrieval-Augmented Generation for Large Language Models",
        "terms": [safe_text(term).strip() for term in terms if safe_text(term).strip()],
        "categories": [safe_text(category).strip() for category in categories if safe_text(category).strip()],
        "lookback_days": int(incremental.get("lookback_days", 7) or 7),
    }


def build_runtime_config(base_config, fetch_settings):
    runtime_config = copy.deepcopy(base_config) if base_config else {}
    runtime_config["topic"] = fetch_settings["topic"]
    runtime_config.setdefault("arxiv", {})
    runtime_config["arxiv"]["search_terms"] = fetch_settings["terms"]
    runtime_config["arxiv"]["categories"] = fetch_settings["categories"]
    runtime_config.setdefault("incremental", {})
    runtime_config["incremental"]["lookback_days"] = fetch_settings["lookback_days"]
    return runtime_config


def write_temp_config(base_config, fetch_settings):
    runtime_config = build_runtime_config(base_config, fetch_settings)
    temp = tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        suffix=".yaml",
        prefix="survey_runtime_",
        delete=False,
    )
    with temp:
        yaml.safe_dump(runtime_config, temp, allow_unicode=True, sort_keys=False)
    return Path(temp.name)


def load_last_fetch_time():
    if not LAST_FETCH_PATH.exists():
        return "尚未记录"
    text = LAST_FETCH_PATH.read_text(encoding="utf-8").strip()
    if not text:
        return "尚未记录"
    parsed = pd.to_datetime(text, errors="coerce")
    if pd.isna(parsed):
        return text
    if parsed.tzinfo is None:
        parsed = parsed.tz_localize("UTC")
    return parsed.tz_convert("Asia/Shanghai").strftime("%Y-%m-%d %H:%M")


@st.cache_data(show_spinner=False)
def load_pipeline_status():
    raw_count = 0
    card_count = 0
    db_count = 0
    pending_count = 0
    latest_paper = "暂无"

    raw_titles = set()
    if RAW_PATH.exists():
        try:
            with RAW_PATH.open("r", encoding="utf-8") as file:
                raw = json.load(file)
            if isinstance(raw, list):
                raw_count = len(raw)
                raw_titles = {safe_text(item.get("title")).strip() for item in raw if item.get("title")}
                dates = pd.to_datetime([item.get("published") for item in raw], errors="coerce")
                if len(dates) and not dates.isna().all():
                    latest_paper = dates.max().strftime("%Y-%m-%d")
        except Exception:
            pass

    card_titles = set()
    if CARDS_PATH.exists():
        with CARDS_PATH.open("r", encoding="utf-8") as file:
            for line in file:
                if not line.strip():
                    continue
                try:
                    card = json.loads(line)
                    card_count += 1
                    if card.get("title"):
                        card_titles.add(safe_text(card.get("title")).strip())
                except json.JSONDecodeError:
                    continue

    if raw_titles:
        pending_count = len(raw_titles - card_titles)

    if DB_PATH.exists():
        try:
            conn = sqlite3.connect(DB_PATH)
            db_count = conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
            conn.close()
        except Exception:
            db_count = 0

    return {
        "raw_count": raw_count,
        "card_count": card_count,
        "db_count": db_count,
        "pending_count": pending_count,
        "latest_paper": latest_paper,
        "last_fetch": load_last_fetch_time(),
    }


def get_output_label(latest_dir):
    if not latest_dir:
        return "暂无输出"
    return latest_dir.name if latest_dir.name != "latest" else "latest"


def next_monday_local():
    now = datetime.now()
    days_until_monday = (7 - now.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    return (now + timedelta(days=days_until_monday)).replace(hour=8, minute=0, second=0, microsecond=0)


def run_command_step(label, command, env=None):
    with st.status(label, expanded=True) as status:
        result = subprocess.run(
            command,
            cwd=PROJECT_ROOT,
            env=env or os.environ.copy(),
            text=True,
            capture_output=True,
        )
        if result.stdout:
            st.code(result.stdout[-4000:])
        if result.stderr:
            st.code(result.stderr[-4000:])
        if result.returncode != 0:
            status.update(label=f"{label} 失败", state="error")
            return False
        status.update(label=f"{label} 完成", state="complete")
        return True


def run_demo_refresh():
    ok = run_command_step(
        "重建本地数据库",
        [sys.executable, "database/db_manager.py"],
    )
    if ok:
        st.cache_data.clear()
        st.success("演示数据已刷新，页面会使用现有论文卡片和图表重新渲染。")


def build_pipeline_env(api_key, model):
    env = os.environ.copy()
    env.update(
        {
            "DEEPSEEK_API_KEY": api_key,
            "DEEPSEEK_BASE_URL": DEEPSEEK_BASE_URL,
            "DEEPSEEK_MODEL": model,
            "AIHUBMIX_API_KEY": api_key,
            "AIHUBMIX_BASE_URL": DEEPSEEK_BASE_URL,
            "AIHUBMIX_MODEL": model,
            "REASONING_MODEL": model,
        }
    )
    return env


def run_real_pipeline(api_key, model, base_config, fetch_settings):
    if not api_key:
        st.warning("请输入 DeepSeek API Key 后再启动真实更新。")
        return
    if not fetch_settings["terms"]:
        st.warning("请至少填写一个 arXiv 搜索关键词。")
        return

    env = build_pipeline_env(api_key, model)
    temp_config = write_temp_config(base_config, fetch_settings)
    st.caption(f"本次联网更新：{fetch_settings['topic']} · 回看 {fetch_settings['lookback_days']} 天")
    try:
        steps = [
            (
                "联网抓取 arXiv 论文",
                [
                    sys.executable,
                    "fetch_arxiv.py",
                    "--incremental",
                    "--summary",
                    "--config",
                    str(temp_config),
                ],
            ),
            ("调用 DeepSeek 抽取 11 个字段", [sys.executable, "generate_cards.py"]),
            ("生成聚类、图表与综述", [sys.executable, "cluster_analysis.py"]),
            ("写入 SQLite 数据库", [sys.executable, "database/db_manager.py"]),
        ]

        progress = st.progress(0)
        for index, (label, command) in enumerate(steps, start=1):
            ok = run_command_step(label, command, env=env)
            progress.progress(index / len(steps))
            if not ok:
                st.error("流水线已停止，请根据上方日志排查。")
                return

        st.cache_data.clear()
        st.success("联网更新完成，最新数据已写入本地输出。")
    finally:
        try:
            temp_config.unlink(missing_ok=True)
        except OSError:
            pass


def render_sidebar(config):
    defaults = default_fetch_settings(config)
    with st.sidebar:
        st.markdown("### 系统控制台")
        st.caption("密钥仅保存在当前会话，不会写入仓库或本地配置。")

        api_key = st.text_input("DeepSeek API Key", type="password", placeholder="sk-...")
        model = st.selectbox("分析模型", MODEL_OPTIONS, index=0)

        with st.expander("本次抓取范围", expanded=True):
            topic = st.text_input("主题", value=defaults["topic"])
            terms_text = st.text_area(
                "关键词（每行一个）",
                value="\n".join(defaults["terms"]),
                height=150,
            )
            categories = st.multiselect(
                "arXiv 分类",
                ARXIV_CATEGORY_OPTIONS,
                default=[item for item in defaults["categories"] if item in ARXIV_CATEGORY_OPTIONS],
            )
            extra_categories = [
                item
                for item in defaults["categories"]
                if item and item not in ARXIV_CATEGORY_OPTIONS
            ]
            lookback_days = st.number_input(
                "增量回看天数",
                min_value=1,
                max_value=90,
                value=max(1, min(int(defaults["lookback_days"]), 90)),
                step=1,
            )
            if extra_categories:
                st.caption(f"配置文件中的额外分类：{', '.join(extra_categories)}")
            st.caption("这里只影响本次联网更新，不会写回 config.yaml。")

        fetch_settings = {
            "topic": safe_text(topic).strip() or defaults["topic"],
            "terms": parse_terms(terms_text),
            "categories": categories + extra_categories,
            "lookback_days": int(lookback_days),
        }

        st.divider()
        st.markdown("#### 更新调度")
        st.caption(f"下次计划抓取：{next_monday_local().strftime('%Y-%m-%d %H:%M')}")

        if st.button("刷新本地展示", use_container_width=True):
            run_demo_refresh()

        confirm_label = (
            f"确认联网更新：{fetch_settings['topic']}，回看 {fetch_settings['lookback_days']} 天"
        )
        confirm = st.checkbox(confirm_label)
        if st.button("联网更新论文", use_container_width=True, disabled=not confirm):
            run_real_pipeline(api_key, model, config, fetch_settings)

        st.divider()
        st.markdown("#### 当前配置")
        st.write(f"Base URL：`{DEEPSEEK_BASE_URL}`")
        st.write(f"Model：`{model}`")
        st.caption("联网更新会依次执行抓取、抽取、分析、入库。")
    return model, fetch_settings


def metric_percent(value):
    return f"{value:.0%}" if pd.notna(value) else "0%"


def summarize_terms(terms, limit=4):
    if not terms:
        return "未配置"
    visible = [safe_text(term) for term in terms[:limit]]
    suffix = f" 等 {len(terms)} 个关键词" if len(terms) > limit else ""
    return "、".join(visible) + suffix


def render_data_status(fetch_settings, status):
    terms = fetch_settings.get("terms", [])
    categories = fetch_settings.get("categories", [])
    lookback_days = fetch_settings.get("lookback_days", 7)

    st.markdown(
        f"""
        <div class="status-line">
          <strong>{status["card_count"]} 篇已结构化</strong>，待抽取 {status["pending_count"]} 篇。
          当前抓取范围：{html.escape(summarize_terms(terms, 3))} ·
          {html.escape(", ".join(categories) if categories else "不限分类")} ·
          回看 {html.escape(safe_text(lookback_days))} 天。
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("数据处理详情", expanded=False):
        s1, s2, s3, s4, s5 = st.columns(5)
        s1.metric("原始论文", f"{status['raw_count']} 篇")
        s2.metric("结构化卡片", f"{status['card_count']} 篇")
        s3.metric("SQLite 入库", f"{status['db_count']} 篇")
        s4.metric("待抽取", f"{status['pending_count']} 篇")
        s5.metric("最近抓取", status["last_fetch"])
        st.caption(
            "若新增为 0 或全部跳过，通常表示最近回看窗口内没有新论文，或已有标题已完成结构化。"
        )


def render_overview(df, latest_dir, future_data, fetch_settings, status):
    high_quality_count = int((df["confidence_level"] >= 0.8).sum()) if not df.empty else 0
    gap_count = len(future_data.get("research_gaps", []))

    st.markdown(
        f"""
        <div class="hero-card">
          <div class="hero-title">面向 RAG 领域的自动化综述后台</div>
          <div class="hero-copy">自动抓取论文、抽取 11 个结构化字段，并生成趋势图、方法对比和完整综述。</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("累计论文", f"{len(df)} 篇")
    col2.metric("最新论文", status["latest_paper"])
    col3.metric("待抽取", f"{status['pending_count']} 篇")
    col4.metric("高置信度", f"{high_quality_count} 篇")
    col5.metric("研究空白", f"{gap_count} 个")

    st.write("")
    render_data_status(fetch_settings, status)

    st.write("")
    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        st.markdown('<div class="section-title">创新类型分布</div>', unsafe_allow_html=True)
        render_chart(latest_dir / "innovation_pie.png" if latest_dir else None)
    with chart_col2:
        st.markdown('<div class="section-title">研究热度趋势</div>', unsafe_allow_html=True)
        render_chart(latest_dir / "annual_total.png" if latest_dir else None)


def render_field(label, value):
    st.markdown(
        f"""
        <div class="field-label">{html.escape(label)}</div>
        <div class="field-value">{html.escape(safe_text(value, "暂无"))}</div>
        """,
        unsafe_allow_html=True,
    )


def bibtex_for(row):
    arxiv_id = safe_text(row.get("arxiv_id")).strip()
    clean_id = re.sub(r"v\d+$", "", arxiv_id) if arxiv_id else "paper"
    first_author = safe_text(row.get("authors")).split(";")[0].split(",")[0].strip() or "author"
    year = safe_text(row.get("year")) if safe_text(row.get("year")) != "nan" else ""
    key_author = re.sub(r"[^A-Za-z0-9]+", "", first_author.split()[-1] if first_author else "paper")
    key = f"{key_author}{year or 'RAG'}{clean_id.replace('.', '')}"
    return (
        f"@article{{{key},\n"
        f"  title = {{{safe_text(row.get('title'))}}},\n"
        f"  author = {{{safe_text(row.get('authors'))}}},\n"
        f"  year = {{{year}}},\n"
        f"  eprint = {{{clean_id}}},\n"
        f"  archivePrefix = {{arXiv}},\n"
        f"  url = {{{safe_text(row.get('arxiv_url'))}}}\n"
        f"}}"
    )


def render_explorer(df):
    st.markdown('<div class="section-title">文献探索器</div>', unsafe_allow_html=True)
    if df.empty:
        st.info("暂无论文数据。")
        return

    categories = sorted([item for item in df["best_fit_category"].dropna().unique() if safe_text(item).strip()])
    search_col, quality_col, sort_col, cat_col, limit_col = st.columns([1.35, 1.05, 1.05, 1.35, .75])
    query = search_col.text_input("标题关键词", placeholder="例如 GraphRAG / Agentic / Benchmark")
    quality_tier = quality_col.selectbox("质量档位", list(QUALITY_TIERS.keys()), index=1)
    sort_mode = sort_col.selectbox(
        "排序",
        ["置信度优先", "最新优先", "标题 A-Z"],
        index=0,
    )
    min_conf = QUALITY_TIERS[quality_tier]
    selected_categories = cat_col.multiselect("应用领域", categories, default=[])
    limit = limit_col.number_input("显示数量", min_value=10, max_value=150, value=30, step=10)

    filtered = df[df["confidence_level"] >= min_conf].copy()
    if query:
        filtered = filtered[filtered["title"].str.contains(query, case=False, na=False)]
    if selected_categories:
        filtered = filtered[filtered["best_fit_category"].isin(selected_categories)]

    if sort_mode == "最新优先":
        filtered = filtered.sort_values(["year", "confidence_level"], ascending=[False, False], na_position="last")
    elif sort_mode == "标题 A-Z":
        filtered = filtered.sort_values("title", ascending=True, na_position="last")
    else:
        filtered = filtered.sort_values(["confidence_level", "year"], ascending=[False, False], na_position="last")

    confidence_summary = (
        df["confidence_level"]
        .round(2)
        .value_counts()
        .sort_index()
        .rename(lambda value: f"{value:.2f}")
        .to_dict()
    )
    st.caption(f"匹配 {len(filtered)} 篇论文，当前展示前 {min(int(limit), len(filtered))} 篇。")
    with st.expander("置信度分布", expanded=False):
        st.write(confidence_summary)
        st.caption("当前数据置信度集中在少数档位，因此使用质量档位筛选比线性滑块更清楚。")

    for _, row in filtered.head(int(limit)).iterrows():
        label, label_class = quality_label(row.get("confidence_level"))
        innovations = split_tags(row.get("innovation_type"))
        meta = " · ".join(
            item
            for item in [
                safe_text(row.get("best_fit_category")),
                safe_text(row.get("year")).replace(".0", ""),
                safe_text(row.get("arxiv_id")),
            ]
            if item and item != "nan"
        )
        with st.expander(safe_text(row.get("title")), expanded=False):
            st.markdown(
                f"""
                <div class="paper-title">{html.escape(safe_text(row.get("title")))}</div>
                <div class="paper-meta">{html.escape(meta)}</div>
                <div>
                  <span class="pill {label_class}">{label} · {float(row.get("confidence_level", 0)):.2f}</span>
                  {render_pills(innovations)}
                </div>
                """,
                unsafe_allow_html=True,
            )

            col_a, col_b = st.columns([1.1, 1])
            with col_a:
                render_field("原文摘要", row.get("abstract") or "原始数据中暂无摘要。")
                render_field("方法摘要", row.get("method"))
                render_field("结果摘要", row.get("results_summary"))
            with col_b:
                render_field("研究痛点", row.get("problem"))
                render_field("核心想法", row.get("key_idea"))
                render_field("数据集 / 场景", row.get("dataset_or_scenario"))
                render_field("评价指标", row.get("metrics"))
                render_field("局限性", row.get("limitations"))

            link_col1, link_col2 = st.columns(2)
            if safe_text(row.get("arxiv_url")):
                link_col1.link_button("查看 arXiv 页面", safe_text(row.get("arxiv_url")), use_container_width=True)
            if safe_text(row.get("pdf_url")):
                link_col2.link_button("打开 PDF", safe_text(row.get("pdf_url")), use_container_width=True)

            st.markdown("**BibTeX**")
            st.code(bibtex_for(row), language="bibtex")


def render_analysis(df, latest_dir):
    st.markdown('<div class="section-title">技术演进与方法对比</div>', unsafe_allow_html=True)

    trend_col, area_col = st.columns(2)
    with trend_col:
        render_chart(latest_dir / "category_horizontal.png" if latest_dir else None, caption="领域分布")
    with area_col:
        render_chart(latest_dir / "trend_line.png" if latest_dir else None, caption="Top 方向趋势")

    taxonomy_path = latest_dir / "taxonomy.md" if latest_dir else None
    taxonomy_text = load_text(taxonomy_path)
    if taxonomy_text:
        with st.expander("研究分类体系", expanded=True):
            st.markdown(taxonomy_text)

    comparison = load_comparison(str(latest_dir) if latest_dir else "")
    if comparison.empty:
        fallback_columns = ["best_fit_category", "method", "metrics", "innovation_type", "confidence_level"]
        st.dataframe(df[fallback_columns], width="stretch")
        return

    keyword = st.text_input("方法 / 数据集 / 指标搜索", placeholder="例如 HotpotQA / F1 / graph retrieval")
    table = comparison.copy()
    if keyword:
        mask = table.astype(str).apply(lambda col: col.str.contains(keyword, case=False, na=False)).any(axis=1)
        table = table[mask]

    st.caption(f"对比表共 {len(table)} 条记录。点击列头可排序，表格支持横向滚动。")
    st.dataframe(table, width="stretch", hide_index=True)


def render_digest(latest_dir, future_data, review_text):
    st.markdown('<div class="section-title">情报简报</div>', unsafe_allow_html=True)
    points = extract_digest_points(review_text, limit=5)
    if points:
        st.markdown("#### 本次综述要点")
        for point in points[:5]:
            st.markdown(
                f'<div class="notion-card compact-copy">{html.escape(point)}</div>',
                unsafe_allow_html=True,
            )
            st.write("")
    else:
        st.info("暂无可提取的简报要点。")

    st.markdown("#### 研究空白")
    gaps = future_data.get("research_gaps", [])
    if not gaps:
        st.info("暂无研究空白数据。")
    for gap in gaps:
        directions = gap.get("future_directions", [])
        st.markdown(
            f"""
            <div class="gap-card">
              <div class="gap-title">{html.escape(safe_text(gap.get("gap"), "研究空白"))}</div>
              <div class="fineprint">{html.escape(safe_text(gap.get("description"), "暂无描述"))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if directions:
            st.markdown(render_pills(directions, "pill-mid"), unsafe_allow_html=True)

    st.caption("完整正文请在“完整综述”页签查看。")


def render_review_markdown(review_text, base_dir):
    image_pattern = re.compile(r"^\s*!\[([^\]]*)\]\(([^)]+)\)\s*$")
    buffer = []

    def flush_buffer():
        if buffer:
            st.markdown("\n".join(buffer))
            buffer.clear()

    for line in review_text.splitlines():
        match = image_pattern.match(line)
        if not match:
            buffer.append(line)
            continue

        flush_buffer()
        caption, target = match.groups()
        if re.match(r"^https?://", target):
            st.markdown(line)
            continue

        image_path = Path(target)
        if not image_path.is_absolute() and base_dir:
            image_path = Path(base_dir) / image_path
        render_chart(image_path, caption=caption or None)

    flush_buffer()


def render_full_review(review_text, latest_dir):
    st.markdown('<div class="section-title">完整综述</div>', unsafe_allow_html=True)
    if not review_text:
        st.info("暂无 review.md。")
        return
    with st.container():
        st.markdown('<div class="review-container">', unsafe_allow_html=True)
        render_review_markdown(review_text, latest_dir)
        st.markdown("</div>", unsafe_allow_html=True)


def main():
    inject_theme()
    config = load_project_config()
    _, fetch_settings = render_sidebar(config)

    df = load_papers()
    latest_dir = get_latest_output_dir()
    future_data = load_future_directions(latest_dir)
    review_text = load_text(latest_dir / "review.md") if latest_dir else ""
    pipeline_status = load_pipeline_status()

    st.title(APP_TITLE)
    st.caption("面向中文阅读场景的 RAG 领域自动化综述、文献结构化分析与趋势洞察。")

    tab_overview, tab_explorer, tab_analysis, tab_digest, tab_review = st.tabs(
        ["概览", "文献库", "技术分析", "情报简报", "完整综述"]
    )

    with tab_overview:
        render_overview(df, latest_dir, future_data, fetch_settings, pipeline_status)
    with tab_explorer:
        render_explorer(df)
    with tab_analysis:
        render_analysis(df, latest_dir)
    with tab_digest:
        render_digest(latest_dir, future_data, review_text)
    with tab_review:
        render_full_review(review_text, latest_dir)


if __name__ == "__main__":
    main()
