@echo off

REM Stop development environment
echo Stopping Gemini Odoo ERP development environment...

docker-compose -f docker-compose.dev.yml down

echo Development environment stopped!
pause