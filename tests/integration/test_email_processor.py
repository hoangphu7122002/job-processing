import sys
from pathlib import Path
import json

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from uuid import uuid4
from processor.processors.email_processor import EmailProcessor
from message_queue.payload import JobPayload
from models import JobType, JobStatus
from repository.database import SessionLocal
from repository.job_repository import JobRepository
from manager.job_manager import JobManager
from utils.redis_client import get_redis_client_sync


async def test_email_processor():
    """Test email processor integration"""
    print("Testing Email Processor...")
    print("=" * 50)
    
    # Setup
    session = SessionLocal()
    repo = JobRepository(session)
    redis_client = get_redis_client_sync()
    manager = JobManager(repo, redis_client)
    processor = EmailProcessor(redis_client, manager)
    
    try:
        # Test 1: Process email job successfully
        print("\nTest 1: Process email job successfully...")
        job = manager.create_new_job(
            job_type=JobType.EMAIL_NOTIFICATION,
            status=JobStatus.PENDING,
            input_data=json.dumps({
                "email": "test@example.com",
                "subject": "Test Subject",
                "body": "Test Body"
            })
        )
        
        message = {
            "MessageId": f"msg-{uuid4()}",
            "Body": json.dumps({
                "job_id": str(job.id),
                "job_type": "email_notification",
                "kind": "email_notification",
                "input_data": {
                    "email": "test@example.com",
                    "subject": "Test Subject",
                    "body": "Test Body"
                }
            })
        }
        
        result = await processor.process_message(message)
        assert result == True, "Email processing should succeed"
        
        # Verify job status updated
        updated_job = manager.by_id(job.id)
        assert updated_job.status == JobStatus.SUCCESS, f"Job should be SUCCESS, got {updated_job.status}"
        print(f"✓ Email job processed successfully, status: {updated_job.status}")
        
        # Test 2: Handle cancelled job
        print("\nTest 2: Handle cancelled job...")
        job2 = manager.create_new_job(
            job_type=JobType.EMAIL_NOTIFICATION,
            status=JobStatus.PENDING
        )
        manager.cancel_job(job2.id)
        
        message2 = {
            "MessageId": f"msg-{uuid4()}",
            "Body": json.dumps({
                "job_id": str(job2.id),
                "job_type": "email_notification",
                "kind": "email_notification",
                "input_data": {"email": "test@example.com"}
            })
        }
        
        result2 = await processor.process_message(message2)
        assert result2 == True, "Should handle cancelled job gracefully"
        
        cancelled_job = manager.by_id(job2.id)
        assert cancelled_job.status == JobStatus.CANCELLED, "Job should remain CANCELLED"
        print(f"✓ Cancelled job handled gracefully")
        
        # Test 3: Handle missing email address
        print("\nTest 3: Handle missing email address...")
        job3 = manager.create_new_job(
            job_type=JobType.EMAIL_NOTIFICATION,
            status=JobStatus.PENDING
        )
        
        message3 = {
            "MessageId": f"msg-{uuid4()}",
            "Body": json.dumps({
                "job_id": str(job3.id),
                "job_type": "email_notification",
                "kind": "email_notification",
                "input_data": {}  # Missing email
            })
        }
        
        result3 = await processor.process_message(message3)
        assert result3 == False, "Should fail when email is missing"
        
        failed_job = manager.by_id(job3.id)
        assert failed_job.status == JobStatus.FAILED, "Job should be FAILED"
        assert failed_job.error is not None, "Error message should be set"
        print(f"✓ Missing email handled correctly, error: {failed_job.error}")
        
        print("\n" + "=" * 50)
        print("✅ All Email Processor tests passed!")
        
    finally:
        session.close()


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_email_processor())

