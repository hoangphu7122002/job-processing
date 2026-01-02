import sys
from pathlib import Path
import json

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from uuid import uuid4
from processor.processors.data_processor import DataProcessor
from message_queue.payload import JobPayload
from models import JobType, JobStatus
from repository.database import SessionLocal
from repository.job_repository import JobRepository
from manager.job_manager import JobManager
from utils.redis_client import get_redis_client_sync


async def test_data_processor():
    """Test data processor integration"""
    print("Testing Data Processor...")
    print("=" * 50)
    
    # Setup
    session = SessionLocal()
    repo = JobRepository(session)
    redis_client = get_redis_client_sync()
    manager = JobManager(repo, redis_client)
    processor = DataProcessor(redis_client, manager)
    
    try:
        # Test 1: Process data job successfully
        print("\nTest 1: Process data job successfully...")
        job = manager.create_new_job(
            job_type=JobType.DATA_PROCESSING,
            status=JobStatus.PENDING,
            input_data=json.dumps({
                "source_url": "https://example.com/data.json",
                "format": "json"
            })
        )
        
        message = {
            "MessageId": f"msg-{uuid4()}",
            "Body": json.dumps({
                "job_id": str(job.id),
                "job_type": "data_processing",
                "kind": "data_processing",
                "input_data": {
                    "source_url": "https://example.com/data.json",
                    "format": "json"
                }
            })
        }
        
        result = await processor.process_message(message)
        assert result == True, "Data processing should succeed"
        
        # Verify job status updated
        updated_job = manager.by_id(job.id)
        assert updated_job.status == JobStatus.SUCCESS, f"Job should be SUCCESS, got {updated_job.status}"
        
        # Verify output stored
        assert updated_job.output is not None, "Output should be stored"
        output_data = json.loads(updated_job.output)
        assert output_data["processed"] == True, "Output should indicate processing success"
        assert output_data["source_url"] == "https://example.com/data.json", "Output should contain source URL"
        print(f"✓ Data job processed successfully, status: {updated_job.status}")
        print(f"✓ Output stored: {output_data['records']} records processed")
        
        # Test 2: Handle missing source_url
        print("\nTest 2: Handle missing source_url...")
        job2 = manager.create_new_job(
            job_type=JobType.DATA_PROCESSING,
            status=JobStatus.PENDING
        )
        
        message2 = {
            "MessageId": f"msg-{uuid4()}",
            "Body": json.dumps({
                "job_id": str(job2.id),
                "job_type": "data_processing",
                "kind": "data_processing",
                "input_data": {}  # Missing source_url
            })
        }
        
        result2 = await processor.process_message(message2)
        assert result2 == False, "Should fail when source_url is missing"
        
        failed_job = manager.by_id(job2.id)
        assert failed_job.status == JobStatus.FAILED, "Job should be FAILED"
        assert failed_job.error is not None, "Error message should be set"
        print(f"✓ Missing source_url handled correctly, error: {failed_job.error}")
        
        # Test 3: Handle cancelled job
        print("\nTest 3: Handle cancelled job...")
        job3 = manager.create_new_job(
            job_type=JobType.DATA_PROCESSING,
            status=JobStatus.PENDING
        )
        manager.cancel_job(job3.id)
        
        message3 = {
            "MessageId": f"msg-{uuid4()}",
            "Body": json.dumps({
                "job_id": str(job3.id),
                "job_type": "data_processing",
                "kind": "data_processing",
                "input_data": {"source_url": "https://example.com/data.json"}
            })
        }
        
        result3 = await processor.process_message(message3)
        assert result3 == True, "Should handle cancelled job gracefully"
        
        cancelled_job = manager.by_id(job3.id)
        assert cancelled_job.status == JobStatus.CANCELLED, "Job should remain CANCELLED"
        print(f"✓ Cancelled job handled gracefully")
        
        print("\n" + "=" * 50)
        print("✅ All Data Processor tests passed!")
        
    finally:
        session.close()


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_data_processor())

