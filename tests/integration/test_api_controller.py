import sys
from pathlib import Path
import json
import os

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from uuid import uuid4
from fastapi.testclient import TestClient
import boto3
from models import JobType, JobStatus
from api.main import app
from api.dependencies import get_job_producer
from message_queue.producer import JobProducer
from config.settings import settings


def setup_test_producer():
    """Setup test producer with queue URL"""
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
    
    # Create producer with queue URL
    queue_urls = {"default": queue_url}
    return JobProducer(sqs_client=sqs_client, queue_urls=queue_urls)


def test_create_job():
    """Test creating a job via API"""
    print("Testing Create Job Endpoint...")
    print("=" * 50)
    
    # Override producer dependency with test producer
    test_producer = setup_test_producer()
    app.dependency_overrides[get_job_producer] = lambda: test_producer
    
    client = TestClient(app)
    
    # Test 1: Create email notification job
    print("\nTest 1: Create email notification job...")
    response = client.post(
        "/api/v1/jobs",
        json={
            "type": "email_notification",
            "input": json.dumps({
                "email": "test@example.com",
                "subject": "Test Subject",
                "body": "Test Body"
            })
        }
    )
    
    assert response.status_code == 201, f"Expected 201, got {response.status_code}: {response.text}"
    data = response.json()
    assert data["success"] == True, "Response should indicate success"
    assert data["job_id"] is not None, "Job ID should be returned"
    job_id = data["job_id"]
    print(f"✓ Created job: {job_id}")
    
    # Test 2: Create data processing job
    print("\nTest 2: Create data processing job...")
    response2 = client.post(
        "/api/v1/jobs",
        json={
            "type": "data_processing",
            "input": json.dumps({
                "source_url": "https://example.com/data.json",
                "format": "json"
            })
        }
    )
    
    assert response2.status_code == 201, f"Expected 201, got {response2.status_code}: {response2.text}"
    data2 = response2.json()
    assert data2["success"] == True, "Response should indicate success"
    assert data2["job_id"] is not None, "Job ID should be returned"
    print(f"✓ Created job: {data2['job_id']}")
    
    # Test 3: Create job with invalid type
    print("\nTest 3: Create job with invalid type...")
    response3 = client.post(
        "/api/v1/jobs",
        json={
            "type": "invalid_type"
        }
    )
    
    assert response3.status_code == 422, "Should return validation error"
    print(f"✓ Invalid type rejected correctly")
    
    print("\n" + "=" * 50)
    print("✅ All Create Job tests passed!")
    
    return job_id


def test_get_job_status(job_id: str):
    """Test getting job status via API"""
    print("\nTesting Get Job Status Endpoint...")
    print("=" * 50)
    
    # Ensure producer override is set
    if get_job_producer not in app.dependency_overrides:
        test_producer = setup_test_producer()
        app.dependency_overrides[get_job_producer] = lambda: test_producer
    
    client = TestClient(app)
    
    # Test 1: Get existing job
    print(f"\nTest 1: Get job {job_id}...")
    response = client.get(f"/api/v1/jobs/{job_id}")
    
    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
    data = response.json()
    assert data["id"] == job_id, "Job ID should match"
    assert data["status"] in ["pending", "running", "success", "failed", "cancelled"], "Status should be valid"
    assert data["type"] == "email_notification", "Type should match"
    print(f"✓ Retrieved job: status={data['status']}, type={data['type']}")
    
    # Test 2: Get non-existent job
    print("\nTest 2: Get non-existent job...")
    fake_id = str(uuid4())
    response2 = client.get(f"/api/v1/jobs/{fake_id}")
    
    assert response2.status_code == 404, "Should return 404 for non-existent job"
    print(f"✓ Non-existent job handled correctly")
    
    # Test 3: Get job with invalid UUID format
    print("\nTest 3: Get job with invalid UUID...")
    response3 = client.get("/api/v1/jobs/invalid-uuid")
    
    assert response3.status_code == 422, "Should return validation error for invalid UUID"
    print(f"✓ Invalid UUID format rejected correctly")
    
    print("\n" + "=" * 50)
    print("✅ All Get Job Status tests passed!")


def test_list_jobs():
    """Test listing jobs via API"""
    print("\nTesting List Jobs Endpoint...")
    print("=" * 50)
    
    # Ensure producer override is set
    if get_job_producer not in app.dependency_overrides:
        test_producer = setup_test_producer()
        app.dependency_overrides[get_job_producer] = lambda: test_producer
    
    client = TestClient(app)
    
    # Test 1: List all jobs
    print("\nTest 1: List all jobs...")
    response = client.get("/api/v1/jobs")
    
    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
    data = response.json()
    assert isinstance(data, list), "Response should be a list"
    print(f"✓ Retrieved {len(data)} jobs")
    
    # Test 2: Filter by status
    print("\nTest 2: Filter by status=pending...")
    response2 = client.get("/api/v1/jobs?status=pending")
    
    assert response2.status_code == 200, f"Expected 200, got {response2.status_code}: {response2.text}"
    data2 = response2.json()
    if len(data2) > 0:
        assert all(job["status"] == "pending" for job in data2), "All jobs should be pending"
    print(f"✓ Filtered {len(data2)} pending jobs")
    
    # Test 3: Filter by type
    print("\nTest 3: Filter by type=email_notification...")
    response3 = client.get("/api/v1/jobs?type=email_notification")
    
    assert response3.status_code == 200, f"Expected 200, got {response3.status_code}: {response3.text}"
    data3 = response3.json()
    if len(data3) > 0:
        assert all(job["type"] == "email_notification" for job in data3), "All jobs should be email_notification"
    print(f"✓ Filtered {len(data3)} email_notification jobs")
    
    # Test 4: Pagination
    print("\nTest 4: Test pagination...")
    response4 = client.get("/api/v1/jobs?limit=5&offset=0")
    
    assert response4.status_code == 200, f"Expected 200, got {response4.status_code}: {response4.text}"
    data4 = response4.json()
    assert len(data4) <= 5, "Should return at most 5 jobs"
    print(f"✓ Pagination working: {len(data4)} jobs returned")
    
    print("\n" + "=" * 50)
    print("✅ All List Jobs tests passed!")


def test_cancel_job():
    """Test cancelling a job via API"""
    print("\nTesting Cancel Job Endpoint...")
    print("=" * 50)
    
    # Ensure producer override is set
    if get_job_producer not in app.dependency_overrides:
        test_producer = setup_test_producer()
        app.dependency_overrides[get_job_producer] = lambda: test_producer
    
    client = TestClient(app)
    
    # Test 1: Create and cancel a job
    print("\nTest 1: Create and cancel job...")
    # Create job first
    create_response = client.post(
        "/api/v1/jobs",
        json={
            "type": "data_processing",
            "input": json.dumps({
                "source_url": "https://example.com/data.json"
            })
        }
    )
    
    assert create_response.status_code == 201, "Job creation should succeed"
    cancel_job_id = create_response.json()["job_id"]
    
    # Cancel the job
    cancel_response = client.post(f"/api/v1/jobs/{cancel_job_id}/cancel")
    
    assert cancel_response.status_code == 200, f"Expected 200, got {cancel_response.status_code}: {cancel_response.text}"
    cancel_data = cancel_response.json()
    assert cancel_data["success"] == True, "Cancellation should succeed"
    print(f"✓ Cancelled job: {cancel_job_id}")
    
    # Verify job is cancelled
    status_response = client.get(f"/api/v1/jobs/{cancel_job_id}")
    assert status_response.status_code == 200, "Should be able to get cancelled job"
    status_data = status_response.json()
    assert status_data["status"] == "cancelled", "Job should be cancelled"
    print(f"✓ Verified job is cancelled")
    
    # Test 2: Cancel non-existent job
    print("\nTest 2: Cancel non-existent job...")
    fake_id = str(uuid4())
    response2 = client.post(f"/api/v1/jobs/{fake_id}/cancel")
    
    assert response2.status_code == 404, "Should return 404 for non-existent job"
    print(f"✓ Non-existent job handled correctly")
    
    # Test 3: Cancel already cancelled job
    print("\nTest 3: Cancel already cancelled job...")
    response3 = client.post(f"/api/v1/jobs/{cancel_job_id}/cancel")
    
    # Should return 400 (cannot cancel again) or 200 (idempotent)
    assert response3.status_code in [200, 400], "Should handle already cancelled job"
    print(f"✓ Already cancelled job handled correctly")
    
    print("\n" + "=" * 50)
    print("✅ All Cancel Job tests passed!")


def test_job_progress_calculation():
    """Test job progress calculation for parent jobs"""
    print("\nTesting Job Progress Calculation...")
    print("=" * 50)
    
    client = TestClient(app)
    
    # Create parent job
    print("\nTest: Create parent job with children...")
    parent_response = client.post(
        "/api/v1/jobs",
        json={
            "type": "data_processing",
            "input": json.dumps({"sections": ["section1", "section2"]})
        }
    )
    
    assert parent_response.status_code == 201, "Parent job creation should succeed"
    parent_id = parent_response.json()["job_id"]
    
    # Create child jobs manually (simulating what a processor would do)
    from repository.database import SessionLocal
    from repository.job_repository import JobRepository
    from manager.job_manager import JobManager
    from utils.redis_client import get_redis_client_sync
    
    session = SessionLocal()
    repo = JobRepository(session)
    redis_client = get_redis_client_sync()
    manager = JobManager(repo, redis_client)
    
    try:
        # Create child jobs
        child1 = manager.create_new_job(
            job_type=JobType.EMAIL_NOTIFICATION,
            status=JobStatus.PENDING,
            parent_id=parent_id
        )
        child2 = manager.create_new_job(
            job_type=JobType.EMAIL_NOTIFICATION,
            status=JobStatus.PENDING,
            parent_id=parent_id
        )
        
        # Update child jobs to SUCCESS
        manager.update_job_status(child1.id, JobStatus.SUCCESS)
        manager.update_job_status(child2.id, JobStatus.SUCCESS)
        
        # Get parent job status via API
        response = client.get(f"/api/v1/jobs/{parent_id}")
        
        assert response.status_code == 200, "Should retrieve parent job"
        data = response.json()
        assert data["total_children"] == 2, "Should have 2 children"
        assert data["completed_children"] == 2, "Should have 2 completed children"
        assert data["progress"] == 100.0, "Progress should be 100%"
        print(f"✓ Progress calculated correctly: {data['progress']}%")
        
    finally:
        session.close()
    
    print("\n" + "=" * 50)
    print("✅ All Progress Calculation tests passed!")


def test_api_controller():
    """Run all API controller tests"""
    print("Testing API Controller...")
    print("=" * 50)
    
    try:
        # Run tests in order
        job_id = test_create_job()
        test_get_job_status(job_id)
        test_list_jobs()
        test_cancel_job()
        test_job_progress_calculation()
        
        print("\n" + "=" * 50)
        print("✅ All API Controller tests passed!")
    finally:
        # Clean up dependency overrides
        app.dependency_overrides.clear()


if __name__ == "__main__":
    test_api_controller()

