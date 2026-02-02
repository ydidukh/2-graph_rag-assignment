"""
Aggregate Results Node

Collects results from all analysis nodes into a single list.
"""
from ..state import MRReviewState
from ...shared.models import AnalysisResult


def aggregate_results(state: MRReviewState) -> dict:
    """
    Aggregate all analysis results into a single list.
    
    Args:
        state: Current workflow state with individual analysis results
        
    Returns:
        Dict with all_analyses list
    """
    analyses = []
    
    # Collect all analysis results that are present
    analysis_keys = [
        "security_analysis",
        "quality_analysis",
        "complexity_analysis",
        "test_analysis",
        "breaking_changes_analysis",
        "jira_alignment_analysis",
    ]
    
    for key in analysis_keys:
        analysis = state.get(key)
        if analysis is not None:
            analyses.append(analysis)
    
    return {
        "all_analyses": analyses,
        "node_execution_order": ["aggregate_results"],
    }
