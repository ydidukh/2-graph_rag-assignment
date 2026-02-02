"""
GitLab API Client

Wrapper for python-gitlab to fetch MR details and diffs.
"""
from typing import Optional
import gitlab
from gitlab.v4.objects import ProjectMergeRequest

from ..shared.config import GITLAB_URL, GITLAB_TOKEN
from ..shared.models import MRDetails


class GitLabClient:
    """Client for interacting with GitLab API."""
    
    def __init__(self, url: Optional[str] = None, token: Optional[str] = None):
        """
        Initialize GitLab client.
        
        Args:
            url: GitLab instance URL (defaults to env var)
            token: Personal access token (defaults to env var)
        """
        self.url = url or GITLAB_URL
        self.token = token or GITLAB_TOKEN
        
        if not self.url:
            raise ValueError("GitLab URL not configured. Set GITLAB_URL environment variable.")
        if not self.token:
            raise ValueError("GitLab token not configured. Set GITLAB_TOKEN environment variable.")
        
        self._client = gitlab.Gitlab(self.url, private_token=self.token)
    
    def get_merge_request(self, project_id: str, mr_iid: int) -> MRDetails:
        """
        Get merge request details.
        
        Args:
            project_id: Project path (e.g., 'group/project') or ID
            mr_iid: Merge request internal ID
            
        Returns:
            MRDetails with merge request information
        """
        project = self._client.projects.get(project_id)
        mr: ProjectMergeRequest = project.mergerequests.get(mr_iid)
        
        return MRDetails(
            iid=mr.iid,
            title=mr.title,
            description=mr.description,
            author=mr.author.get("username", "unknown"),
            source_branch=mr.source_branch,
            target_branch=mr.target_branch,
            state=mr.state,
            web_url=mr.web_url,
            created_at=mr.created_at,
            labels=mr.labels or [],
        )
    
    def get_merge_request_changes(self, project_id: str, mr_iid: int) -> str:
        """
        Get the diff/changes for a merge request.
        
        Args:
            project_id: Project path or ID
            mr_iid: Merge request internal ID
            
        Returns:
            Formatted diff content as a string
        """
        project = self._client.projects.get(project_id)
        mr: ProjectMergeRequest = project.mergerequests.get(mr_iid)
        
        changes = mr.changes()
        diff_parts = []
        
        for change in changes.get("changes", []):
            old_path = change.get("old_path", "")
            new_path = change.get("new_path", "")
            diff = change.get("diff", "")
            
            # Build a readable diff header
            if old_path == new_path:
                header = f"=== {new_path} ==="
            else:
                header = f"=== {old_path} -> {new_path} ==="
            
            diff_parts.append(f"{header}\n{diff}")
        
        return "\n\n".join(diff_parts)
    
    def get_merge_request_stats(self, project_id: str, mr_iid: int) -> dict:
        """
        Get statistics about the merge request changes.
        
        Args:
            project_id: Project path or ID
            mr_iid: Merge request internal ID
            
        Returns:
            Dict with files_changed, lines_added, lines_removed
        """
        project = self._client.projects.get(project_id)
        mr: ProjectMergeRequest = project.mergerequests.get(mr_iid)
        
        changes = mr.changes()
        change_list = changes.get("changes", [])
        
        lines_added = 0
        lines_removed = 0
        
        for change in change_list:
            diff = change.get("diff", "")
            for line in diff.split("\n"):
                if line.startswith("+") and not line.startswith("+++"):
                    lines_added += 1
                elif line.startswith("-") and not line.startswith("---"):
                    lines_removed += 1
        
        return {
            "files_changed": len(change_list),
            "lines_added": lines_added,
            "lines_removed": lines_removed,
        }
    
    def get_merge_request_commits(self, project_id: str, mr_iid: int) -> list[dict]:
        """
        Get commits in a merge request.
        
        Args:
            project_id: Project path or ID
            mr_iid: Merge request internal ID
            
        Returns:
            List of commit info dicts
        """
        project = self._client.projects.get(project_id)
        mr: ProjectMergeRequest = project.mergerequests.get(mr_iid)
        
        commits = mr.commits()
        return [
            {
                "sha": c.id,
                "short_sha": c.short_id,
                "title": c.title,
                "message": c.message,
                "author_name": c.author_name,
                "created_at": c.created_at,
            }
            for c in commits
        ]
