@echo off
chcp 65001 >nul
title 本地音频转文本系统

echo ========================================
echo    本地音频转文本系统 v1.0
echo ========================================
echo.

:menu
echo 请选择启动模式:
echo.
echo 1. 快速启动 (默认设置)
echo 2. 中文优化模式
echo 3. 高质量转写模式
echo 4. 实时 WebSocket 模式
echo 5. 保存到文件模式
echo 6. 查看音频设备
echo 7. 创建配置文件
echo 8. 退出
echo.
set /p choice=请输入选项 (1-8): 

if "%choice%"=="1" goto quick_start
if "%choice%"=="2" goto chinese_mode
if "%choice%"=="3" goto high_quality
if "%choice%"=="4" goto websocket_mode
if "%choice%"=="5" goto file_mode
if "%choice%"=="6" goto list_devices
if "%choice%"=="7" goto create_config
if "%choice%"=="8" goto exit
goto menu

:quick_start
echo.
echo 启动默认模式...
python src/main.py
goto end

:chinese_mode
echo.
echo 启动中文优化模式...
python src/main.py --language zh --model-size base
goto end

:high_quality
echo.
echo 启动高质量转写模式...
python src/main.py --model-size medium --output-file transcription.jsonl
goto end

:websocket_mode
echo.
echo 启动 WebSocket 模式 (端口 8765)...
echo 可通过 ws://localhost:8765 连接获取实时转写结果
python src/main.py --websocket-port 8765
goto end

:file_mode
echo.
set /p filename=请输入保存文件名 (默认: transcription.jsonl): 
if "%filename%"=="" set filename=transcription.jsonl
echo 启动文件保存模式，结果将保存到: %filename%
python src/main.py --output-file %filename% --log-file app.log
goto end

:list_devices
echo.
echo 正在列出音频设备...
python src/main.py --list-devices
echo.
pause
goto menu

:create_config
echo.
echo 正在创建默认配置文件...
python src/main.py --create-config
echo 配置文件已创建: config.yaml
echo 您可以编辑此文件来自定义设置
echo.
pause
goto menu

:end
echo.
echo 程序已结束
pause
goto menu

:exit
echo.
echo 感谢使用本地音频转文本系统！
pause
exit