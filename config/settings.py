import os
from dataclasses import dataclass
from pydantic_settings import BaseSettings


@dataclass
class DatabaseConfig:
    """Database configuration"""
    url: str = os.getenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/jobs")
    pool_size: int = int(os.getenv("DB_POOL_SIZE", "20"))
    max_overflow: int = int(os.getenv("DB_MAX_OVERFLOW", "10"))


@dataclass
class RedisConfig:
    """Redis configuration"""
    host: str = os.getenv("REDIS_HOST", "localhost")
    port: int = int(os.getenv("REDIS_PORT", "6379"))
    password: str = os.getenv("REDIS_PASSWORD", "")
    db: int = int(os.getenv("REDIS_DB", "0"))


@dataclass
class QueueConfig:
    """Message queue configuration"""
    aws_region: str = os.getenv("AWS_REGION", "us-east-1")
    aws_endpoint_url: str = os.getenv("AWS_ENDPOINT_URL", "")
    aws_access_key_id: str = os.getenv("AWS_ACCESS_KEY_ID", "")
    aws_secret_access_key: str = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    default_queue_url: str = os.getenv("SQS_DEFAULT_QUEUE_URL", "")
    priority_queue_url: str = os.getenv("SQS_PRIORITY_QUEUE_URL", "")
    consumer_parallelism: int = int(os.getenv("CONSUMER_PARALLELISM", "10"))


@dataclass
class APIConfig:
    """API configuration"""
    host: str = os.getenv("API_HOST", "0.0.0.0")
    port: int = int(os.getenv("API_PORT", "8000"))


@dataclass
class WorkerConfig:
    """Worker configuration"""
    shutdown_timeout: int = int(os.getenv("WORKER_SHUTDOWN_TIMEOUT", "30"))
    health_check_interval: int = int(os.getenv("HEALTH_CHECK_INTERVAL", "60"))
    max_in_flight_jobs: int = int(os.getenv("MAX_IN_FLIGHT_JOBS", "100"))
    processor_namespace: str = os.getenv("PROCESSOR_NAMESPACE", "job")


class Settings:
    """Application settings"""
    database: DatabaseConfig = DatabaseConfig()
    redis: RedisConfig = RedisConfig()
    queue: QueueConfig = QueueConfig()
    api: APIConfig = APIConfig()
    worker: WorkerConfig = WorkerConfig()
    environment: str = os.getenv("ENVIRONMENT", "development")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")


settings = Settings()

