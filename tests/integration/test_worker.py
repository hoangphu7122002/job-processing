import sys
from pathlib import Path
import json
import asyncio
import time

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from uuid import uuid4
from worker.worker import Worker
from processor.processors.email_processor import EmailProcessor
from processor.processors.data_processor import DataProcessor
from models import JobType, JobStatus
from repository.database import SessionLocal
from repository.job_repository import JobRepository
from manager.job_manager import JobManager
from utils.redis_client import get_redis_client_sync
from message_queue.producer import JobProducer
from message_queue.payload import JobPayload
import boto3
from config.settings import settings


async def test_worker_message_processing():
    """Test worker processes messages from queue"""
    print("Testing Worker Message Processing...")
    print("=" * 50)
    
    # Setup
    session = SessionLocal()
    repo = JobRepository(session)
    redis_client = get_redis_client_sync()
    manager = JobManager(repo, redis_client)
    
    # Setup SQS client
    client_kwargs = {
        'region_name': settings.queue.aws_region,
    }
    if settings.queue.aws_endpoint_url:
        client_kwargs['endpoint_url'] = settings.queue.aws_endpoint_url
    if settings.queue.aws_access_key_id:
        client_kwargs['aws_access_key_id'] = settings.queue.aws_access_key_id
    if settings.queue.aws_secret_access_key:
        client_kwargs['aws_secret_access_key'] = settings.queue.aws_secret_access_key
    
    sqs_client = boto3.client('sqs', **client_kwargs)
    
    # Get or create queue
    try:
        queue_response = sqs_client.get_queue_url(QueueName='default-queue')
        queue_url = queue_response['QueueUrl']
    except:
        queue_response = sqs_client.create_queue(QueueName='default-queue')
        queue_url = queue_response['QueueUrl']
    
    queue_urls = {"default": queue_url}
    
    # Create producer
    producer = JobProducer(sqs_client=sqs_client, queue_urls=queue_urls)
    
    # Create processors
    processors = [
        EmailProcessor(redis_client=redis_client, job_manager=manager),
        DataProcessor(redis_client=redis_client, job_manager=manager),
    ]
    
    # Create worker with low parallelism for testing
    worker = Worker(processors=processors, queue_urls=queue_urls, parallelism=1)
    
    try:
        # Test 1: Create and queue email job
        print("\nTest 1: Create and queue email job...")
        email_job = manager.create_new_job(
            job_type=JobType.EMAIL_NOTIFICATION,
            status=JobStatus.PENDING,
            input_data=json.dumps({
                "email": "test@example.com",
                "subject": "Test Email",
                "body": "Test Body"
            })
        )
        
        email_payload = JobPayload(
            job_id=email_job.id,
            job_type=JobType.EMAIL_NOTIFICATION,
            input_data={
                "email": "test@example.com",
                "subject": "Test Email",
                "body": "Test Body"
            }
        )
        
        message_id = producer.send_sync(email_payload)
        assert message_id is not None, "Message should be sent"
        print(f"✓ Email job queued, message_id: {message_id}")
        
        # Test 2: Process message with worker
        print("\nTest 2: Process message with worker...")
        # Process message directly (simulating worker behavior)
        from message_queue.consumer import JobConsumer
        consumer = JobConsumer(sqs_client=sqs_client, queue_urls=queue_urls)
        
        # Wait a moment for message to be available
        await asyncio.sleep(2)
        
        # Receive and process message
        messages = consumer.receive_messages_sync(
            queue_tag="default",
            max_messages=1,
            wait_time_seconds=5  # Shorter wait for test
        )
        
        if messages:
            message = messages[0]
            success = await worker._process_message(message)
            if success:
                consumer.delete_message_sync("default", message['ReceiptHandle'])
        
        # Wait a moment for status update
        await asyncio.sleep(1)
        
        # Verify job was processed
        updated_email_job = manager.by_id(email_job.id)
        assert updated_email_job.status == JobStatus.SUCCESS, f"Email job should be SUCCESS, got {updated_email_job.status}"
        print(f"✓ Email job processed, status: {updated_email_job.status}")
        
        # Test 3: Create and queue data job
        print("\nTest 3: Create and queue data job...")
        data_job = manager.create_new_job(
            job_type=JobType.DATA_PROCESSING,
            status=JobStatus.PENDING,
            input_data=json.dumps({
                "source_url": "https://example.com/data.json",
                "format": "json"
            })
        )
        
        data_payload = JobPayload(
            job_id=data_job.id,
            job_type=JobType.DATA_PROCESSING,
            input_data={
                "source_url": "https://example.com/data.json",
                "format": "json"
            }
        )
        
        message_id2 = producer.send_sync(data_payload)
        assert message_id2 is not None, "Message should be sent"
        print(f"✓ Data job queued, message_id: {message_id2}")
        
        # Process with worker
        # Wait a moment for message to be available
        await asyncio.sleep(2)
        
        # Receive and process message
        messages2 = consumer.receive_messages_sync(
            queue_tag="default",
            max_messages=1,
            wait_time_seconds=5  # Shorter wait for test
        )
        
        if messages2:
            message2 = messages2[0]
            success2 = await worker._process_message(message2)
            if success2:
                consumer.delete_message_sync("default", message2['ReceiptHandle'])
        
        # Wait a moment for status update
        await asyncio.sleep(1)
        
        # Verify job was processed
        updated_data_job = manager.by_id(data_job.id)
        assert updated_data_job.status == JobStatus.SUCCESS, f"Data job should be SUCCESS, got {updated_data_job.status}"
        assert updated_data_job.output is not None, "Output should be stored"
        print(f"✓ Data job processed, status: {updated_data_job.status}")
        
        print("\n" + "=" * 50)
        print("✅ All Worker tests passed!")
        
    finally:
        session.close()


if __name__ == "__main__":
    asyncio.run(test_worker_message_processing())

