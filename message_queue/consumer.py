import boto3
import json
import logging
from typing import List, Optional, Callable
from uuid import UUID

from message_queue.payload import JobPayload
from config.settings import settings

logger = logging.getLogger(__name__)


class JobConsumer:
    """Receives job payloads from SQS queues"""
    
    def __init__(self, sqs_client=None, queue_urls: Optional[dict] = None):
        """
        Args:
            sqs_client: boto3 SQS client (optional, will create if not provided)
            queue_urls: Map of queue_tag -> queue_url
        """
        if sqs_client:
            self.sqs = sqs_client
        else:
            self.sqs = boto3.client(
                'sqs',
                region_name=settings.queue.aws_region,
                endpoint_url=settings.queue.aws_endpoint_url if settings.queue.aws_endpoint_url else None,
                aws_access_key_id=settings.queue.aws_access_key_id if settings.queue.aws_access_key_id else None,
                aws_secret_access_key=settings.queue.aws_secret_access_key if settings.queue.aws_secret_access_key else None,
            )
        
        self.queue_urls = queue_urls or {
            "default": settings.queue.default_queue_url,
            "priority": settings.queue.priority_queue_url,
        }
    
    async def receive_messages(
        self,
        queue_tag: str = "default",
        max_messages: int = 10,
        wait_time_seconds: int = 20
    ) -> List[dict]:
        """
        Receive messages from SQS queue
        
        Args:
            queue_tag: Which queue to poll ("default" or "priority")
            max_messages: Max number of messages to receive (1-10)
            wait_time_seconds: Long polling wait time
            
        Returns:
            List of message dicts with 'Body', 'ReceiptHandle', 'MessageId'
        """
        return self.receive_messages_sync(queue_tag, max_messages, wait_time_seconds)
    
    def receive_messages_sync(
        self,
        queue_tag: str = "default",
        max_messages: int = 10,
        wait_time_seconds: int = 20
    ) -> List[dict]:
        """
        Synchronous version of receive_messages()
        
        Args:
            queue_tag: Which queue to poll ("default" or "priority")
            max_messages: Max number of messages to receive (1-10)
            wait_time_seconds: Long polling wait time
            
        Returns:
            List of message dicts with 'Body', 'ReceiptHandle', 'MessageId'
        """
        queue_url = self.queue_urls.get(queue_tag)
        if not queue_url:
            logger.error(f"No queue URL configured for tag: {queue_tag}")
            return []
        
        try:
            response = self.sqs.receive_message(
                QueueUrl=queue_url,
                MaxNumberOfMessages=min(max_messages, 10),
                WaitTimeSeconds=wait_time_seconds,
                MessageAttributeNames=['All'],
            )
            
            messages = response.get('Messages', [])
            logger.info(f"Received {len(messages)} messages from queue {queue_tag}")
            return messages
            
        except Exception as e:
            logger.error(f"Failed to receive messages from queue {queue_tag}: {e}")
            return []
    
    def parse_payload(self, message_body: str) -> Optional[JobPayload]:
        """
        Parse message body into JobPayload
        
        Args:
            message_body: JSON string from SQS message
            
        Returns:
            JobPayload instance or None if parsing fails
        """
        try:
            data = json.loads(message_body)
            return JobPayload(**data)
        except Exception as e:
            logger.error(f"Failed to parse payload: {e}")
            return None
    
    async def delete_message(self, queue_tag: str, receipt_handle: str) -> bool:
        """
        Delete message from queue after processing
        
        Args:
            queue_tag: Queue tag
            receipt_handle: SQS receipt handle
            
        Returns:
            True if deleted, False otherwise
        """
        return self.delete_message_sync(queue_tag, receipt_handle)
    
    def delete_message_sync(self, queue_tag: str, receipt_handle: str) -> bool:
        """
        Synchronous version of delete_message()
        
        Args:
            queue_tag: Queue tag
            receipt_handle: SQS receipt handle
            
        Returns:
            True if deleted, False otherwise
        """
        queue_url = self.queue_urls.get(queue_tag)
        if not queue_url:
            return False
        
        try:
            self.sqs.delete_message(
                QueueUrl=queue_url,
                ReceiptHandle=receipt_handle,
            )
            return True
        except Exception as e:
            logger.error(f"Failed to delete message: {e}")
            return False