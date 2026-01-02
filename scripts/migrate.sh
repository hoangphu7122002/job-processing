#!/bin/bash

# Flyway migration script
# Usage: ./scripts/migrate.sh [command]
# Commands: migrate, info, validate, baseline

set -e

COMMAND=${1:-migrate}

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "Error: Docker is not running"
    exit 1
fi

# Check if postgres is running
if ! docker ps | grep -q job-processing-postgres; then
    echo "Starting PostgreSQL..."
    docker-compose up -d postgres
    echo "Waiting for PostgreSQL to be ready..."
    sleep 5
fi

# Run Flyway command
docker run --rm \
    --network job-processing_default \
    -v "$(pwd)/migrations:/flyway/sql" \
    -v "$(pwd)/flyway.conf:/flyway/conf/flyway.conf" \
    flyway/flyway:latest \
    -url=jdbc:postgresql://postgres:5432/jobs \
    -user=user \
    -password=pass \
    -locations=filesystem:/flyway/sql \
    $COMMAND

