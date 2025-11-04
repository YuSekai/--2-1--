@echo off
echo 正在停止所有 Flask 进程...
taskkill /F /FI "WINDOWTITLE eq *Flask*" 2>nul
taskkill /F /FI "IMAGENAME eq python.exe" 2>nul
echo.
echo 检查端口 5000...
netstat -ano | findstr :5000
echo.
echo 如果上面还有输出，请手动结束相关进程
pause

