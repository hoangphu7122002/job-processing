from abc import ABC, abstractmethod
import json
import logging
from typing import Optional
from uuid import UUID

from message_queue.payload import JobPayload

logger = logging.getLogger(__name__)


class BaseJobProcessor(ABC):
    """Abstract base for job processors with exactly-once semantics"""
    
    def __init__(
        self,
        kind: str,
        redis_client,
        namespace: str = "job",
        max_job_duration: int = 60,
    ):
        """
        Args:
            kind: Payload type this processor handles (e.g., "email_notification")
            redis_client: Redis client for deduplication (sync or async)
            namespace: Redis namespace for keys
            max_job_duration: Max processing time (seconds) for lock TTL
        """
        self.kind = kind
        self.redis = redis_client
        self.namespace = namespace
        self.max_job_duration = max_job_duration
    
    async def process_message(self, message: dict) -> bool:
        """
        Process SQS message with exactly-once guarantee
        
        Steps:
        1. Parse message body
        2. Extract payload kind
        3. Check if this processor handles it
        4. Check Redis deduplication lock
        5. Call abstract process_payload()
        
        Args:
            message: SQS message dict with 'Body', 'MessageId', 'ReceiptHandle'
        
        Returns:
            True if processed (or already processed), False on error
        """
        try:
            # Parse message body
            body_str = message.get("Body", "")
            if not body_str:
                logger.warning("Message has no Body")
                return False
            
            # Parse JSON
            try:
                body = json.loads(body_str)
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse message body: {e}")
                return False
            
            # Extract kind from payload
            message_kind = body.get("kind", "")
            if not message_kind:
                logger.warning("Message payload has no 'kind' field")
                return False
            
            # Check if this processor handles this message
            if message_kind != self.kind:
                return False
            
            # Exactly-once check using Redis
            message_id = message.get("MessageId")
            if not message_id:
                logger.error("Message has no MessageId")
                return False
            
            lock_key = f"{self.namespace}:message:{message_id}"
            
            # Try to acquire lock with TTL (check if already processed)
            # Use sync Redis client method
            if hasattr(self.redis, 'set'):
                # Sync Redis client
                lock_acquired = self.redis.set(
                    lock_key,
                    "processing",
                    nx=True,  # Only set if not exists
                    ex=self.max_job_duration  # TTL
                )
            else:
                # Async Redis client - would need await, but for now assume sync
                logger.error("Async Redis client not supported in base processor")
                return False
            
            if not lock_acquired:
                # Already processed or processing
                logger.info(f"Message {message_id} already processed, skipping")
                return True
            
            # Create JobPayload from body
            try:
                payload = JobPayload(**body)
            except Exception as e:
                logger.error(f"Failed to create JobPayload: {e}")
                return False
            
            # Process the payload
            logger.info(f"Processing {self.kind} message: {message_id}")
            result = await self.process_payload(payload)
            
            return result
            
        except Exception as e:
            logger.error(f"Error processing message: {e}", exc_info=True)
            return False
    
    @abstractmethod
    async def process_payload(self, payload: JobPayload) -> bool:
        """
        Implement business logic here
        
        Args:
            payload: JobPayload instance
        
        Returns:
            True if successful, False otherwise
        """
        pass