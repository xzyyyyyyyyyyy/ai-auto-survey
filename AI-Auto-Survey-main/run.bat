@echo off
chcp 65001 >nul
echo ========================================
echo   AI 辅助自动化文献综述系统 v2
echo ========================================
echo.

REM 自动激活 UTF-8 编码
set PYTHONIOENCODING=utf-8

echo [1] 全量抓取（真实 arXiv API）
echo [2] 全量抓取 + HTML 内容增强
echo [3] 增量更新（抓取最近一周新论文）
echo [4] 增量更新 + HTML 内容增强
echo [5] Mock 离线测试
echo [6] 仅生成可视化报告
echo [7] 仅对已有数据补充 HTML 内容
echo.
set /p choice="请选择 (1-7): "

if "%choice%"=="1" (
    python -X utf8 fetch_arxiv.py --summary
    python -X utf8 visualize.py --terminal-only
)
if "%choice%"=="2" (
    python -X utf8 fetch_arxiv.py --summary --enrich
    python -X utf8 visualize.py --terminal-only
)
if "%choice%"=="3" (
    python -X utf8 fetch_arxiv.py --incremental --summary
    python -X utf8 visualize.py --terminal-only
)
if "%choice%"=="4" (
    python -X utf8 fetch_arxiv.py --incremental --enrich --summary
    python -X utf8 visualize.py --terminal-only
)
if "%choice%"=="5" (
    python -X utf8 fetch_arxiv.py --mock --summary
    python -X utf8 visualize.py --terminal-only
)
if "%choice%"=="6" (
    python -X utf8 visualize.py
)
if "%choice%"=="7" (
    python -X utf8 fetch_arxiv.py --enrich-existing
)

echo.
echo 可视化报告: output\report.html
echo 请用浏览器打开该文件查看
start output\report.html 2>nul
pause
