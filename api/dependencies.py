from fastapi import Depends
from sqlalchemy.orm import Session
import boto3

from repository.database import get_db_session
from repository.job_repository import JobRepository
from manager.job_manager import JobManager
from message_queue.producer import JobProducer
from utils.redis_client import get_redis_client_sync
from config.settings import settings


def get_repository(session: Session = Depends(get_db_session)) -> JobRepository:
    """Get job repository instance"""
    return JobRepository(session)


def get_redis_client():
    """Get Redis client instance"""
    return get_redis_client_sync()


def get_job_manager(
    repository: JobRepository = Depends(get_repository),
    redis_client = Depends(get_redis_client),
) -> JobManager:
    """Get job manager instance"""
    return JobManager(repository, redis_client)


def get_sqs_client():
    """Get SQS client instance"""
    client_kwargs = {
        'region_name': settings.queue.aws_region,
    }
    
    if settings.queue.aws_endpoint_url:
        client_kwargs['endpoint_url'] = settings.queue.aws_endpoint_url
    
    if settings.queue.aws_access_key_id:
        client_kwargs['aws_access_key_id'] = settings.queue.aws_access_key_id
    if settings.queue.aws_secret_access_key:
        client_kwargs['aws_secret_access_key'] = settings.queue.aws_secret_access_key
    
    return boto3.client('sqs', **client_kwargs)


def get_job_producer(sqs_client = Depends(get_sqs_client)) -> JobProducer:
    """Get job producer instance"""
    queue_urls = {}
    
    if settings.queue.default_queue_url:
        queue_urls["default"] = settings.queue.default_queue_url
    if settings.queue.priority_queue_url:
        queue_urls["priority"] = settings.queue.priority_queue_url
    
    return JobProducer(sqs_client=sqs_client, queue_urls=queue_urls)