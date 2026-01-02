"""
Application lifecycle management for worker
Handles startup and shutdown events
"""
import asyncio
import logging
from typing import List, Callable, Optional

logger = logging.getLogger(__name__)


class LifecycleManager:
    """Manages application lifecycle events"""
    
    def __init__(self):
        self.startup_handlers: List[Callable] = []
        self.shutdown_handlers: List[Callable] = []
        self._shutdown_timeout = 30  # seconds
    
    def on_startup(self, handler: Callable):
        """Register startup handler"""
        self.startup_handlers.append(handler)
        return handler
    
    def on_shutdown(self, handler: Callable):
        """Register shutdown handler"""
        self.shutdown_handlers.append(handler)
        return handler
    
    async def startup(self):
        """Execute all startup handlers"""
        logger.info("Starting application lifecycle...")
        
        for handler in self.startup_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler()
                else:
                    handler()
                logger.info(f"Startup handler {handler.__name__} completed")
            except Exception as e:
                logger.error(f"Startup handler {handler.__name__} failed: {e}", exc_info=True)
                raise
        
        logger.info("Application startup complete")
    
    async def shutdown(self):
        """Execute all shutdown handlers"""
        logger.info("Shutting down application lifecycle...")
        
        for handler in reversed(self.shutdown_handlers):  # Reverse order
            try:
                if asyncio.iscoroutinefunction(handler):
                    await asyncio.wait_for(handler(), timeout=self._shutdown_timeout)
                else:
                    handler()
                logger.info(f"Shutdown handler {handler.__name__} completed")
            except asyncio.TimeoutError:
                logger.warning(f"Shutdown handler {handler.__name__} timed out")
            except Exception as e:
                logger.error(f"Shutdown handler {handler.__name__} failed: {e}", exc_info=True)
        
        logger.info("Application shutdown complete")

