"""
Fetch MR Node

Fetches merge request details from GitLab API.
"""
from ..state import MRReviewState
from ...tools.gitlab_client import GitLabClient


def fetch_mr(state: MRReviewState) -> dict:
    """
    Fetch merge request details from GitLab.
    
    Args:
        state: Current workflow state with project_id and mr_iid
        
    Returns:
        Dict with mr_details, or error
    """
    project_id = state.get("project_id", "")
    mr_iid = state.get("mr_iid", 0)
    
    if not project_id or not mr_iid:
        return {
            "errors": ["Missing project_id or mr_iid - URL parsing may have failed"],
            "node_execution_order": ["fetch_mr"],
        }
    
    try:
        client = GitLabClient()
        mr_details = client.get_merge_request(project_id, mr_iid)
        
        return {
            "mr_details": mr_details,
            "node_execution_order": ["fetch_mr"],
        }
    
    except Exception as e:
        return {
            "errors": [f"Failed to fetch MR from GitLab: {str(e)}"],
            "node_execution_order": ["fetch_mr"],
        }
