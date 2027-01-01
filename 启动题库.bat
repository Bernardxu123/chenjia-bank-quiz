@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title 银行职员考试题库

where uv >nul 2>nul
if errorlevel 1 (
  echo [错误] 未找到 uv，请先安装：https://docs.astral.sh/uv/
  pause
  exit /b 1
)

if not exist "tool\target\bankq_tool.exe" (
  where blood >nul 2>nul
  if errorlevel 1 (
    echo [错误] 缺少 tool\target\bankq_tool.exe，且未找到 blood 编译器。
    echo 请先安装 Blood 0.0.30 并确保 blood 在 PATH 中。
    pause
    exit /b 1
  )
  echo 未找到 tool\target\bankq_tool.exe，正在编译 Blood 构建工具...
  pushd "tool"
  blood build bankq_tool.main -o target/bankq_tool.exe
  if errorlevel 1 (
    popd
    echo [错误] bankq_tool 编译失败，请查看上方 Blood 输出。
    pause
    exit /b 1
  )
  popd
  if not exist "tool\target\bankq_tool.exe" (
    echo [错误] 编译结束但未生成 tool\target\bankq_tool.exe。
    pause
    exit /b 1
  )
)

echo 正在检查题库、文档与网页是否需要重建...
"tool\target\bankq_tool.exe" ensure
if errorlevel 1 (
  echo [错误] 构建失败，请查看上方错误信息。
  echo 若提示缺少 Typst，请安装 Typst CLI 并确保 typst 可在 PATH 中运行后重试。
  pause
  exit /b 1
)

if not exist "web\dist\index.html" (
  echo [错误] 未找到 web\dist\index.html，构建产物不完整。
  pause
  exit /b 1
)

uv run scripts/serve.py
if errorlevel 1 (
  echo [错误] 本地服务启动失败，请查看上方错误信息。
  pause
  exit /b 1
)
pause
