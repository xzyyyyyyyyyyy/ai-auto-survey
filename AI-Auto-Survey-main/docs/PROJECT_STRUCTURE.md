# 项目结构

核心代码和默认演示数据都放在 `AI-Auto-Survey-main/` 下。推荐提交到仓库的内容包括代码、启动脚本、默认演示项目和文档；本机运行状态、虚拟环境、日志、测试项目不需要提交。

## 顶层文件

- `app.py`：Streamlit 前端入口，负责项目切换、侧边栏、页面展示和后台任务状态。
- `project_workspace.py`：项目工作区管理，负责创建项目、保存 `project.yaml`、解析项目内相对路径。
- `fetch_arxiv.py`：联网抓取 arXiv 论文，支持项目配置、增量抓取和代理配置。
- `generate_cards.py`：调用 DeepSeek，把论文抽取成 11 个结构化字段。
- `cluster_analysis.py`：生成趋势图、分类体系、情报简报和完整综述。
- `database/db_manager.py`：把结构化卡片写入 SQLite。
- `run.bat` / `run.ps1`：Windows 一键启动脚本。
- `requirements.txt`：Python 依赖。
- `config.yaml`：兼容旧版脚本的模板配置，不再作为主要用户配置入口。

## 项目工作区

每个综述项目对应 `projects/<slug>/` 一个文件夹：

```text
projects/<slug>/
  project.yaml
  data/
    papers_raw.json
    paper_cards.jsonl
  database/
    papers.db
  outputs/<date>/
    review.md
    taxonomy.json
    future_directions.json
    *.png
```

`project.yaml` 保存项目名、主题、关键词、arXiv 分类、检索时间跨度和默认模型等配置。产物路径使用相对路径，运行时会解析到当前项目文件夹。

## 默认演示项目

`projects/rag-llm/` 是默认演示项目，包含 141 篇 RAG 论文、结构化卡片、SQLite 数据库、图表和完整综述。它用于老师或测试者打开后立即看到完整效果。

## 不提交的内容

以下内容已经在 `.gitignore` 中排除：

- `.venv/`：本机虚拟环境。
- `.app_state.json`：本机 UI 状态和 DeepSeek Key。
- `.pipeline_jobs/`：后台任务日志和状态。
- `logs/`：运行日志。
- `projects/<非 rag-llm 项目>/`：本机测试项目。
- `.DS_Store`、`__pycache__/` 等系统或缓存文件。
