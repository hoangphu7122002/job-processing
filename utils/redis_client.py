from config.settings import settings
import redis as redis_sync


class NamespacedRedisClient:
    """Redis client with namespace isolation"""
    
    def __init__(self, redis_client, namespace: str = "job"):
        """
        Args:
            redis_client: Base Redis client
            namespace: Namespace prefix for all keys
        """
        self.redis = redis_client
        self.namespace = namespace
    
    def _make_key(self, key: str) -> str:
        """Add namespace prefix to key"""
        return f"{self.namespace}:{key}"
    
    def set(self, key, value, **kwargs):
        """Set with namespace"""
        return self.redis.set(self._make_key(key), value, **kwargs)
    
    def get(self, key):
        """Get with namespace"""
        return self.redis.get(self._make_key(key))
    
    def delete(self, key):
        """Delete with namespace"""
        return self.redis.delete(self._make_key(key))
    
    def exists(self, key):
        """Check existence with namespace"""
        return self.redis.exists(self._make_key(key))
    
    # Delegate other methods as needed
    def __getattr__(self, name):
        """Delegate other Redis methods"""
        return getattr(self.redis, name)


async def get_redis_client():
    """Get async Redis client"""
    # Lazy import to avoid distutils issue in Python 3.12+
    import aioredis
    
    redis = await aioredis.from_url(
        f"redis://{settings.redis.host}:{settings.redis.port}",
        db=settings.redis.db,
        password=settings.redis.password if settings.redis.password else None,
        decode_responses=True
    )
    return redis


def get_redis_client_sync(namespace: str = None):
    """Get synchronous Redis client (optionally with namespace)"""
    client = redis_sync.Redis(
        host=settings.redis.host,
        port=settings.redis.port,
        db=settings.redis.db,
        password=settings.redis.password if settings.redis.password else None,
        decode_responses=True
    )
    
    if namespace:
        return NamespacedRedisClient(client, namespace)
    return client