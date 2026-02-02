"""
Generate Summary Node

Creates the final review summary with red/green flags from all analyses.
"""
import json
from langchain_core.messages import HumanMessage, SystemMessage

from ..state import MRReviewState
from ...shared.ai import get_chat_model
from ...shared.config import MAX_DIFF_CHARS
from ...shared.models import (
    ReviewSummary,
    ReviewFlag,
    FlagType,
    Severity,
    AnalysisResult,
)


def generate_summary(state: MRReviewState) -> dict:
    """
    Generate final review summary from aggregated analyses.
    
    Args:
        state: Current workflow state with all_analyses
        
    Returns:
        Dict with summary and incremented retry_count
    """
    all_analyses = state.get("all_analyses", []) or []
    mr_details = state.get("mr_details")
    jira_details = state.get("jira_details")
    mr_stats = state.get("mr_stats") or {}
    mr_url = state.get("mr_url", "")
    retry_count = state.get("retry_count", 0)
    diff_truncated = state.get("diff_truncated", False)
    
    # Build the summary from analyses
    red_flags = []
    green_flags = []
    
    # Add warning flag if diff was truncated
    if diff_truncated:
        red_flags.append(ReviewFlag(
            flag_type=FlagType.RED,
            category="system",
            title="Diff Truncation Warning",
            description=f"⚠️ WARNING: The merge request diff exceeded the size limit ({MAX_DIFF_CHARS:,} characters) and was truncated. Analysis results may not be accurate as only a portion of the changes were reviewed. Consider reviewing the full diff manually.",
            severity=Severity.WARNING,
        ))
    
    for analysis in all_analyses:
        if not isinstance(analysis, AnalysisResult):
            continue
        
        # Convert analysis findings to review flags
        for rf in analysis.red_flags:
            red_flags.append(ReviewFlag(
                flag_type=FlagType.RED,
                category=analysis.category,
                title=_create_flag_title(rf.description),
                description=rf.description,
                severity=rf.severity,
            ))
        
        for gf in analysis.green_flags:
            green_flags.append(ReviewFlag(
                flag_type=FlagType.GREEN,
                category=analysis.category,
                title=_create_flag_title(gf.description),
                description=gf.description,
                severity=None,
            ))
    
    # Sort flags by severity (critical first for red flags)
    red_flags.sort(key=lambda f: (
        0 if f.severity == Severity.CRITICAL else 
        1 if f.severity == Severity.WARNING else 2
    ))
    
    # Extract Jira alignment status
    jira_alignment_status = None
    jira_alignment_explanation = None
    jira_alignment_analysis = state.get("jira_alignment_analysis")
    
    if jira_alignment_analysis and isinstance(jira_alignment_analysis, AnalysisResult):
        alignment_summary = jira_alignment_analysis.summary
        if alignment_summary:
            # Parse the summary to extract MATCHES/DOES NOT MATCH status
            if "MATCHES:" in alignment_summary:
                jira_alignment_status = "MATCHES"
                # Extract explanation after MATCHES:
                parts = alignment_summary.split("MATCHES:", 1)
                if len(parts) > 1:
                    jira_alignment_explanation = parts[1].strip()
                    # Remove leading colon if present
                    if jira_alignment_explanation.startswith(":"):
                        jira_alignment_explanation = jira_alignment_explanation[1:].strip()
            elif "DOES NOT MATCH:" in alignment_summary :
                jira_alignment_status = "DOES NOT MATCH"
                # Extract explanation after DOES NOT MATCH:
                parts = alignment_summary.split("DOES NOT MATCH:", 1)
                if len(parts) > 1:
                    jira_alignment_explanation = parts[1].strip()
                    # Remove leading colon if present
                    if jira_alignment_explanation.startswith(":"):
                        jira_alignment_explanation = jira_alignment_explanation[1:].strip()
            
            # If we couldn't parse it, use the full summary as explanation
            if not jira_alignment_explanation:
                jira_alignment_explanation = alignment_summary
    
    # Generate overall recommendation and executive summary using LLM
    recommendation, exec_summary = _generate_recommendation_and_summary(
        red_flags, green_flags, all_analyses, mr_details, jira_details, diff_truncated
    )
    
    # Build the final summary
    summary = ReviewSummary(
        mr_title=mr_details.title if mr_details else "Unknown",
        mr_url=mr_url,
        jira_id=state.get("jira_id"),
        jira_summary=jira_details.summary if jira_details else None,
        jira_alignment_status=jira_alignment_status,
        jira_alignment_explanation=jira_alignment_explanation,
        red_flags=red_flags,
        green_flags=green_flags,
        overall_recommendation=recommendation,
        executive_summary=exec_summary,
        files_changed=mr_stats.get("files_changed", 0),
        lines_added=mr_stats.get("lines_added", 0),
        lines_removed=mr_stats.get("lines_removed", 0),
    )
    
    return {
        "summary": summary,
        "retry_count": retry_count + 1,
        "node_execution_order": ["generate_summary"],
    }


def _create_flag_title(description: str) -> str:
    """Create a short title from a description."""
    # Take first sentence or first 50 chars
    if "." in description[:60]:
        return description.split(".")[0]
    return description[:50] + "..." if len(description) > 50 else description


def _generate_recommendation_and_summary(
    red_flags: list[ReviewFlag],
    green_flags: list[ReviewFlag],
    analyses: list[AnalysisResult],
    mr_details,
    jira_details,
    diff_truncated: bool = False,
) -> tuple[str, str]:
    """
    Use LLM to generate overall recommendation and executive summary.
    
    Returns:
        Tuple of (recommendation, executive_summary)
    """
    # Count severities
    critical_count = sum(1 for f in red_flags if f.severity == Severity.CRITICAL)
    warning_count = sum(1 for f in red_flags if f.severity == Severity.WARNING)
    
    # Build context for LLM
    context_parts = []
    
    if mr_details:
        context_parts.append(f"MR Title: {mr_details.title}")
        if mr_details.description:
            context_parts.append(f"MR Description: {mr_details.description[:300]}")
    
    if jira_details:
        context_parts.append(f"Jira Ticket: {jira_details.key} - {jira_details.summary}")
        context_parts.append(f"Jira Type: {jira_details.issue_type}")
    
    # Summarize findings
    context_parts.append(f"\nTotal Red Flags: {len(red_flags)} ({critical_count} critical, {warning_count} warnings)")
    context_parts.append(f"Total Green Flags: {len(green_flags)}")
    
    # Add truncation warning if applicable
    if diff_truncated:
        context_parts.append(f"\n⚠️ IMPORTANT: The diff was truncated at {MAX_DIFF_CHARS:,} characters. Analysis may be incomplete.")
    
    # Add analysis summaries
    context_parts.append("\nAnalysis Summaries:")
    for analysis in analyses:
        if isinstance(analysis, AnalysisResult) and analysis.summary:
            context_parts.append(f"- {analysis.category}: {analysis.summary}")
    
    context = "\n".join(context_parts)
    
    system_prompt = """You are a code review summarizer. Based on the analysis results, provide:
1. An overall recommendation (one of: "Approve", "Approve with minor comments", "Request changes", "Needs discussion")
2. A brief executive summary (2-3 sentences) explaining the MR and key findings

Respond in JSON format:
{
    "recommendation": "your recommendation",
    "executive_summary": "your summary"
}"""

    user_message = f"""Based on these analysis results, provide your recommendation and summary:

{context}

Respond with valid JSON only."""

    try:
        model = get_chat_model(temperature=0.0)
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message),
        ]
        
        response = model.invoke(messages)
        content = response.content.strip()
        
        # Parse JSON response
        if content.startswith("```"):
            lines = content.split("\n")
            content = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
        
        data = json.loads(content)
        
        return (
            data.get("recommendation", "Needs discussion"),
            data.get("executive_summary", "Analysis complete. Please review the flags above."),
        )
    
    except Exception as e:
        # Fallback to rule-based recommendation
        if critical_count > 0:
            recommendation = "Request changes"
        elif warning_count > 2:
            recommendation = "Approve with minor comments"
        elif warning_count > 0:
            recommendation = "Approve with minor comments"
        else:
            recommendation = "Approve"
        
        return (
            recommendation,
            f"MR analysis complete with {len(red_flags)} issues found and {len(green_flags)} positive observations.",
        )
