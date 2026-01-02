import logging
from uuid import UUID

from processor.base_processor import BaseJobProcessor
from processor.registry import register_processor
from message_queue.payload import JobPayload
from manager.job_manager import JobManager
from models import JobStatus

logger = logging.getLogger(__name__)


@register_processor
class EmailProcessor(BaseJobProcessor):
    """Email notification job processor"""
    
    def __init__(
        self,
        redis_client,
        job_manager: JobManager,
        smtp_host: str = "localhost",
        smtp_port: int = 1025,
    ):
        """
        Args:
            redis_client: Redis client for deduplication
            job_manager: JobManager instance
            smtp_host: SMTP server hostname
            smtp_port: SMTP server port
        """
        super().__init__(
            kind="email_notification",
            redis_client=redis_client,
            max_job_duration=120,  # 2 minutes for email
        )
        self.job_manager = job_manager
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
    
    async def process_payload(self, payload: JobPayload) -> bool:
        """
        Process email notification job
        
        Steps:
        1. Check if job can run
        2. Check if cancelled
        3. Update to RUNNING
        4. Send email (simulated)
        5. Update to SUCCESS or FAILED
        """
        job_id = payload.job_id
        
        # Step 1: Check if job can run
        if not self.job_manager.can_run(job_id):
            logger.warning(f"Job {job_id} is not in PENDING state")
            return True  # Already handled/cancelled
        
        # Step 2: Check if cancelled
        if self.job_manager.is_cancelled(job_id):
            logger.info(f"Job {job_id} was cancelled")
            return True
        
        try:
            # Step 3: Update to RUNNING
            self.job_manager.update_job_status(job_id, JobStatus.RUNNING)
            
            # Step 4: Extract email data and send
            input_data = payload.input_data or {}
            email_to = input_data.get("email", "")
            subject = input_data.get("subject", "Notification")
            body = input_data.get("body", "")
            
            if not email_to:
                raise ValueError("Email address is required")
            
            # Simulate email sending (replace with actual SMTP in production)
            logger.info(f"Sending email to {email_to}: {subject}")
            await self._send_email(email_to, subject, body)
            
            # Step 5: Update to SUCCESS
            self.job_manager.update_job_status(job_id, JobStatus.SUCCESS)
            logger.info(f"Email sent successfully for job {job_id}")
            return True
            
        except Exception as e:
            # Step 6: Handle failure
            logger.error(f"Failed to send email for job {job_id}: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.FAILED)
            # Update error separately
            self.job_manager.repo.update(job_id, error=str(e))
            return False
    
    async def _send_email(self, to: str, subject: str, body: str):
        """
        Send email via SMTP (simulated for now)
        
        In production, use aiosmtplib or similar:
        ```python
        import aiosmtplib
        from email.message import EmailMessage
        
        message = EmailMessage()
        message["From"] = "noreply@example.com"
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        
        async with aiosmtplib.SMTP(
            hostname=self.smtp_host,
            port=self.smtp_port
        ) as smtp:
            await smtp.send_message(message)
        ```
        """
        # Simulate email sending
        logger.info(f"Email sent to {to} with subject: {subject}")
        # In production, implement actual SMTP sending here
        pass