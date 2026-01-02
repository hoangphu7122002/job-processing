"""
Processor registry for dynamic processor registration
"""
import logging
from typing import List, Dict, Type
from processor.base_processor import BaseJobProcessor

logger = logging.getLogger(__name__)


class ProcessorRegistry:
    """Registry for job processors"""
    
    def __init__(self):
        self._processors: Dict[str, Type[BaseJobProcessor]] = {}
        self._instances: List[BaseJobProcessor] = []
    
    def register(self, processor_class: Type[BaseJobProcessor]):
        """Register a processor class"""
        # Get kind from processor (would need to instantiate or use class attribute)
        # For now, store by class name
        self._processors[processor_class.__name__] = processor_class
        logger.info(f"Registered processor: {processor_class.__name__}")
        return processor_class
    
    def create_instances(self, **kwargs) -> List[BaseJobProcessor]:
        """
        Create instances of all registered processors
        
        Args:
            **kwargs: Arguments to pass to processor constructors
        
        Returns:
            List of processor instances
        """
        instances = []
        for processor_class in self._processors.values():
            try:
                instance = processor_class(**kwargs)
                instances.append(instance)
            except Exception as e:
                logger.error(f"Failed to create processor {processor_class.__name__}: {e}")
        
        self._instances = instances
        return instances
    
    def get_by_kind(self, kind: str) -> BaseJobProcessor:
        """Get processor instance by kind"""
        for processor in self._instances:
            if processor.kind == kind:
                return processor
        return None
    
    def get_all(self) -> List[BaseJobProcessor]:
        """Get all processor instances"""
        return self._instances


# Global registry instance
registry = ProcessorRegistry()

# Decorator for easy registration
def register_processor(processor_class: Type[BaseJobProcessor]):
    """Decorator to register a processor"""
    return registry.register(processor_class)

