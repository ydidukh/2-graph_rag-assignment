"""
Models Module

Pydantic models for structured data throughout the workflow.
"""
from typing import Optional
from enum import Enum
from pydantic import BaseModel, Field


class Severity(str, Enum):
    """Severity level for findings."""
    CRITICAL = "critical"
    WARNING = "warning"
    INFO = "info"


class FlagType(str, Enum):
    """Type of flag in the review."""
    RED = "red"
    GREEN = "green"


class AnalysisFinding(BaseModel):
    """A single finding from code analysis."""
    description: str = Field(..., description="Description of the finding")
    severity: Severity = Field(..., description="Severity level")
    file_path: Optional[str] = Field(None, description="File where the issue was found")
    line_numbers: Optional[str] = Field(None, description="Relevant line numbers (e.g., '10-15')")
    code_snippet: Optional[str] = Field(None, description="Relevant code snippet")
    suggestion: Optional[str] = Field(None, description="Suggested fix or improvement")


class AnalysisResult(BaseModel):
    """Result from a single analysis category."""
    category: str = Field(..., description="Analysis category (security, quality, etc.)")
    red_flags: list[AnalysisFinding] = Field(default_factory=list, description="Issues found")
    green_flags: list[AnalysisFinding] = Field(default_factory=list, description="Positive observations")
    summary: str = Field(..., description="Brief summary of findings")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence in analysis (0-1)")


class ReviewFlag(BaseModel):
    """A flag in the final review summary."""
    flag_type: FlagType = Field(..., description="Red or green flag")
    category: str = Field(..., description="Which analysis category this came from")
    title: str = Field(..., description="Short title for the flag")
    description: str = Field(..., description="Detailed description")
    severity: Optional[Severity] = Field(None, description="Severity (for red flags)")


class ReviewSummary(BaseModel):
    """Final review summary with all flags."""
    mr_title: str = Field(..., description="Title of the merge request")
    mr_url: str = Field(..., description="URL of the merge request")
    jira_id: Optional[str] = Field(None, description="Linked Jira ticket ID")
    jira_summary: Optional[str] = Field(None, description="Jira ticket summary")
    jira_alignment_status: Optional[str] = Field(None, description="Whether MR matches Jira ticket (MATCHES/DOES NOT MATCH)")
    jira_alignment_explanation: Optional[str] = Field(None, description="Brief explanation of Jira alignment status")
    
    red_flags: list[ReviewFlag] = Field(default_factory=list, description="Issues requiring attention")
    green_flags: list[ReviewFlag] = Field(default_factory=list, description="Positive observations")
    
    overall_recommendation: str = Field(..., description="Overall recommendation (approve/request changes/discuss)")
    executive_summary: str = Field(..., description="Brief executive summary of the MR")
    
    files_changed: int = Field(0, description="Number of files changed")
    lines_added: int = Field(0, description="Lines added")
    lines_removed: int = Field(0, description="Lines removed")


class MRDetails(BaseModel):
    """GitLab Merge Request details."""
    iid: int = Field(..., description="MR internal ID")
    title: str = Field(..., description="MR title")
    description: Optional[str] = Field(None, description="MR description")
    author: str = Field(..., description="Author username")
    source_branch: str = Field(..., description="Source branch")
    target_branch: str = Field(..., description="Target branch")
    state: str = Field(..., description="MR state (opened, merged, closed)")
    web_url: str = Field(..., description="Web URL")
    created_at: str = Field(..., description="Creation timestamp")
    labels: list[str] = Field(default_factory=list, description="Labels")


class JiraDetails(BaseModel):
    """Jira ticket details."""
    key: str = Field(..., description="Jira issue key (e.g., PROJ-123)")
    summary: str = Field(..., description="Issue summary/title")
    description: Optional[str] = Field(None, description="Issue description")
    issue_type: str = Field(..., description="Issue type (Bug, Story, Task, etc.)")
    status: str = Field(..., description="Issue status")
    priority: Optional[str] = Field(None, description="Issue priority")
    assignee: Optional[str] = Field(None, description="Assignee username")
    acceptance_criteria: Optional[str] = Field(None, description="Acceptance criteria if present")
