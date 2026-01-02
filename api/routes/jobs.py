from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel
from uuid import UUID
from typing import Optional, List
import json
import logging

from models import JobEntity, JobStatus, JobType
from manager.job_manager import JobManager
from repository.job_repository import JobRepository
from message_queue.producer import JobProducer
from message_queue.payload import JobPayload
from api.dependencies import (
    get_repository,
    get_job_manager,
    get_job_producer,
)

logger = logging.getLogger(__name__)
router = APIRouter()

# Request Models
class CreateJobRequest(BaseModel):
    """Request model for creating a job"""
    type: JobType
    input: Optional[str] = None
    parent_id: Optional[UUID] = None


# Response Models
class CreateJobResponse(BaseModel):
    """Response model for job creation"""
    success: bool
    job_id: Optional[UUID] = None
    message: Optional[str] = None


class JobStatusResponse(BaseModel):
    """Response model for job status"""
    id: UUID
    type: JobType
    status: JobStatus
    progress: Optional[float] = None
    total_children: int = 0
    completed_children: int = 0
    failed_children: int = 0
    created_at: str
    updated_at: Optional[str] = None
    error: Optional[str] = None

def _create_payload_for_job(job: JobEntity) -> JobPayload:
    """Create JobPayload from JobEntity"""
    input_data = {}
    
    if job.input:
        try:
            input_data = json.loads(job.input)
        except json.JSONDecodeError:
            logger.warning(f"Invalid JSON in job.input for job {job.id}")
            input_data = {}
    
    return JobPayload(
        job_id=job.id,
        job_type=job.type,
        input_data=input_data
    )


@router.post("/jobs", response_model=CreateJobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    request: CreateJobRequest,
    job_manager: JobManager = Depends(get_job_manager),
    job_producer: JobProducer = Depends(get_job_producer),
):
    """
    Create a new job and queue it for processing
    
    Returns job_id immediately (non-blocking)
    """
    try:
        # Create job in database
        job = job_manager.create_new_job(
            job_type=request.type,
            status=JobStatus.PENDING,
            input_data=request.input,
            parent_id=request.parent_id,
        )
        
        if not job:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create job"
            )
        
        # Create payload
        payload = _create_payload_for_job(job)
        
        # Send to queue (non-blocking)
        message_id = job_producer.send_sync(payload)
        
        if not message_id:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to queue job"
            )
        
        return CreateJobResponse(
            success=True,
            job_id=job.id,
            message=f"Job {job.id} created and queued successfully"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating job: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(
    job_id: UUID,
    job_manager: JobManager = Depends(get_job_manager),
    repository: JobRepository = Depends(get_repository),
):
    """Get job status with progress information"""
    try:
        job = job_manager.by_id(job_id)
        
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Job {job_id} not found"
            )
        
        # Calculate progress from child jobs
        total_children = repository.count_by_parent_id(job.id)
        completed = repository.count_by_parent_and_status(job.id, JobStatus.SUCCESS)
        failed = repository.count_by_parent_and_status(job.id, JobStatus.FAILED)
        
        # Calculate progress percentage
        if total_children > 0:
            progress = ((completed + failed) / total_children) * 100.0
        else:
            # No children, progress based on job status
            if job.status == JobStatus.SUCCESS:
                progress = 100.0
            elif job.status == JobStatus.FAILED or job.status == JobStatus.CANCELLED:
                progress = 0.0
            else:
                progress = None  # Still in progress
        
        return JobStatusResponse(
            id=job.id,
            type=job.type,
            status=job.status,
            progress=progress,
            total_children=total_children,
            completed_children=completed,
            failed_children=failed,
            created_at=job.created_at.isoformat() if job.created_at else "",
            updated_at=job.updated_at.isoformat() if job.updated_at else None,
            error=job.error,
        )
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid job ID format: {e}"
        )
    except Exception as e:
        logger.error(f"Error getting job status: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/jobs", response_model=List[JobStatusResponse])
async def list_jobs(
    status: Optional[JobStatus] = None,
    type: Optional[JobType] = None,
    limit: int = 20,
    offset: int = 0,
    repository: JobRepository = Depends(get_repository),
):
    """List jobs with optional filtering"""
    try:
        jobs = repository.find_jobs(
            status=status,
            job_type=type,
            limit=limit,
            offset=offset
        )
        
        result = []
        for job in jobs:
            # Calculate progress for each job
            total_children = repository.count_by_parent_id(job.id)
            completed = repository.count_by_parent_and_status(job.id, JobStatus.SUCCESS)
            failed = repository.count_by_parent_and_status(job.id, JobStatus.FAILED)
            
            progress = None
            if total_children > 0:
                progress = ((completed + failed) / total_children) * 100.0
            elif job.status == JobStatus.SUCCESS:
                progress = 100.0
            
            result.append(JobStatusResponse(
                id=job.id,
                type=job.type,
                status=job.status,
                progress=progress,
                total_children=total_children,
                completed_children=completed,
                failed_children=failed,
                created_at=job.created_at.isoformat() if job.created_at else "",
                updated_at=job.updated_at.isoformat() if job.updated_at else None,
                error=job.error,
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"Error listing jobs: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(
    job_id: UUID,
    job_manager: JobManager = Depends(get_job_manager),
):
    """Cancel job and all children"""
    try:
        # Check if job exists
        job = job_manager.by_id(job_id)
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Job {job_id} not found"
            )
        
        # Cancel the job
        success = job_manager.cancel_job(job_id)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Job cannot be cancelled (may already be cancelled or completed)"
            )
        
        return {
            "success": True,
            "message": f"Job {job_id} and children cancelled successfully"
        }
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid job ID format: {e}"
        )
    except Exception as e:
        logger.error(f"Error cancelling job: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )