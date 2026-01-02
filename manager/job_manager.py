from typing import Optional, List
from uuid import UUID
from redis import Redis
from redis.lock import Lock

from models import JobEntity, JobStatus, JobType
from repository.job_repository import JobRepository
from uuid import uuid4
from datetime import datetime
from utils.locking import acquire_lock

class JobManager:
    """Orchestrates job lifecycle with distributed locking"""
    
    LOCK_TTL = 3600  # 1 hour in seconds
    PAGINATION_LIMIT = 100
    
    def __init__(self, repository: JobRepository, redis_client: Redis):
        self.repo = repository
        self.redis = redis_client
    
    # Helper methods for Redis keys
    def _job_status_update_lock_key(self, job_id: UUID) -> str:
        """Lock key for status updates"""
        return f"job-update-status-lock-{job_id}"
    
    def _job_status_update_count_key(self, job_id: UUID) -> str:
        """Counter key for update throttling"""
        return f"job-update-status-count-{job_id}"
    
    def _job_status_update_count_lock_key(self, job_id: UUID) -> str:
        """Lock key for counter access"""
        return f"job-update-status-count-lock-{job_id}"
    
    def _cancel_job_lock_key(self, job_id: UUID) -> str:
        """Lock key for cancellation"""
        return f"job-cancel-lock-{job_id}"
    
    def _cancel_job_status_key(self, job_id: UUID) -> str:
        """Status key for cancellation flag"""
        return f"job-cancel-status-{job_id}"
    
    def create_new_job(
        self,
        job_type: JobType,
        status: JobStatus,
        input_data: Optional[str] = None,
        parent_id: Optional[UUID] = None,
    ) -> Optional[JobEntity]:
        """
        Create new job and persist to database
        
        Args:
            job_type: Type of job to create
            status: Initial status (usually PENDING)
            input_data: Optional input data as JSON string
            parent_id: Optional parent job ID for hierarchical jobs
        
        Returns:
            JobEntity with generated ID, or None if insert fails
        """
        entity = JobEntity(
            id=uuid4(),
            type=job_type,
            status=status,
            input=input_data,
            parent_id=parent_id,
            created_at=datetime.utcnow(),
        )
        return self.repo.insert(entity)

    def by_id(self, job_id: UUID) -> Optional[JobEntity]:
        """Get job by ID"""
        return self.repo.find_by_id(job_id)
    
    def by_ids(self, job_ids: List[UUID]) -> List[JobEntity]:
        """Get jobs by IDs"""
        return self.repo.find_by_ids(job_ids)
    
    def can_run(self, job_id: UUID) -> bool:
        """
        Check if job can be executed
        
        A job can run if:
        - It exists in database
        - Status is PENDING
        
        Uses lock to ensure consistent read
        """
        lock_key = self._job_status_update_lock_key(job_id)

        with acquire_lock(self.redis, lock_key, timeout=10):
            job = self.repo.find_by_id(job_id)
            return job is not None and job.status == JobStatus.PENDING

    def is_cancelled(self, job_id: UUID) -> bool:
        """Check if job was cancelled"""
        lock_key = self._job_status_update_lock_key(job_id)

        with Lock(self.redis, lock_key, timeout=10):
            job = self.repo.find_by_id(job_id)
            return job is not None and job.status == JobStatus.CANCELLED

    def _update_parent_job_status(self, job_id: UUID, requested_status: JobStatus):
        """
        Update parent job based on children status aggregation
        
        Status Rules:
        - CANCELLED if explicitly requested
        - RUNNING if any child is running
        - FAILED if any child failed
        - PENDING if any child is pending
        - SUCCESS if all children are success/cancelled
        """
        # Handle explicit cancellation
        if requested_status == JobStatus.CANCELLED:
            self.repo.update(job_id, status=JobStatus.CANCELLED)
            return
        
        # Count children by status
        pending = self.repo.count_by_parent_and_status(job_id, JobStatus.PENDING)
        running = self.repo.count_by_parent_and_status(job_id, JobStatus.RUNNING)
        success = self.repo.count_by_parent_and_status(job_id, JobStatus.SUCCESS)
        failed = self.repo.count_by_parent_and_status(job_id, JobStatus.FAILED)
        cancelled = self.repo.count_by_parent_and_status(job_id, JobStatus.CANCELLED)
        
        # Determine parent status based on children
        if running > 0:
            new_status = JobStatus.RUNNING
        elif failed > 0:
            new_status = JobStatus.FAILED
        elif pending > 0:
            new_status = JobStatus.PENDING
        else:
            # All children are SUCCESS or CANCELLED
            new_status = JobStatus.SUCCESS
        
        self.repo.update(job_id, status=new_status)
    
    def update_job_status(self, job_id: UUID, status: JobStatus) -> None:
        """
        Thread-safe job status update with distributed locking
        
        Algorithm:
        1. Check update counter to prevent excessive updates
        2. Acquire distributed lock
        3. Update job status (or aggregate from children)
        4. Propagate to parent if exists
        5. Decrement counter
        """
        job = self.repo.find_by_id(job_id)
        if not job:
            return
        
        # Step 1: Check if we should continue with this update
        count_lock_key = self._job_status_update_count_lock_key(job.id)
        count_key = self._job_status_update_count_key(job.id)
        
        with Lock(self.redis, count_lock_key, timeout=10):
            current_count = int(self.redis.get(count_key) or 0)
            
            # Skip if too many pending updates (prevents thundering herd)
            if current_count > 1:
                return
            
            # Increment counter
            self.redis.setex(count_key, self.LOCK_TTL, current_count + 1)
        
        # Step 2: Perform the actual update
        update_lock_key = self._job_status_update_lock_key(job.id)
        
        try:
            with Lock(self.redis, update_lock_key, timeout=30):
                child_count = self.repo.count_by_parent_id(job.id)
                
                if child_count == 0:
                    # No children - update directly
                    self.repo.update(job_id, status=status)
                else:
                    # Has children - aggregate their status
                    self._update_parent_job_status(job_id, status)
        finally:
            # Step 3: Decrement counter
            with Lock(self.redis, count_lock_key, timeout=10):
                current_count = int(self.redis.get(count_key) or 0)
                if current_count > 0:
                    self.redis.setex(count_key, self.LOCK_TTL, current_count - 1)
        
        # Step 4: Propagate to parent
        if job.parent_id:
            self.update_job_status(job.parent_id, status)
        
    def cancel_job(self, job_id: UUID) -> bool:
        """
        Recursively cancel job and all children
        
        Process:
        1. Acquire cancellation lock (prevent duplicates)
        2. Cancel all child jobs recursively
        3. Update current job to CANCELLED if running
        4. Release lock
        
        Returns:
            True if cancelled, False if already cancelling
        """
        import logging
        logger = logging.getLogger(__name__)
        
        cancel_lock_key = self._cancel_job_lock_key(job_id)
        cancel_status_key = self._cancel_job_status_key(job_id)
        
        # Check if already cancelling
        with Lock(self.redis, cancel_lock_key, timeout=10):
            is_cancelling = self.redis.get(cancel_status_key)
            if is_cancelling:
                return False  # Already being cancelled
            
            # Mark as cancelling
            self.redis.setex(cancel_status_key, self.LOCK_TTL, "true")
        
        try:
            # Cancel all children recursively (paginated)
            offset = 0
            while True:
                children = self.repo.find_by_parent_id(
                    job_id,
                    limit=self.PAGINATION_LIMIT,
                    offset=offset
                )
                
                if not children:
                    break
                
                for child in children:
                    try:
                        self.cancel_job(child.id)
                    except Exception as e:
                        logger.error(f"Failed to cancel child job {child.id}: {e}")
                
                offset += self.PAGINATION_LIMIT
            
            # Cancel current job if still running
            job = self.repo.find_by_id(job_id)
            if job and job.status in (JobStatus.PENDING, JobStatus.RUNNING):
                self.update_job_status(job_id, JobStatus.CANCELLED)
            
            return True
            
        finally:
            # Clean up cancellation lock
            with Lock(self.redis, cancel_lock_key, timeout=10):
                self.redis.delete(cancel_status_key)