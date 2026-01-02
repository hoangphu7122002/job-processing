# Integration Tests

This directory contains integration tests for the job processing system.

## Test Files

### `test_payload_kind.py`
Tests the `JobPayload` kind field auto-population:
- Auto-population from `JobType` enum
- Auto-population from string `job_type`
- Explicit kind override
- Serialization includes kind

**Run:**
```bash
python tests/integration/test_payload_kind.py
```

### `test_base_processor.py`
Tests the base processor functionality:
- Message routing by `kind` field
- Redis deduplication (exactly-once processing)
- Message parsing and validation

**Run:**
```bash
python tests/integration/test_base_processor.py
```

**Requirements:**
- Redis running (for deduplication locks)
- PostgreSQL running (for job storage)

### `test_email_processor.py`
Tests the email processor:
- Successful email job processing
- Handling cancelled jobs
- Error handling (missing email address)
- Job status updates (PENDING → RUNNING → SUCCESS/FAILED)

**Run:**
```bash
python tests/integration/test_email_processor.py
```

**Requirements:**
- Redis running
- PostgreSQL running

### `test_data_processor.py`
Tests the data processor:
- Successful data job processing
- Output storage in job record
- Error handling (missing source_url)
- Handling cancelled jobs

**Run:**
```bash
python tests/integration/test_data_processor.py
```

**Requirements:**
- Redis running
- PostgreSQL running

### `test_worker.py`
Tests the worker polling and message processing:
- Worker processes messages from SQS queue
- Email job processing via worker
- Data job processing via worker
- Message deletion after successful processing

**Run:**
```bash
python tests/integration/test_worker.py
```

**Requirements:**
- Redis running
- PostgreSQL running
- LocalStack running (for SQS emulation)

### `test_message_queue.py`
Tests message queue producer/consumer:
- Sending messages to SQS
- Receiving messages from SQS
- Parsing payloads
- Deleting messages

**Run:**
```bash
python tests/integration/test_message_queue.py
```

**Requirements:**
- LocalStack running (for SQS emulation)

### `test_repository.py`
Tests the repository layer:
- CRUD operations
- Parent-child relationships
- Query methods

**Run:**
```bash
python tests/integration/test_repository.py
```

**Requirements:**
- PostgreSQL running

### `test_job_manager.py`
Tests the job manager:
- Job creation
- Status updates
- Hierarchical jobs
- Cancellation

**Run:**
```bash
python tests/integration/test_job_manager.py
```

**Requirements:**
- PostgreSQL running
- Redis running

## Running All Tests

### Prerequisites

1. **Start Docker Compose services:**
   ```bash
   docker-compose up -d postgres redis localstack
   ```

2. **Wait for services to be ready:**
   ```bash
   # Check PostgreSQL
   docker-compose exec postgres pg_isready
   
   # Check Redis
   docker-compose exec redis redis-cli ping
   
   # Check LocalStack
   curl http://localhost:4566/_localstack/health
   ```

3. **Run database migrations:**
   ```bash
   make migrate
   ```

### Run All Tests

```bash
# Run all integration tests
python -m pytest tests/integration/ -v

# Or run individually
python tests/integration/test_payload_kind.py
python tests/integration/test_base_processor.py
python tests/integration/test_email_processor.py
python tests/integration/test_data_processor.py
python tests/integration/test_worker.py
python tests/integration/test_message_queue.py
python tests/integration/test_repository.py
python tests/integration/test_job_manager.py
```

## Test Coverage

The integration tests cover:

1. **Message Queue Layer:**
   - Payload serialization/deserialization
   - Producer sending messages
   - Consumer receiving messages
   - Message deletion

2. **Job Processor Layer:**
   - Base processor routing
   - Redis deduplication
   - Email processor logic
   - Data processor logic
   - Error handling

3. **Worker Layer:**
   - Queue polling
   - Message processing
   - Processor dispatch
   - Message deletion

4. **Repository Layer:**
   - CRUD operations
   - Query methods
   - Relationships

5. **Manager Layer:**
   - Job lifecycle
   - Status management
   - Hierarchical jobs

## Notes

- All tests use real database connections (PostgreSQL)
- All tests use real Redis connections
- Worker tests require LocalStack for SQS emulation
- Tests clean up after themselves (jobs are created but can be manually cleaned)
- Some tests use `asyncio` for async operations

## Troubleshooting

### Redis Connection Error
```bash
# Check Redis is running
docker-compose ps redis

# Check Redis connection
docker-compose exec redis redis-cli ping
```

### PostgreSQL Connection Error
```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Check connection
docker-compose exec postgres psql -U user -d jobs -c "SELECT 1"
```

### LocalStack Connection Error
```bash
# Check LocalStack is running
docker-compose ps localstack

# Check health
curl http://localhost:4566/_localstack/health
```

### Import Errors
Make sure you're running tests from the project root:
```bash
cd /path/to/job-processing
python tests/integration/test_*.py
```

