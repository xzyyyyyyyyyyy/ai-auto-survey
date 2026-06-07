import html
import json
import os
import re
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st


APP_TITLE = "AI 自动化文献综述系统"
PROJECT_ROOT = Path(__file__).parent
DB_PATH = PROJECT_ROOT / "database" / "papers.db"
CARDS_PATH = PROJECT_ROOT / "data" / "paper_cards.jsonl"
RAW_PATH = PROJECT_ROOT / "data" / "papers_raw.json"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
MODEL_OPTIONS = ["deepseek-v4-flash", "deepseek-v4-pro"]


st.set_page_config(page_title=APP_TITLE, layout="wide", page_icon="AS")


def inject_theme():
    st.markdown(
        """
        <style>
        :root {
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

        html, body, #root, .stApp, [data-testid="stAppViewContainer"],
        [data-testid="stMain"], [data-testid="stVerticalBlock"] {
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
    if score >= 0.8:
        return "High Quality", "pill-good"
    if score >= 0.6:
        return "Medium Confidence", "pill-mid"
    return "Low Confidence", "pill-low"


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


def run_real_pipeline(api_key, model):
    if not api_key:
        st.warning("请输入 DeepSeek API Key 后再启动真实更新。")
        return

    env = build_pipeline_env(api_key, model)
    steps = [
        ("抓取最新 arXiv 论文", [sys.executable, "fetch_arxiv.py", "--incremental", "--summary"]),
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
    st.success("真实更新完成，最新数据已写入本地输出。")


def render_sidebar():
    with st.sidebar:
        st.markdown("### 系统控制台")
        st.caption("密钥仅保存在当前会话，不会写入仓库或本地配置。")

        api_key = st.text_input("DeepSeek API Key", type="password", placeholder="sk-...")
        model = st.selectbox("分析模型", MODEL_OPTIONS, index=0)

        st.divider()
        st.markdown("#### 更新调度")
        st.caption(f"下次计划抓取：{next_monday_local().strftime('%Y-%m-%d %H:%M')}")

        if st.button("刷新演示数据", use_container_width=True):
            run_demo_refresh()

        confirm = st.checkbox("确认调用 DeepSeek 执行真实更新")
        if st.button("启动真实更新", use_container_width=True, disabled=not confirm):
            run_real_pipeline(api_key, model)

        st.divider()
        st.markdown("#### 当前配置")
        st.write(f"Base URL：`{DEEPSEEK_BASE_URL}`")
        st.write(f"Model：`{model}`")
        st.caption("真实更新会依次执行抓取、抽取、分析、入库。")
    return model


def metric_percent(value):
    return f"{value:.0%}" if pd.notna(value) else "0%"


def render_overview(df, latest_dir, future_data, review_text):
    high_quality_ratio = (df["confidence_level"] >= 0.8).mean() if not df.empty else 0
    gap_count = len(future_data.get("research_gaps", []))
    latest_label = get_output_label(latest_dir)

    st.markdown(
        f"""
        <div class="hero-card">
          <div class="eyebrow">Research Intelligence Workspace</div>
          <div class="hero-title">面向 RAG 领域的自动化综述后台</div>
          <div class="hero-copy">
            系统已完成论文抓取、结构化字段抽取、趋势分析、研究空白提炼与综述生成。
            当前页面将这些产物收束成一个适合中文阅读和课堂演示的科研工作台。
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("累计论文", f"{len(df)} 篇")
    col2.metric("最新输出", latest_label)
    col3.metric("高置信度占比", metric_percent(high_quality_ratio))
    col4.metric("研究空白", f"{gap_count} 个")

    st.write("")
    action_col, note_col = st.columns([1, 2.2])
    with action_col:
        if st.button("查看 AI 综述", use_container_width=True):
            st.session_state["open_review_dialog"] = True
        st.caption("综述来自最新输出目录中的 review.md。")
    with note_col:
        st.markdown(
            """
            <div class="notion-card fineprint">
            建议演示顺序：先打开综述说明系统能自动生成完整报告，再进入文献库查看单篇论文的 11 个字段，
            最后用技术分析和情报简报展示趋势图、方法对比与研究空白。
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")
    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        st.markdown('<div class="section-title">创新类型分布</div>', unsafe_allow_html=True)
        chart = latest_dir / "innovation_pie.png" if latest_dir else None
        if chart and chart.exists():
            st.image(str(chart), width="stretch")
        else:
            st.info("暂无创新类型图。")
    with chart_col2:
        st.markdown('<div class="section-title">研究热度趋势</div>', unsafe_allow_html=True)
        chart = latest_dir / "annual_total.png" if latest_dir else None
        if chart and chart.exists():
            st.image(str(chart), width="stretch")
        else:
            st.info("暂无年度趋势图。")

    if st.session_state.get("open_review_dialog"):
        show_review_dialog(review_text)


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
    search_col, conf_col, cat_col, limit_col = st.columns([1.5, 1, 1.4, .8])
    query = search_col.text_input("标题关键词", placeholder="例如 GraphRAG / Agentic / Benchmark")
    min_conf = conf_col.slider("最低置信度", 0.0, 1.0, 0.6, 0.05)
    selected_categories = cat_col.multiselect("应用领域", categories, default=[])
    limit = limit_col.number_input("显示数量", min_value=10, max_value=150, value=30, step=10)

    filtered = df[df["confidence_level"] >= min_conf].copy()
    if query:
        filtered = filtered[filtered["title"].str.contains(query, case=False, na=False)]
    if selected_categories:
        filtered = filtered[filtered["best_fit_category"].isin(selected_categories)]

    st.caption(f"匹配 {len(filtered)} 篇论文，当前展示前 {min(int(limit), len(filtered))} 篇。")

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
        chart = latest_dir / "category_horizontal.png" if latest_dir else None
        if chart and chart.exists():
            st.image(str(chart), caption="领域分布", width="stretch")
    with area_col:
        chart = latest_dir / "trend_line.png" if latest_dir else None
        if chart and chart.exists():
            st.image(str(chart), caption="Top 方向趋势", width="stretch")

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

    st.write("")
    st.markdown("#### 每周综述摘录")
    if review_text:
        st.markdown(review_text[:4500] + ("\n\n..." if len(review_text) > 4500 else ""))
    else:
        st.info("暂无 review.md。")


def render_full_review(review_text):
    st.markdown('<div class="section-title">完整 AI 综述</div>', unsafe_allow_html=True)
    if review_text:
        st.markdown(review_text)
    else:
        st.info("暂无完整综述。")


if hasattr(st, "dialog"):

    @st.dialog("AI 自动化综述", width="large")
    def show_review_dialog(review_text):
        if review_text:
            st.markdown(review_text[:9000] + ("\n\n..." if len(review_text) > 9000 else ""))
            st.caption("完整内容可在“完整综述”页签阅读。")
        else:
            st.info("暂无 review.md。")
        if st.button("关闭"):
            st.session_state["open_review_dialog"] = False
            st.rerun()

else:

    def show_review_dialog(review_text):
        with st.expander("AI 自动化综述", expanded=True):
            if review_text:
                st.markdown(review_text[:9000] + ("\n\n..." if len(review_text) > 9000 else ""))
                st.caption("完整内容可在“完整综述”页签阅读。")
            else:
                st.info("暂无 review.md。")


def main():
    inject_theme()
    render_sidebar()

    df = load_papers()
    latest_dir = get_latest_output_dir()
    future_data = load_future_directions(latest_dir)
    review_text = load_text(latest_dir / "review.md") if latest_dir else ""

    st.title(APP_TITLE)
    st.caption("面向中文阅读场景的 RAG 领域自动化综述、文献结构化分析与趋势洞察。")

    tab_overview, tab_explorer, tab_analysis, tab_digest, tab_review = st.tabs(
        ["概览", "文献库", "技术分析", "情报简报", "完整综述"]
    )

    with tab_overview:
        render_overview(df, latest_dir, future_data, review_text)
    with tab_explorer:
        render_explorer(df)
    with tab_analysis:
        render_analysis(df, latest_dir)
    with tab_digest:
        render_digest(latest_dir, future_data, review_text)
    with tab_review:
        render_full_review(review_text)


if __name__ == "__main__":
    main()
