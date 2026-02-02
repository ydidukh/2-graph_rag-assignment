"""
Shared module - Configuration, AI setup, and common models.
"""
from .config import (
    AZURE_OPENAI_ENDPOINT,
    AZURE_OPENAI_API_KEY,
    AZURE_OPENAI_API_VERSION,
    AZURE_OPENAI_CHAT_DEPLOYMENT,
    GITLAB_URL,
    GITLAB_TOKEN,
    JIRA_URL,
    JIRA_API_TOKEN,
    JIRA_EMAIL,
    TRACING_ENABLED,
    APPLICATIONINSIGHTS_CONNECTION_STRING,
)
from .ai import get_chat_model
from .models import (
    AnalysisFinding,
    AnalysisResult,
    ReviewSummary,
    MRDetails,
    JiraDetails,
)
from .tracing import configure_tracing, flush_traces, traced, get_tracer

__all__ = [
    "AZURE_OPENAI_ENDPOINT",
    "AZURE_OPENAI_API_KEY",
    "AZURE_OPENAI_API_VERSION",
    "AZURE_OPENAI_CHAT_DEPLOYMENT",
    "GITLAB_URL",
    "GITLAB_TOKEN",
    "JIRA_URL",
    "JIRA_API_TOKEN",
    "JIRA_EMAIL",
    "TRACING_ENABLED",
    "APPLICATIONINSIGHTS_CONNECTION_STRING",
    "get_chat_model",
    "AnalysisFinding",
    "AnalysisResult",
    "ReviewSummary",
    "MRDetails",
    "JiraDetails",
    "configure_tracing",
    "flush_traces",
    "traced",
    "get_tracer",
]
