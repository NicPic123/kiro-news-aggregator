@echo off
cd /d "%~dp0"
echo.
echo ⚡ Aggiornamento Kiro News Dashboard...
echo.
python kiro_news_aggregator.py
echo.
echo Apertura dashboard nel browser...
start "" "kiro_news_dashboard.html"
