"""
Fetch Jira Node

Fetches Jira ticket details if a Jira ID was found.
"""
from ..state import MRReviewState
from ...tools.jira_client import JiraClient


def fetch_jira(state: MRReviewState) -> dict:
    """
    Fetch Jira ticket details.
    
    This node is only called if jira_id is present in state.
    
    Args:
        state: Current workflow state with jira_id
        
    Returns:
        Dict with jira_details, or error
    """
    jira_id = state.get("jira_id")
    
    if not jira_id:
        # This shouldn't happen if routing is correct, but handle gracefully
        return {
            "jira_details": None,
            "node_execution_order": ["fetch_jira"],
        }
    
    try:
        client = JiraClient()
        jira_details = client.get_issue(jira_id)
        
        return {
            "jira_details": jira_details,
            "node_execution_order": ["fetch_jira"],
        }
    
    except Exception as e:
        # Don't fail the whole workflow if Jira fetch fails
        # Just log the error and continue
        return {
            "jira_details": None,
            "errors": [f"Failed to fetch Jira ticket {jira_id}: {str(e)}"],
            "node_execution_order": ["fetch_jira"],
        }
