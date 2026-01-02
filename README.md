# Job Processing System

A distributed job processing system built with Python, FastAPI, PostgreSQL, Redis, and AWS SQS (or LocalStack for local development).

## Architecture

This project follows a layered architecture pattern:

- **API Layer**: FastAPI REST endpoints for job management
- **Manager Layer**: Business logic and job lifecycle management
- **Repository Layer**: Database access and persistence
- **Queue Layer**: Message queue producer/consumer for async job dispatch
- **Processor Layer**: Job execution workers
- **Utils Layer**: Redis locking and other utilities

### Architecture Overview

#### Layered Architecture

```mermaid
graph TB
    subgraph PresentationLayer["📱 Presentation Layer"]
        API[REST API<br/>FastAPI Endpoints<br/>Request/Response Handling]
        Health[Health Checks<br/>Monitoring Endpoints]
    end
    
    subgraph ApplicationLayer["🎯 Application Layer"]
        Manager[Job Manager<br/>Business Logic<br/>Lifecycle Management]
        Factory[Worker Factory<br/>Dependency Injection]
        Lifecycle[Lifecycle Manager<br/>Startup/Shutdown]
    end
    
    subgraph DomainLayer["💼 Domain Layer"]
        Models[Domain Models<br/>JobEntity, JobStatus, JobType]
        Payload[Message Payloads<br/>JobPayload]
        Rules[Business Rules<br/>Status Transitions<br/>Validation]
    end
    
    subgraph InfrastructureLayer["🔧 Infrastructure Layer"]
        direction TB
        subgraph DataAccess["Data Access"]
            Repo[Repository<br/>CRUD Operations<br/>Query Abstraction]
        end
        subgraph Messaging["Messaging"]
            Producer[Message Producer<br/>Queue Publishing]
            Consumer[Message Consumer<br/>Queue Polling]
        end
        subgraph Coordination["Coordination"]
            Locking[Distributed Locking<br/>Concurrency Control]
            Dedup[Deduplication<br/>Exactly-Once Processing]
        end
    end
    
    subgraph ProcessorLayer["⚙️ Processor Layer"]
        BaseProc[Base Processor<br/>Exactly-Once Logic<br/>Message Routing]
        EmailProc[Email Processor<br/>Email Notifications]
        DataProc[Data Processor<br/>Data Processing]
        Registry[Processor Registry<br/>Dynamic Registration]
    end
    
    subgraph ExternalServices["🌍 External Services"]
        DB[(PostgreSQL<br/>Persistent Storage)]
        Redis[(Redis<br/>Cache & Locks)]
        SQS[SQS Queue<br/>Message Broker]
    end
    
    API --> Manager
    Health --> Manager
    Manager --> Models
    Manager --> Repo
    Manager --> Locking
    API --> Producer
    
    Factory --> Manager
    Factory --> ProcessorLayer
    Lifecycle --> ProcessorLayer
    
    Producer --> SQS
    Consumer --> SQS
    Consumer --> BaseProc
    
    BaseProc --> Dedup
    Dedup --> Redis
    BaseProc --> Registry
    Registry --> EmailProc
    Registry --> DataProc
    
    EmailProc --> Manager
    DataProc --> Manager
    
    Repo --> DB
    Locking --> Redis
    Dedup --> Redis
    
    style PresentationLayer fill:#e1f5ff
    style ApplicationLayer fill:#fff4e1
    style DomainLayer fill:#ffe1f5
    style InfrastructureLayer fill:#f0f0f0
    style ProcessorLayer fill:#e1ffe1
    style ExternalServices fill:#ffe1e1
```

#### Simplified Layer View

```mermaid
graph LR
    subgraph Layer1["Layer 1: Presentation"]
        API[API Controller<br/>HTTP Interface]
    end
    
    subgraph Layer2["Layer 2: Application"]
        Manager[Job Manager<br/>Business Logic]
    end
    
    subgraph Layer3["Layer 3: Domain"]
        Models[Domain Models<br/>Business Entities]
    end
    
    subgraph Layer4["Layer 4: Infrastructure"]
        Repo[Repository<br/>Data Access]
        Queue[Message Queue<br/>Async Communication]
        Cache[Redis<br/>Coordination]
    end
    
    subgraph Layer5["Layer 5: Processing"]
        Worker[Worker<br/>Job Execution]
        Processor[Processors<br/>Business Logic]
    end
    
    API -->|Uses| Manager
    Manager -->|Uses| Models
    Manager -->|Uses| Repo
    Manager -->|Uses| Cache
    API -->|Publishes| Queue
    Queue -->|Consumes| Worker
    Worker -->|Routes| Processor
    Processor -->|Updates| Manager
    
    style Layer1 fill:#e1f5ff
    style Layer2 fill:#fff4e1
    style Layer3 fill:#ffe1f5
    style Layer4 fill:#f0f0f0
    style Layer5 fill:#e1ffe1
```

#### Request vs Processing Flow

```mermaid
graph TD
    subgraph RequestFlow["Request Flow (Synchronous)"]
        Client[Client] -->|1. Create Job| API[API Layer]
        API -->|2. Business Logic| Manager[Manager Layer]
        Manager -->|3. Persist| Repo[Repository Layer]
        Repo -->|4. Store| DB[(Database)]
        API -->|5. Queue| Producer[Producer]
        Producer -->|6. Publish| SQS[(Message Queue)]
    end
    
    subgraph ProcessingFlow["Processing Flow (Asynchronous)"]
        SQS -->|7. Poll| Consumer[Consumer]
        Consumer -->|8. Route| Processor[Processor Layer]
        Processor -->|9. Execute| BusinessLogic[Business Logic]
        Processor -->|10. Update| Manager
        Manager -->|11. Persist| Repo
    end
    
    subgraph CrossCutting["Cross-Cutting Concerns"]
        Manager -.->|Locking| Redis[(Redis)]
        Processor -.->|Deduplication| Redis
    end
    
    style RequestFlow fill:#e1f5ff
    style ProcessingFlow fill:#e1ffe1
    style CrossCutting fill:#fff4e1
```

## Project Structure

```
job-processing/
├── api/                    # API Layer (FastAPI)
│   ├── main.py            # FastAPI app entry point
│   └── routes/            # API routes
├── models/                # Data models
│   ├── job_entity.py     # Job entity model
│   ├── job_status.py     # Job status enum
│   └── job_type.py       # Job type enum
├── repository/            # Repository Layer (Data Access)
│   ├── database.py       # Database connection
│   └── job_repository.py # Job CRUD operations
├── manager/               # Job Manager (Business Logic)
│   └── job_manager.py    # Job lifecycle management
├── queue/                 # Message Queue Layer
│   ├── producer.py       # Job producer
│   ├── consumer.py       # Job consumer
│   └── payload.py        # Queue message payloads
├── processor/            # Job Processor Layer
│   ├── base_processor.py # Base processor class
│   └── processors/       # Specific job processors
├── utils/                # Utilities
│   ├── redis_client.py   # Redis connection
│   └── locking.py        # Distributed locking
├── config/               # Configuration
│   └── settings.py       # Environment-based settings
├── worker/               # Worker Process
│   └── worker.py         # Main worker entry point
├── docker/               # Docker files
│   ├── Dockerfile.api
│   └── Dockerfile.worker
├── docker-compose.yml    # Docker Compose configuration
└── requirements.txt      # Python dependencies
```

## Prerequisites

- Docker and Docker Compose (for containerized setup)
- Python 3.13+ (for local development with venv)

## Quick Start

### Option 1: Docker Compose (Recommended for Full Stack)

This runs everything in containers - perfect for testing the complete system.

#### 1. Build and Start All Services

```bash
# Build images and start all services
docker-compose up -d

# Or use Makefile
make build
make up
```

This will start:
- PostgreSQL (port 5432)
- Redis (port 6379)
- LocalStack (port 4566) - AWS services emulation
- API service (port 8000)
- Worker service

#### 2. Check Service Status

```bash
# View logs
docker-compose logs -f

# Or use Makefile
make logs

# Check specific service
make logs-api
make logs-worker
```

#### 3. Initialize Database

```bash
# Run migrations with Flyway
make migrate

# Or using Docker Compose
docker-compose up flyway

# Or using script directly
./scripts/migrate.sh migrate

# Check migration status
make migrate-info
```

#### 4. Access Services

- **API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

#### 5. Useful Docker Compose Commands

```bash
# Stop all services
docker-compose down
# Or: make down

# Restart services
docker-compose restart
# Or: make restart

# Rebuild images
docker-compose build --no-cache
# Or: make build

# Access container shell
docker-compose exec api /bin/bash
# Or: make shell-api

# Clean everything (containers, volumes, images)
docker-compose down -v --rmi all
# Or: make clean
```

### Option 2: Local Development with venv

For development, you can run the API/Worker locally while using Docker for infrastructure.

#### 1. Start Infrastructure Services Only

```bash
# Start only PostgreSQL, Redis, and LocalStack
docker-compose up -d postgres redis localstack
```

#### 2. Setup Python Environment

```bash
# Create virtual environment
python3.13 -m venv venv

# Activate virtual environment
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

#### 3. Run Services Locally

```bash
# Run API locally (in one terminal)
source venv/bin/activate
uvicorn api.main:app --reload --port 8000

# Run worker locally (in another terminal)
source venv/bin/activate
python -m worker.worker
```

#### 4. Environment Variables

Create a `.env` file (or use `env.example`):

```bash
cp env.example .env
```

Update `.env` for local development:
```bash
DATABASE_URL=postgresql://user:pass@localhost:5432/jobs
REDIS_HOST=localhost
REDIS_PORT=6379
AWS_ENDPOINT_URL=http://localhost:4566
```

## Development Workflow

### Hybrid Approach (Recommended)

Best of both worlds: Run infrastructure in Docker, code locally with venv.

1. **Start infrastructure**: `docker-compose up -d postgres redis localstack`
2. **Develop locally**: Use venv for API and Worker
3. **Test in containers**: Use `docker-compose up` for full integration testing

### Full Docker Approach

Everything runs in containers - good for:
- Testing complete system
- CI/CD pipelines
- Production-like environment

### Full Local Approach

Run everything locally (requires local PostgreSQL, Redis, etc.) - good for:
- Quick iteration
- Debugging
- Development without Docker

## Environment Variables

See `.env.example` for all available environment variables. Key variables:

- `DATABASE_URL`: PostgreSQL connection string
- `REDIS_HOST`, `REDIS_PORT`: Redis connection
- `AWS_ENDPOINT_URL`: LocalStack endpoint (for local dev)
- `SQS_DEFAULT_QUEUE_URL`: SQS queue URL
- `CONSUMER_PARALLELISM`: Number of parallel workers

## Development Workflow

1. **Read Architecture Rules**: Check `.cursor/rules/` for detailed implementation guides
2. **Implement Layer by Layer**: Start with Repository → Manager → Queue → Processor → API
3. **Follow Patterns**: Each layer has specific patterns documented in the rules
4. **Test**: Write tests as you implement each component

## Architecture Documentation

Detailed architecture documentation is available in `.cursor/rules/`:

- `01-architecture-overview.mdc`: System design and flow
- `02-repository-layer.mdc`: Database schema and ORM patterns
- `03-job-manager.mdc`: Business logic and job lifecycle
- `04-message-queue.mdc`: Producer/Consumer patterns
- `05-job-processor.mdc`: Worker execution patterns
- `06-api-controller.mdc`: REST API endpoints
- `07-redis-locking.mdc`: Distributed locking strategies
- `08-testing.mdc`: Testing patterns
- `09-config-deployment.mdc`: Deployment configuration

## Job Status Flow

```
PENDING → RUNNING → SUCCESS
              ↓
           FAILED
              ↓
         CANCELLED (can happen from PENDING or RUNNING)
```

## Next Steps

1. Implement database schema (Repository Layer)
2. Implement job manager (Manager Layer)
3. Set up message queue integration (Queue Layer)
4. Create job processors (Processor Layer)
5. Build API endpoints (API Layer)
6. Add tests (Testing)

## License

MIT

