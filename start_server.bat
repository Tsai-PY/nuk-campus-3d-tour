@echo off
chcp 65001 >nul
echo ============================================================
echo   國立高雄大學（NUK）三維校園導覽系統
echo   National University of Kaohsiung 3D GIS Campus Tour
echo ============================================================
echo.
echo 正在啟動本機網頁伺服器 (http://localhost:8092) ...
start "" http://localhost:8092/index.html
cd /d "%~dp0"
python -m http.server 8092
pause
