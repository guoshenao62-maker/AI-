@echo off
chcp 65001 >nul
cd /d "E:\工作\关务\AI报关系统"

echo.
echo ========================================
echo   AI 报关系统 - Web 管理面板
echo ========================================
echo.
echo   正在启动服务...
echo.

"C:\Users\Shenao\.workbuddy\binaries\python\versions\3.13.12\python.exe" run_web.py

pause
