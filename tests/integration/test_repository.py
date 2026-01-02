import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from uuid import uuid4
from repository.database import SessionLocal
from repository.job_repository import JobRepository
from models import JobEntity, JobStatus, JobType

def test_repository():
    session = SessionLocal()
    repo = JobRepository(session)
    
    try:
        # Test 1: Create a job
        print("Test 1: Creating job...")
        entity = JobEntity(
            id=uuid4(),
            type=JobType.EMAIL_NOTIFICATION,
            status=JobStatus.PENDING,
            input='{"email": "test@example.com"}'
        )
        saved = repo.insert(entity)
        print(f"✓ Created job: {saved.id}")
        
        # Test 2: Find by ID
        print("\nTest 2: Finding job by ID...")
        found = repo.find_by_id(saved.id)
        assert found is not None, "Job should be found"
        assert found.id == saved.id, "IDs should match"
        assert found.status == JobStatus.PENDING, "Status should be PENDING"
        print(f"✓ Found job: {found.id}, status: {found.status}")
        
        # Test 3: Update job
        print("\nTest 3: Updating job status...")
        updated = repo.update(saved.id, status=JobStatus.RUNNING)
        assert updated is not None, "Update should succeed"
        assert updated.status == JobStatus.RUNNING, "Status should be RUNNING"
        print(f"✓ Updated status: {updated.status}")
        
        # Verify update persisted
        found_again = repo.find_by_id(saved.id)
        assert found_again.status == JobStatus.RUNNING, "Status should persist"
        
        # Test 4: Query by type
        print("\nTest 4: Finding last job by type...")
        last_job = repo.last_by_type(JobType.EMAIL_NOTIFICATION)
        assert last_job is not None, "Should find job"
        assert last_job.type == JobType.EMAIL_NOTIFICATION, "Type should match"
        print(f"✓ Last job: {last_job.id}")
        
        # Test 5: Test parent-child relationship
        print("\nTest 5: Testing parent-child relationship...")
        parent = repo.insert(JobEntity(
            id=uuid4(),
            type=JobType.DATA_PROCESSING,
            status=JobStatus.PENDING
        ))
        child = repo.insert(JobEntity(
            id=uuid4(),
            type=JobType.EMAIL_NOTIFICATION,
            status=JobStatus.PENDING,
            parent_id=parent.id
        ))
        count = repo.count_by_parent_id(parent.id)
        assert count == 1, f"Should have 1 child, got {count}"
        print(f"✓ Parent has {count} child job(s)")
        
        # Test 6: Test find_by_ids
        print("\nTest 6: Testing find_by_ids...")
        job_ids = [parent.id, child.id]
        jobs = repo.find_by_ids(job_ids)
        assert len(jobs) == 2, f"Should find 2 jobs, got {len(jobs)}"
        print(f"✓ Found {len(jobs)} jobs by IDs")
        
        # Test 7: Test count_by_parent_and_status
        print("\nTest 7: Testing count_by_parent_and_status...")
        pending_count = repo.count_by_parent_and_status(parent.id, JobStatus.PENDING)
        assert pending_count == 1, f"Should have 1 pending child, got {pending_count}"
        print(f"✓ Parent has {pending_count} pending child job(s)")
        
        # Test 8: Test find_by_parent_id (pagination)
        print("\nTest 8: Testing find_by_parent_id pagination...")
        children = repo.find_by_parent_id(parent.id, limit=10, offset=0)
        assert len(children) == 1, f"Should find 1 child, got {len(children)}"
        assert children[0].id == child.id, "Should find the correct child"
        print(f"✓ Found {len(children)} child job(s)")
        
        # Test 9: Test last_by_type_and_status
        print("\nTest 9: Testing last_by_type_and_status...")
        last_pending = repo.last_by_type_and_status(JobType.EMAIL_NOTIFICATION, JobStatus.PENDING)
        assert last_pending is not None, "Should find pending email job"
        print(f"✓ Found last pending email job: {last_pending.id}")
        
        print("\n✅ All repository tests passed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        raise
    finally:
        session.close()

if __name__ == "__main__":
    test_repository()