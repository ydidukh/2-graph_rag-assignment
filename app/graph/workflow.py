"""
Workflow Definition

Constructs the LangGraph workflow for MR review.
"""
from langgraph.graph import StateGraph, END, START

from .state import MRReviewState
from .nodes import (
    parse_url,
    fetch_mr,
    extract_jira,
    fetch_jira,
    fetch_diff,
    analyze_security,
    analyze_quality,
    analyze_complexity,
    analyze_tests,
    analyze_breaking_changes,
    analyze_jira_alignment,
    aggregate_results,
    generate_summary,
    verify_output,
)
# from .nodes.logging import log_node_execution


def should_fetch_jira(state: MRReviewState) -> str:
    """
    Conditional edge: decide whether to fetch Jira details.
    
    Args:
        state: Current workflow state
        
    Returns:
        "fetch_jira" if Jira ID found, "fetch_diff" otherwise
    """
    jira_id = state.get("jira_id")
    return "fetch_jira" if jira_id else "fetch_diff"


def should_retry_or_end(state: MRReviewState) -> str:
    """
    Conditional edge: decide whether to retry or end.
    
    Args:
        state: Current workflow state
        
    Returns:
        "end" if verification passed or max retries reached,
        "generate_summary" to retry
    """
    verification_passed = state.get("verification_passed", False)
    retry_count = state.get("retry_count", 0)
    
    if verification_passed:
        return "end"
    
    # Allow up to 3 retries
    if retry_count < 3:
        return "generate_summary"
    
    return "error_end"


def create_mr_review_graph() -> StateGraph:
    """
    Create the MR review workflow graph.
    
    The graph has the following structure:
    
    1. Parse URL -> Fetch MR -> Extract Jira ID
    2. Branch: If Jira ID found -> Fetch Jira -> Fetch Diff
              Else -> Fetch Diff directly
    3. Sequential Analysis (6 analyzers run in sequence)
    4. Aggregate Results -> Generate Summary -> Verify
    5. Branch: If verification passed -> END
              Else if retry < 3 -> Generate Summary (retry)
              Else -> Error END
    
    Returns:
        Compiled StateGraph
    """
    # Create the graph
    workflow = StateGraph(MRReviewState)
    
    # Add nodes - Data Collection (with logging)
    workflow.add_node("parse_url", parse_url)
    workflow.add_node("fetch_mr", fetch_mr)
    workflow.add_node("extract_jira", extract_jira)
    workflow.add_node("fetch_jira", fetch_jira)
    workflow.add_node("fetch_diff", fetch_diff)
    
    # Add nodes - Analysis (run sequentially, with logging)
    workflow.add_node("analyze_security", analyze_security)
    workflow.add_node("analyze_quality", analyze_quality)
    workflow.add_node("analyze_complexity", analyze_complexity)
    workflow.add_node("analyze_tests", analyze_tests)
    workflow.add_node("analyze_breaking_changes", analyze_breaking_changes)
    workflow.add_node("analyze_jira_alignment", analyze_jira_alignment)
    
    # Add nodes - Output (with logging)
    workflow.add_node("aggregate_results", aggregate_results)
    workflow.add_node("generate_summary", generate_summary)
    workflow.add_node("verify_output", verify_output)
    
    # Add edges - Linear flow for data collection
    workflow.add_edge(START, "parse_url")
    workflow.add_edge("parse_url", "fetch_mr")
    workflow.add_edge("fetch_mr", "extract_jira")
    
    # Add conditional edge - Jira branching
    workflow.add_conditional_edges(
        "extract_jira",
        should_fetch_jira,
        {
            "fetch_jira": "fetch_jira",
            "fetch_diff": "fetch_diff",
        }
    )
    workflow.add_edge("fetch_jira", "fetch_diff")
    
    # Add edges - Analysis chain (run sequentially)
    workflow.add_edge("fetch_diff", "analyze_security")
    workflow.add_edge("analyze_security", "analyze_quality")
    workflow.add_edge("analyze_quality", "analyze_complexity")
    workflow.add_edge("analyze_complexity", "analyze_tests")
    workflow.add_edge("analyze_tests", "analyze_breaking_changes")
    workflow.add_edge("analyze_breaking_changes", "analyze_jira_alignment")
    
    # Add edges - Output generation
    workflow.add_edge("analyze_jira_alignment", "aggregate_results")
    workflow.add_edge("aggregate_results", "generate_summary")
    workflow.add_edge("generate_summary", "verify_output")
    
    # Add conditional edge - Retry loop
    workflow.add_conditional_edges(
        "verify_output",
        should_retry_or_end,
        {
            "end": END,
            "generate_summary": "generate_summary",
            "error_end": END,
        }
    )
    
    # Compile and return
    return workflow.compile()
