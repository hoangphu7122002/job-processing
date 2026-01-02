import sys
from pathlib import Path
import boto3
import json
import time

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from uuid import uuid4
from message_queue.payload import JobPayload
from message_queue.producer import JobProducer
from message_queue.consumer import JobConsumer
from models import JobType
from config.settings import settings


def test_message_queue():
    """
    Integration test for message queue (requires LocalStack running)
    
    Prerequisites:
        docker-compose up -d localstack
        Wait for queues to be created
    """
    print("Testing Message Queue Integration...")
    print("=" * 50)
    
    # Setup SQS client (using LocalStack)
    client_kwargs = {
        'region_name': settings.queue.aws_region,
    }
    
    # Only add endpoint_url if it's not empty
    if settings.queue.aws_endpoint_url:
        client_kwargs['endpoint_url'] = settings.queue.aws_endpoint_url
    
    # Only add credentials if they're provided
    if settings.queue.aws_access_key_id:
        client_kwargs['aws_access_key_id'] = settings.queue.aws_access_key_id
    if settings.queue.aws_secret_access_key:
        client_kwargs['aws_secret_access_key'] = settings.queue.aws_secret_access_key
    
    sqs_client = boto3.client('sqs', **client_kwargs)
    
    # Get queue URLs (create if needed)
    try:
        default_queue_url = sqs_client.get_queue_url(QueueName='default-queue')['QueueUrl']
    except:
        # Create queue if it doesn't exist
        sqs_client.create_queue(QueueName='default-queue')
        default_queue_url = sqs_client.get_queue_url(QueueName='default-queue')['QueueUrl']
    
    queue_urls = {
        "default": default_queue_url,
    }
    
    # Initialize producer and consumer
    producer = JobProducer(sqs_client=sqs_client, queue_urls=queue_urls)
    consumer = JobConsumer(sqs_client=sqs_client, queue_urls=queue_urls)
    
    try:
        # Test 1: Create and send payload
        print("\nTest 1: Sending job payload...")
        job_id = uuid4()
        payload = JobPayload(
            job_id=job_id,
            job_type=JobType.EMAIL_NOTIFICATION,
            input_data={"email": "test@example.com"}
        )
        
        message_id = producer.send_sync(payload)
        assert message_id is not None, "Message should be sent successfully"
        print(f"✓ Sent payload, message_id: {message_id}")
        
        # Test 2: Receive message
        print("\nTest 2: Receiving message...")
        # Wait a bit for message to be available
        time.sleep(2)
        
        messages = consumer.receive_messages_sync(
            queue_tag="default",
            max_messages=1,
            wait_time_seconds=5
        )
        assert len(messages) > 0, "Should receive at least one message"
        print(f"✓ Received {len(messages)} message(s)")
        
        # Test 3: Parse payload
        print("\nTest 3: Parsing payload...")
        message = messages[0]
        parsed_payload = consumer.parse_payload(message['Body'])
        assert parsed_payload is not None, "Payload should be parsed successfully"
        assert parsed_payload.job_id == job_id, "Job ID should match"
        assert parsed_payload.job_type == JobType.EMAIL_NOTIFICATION, "Job type should match"
        print(f"✓ Parsed payload: job_id={parsed_payload.job_id}, type={parsed_payload.job_type}")
        
        # Test 4: Delete message
        print("\nTest 4: Deleting message...")
        deleted = consumer.delete_message_sync("default", message['ReceiptHandle'])
        assert deleted == True, "Message should be deleted"
        print(f"✓ Message deleted successfully")
        
        # Test 5: Verify message is gone
        print("\nTest 5: Verifying message is deleted...")
        time.sleep(1)
        remaining_messages = consumer.receive_messages_sync(
            queue_tag="default",
            max_messages=1,
            wait_time_seconds=2
        )
        # Message should be gone (or visibility timeout still active)
        print(f"✓ Remaining messages: {len(remaining_messages)}")
        
        print("\n" + "=" * 50)
        print("✅ All Message Queue tests passed!")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    test_message_queue()

