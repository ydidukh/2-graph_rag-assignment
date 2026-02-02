"""
Logging utilities for node execution progress.
"""
import sys
from functools import wraps
from typing import Callable

from ..state import MRReviewState


def log_node_execution(node_name: str, display_name: str = None):
    """
    Decorator to log node execution progress.
    
    Args:
        node_name: Internal node name
        display_name: Human-readable name (defaults to node_name)
    """
    def decorator(func: Callable[[MRReviewState], dict]) -> Callable[[MRReviewState], dict]:
        @wraps(func)
        def wrapper(state: MRReviewState) -> dict:
            display = display_name or node_name.replace("_", " ").title()
            
            # Log start
            print(f"[→] Executing: {display}", file=sys.stderr)
            sys.stderr.flush()
            
            try:
                # Execute the node
                result = func(state)
                
                # Log completion
                print(f"[✓] Completed: {display}", file=sys.stderr)
                sys.stderr.flush()
                
                return result
            
            except Exception as e:
                # Log error
                print(f"[✗] Failed: {display} - {str(e)}", file=sys.stderr)
                sys.stderr.flush()
                raise
        
        return wrapper
    return decorator
