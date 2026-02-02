"""
Extract Jira ID Node

Extracts Jira ticket ID from MR title or description.
"""
import re
from typing import Optional

from ..state import MRReviewState


def extract_jira(state: MRReviewState) -> dict:
    """
    Extract Jira ticket ID from MR title or description.
    
    Looks for patterns like:
    - PROJ-123
    - [PROJ-123]
    - PROJECT-4567
    
    Args:
        state: Current workflow state with mr_details
        
    Returns:
        Dict with jira_id (or None if not found)
    """
    mr_details = state.get("mr_details")
    
    if not mr_details:
        return {
            "jira_id": None,
            "node_execution_order": ["extract_jira"],
        }
    
    # Try title first, then description
    title = mr_details.title or ""
    description = mr_details.description or ""
    
    # Search in title first (most common location)
    jira_id = _find_jira_id(title)
    
    if not jira_id:
        # Fall back to description
        jira_id = _find_jira_id(description)
    
    return {
        "jira_id": jira_id,
        "node_execution_order": ["extract_jira"],
    }


def _find_jira_id(text: str) -> Optional[str]:
    """
    Find Jira ticket ID in text.
    
    Args:
        text: Text to search
        
    Returns:
        Jira ID if found, None otherwise
    """
    if not text:
        return None
    
    # Pattern matches typical Jira ticket IDs:
    # - 2-10 uppercase letters for project key
    # - Hyphen
    # - 1-6 digits for issue number
    pattern = r"\b([A-Z]{2,10}-\d{1,6})\b"
    
    match = re.search(pattern, text)
    
    if match:
        return match.group(1)
    
    return None
