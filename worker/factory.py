"""
Factory for creating worker dependencies
Centralizes dependency creation and configuration
"""
import logging
from typing import List

from repository.database import SessionLocal
from repository.job_repository import JobRepository
from manager.job_manager import JobManager
from utils.redis_client import get_redis_client_sync
from processor.base_processor import BaseJobProcessor
from processor.processors.email_processor import EmailProcessor
from processor.processors.data_processor import DataProcessor
from config.settings import settings

logger = logging.getLogger(__name__)


class WorkerFactory:
    """Factory for creating worker dependencies"""
    
    @staticmethod
    def create_repository():
        """Create job repository instance"""
        session = SessionLocal()
        return JobRepository(session), session
    
    @staticmethod
    def create_redis_client():
        """Create Redis client instance"""
        return get_redis_client_sync()
    
    @staticmethod
    def create_job_manager(repository, redis_client):
        """Create job manager instance"""
        return JobManager(repository, redis_client)
    
    @staticmethod
    def create_processors(
        redis_client,
        job_manager: JobManager
    ) -> List[BaseJobProcessor]:
        """
        Create all job processors
        
        Returns:
            List of processor instances
        """
        processors = []
        
        # Email processor
        processors.append(
            EmailProcessor(
                redis_client=redis_client,
                job_manager=job_manager,
                smtp_host=getattr(settings, 'smtp_host', 'localhost'),
                smtp_port=getattr(settings, 'smtp_port', 1025),
            )
        )
        
        # Data processor
        processors.append(
            DataProcessor(
                redis_client=redis_client,
                job_manager=job_manager,
            )
        )
        
        logger.info(f"Created {len(processors)} processors")
        return processors
    
    @staticmethod
    def create_all_dependencies():
        """
        Create all dependencies needed for worker
        
        Returns:
            Tuple of (repository, session, redis_client, job_manager, processors)
        """
        repository, session = WorkerFactory.create_repository()
        redis_client = WorkerFactory.create_redis_client()
        job_manager = WorkerFactory.create_job_manager(repository, redis_client)
        processors = WorkerFactory.create_processors(redis_client, job_manager)
        
        return repository, session, redis_client, job_manager, processors

