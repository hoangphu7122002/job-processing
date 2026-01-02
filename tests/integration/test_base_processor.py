import sys
from pathlib import Path
import json

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from uuid import uuid4
from processor.base_processor import BaseJobProcessor
from message_queue.payload import JobPayload
from models import JobType, JobStatus
from repository.database import SessionLocal
from repository.job_repository import JobRepository
from manager.job_manager import JobManager
from utils.redis_client import get_redis_client_sync


class TestProcessor(BaseJobProcessor):
    """Test processor for base processor tests"""
    
    def __init__(self, redis_client, job_manager):
        super().__init__(
            kind="test_job",
            redis_client=redis_client,
            max_job_duration=60,
        )
        self.job_manager = job_manager
        self.processed_jobs = []
    
    async def process_payload(self, payload: JobPayload) -> bool:
        """Test implementation"""
        self.processed_jobs.append(payload.job_id)
        return True


async def test_base_processor_routing():
    """Test that base processor routes messages by kind"""
    print("Testing Base Processor Routing...")
    print("=" * 50)
    
    # Setup
    session = SessionLocal()
    repo = JobRepository(session)
    redis_client = get_redis_client_sync()
    manager = JobManager(repo, redis_client)
    
    try:
        # Create test processor
        processor = TestProcessor(redis_client, manager)
        
        # Test 1: Process message with matching kind
        print("\nTest 1: Process message with matching kind...")
        job_id = uuid4()
        message = {
            "MessageId": f"msg-{uuid4()}",
            "Body": json.dumps({
                "job_id": str(job_id),
                "job_type": "email_notification",  # Use valid JobType enum value
                "kind": "test_job",  # But use test_job for routing
                "input_data": {}
            })
        }
        
        result = await processor.process_message(message)
        assert result == True, "Should process message with matching kind"
        assert job_id in processor.processed_jobs, "Job should be processed"
        print(f"✓ Message processed successfully")
        
        # Test 2: Ignore message with different kind
        print("\nTest 2: Ignore message with different kind...")
        processor.processed_jobs.clear()
        message2 = {
            "MessageId": f"msg-{uuid4()}",
            "Body": json.dumps({
                "job_id": str(uuid4()),
                "job_type": "email_notification",
                "kind": "email_notification",
                "input_data": {}
            })
        }
        
        result2 = await processor.process_message(message2)
        assert result2 == False, "Should not process message with different kind"
        assert len(processor.processed_jobs) == 0, "No jobs should be processed"
        print(f"✓ Message with different kind ignored")
        
        # Test 3: Deduplication - same message twice
        print("\nTest 3: Test Redis deduplication...")
        processor.processed_jobs.clear()
        message_id = f"msg-{uuid4()}"
        message3 = {
            "MessageId": message_id,
            "Body": json.dumps({
                "job_id": str(uuid4()),
                "job_type": "email_notification",  # Use valid JobType enum value
                "kind": "test_job",  # But use test_job for routing
                "input_data": {}
            })
        }
        
        # Process first time
        result3a = await processor.process_message(message3)
        assert result3a == True, "First processing should succeed"
        assert len(processor.processed_jobs) == 1, "One job should be processed"
        
        # Process second time (should be deduplicated)
        processor.processed_jobs.clear()
        result3b = await processor.process_message(message3)
        assert result3b == True, "Second processing should return True (already processed)"
        assert len(processor.processed_jobs) == 0, "No new jobs should be processed (deduplicated)"
        print(f"✓ Deduplication working - message processed only once")
        
        print("\n" + "=" * 50)
        print("✅ All Base Processor tests passed!")
        
    finally:
        session.close()


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_base_processor_routing())

