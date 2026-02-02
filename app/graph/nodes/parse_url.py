"""
Parse URL Node

Extracts project ID and MR IID from a GitLab MR URL.
"""
import re
from typing import Optional
from urllib.parse import urlparse

from ..state import MRReviewState


def parse_url(state: MRReviewState) -> dict:
    """
    Parse GitLab MR URL to extract project_id and mr_iid.
    
    Supports URLs like:
    - https://gitlab.com/group/project/-/merge_requests/123
    - https://gitlab.com/group/subgroup/project/-/merge_requests/456
    - https://gitlab.example.com/namespace/project/-/merge_requests/789
    
    Args:
        state: Current workflow state with mr_url
        
    Returns:
        Dict with project_id and mr_iid, or error
    """
    mr_url = state.get("mr_url", "")
    
    if not mr_url:
        return {
            "errors": ["No MR URL provided"],
            "node_execution_order": ["parse_url"],
        }
    
    result = _parse_gitlab_mr_url(mr_url)
    
    if result is None:
        return {
            "errors": [f"Invalid GitLab MR URL format: {mr_url}"],
            "node_execution_order": ["parse_url"],
        }
    
    project_id, mr_iid = result
    
    return {
        "project_id": project_id,
        "mr_iid": mr_iid,
        "node_execution_order": ["parse_url"],
    }


def _parse_gitlab_mr_url(url: str) -> Optional[tuple[str, int]]:
    """
    Parse a GitLab MR URL.
    
    Args:
        url: Full GitLab MR URL
        
    Returns:
        Tuple of (project_id, mr_iid) or None if invalid
    """
    try:
        parsed = urlparse(url)
        path = parsed.path
        
        # Pattern: /group/project/-/merge_requests/123
        # or: /group/subgroup/project/-/merge_requests/123
        pattern = r"^/(.+?)/-/merge_requests/(\d+)/?$"
        match = re.match(pattern, path)
        
        if match:
            project_path = match.group(1)
            mr_iid = int(match.group(2))
            return (project_path, mr_iid)
        
        return None
    
    except Exception:
        return None
