# GitHub 上传说明

## 推荐方式

如果本机 GitHub 账号不是目标仓库账号，最省事的方式通常是在 GitHub 网页端上传：

1. 打开目标仓库页面。
2. 点击 `Add file` -> `Upload files`。
3. 上传仓库根目录中的项目文件，不要再套一层 `AI-Auto-Survey-main/` 文件夹。
4. 不要上传 `.venv/`、`.app_state.json`、`.pipeline_jobs/`、测试项目和压缩包。
5. 提交前检查文件列表，确认没有真实 API Key。

## 命令行方式

如果目标账号已经在本机登录，可以在仓库根目录执行：

```bash
git status --short
git add .
git commit -m "Polish projectized auto survey app"
git branch -M main
git remote -v
git push -u origin main
```

如果目标仓库属于别人，通常需要对方把你加入协作者，或者你先 fork 仓库后再提交 Pull Request。

## 启动验证

Windows 推荐双击：

```text
run.bat
```

macOS / Linux 推荐：

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

打开 `http://127.0.0.1:8501`，默认项目 `rag-llm` 应该能直接看到论文库、图表和完整综述。
