import logging
import asyncio
from uuid import UUID

from processor.base_processor import BaseJobProcessor
from processor.registry import register_processor
from message_queue.payload import JobPayload
from manager.job_manager import JobManager
from models import JobStatus

logger = logging.getLogger(__name__)


@register_processor
class DataProcessor(BaseJobProcessor):
    """Data processing job processor"""
    
    def __init__(
        self,
        redis_client,
        job_manager: JobManager,
    ):
        """
        Args:
            redis_client: Redis client for deduplication
            job_manager: JobManager instance
        """
        super().__init__(
            kind="data_processing",
            redis_client=redis_client,
            max_job_duration=3600,  # 1 hour for data processing
        )
        self.job_manager = job_manager
    
    async def process_payload(self, payload: JobPayload) -> bool:
        """
        Process data processing job
        
        Steps:
        1. Check if job can run
        2. Check if cancelled
        3. Update to RUNNING
        4. Process data (simulated)
        5. Update to SUCCESS or FAILED
        """
        job_id = payload.job_id
        
        # Step 1: Check if job can run
        if not self.job_manager.can_run(job_id):
            logger.warning(f"Job {job_id} is not in PENDING state")
            return True
        
        # Step 2: Check if cancelled
        if self.job_manager.is_cancelled(job_id):
            logger.info(f"Job {job_id} was cancelled")
            return True
        
        try:
            # Step 3: Update to RUNNING
            self.job_manager.update_job_status(job_id, JobStatus.RUNNING)
            
            # Step 4: Extract and process data
            input_data = payload.input_data or {}
            source_url = input_data.get("source_url", "")
            format_type = input_data.get("format", "json")
            
            if not source_url:
                raise ValueError("source_url is required")
            
            # Simulate data processing
            logger.info(f"Processing data from {source_url} in {format_type} format")
            result = await self._process_data(source_url, format_type)
            
            # Store result in job output
            import json
            self.job_manager.repo.update(
                job_id,
                output=json.dumps(result)
            )
            
            # Step 5: Update to SUCCESS
            self.job_manager.update_job_status(job_id, JobStatus.SUCCESS)
            logger.info(f"Data processed successfully for job {job_id}")
            return True
            
        except Exception as e:
            # Step 6: Handle failure
            logger.error(f"Data processing failed for job {job_id}: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.FAILED)
            # Update error separately
            self.job_manager.repo.update(job_id, error=str(e))
            return False
    
    async def _process_data(self, source_url: str, format_type: str) -> dict:
        """
        Process data from source URL (simulated)
        
        In production, implement actual data fetching and processing:
        ```python
        import aiohttp
        
        async with aiohttp.ClientSession() as session:
            async with session.get(source_url) as response:
                data = await response.json()
                # Process data...
                return processed_data
        ```
        """
        # Simulate processing delay
        await asyncio.sleep(1)
        
        # Simulate processing result
        result = {
            "source_url": source_url,
            "format": format_type,
            "processed": True,
            "records": 100,  # Simulated record count
        }
        
        logger.info(f"Processed {result['records']} records from {source_url}")
        return result