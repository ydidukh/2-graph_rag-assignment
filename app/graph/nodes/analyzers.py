"""
Analysis Nodes

LLM-powered analysis nodes for different aspects of code review.
Each analyzer focuses on a specific category and returns structured findings.
"""
import json
from typing import Optional
from langchain_core.messages import HumanMessage, SystemMessage

from ..state import MRReviewState
from ...shared.ai import get_chat_model
from ...shared.models import AnalysisResult, AnalysisFinding, Severity


# Shared analysis function
def _run_analysis(
    state: MRReviewState,
    category: str,
    system_prompt: str,
    node_name: str,
) -> dict:
    """
    Run LLM analysis for a specific category.
    
    Args:
        state: Current workflow state
        category: Analysis category name
        system_prompt: System prompt for the analysis
        node_name: Name of this node for tracking
        
    Returns:
        Dict with analysis result or error
    """
    diff_content = state.get("diff_content")
    mr_details = state.get("mr_details")
    
    if not diff_content:
        return {
            f"{category}_analysis": AnalysisResult(
                category=category,
                red_flags=[],
                green_flags=[],
                summary="No diff content available for analysis",
                confidence=0.0,
            ),
            "node_execution_order": [node_name],
        }
    
    # Build context
    context_parts = []
    
    if mr_details:
        context_parts.append(f"MR Title: {mr_details.title}")
        if mr_details.description:
            context_parts.append(f"MR Description: {mr_details.description[:500]}")
    
    context = "\n".join(context_parts) if context_parts else "No additional context"
    
    # Build the user message
    user_message = f"""Analyze the following merge request diff for {category} issues.

## Context
{context}

## Code Changes (Diff)
{diff_content}

## Instructions
Analyze the code changes and provide your findings in the following JSON format:
{{
    "red_flags": [
        {{
            "description": "Description of the issue",
            "severity": "critical|warning|info",
            "file_path": "path/to/file.py",
            "line_numbers": "10-15",
            "code_snippet": "relevant code",
            "suggestion": "How to fix it"
        }}
    ],
    "green_flags": [
        {{
            "description": "Positive observation",
            "severity": "info",
            "file_path": "path/to/file.py",
            "line_numbers": "20-25",
            "code_snippet": "good code example",
            "suggestion": null
        }}
    ],
    "summary": "Brief summary of your analysis",
    "confidence": 0.85
}}

Important:
- Only include findings that are directly evidenced in the diff
- Be specific with file paths and line numbers from the diff
- severity must be one of: critical, warning, info
- confidence should be between 0.0 and 1.0
- Return valid JSON only, no additional text
"""
    
    try:
        model = get_chat_model(temperature=0.0)
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message),
        ]
        
        response = model.invoke(messages)
        result = _parse_analysis_response(response.content, category)
        
        return {
            f"{category}_analysis": result,
            "node_execution_order": [node_name],
        }
    
    except Exception as e:
        return {
            f"{category}_analysis": AnalysisResult(
                category=category,
                red_flags=[],
                green_flags=[],
                summary=f"Analysis failed: {str(e)}",
                confidence=0.0,
            ),
            "errors": [f"{category} analysis failed: {str(e)}"],
            "node_execution_order": [node_name],
        }


def _parse_analysis_response(content: str, category: str) -> AnalysisResult:
    """Parse LLM response into AnalysisResult."""
    try:
        # Try to extract JSON from the response
        # Handle cases where LLM might wrap in markdown code blocks
        content = content.strip()
        if content.startswith("```"):
            # Remove markdown code block
            lines = content.split("\n")
            content = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
        
        data = json.loads(content)
        
        red_flags = []
        for rf in data.get("red_flags", []):
            red_flags.append(AnalysisFinding(
                description=rf.get("description", ""),
                severity=Severity(rf.get("severity", "warning")),
                file_path=rf.get("file_path"),
                line_numbers=rf.get("line_numbers"),
                code_snippet=rf.get("code_snippet"),
                suggestion=rf.get("suggestion"),
            ))
        
        green_flags = []
        for gf in data.get("green_flags", []):
            green_flags.append(AnalysisFinding(
                description=gf.get("description", ""),
                severity=Severity(gf.get("severity", "info")),
                file_path=gf.get("file_path"),
                line_numbers=gf.get("line_numbers"),
                code_snippet=gf.get("code_snippet"),
                suggestion=gf.get("suggestion"),
            ))
        
        return AnalysisResult(
            category=category,
            red_flags=red_flags,
            green_flags=green_flags,
            summary=data.get("summary", ""),
            confidence=float(data.get("confidence", 0.5)),
        )
    
    except (json.JSONDecodeError, KeyError, ValueError) as e:
        # Return empty result if parsing fails
        return AnalysisResult(
            category=category,
            red_flags=[],
            green_flags=[],
            summary=f"Failed to parse analysis: {str(e)}",
            confidence=0.0,
        )


# Individual analysis nodes

def analyze_security(state: MRReviewState) -> dict:
    """
    Analyze code changes for security vulnerabilities.
    
    Looks for:
    - SQL injection vulnerabilities
    - XSS vulnerabilities
    - Hardcoded secrets/credentials
    - Insecure cryptography
    - Authentication/authorization issues
    - Input validation problems
    - Unsafe deserialization
    """
    system_prompt = """You are a security-focused code reviewer. Your job is to identify security vulnerabilities in code changes.

Focus on:
- SQL injection risks (unsanitized queries, string concatenation in SQL)
- Cross-site scripting (XSS) vulnerabilities
- Hardcoded secrets, API keys, passwords, or tokens
- Insecure cryptographic practices (weak algorithms, hardcoded IVs)
- Authentication and authorization bypasses
- Missing input validation or sanitization
- Unsafe deserialization
- Path traversal vulnerabilities
- Command injection risks
- SSRF (Server-Side Request Forgery) possibilities

Be precise and only flag issues you can clearly see in the diff. Avoid false positives.
If the code looks secure, acknowledge that with green flags."""
    
    return _run_analysis(state, "security", system_prompt, "analyze_security")


def analyze_quality(state: MRReviewState) -> dict:
    """
    Analyze code changes for code quality and best practices.
    
    Looks for:
    - Code style issues
    - Naming conventions
    - DRY violations
    - SOLID principle violations
    - Error handling
    - Documentation
    """
    system_prompt = """You are a code quality reviewer. Your job is to identify code quality issues and best practice violations.

Focus on:
- Poor naming conventions (unclear variable/function names)
- DRY violations (duplicated code)
- Functions/methods that are too long or do too many things
- Missing or inadequate error handling
- Inconsistent code style
- Missing documentation for complex logic
- Magic numbers or strings without explanation
- Dead code or unused imports
- Overly complex conditionals
- Missing type hints (for Python) or type annotations

Acknowledge good practices with green flags (good naming, clean structure, proper documentation)."""
    
    return _run_analysis(state, "quality", system_prompt, "analyze_quality")


def analyze_complexity(state: MRReviewState) -> dict:
    """
    Analyze code changes for complexity issues.
    
    Looks for:
    - High cyclomatic complexity
    - Deep nesting
    - Long methods/functions
    - Complex conditionals
    - Architectural complexity
    """
    system_prompt = """You are a complexity analyst. Your job is to identify overly complex code that may be hard to maintain.

Focus on:
- High cyclomatic complexity (many branches/loops)
- Deep nesting levels (more than 3-4 levels)
- Long methods or functions (50+ lines)
- Complex boolean expressions
- Too many parameters in functions
- God classes or functions doing too much
- Tight coupling between components
- Circular dependencies
- Complex inheritance hierarchies

Acknowledge simple, clean designs with green flags."""
    
    return _run_analysis(state, "complexity", system_prompt, "analyze_complexity")


def analyze_tests(state: MRReviewState) -> dict:
    """
    Analyze code changes for test coverage concerns.
    
    Looks for:
    - Missing tests for new functionality
    - Test quality issues
    - Edge cases not covered
    - Brittle tests
    """
    system_prompt = """You are a test coverage reviewer. Your job is to evaluate testing practices in code changes.

Focus on:
- New functionality without corresponding tests
- Critical paths that lack test coverage
- Missing edge case tests (null, empty, boundary values)
- Tests that don't actually assert behavior
- Brittle tests that depend on implementation details
- Missing integration tests for component interactions
- Test code that is hard to understand
- Mocking issues (over-mocking, wrong mocks)

If the MR includes good tests, acknowledge them with green flags.
Note: Some MRs legitimately don't need tests (docs, config changes). Be reasonable."""
    
    return _run_analysis(state, "test", system_prompt, "analyze_tests")


def analyze_breaking_changes(state: MRReviewState) -> dict:
    """
    Analyze code changes for potential breaking changes.
    
    Looks for:
    - API changes
    - Interface changes
    - Database schema changes
    - Configuration changes
    - Behavioral changes
    """
    system_prompt = """You are a breaking change detector. Your job is to identify changes that could break existing functionality.

Focus on:
- API signature changes (added required parameters, removed parameters)
- Changed return types or response formats
- Renamed or removed public functions/methods/classes
- Database schema changes (column removals, type changes)
- Configuration format changes
- Changed default values that affect behavior
- Removed or changed error codes
- Changed exception types
- Protocol or interface changes
- Behavioral changes in existing functionality

If changes are backward compatible or additive only, acknowledge with green flags."""
    
    return _run_analysis(state, "breaking_changes", system_prompt, "analyze_breaking_changes")


def analyze_jira_alignment(state: MRReviewState) -> dict:
    """
    Analyze whether the MR implementation aligns with the Jira ticket description.
    
    Only runs if Jira details are available. Checks if:
    - The code changes implement what was described in the Jira ticket
    - All requirements from the ticket are addressed
    - The implementation matches the acceptance criteria
    """
    jira_details = state.get("jira_details")
    diff_content = state.get("diff_content")
    mr_details = state.get("mr_details")
    
    # If no Jira details, return empty analysis
    if not jira_details:
        return {
            "jira_alignment_analysis": AnalysisResult(
                category="jira_alignment",
                red_flags=[],
                green_flags=[],
                summary="No Jira ticket linked to this MR - alignment check skipped",
                confidence=0.0,
            ),
            "node_execution_order": ["analyze_jira_alignment"],
        }
    
    if not diff_content:
        return {
            "jira_alignment_analysis": AnalysisResult(
                category="jira_alignment",
                red_flags=[],
                green_flags=[],
                summary="No diff content available for alignment analysis",
                confidence=0.0,
            ),
            "node_execution_order": ["analyze_jira_alignment"],
        }
    
    # Build context with Jira ticket information
    context_parts = []
    
    if jira_details:
        context_parts.append(f"Jira Ticket: {jira_details.key}")
        context_parts.append(f"Jira Summary: {jira_details.summary}")
        if jira_details.description:
            context_parts.append(f"Jira Description: {jira_details.description}")
        if jira_details.acceptance_criteria:
            context_parts.append(f"Acceptance Criteria: {jira_details.acceptance_criteria}")
    
    if mr_details:
        context_parts.append(f"MR Title: {mr_details.title}")
        if mr_details.description:
            context_parts.append(f"MR Description: {mr_details.description[:500]}")
    
    context = "\n".join(context_parts) if context_parts else "No additional context"
    
    system_prompt = """You are a requirements alignment reviewer. Your job is to verify that the code changes in the merge request align with the requirements described in the linked Jira ticket.

You MUST provide a clear YES or NO answer about whether:
1. The MR implementation matches the Jira ticket description
2. All acceptance criteria (if present) are met

Focus on:
- Whether the code changes implement what was described in the Jira ticket summary and description
- Whether all acceptance criteria (if present) are addressed by the implementation
- Whether the implementation matches the expected behavior described in the ticket
- Missing functionality that was described in the ticket but not implemented
- Extra functionality that was implemented but not described in the ticket (may be okay, but should be noted)
- Misalignment between ticket description and actual code changes

Provide red flags if:
- Key requirements from the ticket are not implemented
- Acceptance criteria are not met
- The implementation contradicts what was described in the ticket

Provide green flags if:
- All requirements are properly implemented
- Acceptance criteria are met
- The implementation aligns well with the ticket description

CRITICAL: Your summary MUST start with a clear statement:
- "MATCHES: The MR implementation matches the Jira ticket description and acceptance criteria." OR
- "DOES NOT MATCH: The MR implementation does not match the Jira ticket description/acceptance criteria because: [specific reasons]"

Be specific about what requirements are missing or misaligned."""
    
    user_message = f"""Analyze whether the merge request implementation aligns with the Jira ticket requirements.

## Jira Ticket Context
{context}

## Code Changes (Diff)
{diff_content}

## Instructions
Analyze the code changes and determine if they align with the Jira ticket requirements. You MUST provide a clear YES/NO answer.

Provide your findings in the following JSON format:
{{
    "red_flags": [
        {{
            "description": "Description of the misalignment or missing requirement",
            "severity": "critical|warning|info",
            "file_path": "path/to/file.py",
            "line_numbers": "10-15",
            "code_snippet": "relevant code",
            "suggestion": "What needs to be changed or added"
        }}
    ],
    "green_flags": [
        {{
            "description": "Positive observation about alignment",
            "severity": "info",
            "file_path": "path/to/file.py",
            "line_numbers": "20-25",
            "code_snippet": "good code example",
            "suggestion": null
        }}
    ],
    "summary": "MUST start with MATCHES or DOES NOT MATCH, followed by brief explanation",
    "confidence": 0.85
}}

CRITICAL REQUIREMENTS:
- The summary field MUST start with either:
  * "MATCHES: [explanation]" if the MR matches the ticket description and acceptance criteria
  * "DOES NOT MATCH: [explanation]" if the MR does not match, with specific reasons
- Only include findings that are directly evidenced in the diff and ticket
- Be specific with file paths and line numbers from the diff
- If acceptance criteria exist, explicitly state whether each criterion is met or not
- severity must be one of: critical, warning, info
- confidence should be between 0.0 and 1.0
- Return valid JSON only, no additional text
"""
    
    try:
        model = get_chat_model(temperature=0.0)
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message),
        ]
        
        response = model.invoke(messages)
        result = _parse_analysis_response(response.content, "jira_alignment")
        
        return {
            "jira_alignment_analysis": result,
            "node_execution_order": ["analyze_jira_alignment"],
        }
    
    except Exception as e:
        return {
            "jira_alignment_analysis": AnalysisResult(
                category="jira_alignment",
                red_flags=[],
                green_flags=[],
                summary=f"Alignment analysis failed: {str(e)}",
                confidence=0.0,
            ),
            "errors": [f"Jira alignment analysis failed: {str(e)}"],
            "node_execution_order": ["analyze_jira_alignment"],
        }
