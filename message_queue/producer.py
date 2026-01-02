import boto3
import json
import logging
from typing import Optional
from uuid import UUID

from message_queue.payload import JobPayload
from config.settings import settings

logger = logging.getLogger(__name__)

class JobProducer:
    """Sends job payloads to SQS queues"""
    
    def __init__(self, sqs_client=None, queue_urls: Optional[dict] = None):
        """
        Args:
            sqs_client: boto3 SQS client (optional, will create if not provided)
            queue_urls: Map of queue_tag -> queue_url
                        {"default": "https://...", "priority": "https://..."}
        """
        if sqs_client:
            self.sqs = sqs_client
        else:
            # Create SQS client from settings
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

    async def send(self, payload: JobPayload) -> Optional[str]:
        """
        Send job payload to appropriate SQS queue
        
        Args:
            payload: JobPayload instance
            
        Returns:
            Message ID if successful, None otherwise
        """
        try:
            # Get queue URL based on payload type or default
            queue_tag = getattr(payload, 'queue_tag', 'default')
            queue_url = self.queue_urls.get(queue_tag, self.queue_urls['default'])
            
            if not queue_url:
                logger.error(f"No queue URL configured for tag: {queue_tag}")
                return None
            
            # Serialize payload
            message_body = json.dumps(payload.to_dict())
            
            # Send to SQS
            response = self.sqs.send_message(
                QueueUrl=queue_url,
                MessageBody=message_body,
            )
            
            message_id = response.get('MessageId')
            logger.info(f"Sent job {payload.job_id} to queue {queue_tag}, message_id: {message_id}")
            return message_id
            
        except Exception as e:
            logger.error(f"Failed to send job {payload.job_id} to queue: {e}")
            return None
    
    def send_sync(self, payload: JobPayload) -> Optional[str]:
        """Synchronous version of send()"""
        try:
            queue_tag = getattr(payload, 'queue_tag', 'default')
            queue_url = self.queue_urls.get(queue_tag, self.queue_urls['default'])
            
            if not queue_url:
                logger.error(f"No queue URL configured for tag: {queue_tag}")
                return None
            
            message_body = json.dumps(payload.to_dict())
            
            response = self.sqs.send_message(
                QueueUrl=queue_url,
                MessageBody=message_body,
            )
            
            message_id = response.get('MessageId')
            logger.info(f"Sent job {payload.job_id} to queue {queue_tag}, message_id: {message_id}")
            return message_id
            
        except Exception as e:
            logger.error(f"Failed to send job {payload.job_id} to queue: {e}")
            return None