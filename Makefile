# Makefile for Gemini Odoo ERP development

.PHONY: help start stop restart logs shell test clean reset

help: ## Show this help message
	@echo "Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

start: ## Start development environment
	docker-compose -f docker-compose.dev.yml up -d

stop: ## Stop development environment
	docker-compose -f docker-compose.dev.yml down

restart: ## Restart development environment
	docker-compose -f docker-compose.dev.yml restart

logs: ## Show container logs
	docker-compose -f docker-compose.dev.yml logs -f

shell: ## Access Odoo shell
	docker-compose -f docker-compose.dev.yml exec web odoo shell -d postgres

test: ## Run tests
	docker-compose -f docker-compose.dev.yml exec web python -m pytest /mnt/extra-addons

clean: ## Clean up containers and volumes
	docker-compose -f docker-compose.dev.yml down -v
	docker system prune -f

reset: ## Reset database and restart
	docker-compose -f docker-compose.dev.yml down -v
	docker-compose -f docker-compose.dev.yml up -d

install: ## Install custom addons
	docker-compose -f docker-compose.dev.yml exec web odoo -d postgres -i ai_gemini --stop-after-init

upgrade: ## Upgrade custom addons
	docker-compose -f docker-compose.dev.yml exec web odoo -d postgres -u ai_gemini --stop-after-init

backup: ## Backup database
	docker-compose -f docker-compose.dev.yml exec db pg_dump -U odoo postgres > backup_$(shell date +%Y%m%d_%H%M%S).sql

restore: ## Restore database (usage: make restore FILE=backup.sql)
	docker-compose -f docker-compose.dev.yml exec -T db psql -U odoo postgres < $(FILE)