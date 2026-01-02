from sqlalchemy.orm import Session
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, and_, desc
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from typing import Optional, List
from uuid import UUID
from datetime import datetime
import uuid

from models import JobEntity, JobStatus, JobType
from repository.database import Base

class JobTable(Base):
    """SQLAlchemy model for the jobs table"""
    __tablename__ = "jobs"
    
    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parent_id = Column(PG_UUID(as_uuid=True), ForeignKey("jobs.id"), nullable=True)
    status = Column(String(255), nullable=False, index=True)
    type = Column(String(255), nullable=False, index=True)
    sqs_message_id = Column(String(255), nullable=True)
    error = Column(Text, nullable=True)
    input = Column(Text, nullable=True)
    output = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)

class JobRepository:
    """Repository for the jobs table"""
    def __init__(self, session: Session):
        self.session = session
    
    def insert(self, entity: JobEntity) -> JobEntity:
        """Create new job record"""
        job = JobTable(
            id = entity.id,
            parent_id = entity.parent_id,
            status = entity.status.value if isinstance(entity.status, JobStatus) else entity.status,
            type = entity.type.value if isinstance(entity.type, JobType) else entity.type,
            input = entity.input,
            created_at = entity.created_at
        )
        self.session.add(job)
        self.session.commit()
        self.session.refresh(job)
        return self._to_entity(job)
    
    def update(
        self,
        job_id: UUID,
        status: Optional[JobStatus] = None,
        error: Optional[str] = None,
        output: Optional[str] = None,  # Add output parameter
        sqs_message_id: Optional[str] = None,
    ) -> Optional[JobEntity]:
        """Update job record"""
        job = self.session.query(JobTable).filter(JobTable.id == job_id).first()
        if not job:
            return None
        
        if status is not None:
            job.status = status.value if isinstance(status, JobStatus) else status
        if error is not None:
            job.error = error
        if output is not None:  # Add output handling
            job.output = output
        if sqs_message_id is not None:
            job.sqs_message_id = sqs_message_id
        
        job.updated_at = datetime.utcnow()
        self.session.commit()
        self.session.refresh(job)
        return self._to_entity(job)
    
    def find_by_id(self, job_id: UUID) -> Optional[JobEntity]:
        """Get job by ID"""
        job = self.session.query(JobTable).filter(
            and_(
                JobTable.id == job_id,
                JobTable.deleted_at.is_(None)
            )
        ).first()
        return self._to_entity(job) if job else None

    def find_by_ids(self, job_ids: List[UUID]) -> List[JobEntity]:
        """Get jobs by IDs"""
        if not job_ids:
            return []
        jobs = self.session.query(JobTable).filter(
            and_(
                JobTable.id.in_(job_ids),
                JobTable.deleted_at.is_(None)
            )
        ).all()
        return [self._to_entity(job) for job in jobs]
    
    def count_by_parent_id(self, parent_id: UUID) -> int:
        """Count jobs by parent ID"""
        return self.session.query(JobTable).filter(
            and_(
                JobTable.parent_id == parent_id,
                JobTable.deleted_at.is_(None)
            )
        ).count()
    
    def count_by_parent_and_status(self, parent_id: UUID, status: JobStatus) -> int:
        """Count jobs by parent ID and status"""
        status_value = status.value if isinstance(status, JobStatus) else status
        return self.session.query(JobTable).filter(
            and_(
                JobTable.parent_id == parent_id,
                JobTable.status == status_value,
                JobTable.deleted_at.is_(None)
            )
        ).count()
    
    def find_by_parent_id(
        self,
        parent_id: UUID,
        limit: int,
        offset: int
    ) -> List[JobEntity]:
        """Paginated child jobs"""
        jobs = self.session.query(JobTable).filter(
            and_(
                JobTable.parent_id == parent_id,
                JobTable.deleted_at.is_(None)
            )
        ).order_by(desc(JobTable.created_at)).limit(limit).offset(offset).all()
        return [self._to_entity(job) for job in jobs]
    
    def last_by_type(self, job_type: JobType) -> Optional[JobEntity]:
        """Most recent job of type"""
        type_value = job_type.value if isinstance(job_type, JobType) else job_type
        job = self.session.query(JobTable).filter(
            and_(
                JobTable.type == type_value,
                JobTable.deleted_at.is_(None)
            )
        ).order_by(desc(JobTable.created_at)).first()
        return self._to_entity(job) if job else None
    
    def last_by_type_and_status(
        self,
        job_type: JobType,
        status: JobStatus
    ) -> Optional[JobEntity]:
        """Most recent job of type with status"""
        type_value = job_type.value if isinstance(job_type, JobType) else job_type
        status_value = status.value if isinstance(status, JobStatus) else status
        job = self.session.query(JobTable).filter(
            and_(
                JobTable.type == type_value,
                JobTable.status == status_value,
                JobTable.deleted_at.is_(None)
            )
        ).order_by(desc(JobTable.created_at)).first()
        return self._to_entity(job) if job else None
    
    def find_jobs(
        self,
        status: Optional[JobStatus] = None,
        job_type: Optional[JobType] = None,
        limit: int = 20,
        offset: int = 0
    ) -> List[JobEntity]:
        """Find jobs with optional filtering"""
        query = self.session.query(JobTable).filter(
            JobTable.deleted_at.is_(None)
        )
        
        if status is not None:
            status_value = status.value if isinstance(status, JobStatus) else status
            query = query.filter(JobTable.status == status_value)
        
        if job_type is not None:
            type_value = job_type.value if isinstance(job_type, JobType) else job_type
            query = query.filter(JobTable.type == type_value)
        
        jobs = query.order_by(desc(JobTable.created_at)).limit(limit).offset(offset).all()
        return [self._to_entity(job) for job in jobs]
    
    def _to_entity(self, job: JobTable) -> JobEntity:
        """Convert ORM model to domain entity"""
        return JobEntity(
            id=job.id,
            type=JobType.from_string(job.type),
            status=JobStatus.from_string(job.status),
            parent_id=job.parent_id,
            input=job.input,
            output=job.output,
            error=job.error,
            sqs_message_id=job.sqs_message_id,
            created_at=job.created_at,
            updated_at=job.updated_at,
            deleted_at=job.deleted_at,
        )