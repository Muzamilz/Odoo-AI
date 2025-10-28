@echo off

REM Reset database for fresh start
echo Resetting database...

REM Stop services
docker-compose -f docker-compose.dev.yml down

REM Remove database volume
docker volume rm gemini-odoo-erp_postgres_data 2>nul

REM Start services again
docker-compose -f docker-compose.dev.yml up -d

echo Database reset complete!
pause