"""
Health check endpoints for monitoring
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from repository.database import get_db_session
from utils.redis_client import get_redis_client_sync
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health")
async def health_check():
    """Basic health check"""
    return {
        "status": "healthy",
        "service": "job-processing-api"
    }


@router.get("/health/ready")
async def readiness_check(
    session: Session = Depends(get_db_session)
):
    """
    Readiness check - verifies dependencies are available
    
    Checks:
    - Database connectivity
    - Redis connectivity
    """
    checks = {
        "database": False,
        "redis": False,
    }
    
    # Check database
    try:
        session.execute(text("SELECT 1"))
        checks["database"] = True
    except Exception as e:
        logger.error(f"Database check failed: {e}")
    
    # Check Redis
    try:
        redis_client = get_redis_client_sync()
        redis_client.ping()
        checks["redis"] = True
    except Exception as e:
        logger.error(f"Redis check failed: {e}")
    
    all_healthy = all(checks.values())
    
    return {
        "status": "ready" if all_healthy else "not_ready",
        "checks": checks
    }


@router.get("/health/live")
async def liveness_check():
    """
    Liveness check - indicates service is running
    
    Always returns healthy if service is running
    """
    return {
        "status": "alive",
        "service": "job-processing-api"
    }

