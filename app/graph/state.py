"""
Graph State Definition

Defines the state schema that flows through the LangGraph workflow.
"""
from typing import TypedDict, Optional, Annotated
from operator import add

from ..shared.models import MRDetails, JiraDetails, AnalysisResult, ReviewSummary


class MRReviewState(TypedDict, total=False):
    """
    State for the MR Review workflow.
    
    This state is passed between all nodes in the graph and accumulates
    data as the workflow progresses.
    """
    # Input
    mr_url: str
    
    # Parsed URL components
    project_id: str
    mr_iid: int
    
    # Fetched MR data
    mr_details: Optional[MRDetails]
    mr_stats: Optional[dict]  # files_changed, lines_added, lines_removed
    
    # Jira integration
    jira_id: Optional[str]
    jira_details: Optional[JiraDetails]
    
    # Raw diff content
    diff_content: Optional[str]
    diff_truncated: bool  # True if diff was truncated due to size limit
    
    # Analysis results from each category
    security_analysis: Optional[AnalysisResult]
    quality_analysis: Optional[AnalysisResult]
    complexity_analysis: Optional[AnalysisResult]
    test_analysis: Optional[AnalysisResult]
    breaking_changes_analysis: Optional[AnalysisResult]
    jira_alignment_analysis: Optional[AnalysisResult]
    
    # Aggregated analysis
    all_analyses: Optional[list[AnalysisResult]]
    
    # Final output
    summary: Optional[ReviewSummary]
    
    # Control flow
    errors: Annotated[list[str], add]  # Accumulates errors
    retry_count: int
    verification_passed: bool
    
    # Metadata for evaluation
    node_execution_order: Annotated[list[str], add]  # Tracks which nodes ran


def create_initial_state(mr_url: str) -> MRReviewState:
    """
    Create the initial state for the workflow.
    
    Args:
        mr_url: GitLab MR URL to review
        
    Returns:
        Initial MRReviewState
    """
    return MRReviewState(
        mr_url=mr_url,
        project_id="",
        mr_iid=0,
        mr_details=None,
        mr_stats=None,
        jira_id=None,
        jira_details=None,
        diff_content=None,
        diff_truncated=False,
        security_analysis=None,
        quality_analysis=None,
        complexity_analysis=None,
        test_analysis=None,
        breaking_changes_analysis=None,
        jira_alignment_analysis=None,
        all_analyses=None,
        summary=None,
        errors=[],
        retry_count=0,
        verification_passed=False,
        node_execution_order=[],
    )
