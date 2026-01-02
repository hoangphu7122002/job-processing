from pydantic import BaseModel
from uuid import UUID
from models import JobType


class JobPayload(BaseModel):
    """Job payload for message queue"""
    job_id: UUID
    job_type: JobType
    input_data: dict = {}
    kind: str = "" # Add kind field for processing routing

    def __init__(self, **data):
        # Auto-set kind from job_type if not provided
        if 'kind' not in data and 'job_type' in data:
            job_type = data['job_type']
            if isinstance(job_type, JobType):
                data['kind'] = job_type.value
            elif isinstance(job_type, str):
                data['kind'] = job_type
        super().__init__(**data)

    def to_dict(self) -> dict:
        """Serialize to dictionary for JSON encoding"""
        return self.model_dump(mode='json')