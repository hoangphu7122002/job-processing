from enum import Enum


class JobType(str, Enum):
    """Job type enumeration"""
    EMAIL_NOTIFICATION = "email_notification"
    DATA_PROCESSING = "data_processing"
    REPORT_GENERATION = "report_generation"

    def __str__(self) -> str:
        return self.value

    @classmethod
    def from_string(cls, value: str) -> "JobType":
        return cls(value.lower())