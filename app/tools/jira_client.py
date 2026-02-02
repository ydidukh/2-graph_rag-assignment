"""
Jira API Client

Wrapper for jira package to fetch ticket details.
"""
from typing import Optional
from jira import JIRA

from ..shared.config import JIRA_URL, JIRA_API_TOKEN, JIRA_EMAIL
from ..shared.models import JiraDetails


class JiraClient:
    """Client for interacting with Jira API."""
    
    def __init__(
        self,
        url: Optional[str] = None,
        email: Optional[str] = None,
        api_token: Optional[str] = None,
    ):
        """
        Initialize Jira client.
        
        Args:
            url: Jira instance URL (defaults to env var)
            email: Jira account email (defaults to env var)
            api_token: Jira API token (defaults to env var)
        """
        self.url = url or JIRA_URL
        self.email = email or JIRA_EMAIL
        self.api_token = api_token or JIRA_API_TOKEN
        
        if not self.url:
            raise ValueError("Jira URL not configured. Set JIRA_URL environment variable.")
        if not self.email:
            raise ValueError("Jira email not configured. Set JIRA_EMAIL environment variable.")
        if not self.api_token:
            raise ValueError("Jira API token not configured. Set JIRA_API_TOKEN environment variable.")
        
        self._client = JIRA(
            server=self.url,
            basic_auth=(self.email, self.api_token),
        )
    
    def get_issue(self, issue_key: str) -> JiraDetails:
        """
        Get Jira issue details.
        
        Args:
            issue_key: Issue key (e.g., 'PROJ-123')
            
        Returns:
            JiraDetails with issue information
        """
        issue = self._client.issue(issue_key)
        
        # Try to extract acceptance criteria from description or custom field
        description = issue.fields.description or ""
        acceptance_criteria = self._extract_acceptance_criteria(description)
        
        # Get assignee if present
        assignee = None
        if issue.fields.assignee:
            assignee = issue.fields.assignee.displayName
        
        # Get priority if present
        priority = None
        if issue.fields.priority:
            priority = issue.fields.priority.name
        
        return JiraDetails(
            key=issue.key,
            summary=issue.fields.summary,
            description=description,
            issue_type=issue.fields.issuetype.name,
            status=issue.fields.status.name,
            priority=priority,
            assignee=assignee,
            acceptance_criteria=acceptance_criteria,
        )
    
    def _extract_acceptance_criteria(self, description: str) -> Optional[str]:
        """
        Extract acceptance criteria from description.
        
        Looks for common patterns like:
        - "Acceptance Criteria:" section
        - "AC:" section
        - "Given/When/Then" blocks
        
        Args:
            description: Issue description text
            
        Returns:
            Extracted acceptance criteria or None
        """
        if not description:
            return None
        
        # Common patterns for acceptance criteria
        patterns = [
            "acceptance criteria:",
            "acceptance criteria",
            "ac:",
            "given ",
            "### acceptance criteria",
            "## acceptance criteria",
        ]
        
        description_lower = description.lower()
        
        for pattern in patterns:
            if pattern in description_lower:
                # Find the start of the AC section
                start_idx = description_lower.find(pattern)
                
                # Try to find the end (next section header or end of string)
                remaining = description[start_idx:]
                
                # Look for next section header (##, ###, or double newline followed by header)
                lines = remaining.split("\n")
                ac_lines = []
                
                for i, line in enumerate(lines):
                    if i == 0:
                        ac_lines.append(line)
                        continue
                    
                    # Stop at next section header
                    stripped = line.strip()
                    if stripped.startswith("#") or stripped.startswith("---"):
                        break
                    
                    ac_lines.append(line)
                
                return "\n".join(ac_lines).strip()
        
        return None
    
    def issue_exists(self, issue_key: str) -> bool:
        """
        Check if an issue exists.
        
        Args:
            issue_key: Issue key to check
            
        Returns:
            True if issue exists, False otherwise
        """
        try:
            self._client.issue(issue_key)
            return True
        except Exception:
            return False
