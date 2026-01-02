.PHONY: help build up down restart logs clean test

help:
	@echo "Available commands:"
	@echo "  make build     - Build Docker images"
	@echo "  make up        - Start all services"
	@echo "  make down      - Stop all services"
	@echo "  make restart   - Restart all services"
	@echo "  make logs      - Show logs from all services"
	@echo "  make clean     - Remove containers, volumes, and images"
	@echo "  make test      - Run tests (when implemented)"
	@echo "  make shell-api - Open shell in API container"
	@echo "  make shell-worker - Open shell in worker container"

build:
	docker-compose build

up:
	docker-compose up -d
	@echo "Services started. API available at http://localhost:8000"
	@echo "API docs at http://localhost:8000/docs"

down:
	docker-compose down

restart:
	docker-compose restart

logs:
	docker-compose logs -f

logs-api:
	docker-compose logs -f api

logs-worker:
	docker-compose logs -f worker

clean:
	docker-compose down -v --rmi all

shell-api:
	docker-compose exec api /bin/bash

shell-worker:
	docker-compose exec worker /bin/bash

migrate:
	./scripts/migrate.sh migrate

migrate-info:
	./scripts/migrate.sh info

migrate-validate:
	./scripts/migrate.sh validate

migrate-baseline:
	./scripts/migrate.sh baseline

test:
	docker-compose exec api pytest

