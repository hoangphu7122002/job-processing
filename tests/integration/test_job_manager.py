import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from uuid import uuid4
from repository.database import SessionLocal
from repository.job_repository import JobRepository
from manager.job_manager import JobManager
from utils.redis_client import get_redis_client_sync
from models import JobEntity, JobStatus, JobType

def test_job_manager():
    # Setup
    session = SessionLocal()
    repo = JobRepository(session)
    redis_client = get_redis_client_sync()
    manager = JobManager(repo, redis_client)
    
    try:
        # Test 1: Create job
        print("Test 1: Creating job...")
        job = manager.create_new_job(
            job_type=JobType.EMAIL_NOTIFICATION,
            status=JobStatus.PENDING,
            input_data='{"email": "test@example.com"}'
        )
        assert job is not None, "Job should be created"
        assert job.status == JobStatus.PENDING, "Status should be PENDING"
        print(f"✓ Created job: {job.id}")
        
        # Test 2: Check can_run
        print("\nTest 2: Checking can_run...")
        can_run = manager.can_run(job.id)
        assert can_run == True, "Job should be able to run"
        print(f"✓ Job can run: {can_run}")
        
        # Test 3: Update status
        print("\nTest 3: Updating job status...")
        manager.update_job_status(job.id, JobStatus.RUNNING)
        updated = manager.by_id(job.id)
        assert updated.status == JobStatus.RUNNING, "Status should be RUNNING"
        print(f"✓ Updated status: {updated.status}")
        
        # Test 4: Test hierarchical jobs
        print("\nTest 4: Testing hierarchical jobs...")
        parent = manager.create_new_job(
            job_type=JobType.DATA_PROCESSING,
            status=JobStatus.PENDING
        )
        child1 = manager.create_new_job(
            job_type=JobType.EMAIL_NOTIFICATION,
            status=JobStatus.PENDING,
            parent_id=parent.id
        )
        child2 = manager.create_new_job(
            job_type=JobType.EMAIL_NOTIFICATION,
            status=JobStatus.PENDING,
            parent_id=parent.id
        )
        
        # Update children status
        manager.update_job_status(child1.id, JobStatus.SUCCESS)
        manager.update_job_status(child2.id, JobStatus.SUCCESS)
        
        # Check parent status
        parent_updated = manager.by_id(parent.id)
        assert parent_updated.status == JobStatus.SUCCESS, "Parent should be SUCCESS"
        print(f"✓ Parent status aggregated: {parent_updated.status}")
        
        # Test 5: Cancel job
        print("\nTest 5: Testing cancellation...")
        job_to_cancel = manager.create_new_job(
            job_type=JobType.DATA_PROCESSING,
            status=JobStatus.PENDING
        )
        cancelled = manager.cancel_job(job_to_cancel.id)
        assert cancelled == True, "Cancellation should succeed"
        cancelled_job = manager.by_id(job_to_cancel.id)
        assert cancelled_job.status == JobStatus.CANCELLED, "Job should be CANCELLED"
        print(f"✓ Job cancelled: {cancelled_job.status}")
        
        print("\n✅ All Job Manager tests passed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        raise
    finally:
        session.close()

if __name__ == "__main__":
    test_job_manager()
