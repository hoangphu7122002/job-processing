# Running the Full Pipeline

This guide shows you how to run the complete job processing system end-to-end.

## Prerequisites

- Docker and Docker Compose installed
- Make (optional, but recommended)

## Quick Start (Full Pipeline)

### Step 1: Start All Services

```bash
# Build and start all services (PostgreSQL, Redis, LocalStack, API, Worker)
make up

# Or manually:
docker-compose up -d
```

This starts:
- ✅ PostgreSQL (port 5432)
- ✅ Redis (port 6379)
- ✅ LocalStack/SQS (port 4566)
- ✅ API (port 8000)
- ✅ Worker (background process)

### Step 2: Wait for Services to Be Ready

```bash
# Check service status
docker-compose ps

# View logs to see when services are ready
make logs

# Or check specific service
make logs-api
make logs-worker
```

Wait until you see:
- PostgreSQL: `database system is ready to accept connections`
- Redis: `Ready to accept connections`
- LocalStack: `Ready.` and SQS queues created
- API: `Application startup complete` and `Uvicorn running on http://0.0.0.0:8000`
- Worker: `Worker startup handler called` and `Starting worker with X processors`

### Step 3: Run Database Migrations

```bash
# Run migrations (creates jobs table)
make migrate

# Or manually:
./scripts/migrate.sh migrate

# Verify migrations
make migrate-info
```

### Step 4: Verify Services Are Running

```bash
# Check API health
curl http://localhost:8000/health

# Check API readiness (database + Redis)
curl http://localhost:8000/health/ready

# Check API liveness
curl http://localhost:8000/health/live

# View API documentation
# Open in browser: http://localhost:8000/docs
```

Expected responses:
- `/health`: `{"status":"healthy","service":"job-processing-api"}`
- `/health/ready`: `{"status":"ready","checks":{"database":true,"redis":true}}`
- `/health/live`: `{"status":"alive","service":"job-processing-api"}`

### Step 5: Test the Full Pipeline

#### 5.1 Create a Job via API

```bash
# Create an email notification job
curl -X POST "http://localhost:8000/api/v1/jobs" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "email_notification",
    "input_data": {
      "email": "test@example.com",
      "subject": "Test Email",
      "body": "This is a test email"
    }
  }'
```

Expected response:
```json
{
  "success": true,
  "data": {
    "job_id": "uuid-here",
    "status": "pending",
    "type": "email_notification",
    "created_at": "2024-01-01T00:00:00Z"
  }
}
```

Save the `job_id` from the response.

#### 5.2 Check Job Status

```bash
# Replace JOB_ID with the actual job ID from step 5.1
curl http://localhost:8000/api/v1/jobs/JOB_ID
```

#### 5.3 Monitor Worker Processing

```bash
# Watch worker logs to see job processing
make logs-worker

# Or in another terminal:
docker-compose logs -f worker
```

You should see:
- `Processing message: <message-id>`
- `Message <message-id> processed by email_notification processor`
- `Email sent successfully for job <job-id>`

#### 5.4 Verify Job Completion

```bash
# Check job status again (should be "success")
curl http://localhost:8000/api/v1/jobs/JOB_ID
```

Expected response:
```json
{
  "success": true,
  "data": {
    "job_id": "uuid-here",
    "status": "success",
    "type": "email_notification",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:01Z"
  }
}
```

### Step 6: Test Data Processing Job

```bash
# Create a data processing job
curl -X POST "http://localhost:8000/api/v1/jobs" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "data_processing",
    "input_data": {
      "source_url": "https://example.com/data.json",
      "format": "json"
    }
  }'
```

Monitor the worker logs and check job status as above.

### Step 7: Test Job Cancellation

```bash
# Create a job
JOB_ID=$(curl -s -X POST "http://localhost:8000/api/v1/jobs" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "email_notification",
    "input_data": {"email": "test@example.com", "subject": "Test", "body": "Test"}
  }' | jq -r '.data.job_id')

# Cancel the job immediately
curl -X POST "http://localhost:8000/api/v1/jobs/$JOB_ID/cancel"

# Check status (should be "cancelled")
curl http://localhost:8000/api/v1/jobs/$JOB_ID
```

## Using the API Documentation

The easiest way to test the API is using the interactive documentation:

1. Open browser: http://localhost:8000/docs
2. Click on any endpoint (e.g., `POST /api/v1/jobs`)
3. Click "Try it out"
4. Fill in the request body
5. Click "Execute"
6. See the response

## Monitoring the Pipeline

### View All Logs

```bash
# All services
make logs

# Specific service
make logs-api
make logs-worker
make logs-postgres
make logs-redis
make logs-localstack
```

### Check Service Status

```bash
# Docker containers
docker-compose ps

# API health
curl http://localhost:8000/health/ready

# Database connection
docker-compose exec postgres psql -U user -d jobs -c "SELECT COUNT(*) FROM jobs;"

# Redis connection
docker-compose exec redis redis-cli ping

# SQS queues (via LocalStack)
docker-compose exec localstack awslocal sqs list-queues
```

## Troubleshooting

### Services Won't Start

```bash
# Check logs
docker-compose logs <service-name>

# Rebuild and restart
make clean
make build
make up
```

### Migrations Fail

```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Check migration status
make migrate-info

# Manually run migrations
docker-compose exec flyway flyway migrate
```

### Worker Not Processing Jobs

```bash
# Check worker logs
make logs-worker

# Verify SQS queues exist
docker-compose exec localstack awslocal sqs list-queues

# Check worker is connected to queues
docker-compose exec worker python -c "from config.settings import settings; print(settings.queue.default_queue_url)"
```

### API Not Responding

```bash
# Check API logs
make logs-api

# Verify API is running
curl http://localhost:8000/health

# Check if port is in use
lsof -i :8000
```

## Stopping the Pipeline

```bash
# Stop all services
make down

# Stop and remove volumes (clean slate)
make clean
```

## Development Mode (Hybrid Approach)

For active development, run infrastructure in Docker but code locally:

```bash
# 1. Start only infrastructure
docker-compose up -d postgres redis localstack

# 2. Setup Python environment (if not done)
python3.13 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3. Run migrations
make migrate

# 4. Set environment variables
export DATABASE_URL=postgresql://user:pass@localhost:5432/jobs
export REDIS_HOST=localhost
export REDIS_PORT=6379
export AWS_ENDPOINT_URL=http://localhost:4566
export AWS_ACCESS_KEY_ID=test
export AWS_SECRET_ACCESS_KEY=test
export SQS_DEFAULT_QUEUE_URL=http://localhost:4566/000000000000/default-queue
export SQS_PRIORITY_QUEUE_URL=http://localhost:4566/000000000000/priority-queue

# 5. Run API (Terminal 1)
source venv/bin/activate
uvicorn api.main:app --reload --port 8000

# 6. Run Worker (Terminal 2)
source venv/bin/activate
python -m worker.worker
```

## Full Pipeline Flow Diagram

```
┌─────────────┐
│   Client    │
│  (Browser/  │
│    curl)    │
└──────┬──────┘
       │ HTTP POST /api/v1/jobs
       ▼
┌─────────────┐
│     API     │
│  (FastAPI)  │
└──────┬──────┘
       │ 1. Create job in DB
       │ 2. Send message to SQS
       ▼
┌─────────────┐
│     SQS     │
│ (LocalStack)│
└──────┬──────┘
       │ Message available
       ▼
┌─────────────┐
│   Worker    │
│  (Consumer) │
└──────┬──────┘
       │ 1. Receive message
       │ 2. Route to processor
       │ 3. Process job
       │ 4. Update DB
       │ 5. Delete message
       ▼
┌─────────────┐
│  Processor  │
│ (Email/Data) │
└─────────────┘
```

## Next Steps

1. **Explore API**: Visit http://localhost:8000/docs
2. **Create Jobs**: Use the API to create different job types
3. **Monitor Processing**: Watch worker logs in real-time
4. **Check Results**: Query job status via API
5. **Read Architecture**: Check `.cursor/rules/` for implementation details

