from redis import Redis
from redis.lock import Lock
from typing import Optional
from uuid import UUID

class DistributedLock:
    """Wrapper for Redis distributed locks"""
    
    def __init__(self, redis_client: Redis, key: str, timeout: int = 30):
        self.redis = redis_client
        self.key = key
        self.timeout = timeout
        self.lock: Optional[Lock] = None
    
    def __enter__(self):
        self.lock = Lock(self.redis, self.key, timeout=self.timeout)
        self.lock.acquire()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.lock:
            self.lock.release()
        return False


def acquire_lock(redis_client: Redis, key: str, timeout: int = 30) -> DistributedLock:
    """Helper function to acquire a distributed lock"""
    return DistributedLock(redis_client, key, timeout)
