#!/bin/bash

# Start development environment
echo "Starting Gemini Odoo ERP development environment..."

# Check if .env file exists
if [ ! -f .env ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "Please edit .env file with your configuration before running again."
    exit 1
fi

# Start services
docker-compose -f docker-compose.dev.yml up -d

echo "Development environment started!"
echo "Odoo: http://localhost:8069"
echo "PgAdmin: http://localhost:5050"
echo ""
echo "Default credentials:"
echo "Odoo admin: admin / admin_password"
echo "PgAdmin: admin@example.com / admin"