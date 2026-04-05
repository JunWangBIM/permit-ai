.PHONY: setup test monitor docs clean help

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

setup: ## Start all services and set up knowledge base
	@bash scripts/start.sh
	@echo "Running knowledge base setup..."
	python scripts/setup_knowledge_base.py

up: ## Start Docker services
	docker-compose up -d

down: ## Stop Docker services
	docker-compose down

test: ## Run all tests
	python -m pytest tests/ -v

test-integration: ## Run integration test script
	python scripts/test_skills.py

monitor: ## Start background monitoring worker
	python -m backend.workers.scheduler

docs: ## Generate documents for a test project (requires running backend)
	@echo "Generating test documents..."
	python scripts/test_skills.py

migrate: ## Run database migrations
	alembic upgrade head

lint: ## Run basic Python checks
	python -m py_compile backend/api/main.py
	python -m py_compile backend/api/services/permit_classifier.py
	python -m py_compile backend/api/services/doc_generator.py
	python -m py_compile backend/workers/monitor_worker.py
	@echo "All files compile successfully"

clean: ## Remove generated files and Docker volumes
	docker-compose down -v
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
	rm -rf /tmp/permit_docs/*
