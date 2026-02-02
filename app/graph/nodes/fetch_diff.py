"""
Fetch Diff Node

Fetches the code diff/changes for the merge request.
"""
from ..state import MRReviewState
from ...tools.gitlab_client import GitLabClient
from ...shared.config import MAX_DIFF_CHARS


def fetch_diff(state: MRReviewState) -> dict:
    """
    Fetch merge request diff and statistics.
    
    Args:
        state: Current workflow state with project_id and mr_iid
        
    Returns:
        Dict with diff_content and mr_stats, or error
    """
    project_id = state.get("project_id", "")
    mr_iid = state.get("mr_iid", 0)
    
    if not project_id or not mr_iid:
        return {
            "errors": ["Missing project_id or mr_iid for fetching diff"],
            "node_execution_order": ["fetch_diff"],
        }
    
    try:
        client = GitLabClient()
        
        # Fetch diff content
        diff_content = client.get_merge_request_changes(project_id, mr_iid)
        original_diff_size = len(diff_content)
        
        # Fetch stats
        mr_stats = client.get_merge_request_stats(project_id, mr_iid)
        
        # Truncate very large diffs to avoid token limits
        diff_truncated = False
        if original_diff_size > MAX_DIFF_CHARS:
            diff_content = diff_content[:MAX_DIFF_CHARS] + "\n\n... [diff truncated due to size] ..."
            diff_truncated = True
        
        return {
            "diff_content": diff_content,
            "diff_truncated": diff_truncated,
            "mr_stats": mr_stats,
            "node_execution_order": ["fetch_diff"],
        }
    
    except Exception as e:
        return {
            "errors": [f"Failed to fetch diff from GitLab: {str(e)}"],
            "node_execution_order": ["fetch_diff"],
        }
