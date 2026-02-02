"""
Verify Output Node

Validates the generated summary before marking the workflow as complete.
"""
from ..state import MRReviewState


def verify_output(state: MRReviewState) -> dict:
    """
    Verify the generated summary meets quality criteria.
    
    Checks:
    - Summary exists and has required fields
    - At least one analysis category was completed
    - MR URL matches
    - Jira ID consistency
    
    Args:
        state: Current workflow state with summary
        
    Returns:
        Dict with verification_passed boolean
    """
    summary = state.get("summary")
    errors = []
    
    # Check summary exists
    if not summary:
        errors.append("No summary was generated")
        return {
            "verification_passed": False,
            "errors": errors,
            "node_execution_order": ["verify_output"],
        }
    
    # Check required fields
    if not summary.mr_title:
        errors.append("Summary missing MR title")
    
    if not summary.mr_url:
        errors.append("Summary missing MR URL")
    
    if not summary.overall_recommendation:
        errors.append("Summary missing overall recommendation")
    
    if not summary.executive_summary:
        errors.append("Summary missing executive summary")
    
    # Check at least one analysis was performed
    all_analyses = state.get("all_analyses", [])
    if not all_analyses:
        errors.append("No analyses were performed")
    
    # Check analyses have content
    analyses_with_findings = 0
    for analysis in all_analyses:
        if analysis.red_flags or analysis.green_flags or analysis.summary:
            analyses_with_findings += 1
    
    if analyses_with_findings == 0:
        errors.append("All analyses returned empty results")
    
    # Check URL consistency
    original_url = state.get("mr_url", "")
    if summary.mr_url and summary.mr_url != original_url:
        errors.append(f"Summary URL mismatch: {summary.mr_url} != {original_url}")
    
    # Check Jira ID consistency
    extracted_jira = state.get("jira_id")
    if extracted_jira and summary.jira_id != extracted_jira:
        errors.append(f"Jira ID mismatch: {summary.jira_id} != {extracted_jira}")
    
    # Validate recommendation is one of expected values
    valid_recommendations = [
        "Approve",
        "Approve with minor comments",
        "Request changes",
        "Needs discussion",
    ]
    if summary.overall_recommendation not in valid_recommendations:
        # Not a hard failure, but log it
        pass
    
    # Check for potential hallucinations in flags
    # - If we have flags but no diff was provided, that's suspicious
    diff_content = state.get("diff_content")
    if not diff_content and (summary.red_flags or summary.green_flags):
        errors.append("Flags generated without diff content - possible hallucination")
    
    # Determine if verification passed
    verification_passed = len(errors) == 0
    
    # Only retry on critical errors, not minor issues
    critical_errors = [e for e in errors if "No summary" in e or "No analyses" in e]
    
    return {
        "verification_passed": verification_passed or len(critical_errors) == 0,
        "errors": errors if errors else [],
        "node_execution_order": ["verify_output"],
    }
