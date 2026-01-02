import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from uuid import uuid4
from message_queue.payload import JobPayload
from models import JobType


def test_payload_kind_auto_population():
    """Test that kind field is auto-populated from job_type"""
    print("Testing Payload Kind Auto-Population...")
    print("=" * 50)
    
    # Test 1: Auto-populate from JobType enum
    print("\nTest 1: Auto-populate kind from JobType enum...")
    payload1 = JobPayload(
        job_id=uuid4(),
        job_type=JobType.EMAIL_NOTIFICATION
    )
    assert payload1.kind == "email_notification", f"Expected 'email_notification', got '{payload1.kind}'"
    print(f"✓ Kind auto-populated: {payload1.kind}")
    
    # Test 2: Auto-populate from string job_type
    print("\nTest 2: Auto-populate kind from string job_type...")
    payload2 = JobPayload(
        job_id=uuid4(),
        job_type="data_processing"
    )
    assert payload2.kind == "data_processing", f"Expected 'data_processing', got '{payload2.kind}'"
    print(f"✓ Kind auto-populated: {payload2.kind}")
    
    # Test 3: Explicit kind overrides auto-population
    print("\nTest 3: Explicit kind overrides auto-population...")
    payload3 = JobPayload(
        job_id=uuid4(),
        job_type=JobType.EMAIL_NOTIFICATION,
        kind="custom_kind"
    )
    assert payload3.kind == "custom_kind", f"Expected 'custom_kind', got '{payload3.kind}'"
    print(f"✓ Explicit kind preserved: {payload3.kind}")
    
    # Test 4: Serialization includes kind
    print("\nTest 4: Serialization includes kind...")
    payload_dict = payload1.to_dict()
    assert "kind" in payload_dict, "Kind should be in serialized dict"
    assert payload_dict["kind"] == "email_notification", "Kind should be correct in serialized dict"
    print(f"✓ Serialization includes kind: {payload_dict['kind']}")
    
    print("\n" + "=" * 50)
    print("✅ All Payload Kind tests passed!")


if __name__ == "__main__":
    test_payload_kind_auto_population()

