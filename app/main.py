"""
Main Entry Point

CLI and programmatic interface for running MR reviews.
"""
import argparse
import json
import sys
from typing import Optional

from .graph import create_mr_review_graph, MRReviewState
from .graph.state import create_initial_state
from .shared.models import ReviewSummary, ReviewFlag, FlagType, Severity
from .shared.tracing import configure_tracing, flush_traces
from .shared.config import TRACING_ENABLED, APPLICATIONINSIGHTS_CONNECTION_STRING

# Tracing Setup
if TRACING_ENABLED:
    configure_tracing(service_name="2-graph_rag-assignment")


def run_review(mr_url: str) -> dict:
    """
    Run a full MR review for the given URL.
    
    Args:
        mr_url: GitLab MR URL to review
        
    Returns:
        Final state dict with review results
    """
    # Create the graph
    graph = create_mr_review_graph()
    
    # Create initial state
    initial_state = create_initial_state(mr_url)
    
    # Run the graph
    final_state = graph.invoke(initial_state)
    
    return final_state


def format_summary_text(summary: ReviewSummary) -> str:
    """
    Format review summary as readable text.
    
    Args:
        summary: ReviewSummary to format
        
    Returns:
        Formatted text string
    """
    lines = []
    
    # Header
    lines.append("=" * 70)
    lines.append("MR REVIEW SUMMARY")
    lines.append("=" * 70)
    lines.append("")
    
    # MR Info
    lines.append(f"Title: {summary.mr_title}")
    lines.append(f"URL: {summary.mr_url}")
    
    if summary.jira_id:
        lines.append(f"Jira: {summary.jira_id} - {summary.jira_summary or 'N/A'}")
    
    lines.append(f"Changes: {summary.files_changed} files, +{summary.lines_added}/-{summary.lines_removed} lines")
    lines.append("")
    
    # Jira Alignment Status
    if summary.jira_alignment_status:
        lines.append("-" * 70)
        lines.append("JIRA ALIGNMENT")
        lines.append("-" * 70)
        if summary.jira_alignment_status == "MATCHES":
            lines.append("MATCHES: The MR implementation matches the Jira ticket description and acceptance criteria.")
        elif summary.jira_alignment_status == "DOES NOT MATCH":
            lines.append("DOES NOT MATCH: The MR implementation does not match the Jira ticket description/acceptance criteria.")
        
        if summary.jira_alignment_explanation:
            lines.append("")
            lines.append("Explanation:")
            lines.append(summary.jira_alignment_explanation)
        lines.append("")
    
    # Executive Summary
    lines.append("-" * 70)
    lines.append("EXECUTIVE SUMMARY")
    lines.append("-" * 70)
    lines.append(summary.executive_summary)
    lines.append("")
    
    # Recommendation
    lines.append(f"RECOMMENDATION: {summary.overall_recommendation}")
    lines.append("")
    
    # Red Flags
    if summary.red_flags:
        lines.append("-" * 70)
        lines.append(f"RED FLAGS ({len(summary.red_flags)})")
        lines.append("-" * 70)
        
        for i, flag in enumerate(summary.red_flags, 1):
            severity_icon = "🔴" if flag.severity == Severity.CRITICAL else "🟠" if flag.severity == Severity.WARNING else "🟡"
            lines.append(f"{i}. [{flag.category}] {severity_icon} {flag.title}")
            lines.append(f"   {flag.description}")
            lines.append("")
    
    # Green Flags
    if summary.green_flags:
        lines.append("-" * 70)
        lines.append(f"GREEN FLAGS ({len(summary.green_flags)})")
        lines.append("-" * 70)
        
        for i, flag in enumerate(summary.green_flags, 1):
            lines.append(f"{i}. [{flag.category}] 🟢 {flag.title}")
            lines.append(f"   {flag.description}")
            lines.append("")
    
    lines.append("=" * 70)
    
    return "\n".join(lines)


def format_summary_json(summary: ReviewSummary) -> str:
    """
    Format review summary as JSON.
    
    Args:
        summary: ReviewSummary to format
        
    Returns:
        JSON string
    """
    def flag_to_dict(flag: ReviewFlag) -> dict:
        return {
            "flag_type": flag.flag_type.value,
            "category": flag.category,
            "title": flag.title,
            "description": flag.description,
            "severity": flag.severity.value if flag.severity else None,
        }
    
    data = {
        "mr_title": summary.mr_title,
        "mr_url": summary.mr_url,
        "jira_id": summary.jira_id,
        "jira_summary": summary.jira_summary,
        "jira_alignment_status": summary.jira_alignment_status,
        "jira_alignment_explanation": summary.jira_alignment_explanation,
        "overall_recommendation": summary.overall_recommendation,
        "executive_summary": summary.executive_summary,
        "files_changed": summary.files_changed,
        "lines_added": summary.lines_added,
        "lines_removed": summary.lines_removed,
        "red_flags": [flag_to_dict(f) for f in summary.red_flags],
        "green_flags": [flag_to_dict(f) for f in summary.green_flags],
    }
    
    return json.dumps(data, indent=2)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="GitLab MR Review Assistant - Automated code review using AI"
    )
    
    parser.add_argument(
        "mr_url",
        help="GitLab Merge Request URL to review"
    )
    
    parser.add_argument(
        "--format", "-f",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)"
    )
    
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Show detailed execution information"
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        print(f"Reviewing MR: {args.mr_url}")
        print("Running analysis...")
        print("")
    
    try:
        # Run the review
        final_state = run_review(args.mr_url)
        
        # Check for errors
        errors = final_state.get("errors", [])
        if errors and args.verbose:
            print("Warnings/Errors encountered:")
            for error in errors:
                print(f"  - {error}")
            print("")
        
        # Get the summary
        summary = final_state.get("summary")
        
        if not summary:
            print("Error: No summary generated", file=sys.stderr)
            if errors:
                print("Errors:", file=sys.stderr)
                for error in errors:
                    print(f"  - {error}", file=sys.stderr)
            sys.exit(1)
        
        # Output the result
        if args.format == "json":
            print(format_summary_json(summary))
        else:
            print(format_summary_text(summary))
        
        # Show node execution order if verbose
        if args.verbose:
            print("")
            print("Node execution order:")
            for node in final_state.get("node_execution_order", []):
                print(f"  - {node}")
    
    except KeyboardInterrupt:
        print("\nReview cancelled", file=sys.stderr)
        flush_traces()
        sys.exit(130)
    
    except Exception as e:
        print(f"Error running review: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        flush_traces()
        sys.exit(1)
    
    finally:
        # Flush traces before exit
        flush_traces()


if __name__ == "__main__":
    main()
