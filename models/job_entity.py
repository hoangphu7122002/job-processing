from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4
from typing import Optional

from .job_status import JobStatus
from .job_type import JobType


@dataclass
class JobEntity:
    """Job entity model"""
    id: UUID
    type: JobType
    status: JobStatus
    parent_id: Optional[UUID] = None
    input: Optional[str] = None
    output: Optional[str] = None
    error: Optional[str] = None
    sqs_message_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None
    
    def __post_init__(self):
        if not self.id:
            self.id = uuid4()
        if not self.created_at:
            self.created_at = datetime.utcnow()

