#!/bin/bash

# Reset database for fresh start
echo "Resetting database..."

# Stop services
docker-compose -f docker-compose.dev.yml down

# Remove database volume
docker volume rm gemini-odoo-erp_postgres_data 2>/dev/null || true

# Start services again
docker-compose -f docker-compose.dev.yml up -d

echo "Database reset complete!"