$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
$env:PIP_DISABLE_PIP_VERSION_CHECK = "1"

Write-Host "========================================"
Write-Host "  AI 自动化文献综述系统"
Write-Host "========================================"
Write-Host ""

function Find-Python {
    $candidates = @(
        @{ Command = "py"; Args = @("-3.12") },
        @{ Command = "py"; Args = @("-3.11") },
        @{ Command = "py"; Args = @("-3.10") },
        @{ Command = "py"; Args = @("-3") },
        @{ Command = "python"; Args = @() },
        @{ Command = "python3"; Args = @() }
    )

    foreach ($candidate in $candidates) {
        $cmd = Get-Command $candidate.Command -ErrorAction SilentlyContinue
        if (-not $cmd) {
            continue
        }

        $args = @($candidate.Args) + @("-c", "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)")
        & $candidate.Command @args *> $null
        if ($LASTEXITCODE -eq 0) {
            return $candidate
        }
    }

    return $null
}

function Invoke-Python {
    param(
        [Parameter(Mandatory = $true)] $Python,
        [Parameter(ValueFromRemainingArguments = $true)] [string[]] $Args
    )
    & $Python.Command @($Python.Args) @Args
}

function Test-PortInUse {
    param([int] $Port)
    try {
        $client = New-Object Net.Sockets.TcpClient
        $iar = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
        $connected = $iar.AsyncWaitHandle.WaitOne(200, $false)
        if ($connected) {
            $client.EndConnect($iar)
            $client.Close()
            return $true
        }
        $client.Close()
        return $false
    } catch {
        return $false
    }
}

function Pick-Port {
    foreach ($port in 8501, 8502, 8503, 8504, 8505) {
        if (-not (Test-PortInUse -Port $port)) {
            return $port
        }
    }
    return 8501
}

$python = Find-Python
if (-not $python) {
    Write-Host "[错误] 没有找到 Python 3.10 或更高版本。" -ForegroundColor Red
    Write-Host "请安装 Python，并在安装时勾选 Add Python to PATH。"
    Write-Host "下载地址: https://www.python.org/downloads/"
    exit 1
}

Write-Host "[Python] $($python.Command) $($python.Args -join ' ')"
Invoke-Python $python --version

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if ((Test-Path -LiteralPath (Join-Path $PSScriptRoot ".venv")) -and -not (Test-Path -LiteralPath $venvPython)) {
    Write-Host "[提示] 检测到损坏或不完整的 .venv，正在重建..."
    Remove-Item -LiteralPath (Join-Path $PSScriptRoot ".venv") -Recurse -Force
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host "[1/4] 正在创建虚拟环境 .venv ..."
    Invoke-Python $python -m venv ".venv"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[错误] 创建虚拟环境失败。" -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "[1/4] 已找到虚拟环境 .venv"
}

$stamp = Join-Path $PSScriptRoot ".venv\.deps-installed"
if ((Test-Path -LiteralPath $stamp) -and ((Get-Item -LiteralPath $stamp).LastWriteTime -lt (Get-Item -LiteralPath "requirements.txt").LastWriteTime)) {
    Remove-Item -LiteralPath $stamp -Force
}

if (-not (Test-Path -LiteralPath $stamp)) {
    Write-Host "[2/4] 正在安装依赖，首次运行可能需要几分钟..."
    & $venvPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "[错误] 依赖安装失败。请检查网络，或换用国内 pip 源后重试。" -ForegroundColor Red
        Write-Host "备用命令:"
        Write-Host ".\.venv\Scripts\python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple"
        exit 1
    }
    "ok" | Set-Content -LiteralPath $stamp -Encoding ASCII
} else {
    Write-Host "[2/4] 依赖已安装，跳过安装"
}

Write-Host "[3/4] 检查运行依赖 ..."
& $venvPython -c "import streamlit, arxiv, feedparser, pandas, yaml, tqdm, cgi" *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[提示] 运行依赖未安装完整，正在补装依赖..."
    if (Test-Path -LiteralPath $stamp) {
        Remove-Item -LiteralPath $stamp -Force
    }
    & $venvPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[错误] 运行依赖安装失败。" -ForegroundColor Red
        exit 1
    }
    "ok" | Set-Content -LiteralPath $stamp -Encoding ASCII
}

$port = Pick-Port
Write-Host "[4/4] 正在启动页面 ..."
Write-Host ""
Write-Host "浏览器地址: http://127.0.0.1:$port"
Write-Host "如果浏览器没有自动打开，请手动复制上面的地址。"
Write-Host "按 Ctrl+C 可以停止服务。"
Write-Host ""

& $venvPython -m streamlit run app.py --server.address 127.0.0.1 --server.port $port
