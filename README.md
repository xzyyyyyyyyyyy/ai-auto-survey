# ai-auto-survey · AI 自动化文献综述

按主题从 arXiv 抓取论文，用大模型抽取结构化字段，自动生成趋势图、方法对比、研究空白和完整综述，并在 Streamlit 后台展示。

> 状态：可用。内置离线演示项目（RAG + LLM 方向，141 篇论文），不联网、不填 API Key 也能看到完整效果。

## 功能

- 项目化管理综述主题、关键词、arXiv 分类和检索时间跨度。
- 自动抓取 arXiv 论文，调用 DeepSeek 抽取结构化字段。
- 生成趋势图、分类体系、方法对比、情报简报和完整综述。
- 内置 `projects/rag-llm/` 默认演示项目，离线也能查看完整效果。
- Windows 提供双击启动脚本，macOS/Linux 可用命令行启动。

## 快速开始

### Windows 推荐方式

双击 `run.bat`，脚本会自动创建 `.venv`、安装依赖并启动页面。

如果双击没有反应，可以右键当前文件夹空白处选择“在终端中打开”，然后执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1
```

也可以在 PowerShell 里手动执行：

```powershell
cd ai-auto-survey
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe database\db_manager.py --config projects\rag-llm\project.yaml
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

如果电脑没有 `py` 命令，把第二行改成：

```powershell
python -m venv .venv
```

### macOS / Linux

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python database/db_manager.py --config projects/rag-llm/project.yaml
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

打开 `http://127.0.0.1:8501` 即可查看页面。

项目已内置默认演示项目 `projects/rag-llm/`，解压后无需联网即可查看 141 篇论文、图表和完整综述。

如果出现 `streamlit: The term 'streamlit' is not recognized`，说明当前终端没有找到 Streamlit 的命令入口。请使用上面的 `python -m streamlit run ...` 写法，或先激活 `.venv` 后再运行。

建议使用 Python 3.10-3.12。Python 3.13 也可运行，但需要 `legacy-cgi` 兼容包；新版 `requirements.txt` 已自动处理。

## DeepSeek 配置

前端侧边栏的“控制台设置”提供 DeepSeek API Key 密码输入框，密钥保存为本机应用状态，方便刷新后继续使用；该状态文件已被 `.gitignore` 忽略，不会写入项目配置或 git。

如果生成日志出现 `Authentication Fails` 或 `api key is invalid`，说明请求已经到达 DeepSeek，但当前机器保存的 Key 被服务端拒绝。请在“控制台设置”里重新粘贴正确的 DeepSeek Key，点击“测试 Key”确认通过后再生成综述。

如果需要命令行运行完整流水线，可以复制 `.env.example` 为 `.env` 并填写：

```bash
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
```

`.env` 已被 `.gitignore` 忽略，请不要提交真实密钥。

## 演示建议

1. 先看左侧项目卡片，默认项目 `rag-llm` 会自动加载。
2. 在“概览”页查看论文数、当前抓取范围、趋势图；“数据处理详情”里可以刷新本地展示。
3. 进入“文献库”，用标题搜索、置信度滑条和研究方向标签查看单篇论文的 11 个字段。
4. 进入“技术分析”，展示分类体系、趋势图和可搜索的对比表。
5. 进入“情报简报”，展示系统自动提炼的研究空白和未来方向。
6. 进入“完整综述”，查看当前项目的 `review.md` 正文。

页面标题右侧的“自动搜索并生成综述”会联网抓取 arXiv 并调用 DeepSeek；未填写 API Key 时不会启动真实更新。

## 项目结构

```
app.py                  Streamlit 后台入口
project_workspace.py    综述项目的创建、配置与切换
fetch_arxiv.py          arXiv 检索与抓取
generate_cards.py       调用大模型抽取 11 个结构化字段
evaluate_cards.py       抽取质量评估（字段缺失率、领域分布）
cluster_analysis.py     分类体系、趋势分析、研究空白与综述正文生成
visualize.py            趋势图与对比图
database/               SQLite 数据管理
projects/rag-llm/       默认演示项目
.github/workflows/      每周自动更新（daily_update.yml）
```

## 文档

- [项目结构](docs/PROJECT_STRUCTURE.md)
- [GitHub 上传说明](docs/GITHUB_UPLOAD.md)

## 许可证

暂未指定许可证。
