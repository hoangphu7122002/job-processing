import asyncio
import logging
import signal
from typing import List, Optional

from message_queue.consumer import JobConsumer
from processor.base_processor import BaseJobProcessor
from config.settings import settings
from worker.lifecycle import LifecycleManager
import boto3

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Worker:
    """Worker that polls SQS queues and dispatches to processors"""
    
    def __init__(
        self,
        processors: List[BaseJobProcessor] = None,
        queue_urls: dict = None,
        parallelism: int = None,
        lifecycle_manager: LifecycleManager = None,
    ):
        """
        Args:
            processors: List of job processors (optional, will create if not provided)
            queue_urls: Map of queue_tag -> queue_url (optional, uses settings if not provided)
            parallelism: Number of concurrent workers per queue (optional, uses settings if not provided)
            lifecycle_manager: Lifecycle manager instance
        """
        self.lifecycle = lifecycle_manager or LifecycleManager()
        self.processors = processors or []
        self.queue_urls = queue_urls or self._get_queue_urls_from_settings()
        self.parallelism = parallelism or settings.queue.consumer_parallelism
        self.running = False
        self.tasks = []
        
        # Setup SQS client
        client_kwargs = {
            'region_name': settings.queue.aws_region,
        }
        
        if settings.queue.aws_endpoint_url:
            client_kwargs['endpoint_url'] = settings.queue.aws_endpoint_url
        if settings.queue.aws_access_key_id:
            client_kwargs['aws_access_key_id'] = settings.queue.aws_access_key_id
        if settings.queue.aws_secret_access_key:
            client_kwargs['aws_secret_access_key'] = settings.queue.aws_secret_access_key
        
        self.sqs_client = boto3.client('sqs', **client_kwargs)
        self.consumer = JobConsumer(
            sqs_client=self.sqs_client,
            queue_urls=self.queue_urls
        )
        
        # Register lifecycle handlers
        self.lifecycle.on_startup(self._on_startup)
        self.lifecycle.on_shutdown(self._on_shutdown)
    
    async def _on_startup(self):
        """Startup handler"""
        logger.info("Worker startup handler called")
        # Any startup logic here
    
    async def _on_shutdown(self):
        """Shutdown handler"""
        logger.info("Worker shutdown handler called")
        await self.stop()
    
    def _get_queue_urls_from_settings(self) -> dict:
        """Get queue URLs from settings"""
        queue_urls = {}
        if settings.queue.default_queue_url:
            queue_urls["default"] = settings.queue.default_queue_url
        if settings.queue.priority_queue_url:
            queue_urls["priority"] = settings.queue.priority_queue_url
        return queue_urls
    
    async def start(self):
        """Start consuming messages from all queues"""
        if self.running:
            logger.warning("Worker is already running")
            return
        
        self.running = True
        logger.info(f"Starting worker with {len(self.processors)} processors")
        logger.info(f"Queues: {list(self.queue_urls.keys())}")
        logger.info(f"Parallelism: {self.parallelism} workers per queue")
        
        # Launch worker tasks for each queue
        for queue_tag, queue_url in self.queue_urls.items():
            for i in range(self.parallelism):
                task = asyncio.create_task(
                    self._poll_and_process(queue_tag, queue_url, i)
                )
                self.tasks.append(task)
        
        # Wait for all tasks
        try:
            await asyncio.gather(*self.tasks, return_exceptions=True)
        except Exception as e:
            logger.error(f"Worker error: {e}", exc_info=True)
    
    async def stop(self, timeout: int = 30):
        """
        Stop consuming messages gracefully
        
        Args:
            timeout: Maximum time to wait for in-flight jobs (seconds)
        """
        if not self.running:
            return
        
        logger.info("Stopping worker gracefully...")
        self.running = False
        
        # Wait for current processing to complete
        logger.info(f"Waiting up to {timeout}s for in-flight jobs to complete...")
        
        try:
            # Wait for all tasks to complete or timeout
            await asyncio.wait_for(
                asyncio.gather(*self.tasks, return_exceptions=True),
                timeout=timeout
            )
            logger.info("All tasks completed")
        except asyncio.TimeoutError:
            logger.warning(f"Timeout waiting for tasks, cancelling...")
            # Cancel remaining tasks
            for task in self.tasks:
                if not task.done():
                    task.cancel()
            
            # Wait a bit more for cancellation
            await asyncio.sleep(1)
        
        logger.info("Worker stopped")
    
    async def _poll_and_process(self, queue_tag: str, queue_url: str, worker_id: int):
        """Poll queue and process messages"""
        logger.info(f"Worker {worker_id} started for queue: {queue_tag}")
        
        while self.running:
            try:
                # Receive messages (long polling)
                messages = self.consumer.receive_messages_sync(
                    queue_tag=queue_tag,
                    max_messages=10,
                    wait_time_seconds=20
                )
                
                if not messages:
                    continue
                
                # Process each message
                for message in messages:
                    if not self.running:
                        break
                    
                    success = await self._process_message(message)
                    
                    if success:
                        # Delete message if processed successfully
                        receipt_handle = message.get('ReceiptHandle')
                        if receipt_handle:
                            self.consumer.delete_message_sync(
                                queue_tag,
                                receipt_handle
                            )
                    else:
                        # Message will become visible again after visibility timeout
                        logger.warning(f"Failed to process message {message.get('MessageId')}")
                
            except Exception as e:
                logger.error(f"Error in worker {worker_id} for queue {queue_tag}: {e}", exc_info=True)
                await asyncio.sleep(1)  # Back off on error
        
        logger.info(f"Worker {worker_id} stopped for queue: {queue_tag}")
    
    async def _process_message(self, message: dict) -> bool:
        """Route message to appropriate processor"""
        try:
            message_id = message.get('MessageId', 'unknown')
            logger.debug(f"Processing message: {message_id}")
            
            # Try each processor until one handles it
            for processor in self.processors:
                if await processor.process_message(message):
                    logger.info(f"Message {message_id} processed by {processor.kind} processor")
                    return True
            
            logger.warning(f"No processor handled message: {message_id}")
            return False
            
        except Exception as e:
            logger.error(f"Error processing message: {e}", exc_info=True)
            return False


async def main():
    """Main worker entry point with lifecycle management"""
    from worker.factory import WorkerFactory
    from worker.lifecycle import LifecycleManager
    
    logger.info("Initializing worker with lifecycle management...")
    
    # Create lifecycle manager
    lifecycle = LifecycleManager()
    
    # Create dependencies using factory
    repository, session, redis_client, job_manager, processors = \
        WorkerFactory.create_all_dependencies()
    
    # Create worker with lifecycle
    worker = Worker(
        processors=processors,
        lifecycle_manager=lifecycle
    )
    
    # Register resource cleanup on shutdown
    async def cleanup_resources():
        """Cleanup database and Redis connections"""
        logger.info("Cleaning up resources...")
        session.close()
        # Redis client cleanup if needed
        logger.info("Resources cleaned up")
    
    lifecycle.on_shutdown(cleanup_resources)
    
    # Setup signal handlers
    def signal_handler(sig, frame):
        logger.info(f"Received signal {sig}")
        asyncio.create_task(lifecycle.shutdown())
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        # Execute startup
        await lifecycle.startup()
        
        # Start worker (this will run until stopped)
        await worker.start()
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    finally:
        # Execute shutdown
        await lifecycle.shutdown()
        logger.info("Worker application shutdown complete")


if __name__ == "__main__":
    asyncio.run(main())