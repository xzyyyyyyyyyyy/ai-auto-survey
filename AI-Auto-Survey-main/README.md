# AI 自动化文献综述系统

这是一个面向 RAG 领域的自动化综述生成与展示系统。项目会从 arXiv 抓取论文，调用大模型提取 11 个结构化字段，再生成趋势图、方法对比表、研究空白和综述报告，最后通过 Streamlit 中文 SaaS 后台展示。

## 本地启动

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python database/db_manager.py
streamlit run app.py
```

打开 `http://127.0.0.1:8501` 即可查看页面。

## DeepSeek 配置

前端侧边栏提供 DeepSeek API Key 密码输入框，密钥只保存在当前会话中，不会写入本地文件或 git。

如果需要命令行运行完整流水线，可以复制 `.env.example` 为 `.env` 并填写：

```bash
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
```

`.env` 已被 `.gitignore` 忽略，请不要提交真实密钥。

## 演示建议

1. 先在“概览”页点击“查看 AI 综述”，展示系统能自动生成完整综述。
2. 进入“文献库”，用标题搜索、置信度筛选和领域筛选查看单篇论文的 11 个字段。
3. 进入“技术分析”，展示分类体系、趋势图和可搜索的 master table。
4. 进入“情报简报”，展示系统自动提炼的研究空白和未来方向。

侧边栏的“刷新演示数据”只会重建本地 SQLite 数据库，不会调用 DeepSeek；“启动真实更新”需要勾选确认并输入 API Key。
