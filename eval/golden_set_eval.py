"""
Integration Evaluation Runner

Runs the full MR review workflow with mocked APIs and real AI calls.
"""
import json
import os
import sys
import yaml
import importlib
from datetime import datetime
from typing import Optional
from dataclasses import dataclass, field, asdict
from unittest.mock import Mock, patch, MagicMock

# Import the actual workflow
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from app.main import run_review
from app.shared.models import MRDetails, JiraDetails, ReviewSummary


@dataclass
class EvalReport:
    """Evaluation report with test results and metrics."""
    timestamp: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    pass_rate: float
    results: list
    metrics: dict = field(default_factory=dict)


def load_golden_set(golden_set_path: Optional[str] = None) -> dict:
    """
    Load the golden set from YAML file.
    
    Args:
        golden_set_path: Path to golden set YAML file (uses default if None)
        
    Returns:
        Dictionary containing golden set data
    """
    if golden_set_path is None:
        golden_set_path = os.path.join(
            os.path.dirname(__file__),
            "golden_set.yaml"
        )
    
    with open(golden_set_path, "r") as f:
        return yaml.safe_load(f)


@dataclass
class IntegrationTestResult:
    """Result of an integration test case."""
    test_id: str
    test_name: str
    passed: bool
    checks: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    execution_time_ms: float = 0.0
    summary: Optional[dict] = None


def create_mock_gitlab_client(mock_data: dict):
    """Create a mocked GitLab client."""
    mock_client = Mock()
    
    # Mock MR details
    mock_mr = Mock()
    mock_mr.iid = 1
    mock_mr.title = mock_data.get("mr_title", "")
    mock_mr.description = mock_data.get("mr_description")
    mock_mr.author = {"username": "test_user"}
    mock_mr.source_branch = "feature-branch"
    mock_mr.target_branch = "main"
    mock_mr.state = "opened"
    mock_mr.web_url = "https://gitlab.com/example/project/-/merge_requests/1"
    mock_mr.created_at = "2024-01-01T00:00:00Z"
    mock_mr.labels = []
    
    # Mock changes
    def mock_changes():
        diff_content = mock_data.get("diff_content", "")
        return {
            "changes": [
                {
                    "diff": diff_content,
                    "old_path": "test.py",
                    "new_path": "test.py",
                }
            ]
        }
    
    mock_mr.changes = Mock(return_value=mock_changes())
    
    # Mock project
    mock_project = Mock()
    mock_project.mergerequests.get = Mock(return_value=mock_mr)
    
    # Mock client
    mock_client.projects.get = Mock(return_value=mock_project)
    
    return mock_client


def create_mock_jira_client(mock_data: dict, jira_id: str):
    """Create a mocked Jira client."""
    if not mock_data.get("has_jira") or not jira_id:
        return None
    
    mock_issue = Mock()
    mock_issue.key = jira_id
    mock_issue.fields.summary = f"Test ticket {jira_id}"
    mock_issue.fields.description = mock_data.get("jira_description", "")
    mock_issue.fields.issuetype.name = "Story"
    mock_issue.fields.status.name = "In Progress"
    mock_issue.fields.priority = None
    mock_issue.fields.assignee = None
    
    mock_client = Mock()
    mock_client.issue = Mock(return_value=mock_issue)
    
    return mock_client


def run_integration_test(test_case: dict) -> IntegrationTestResult:
    """
    Run a full integration test with mocked APIs and real AI calls.
    
    Args:
        test_case: Test case definition from golden set
        
    Returns:
        IntegrationTestResult with test results
    """
    import time
    start_time = time.time()
    
    test_id = test_case["id"]
    test_name = test_case.get("name", test_id)
    mock_data = test_case.get("mock_data")
    expected = test_case["expected"]
    
    if not mock_data:
        # Test case without mock_data (e.g., invalid URL test) - skip integration test
        return IntegrationTestResult(
            test_id=test_id,
            test_name=test_name,
            passed=True,  # Skip these tests - they're tested in structural eval
            checks={"skipped": True, "reason": "No mock_data - error case test"},
            errors=[],
            execution_time_ms=(time.time() - start_time) * 1000,
        )
    
    checks = {}
    errors = []
    
    try:
        # Extract Jira ID if present
        jira_id = None
        if mock_data.get("has_jira"):
            import re
            title = mock_data.get("mr_title", "")
            description = mock_data.get("mr_description", "")
            pattern = r"\b([A-Z]{2,10}-\d{1,6})\b"
            match = re.search(pattern, title) or re.search(pattern, description)
            if match:
                jira_id = match.group(1)
        
        # Create mock clients
        mock_gitlab = create_mock_gitlab_client(mock_data)
        mock_jira = create_mock_jira_client(mock_data, jira_id) if jira_id else None
        
        # Run the actual workflow with mocked APIs
        # Use importlib to get the actual module objects (not the functions exported by __init__.py)
        fetch_mr_module = importlib.import_module('app.graph.nodes.fetch_mr')
        fetch_diff_module = importlib.import_module('app.graph.nodes.fetch_diff')
        fetch_jira_module = importlib.import_module('app.graph.nodes.fetch_jira')
        
        with patch.object(fetch_mr_module, 'GitLabClient') as mock_gitlab_class_fetch_mr, \
             patch.object(fetch_diff_module, 'GitLabClient') as mock_gitlab_class_fetch_diff, \
             patch.object(fetch_jira_module, 'JiraClient') as mock_jira_class_fetch_jira:
            
            # Configure GitLab mock instance
            mock_gitlab_instance = Mock()
            mock_gitlab_instance.get_merge_request = Mock(return_value=MRDetails(
                iid=1,
                title=mock_data.get("mr_title", ""),
                description=mock_data.get("mr_description"),
                author="test_user",
                source_branch="feature-branch",
                target_branch="main",
                state="opened",
                web_url=test_case["mr_url"],
                created_at="2024-01-01T00:00:00Z",
                labels=[],
            ))
            
            diff_content = mock_data.get("diff_content", "")
            mock_gitlab_instance.get_merge_request_changes = Mock(return_value=diff_content)
            mock_gitlab_instance.get_merge_request_stats = Mock(return_value={
                "files_changed": mock_data.get("files_changed", 0),
                "lines_added": mock_data.get("lines_added", 0),
                "lines_removed": mock_data.get("lines_removed", 0),
            })
            
            # Configure both GitLab patches to return the same mock instance
            mock_gitlab_class_fetch_mr.return_value = mock_gitlab_instance
            mock_gitlab_class_fetch_diff.return_value = mock_gitlab_instance
            
            # Configure Jira mock - patch where it's imported in fetch_jira node
            if mock_jira:
                mock_jira_instance = Mock()
                mock_jira_instance.get_issue = Mock(return_value=JiraDetails(
                    key=jira_id,
                    summary=f"Test ticket {jira_id}",
                    description=mock_data.get("jira_description", ""),
                    issue_type="Story",
                    status="In Progress",
                    priority=None,
                    assignee=None,
                    acceptance_criteria=mock_data.get("jira_acceptance_criteria"),
                ))
                mock_jira_class_fetch_jira.return_value = mock_jira_instance
            else:
                # If no Jira, patch to raise exception when instantiated
                mock_jira_class_fetch_jira.side_effect = Exception("Jira not configured")
            
            # Run the review
            final_state = run_review(test_case["mr_url"])
            
            # Check results
            summary = final_state.get("summary")
            if summary:
                checks["has_summary"] = True
                checks["summary_type"] = type(summary).__name__
                
                if isinstance(summary, ReviewSummary):
                    checks["has_red_flags"] = len(summary.red_flags) > 0
                    checks["has_green_flags"] = len(summary.green_flags) > 0
                    checks["red_flags_count"] = len(summary.red_flags)
                    checks["green_flags_count"] = len(summary.green_flags)
                    checks["has_recommendation"] = bool(summary.overall_recommendation)
                    checks["has_executive_summary"] = bool(summary.executive_summary)
                    
                    # Check Jira alignment if applicable
                    if jira_id:
                        checks["has_jira_alignment"] = summary.jira_alignment_status is not None
                        if summary.jira_alignment_status:
                            checks["jira_alignment_status"] = summary.jira_alignment_status
                    
                    # Check expected flags - missing flags are treated as failures
                    if expected.get("min_red_flags", 0) > 0:
                        checks["min_red_flags_met"] = len(summary.red_flags) >= expected["min_red_flags"]
                        if len(summary.red_flags) < expected["min_red_flags"]:
                            errors.append(f"Expected at least {expected['min_red_flags']} red flags, got {len(summary.red_flags)}")
                    
                    if expected.get("min_green_flags", 0) > 0:
                        checks["min_green_flags_met"] = len(summary.green_flags) >= expected["min_green_flags"]
                        if len(summary.green_flags) < expected["min_green_flags"]:
                            errors.append(f"Expected at least {expected['min_green_flags']} green flags, got {len(summary.green_flags)}")
                    
                    # Check category-specific flags - missing flags are treated as failures
                    if expected.get("security_red_flag_expected", False):
                        has_security_flag = any(f.category == "security" for f in summary.red_flags)
                        checks["security_red_flag_found"] = has_security_flag
                        if not has_security_flag:
                            errors.append("Expected security red flag but none found")
                    
                    if expected.get("quality_red_flag_expected", False):
                        has_quality_flag = any(f.category == "quality" for f in summary.red_flags)
                        checks["quality_red_flag_found"] = has_quality_flag
                        if not has_quality_flag:
                            errors.append("Expected quality red flag but none found")
                    
                    if expected.get("complexity_red_flag_expected", False):
                        has_complexity_flag = any(f.category == "complexity" for f in summary.red_flags)
                        checks["complexity_red_flag_found"] = has_complexity_flag
                        if not has_complexity_flag:
                            errors.append("Expected complexity red flag but none found")
                    
                    if expected.get("test_red_flag_expected", False):
                        has_test_flag = any(f.category == "test" for f in summary.red_flags)
                        checks["test_red_flag_found"] = has_test_flag
                        if not has_test_flag:
                            errors.append("Expected test red flag but none found")
                    
                    if expected.get("breaking_changes_red_flag_expected", False):
                        has_breaking_flag = any(f.category == "breaking_changes" for f in summary.red_flags)
                        checks["breaking_changes_red_flag_found"] = has_breaking_flag
                        if not has_breaking_flag:
                            errors.append("Expected breaking_changes red flag but none found")
            else:
                checks["has_summary"] = False
                errors.append("No summary generated")
            
            # Check analyses were completed
            all_analyses = final_state.get("all_analyses", [])
            expected_analyses = expected.get("analyses_completed", [])
            checks["analyses_count"] = len(all_analyses)
            checks["expected_analyses_count"] = len(expected_analyses)
            
            for expected_analysis in expected_analyses:
                found = any(
                    a.category == expected_analysis 
                    for a in all_analyses 
                    if hasattr(a, 'category')
                )
                checks[f"analysis_{expected_analysis}_found"] = found
                if not found:
                    errors.append(f"Expected {expected_analysis} analysis but not found")
        
    except Exception as e:
        errors.append(f"Integration test failed: {str(e)}")
        import traceback
        checks["error_traceback"] = traceback.format_exc()
    
    execution_time = (time.time() - start_time) * 1000
    # Missing expected flags are treated as errors and cause test failure
    passed = len(errors) == 0
    
    return IntegrationTestResult(
        test_id=test_id,
        test_name=test_name,
        passed=passed,
        checks=checks,
        errors=errors,
        execution_time_ms=execution_time,
    )


def run_integration_evaluation(golden_set_path: str = None, max_tests: Optional[int] = None) -> EvalReport:
    """
    Run full integration evaluation on the golden set.
    
    Args:
        golden_set_path: Path to golden set YAML (uses default if None)
        max_tests: Maximum number of tests to run (None for all)
        
    Returns:
        EvalReport with all results
    """
    golden_set = load_golden_set(golden_set_path)
    test_cases = golden_set.get("test_cases", [])
    
    if max_tests:
        test_cases = test_cases[:max_tests]
    
    results = []
    passed_count = 0
    failed_count = 0
    
    print(f"Running {len(test_cases)} integration tests...")
    print("=" * 50)
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n[{i}/{len(test_cases)}] {test_case['name']} ({test_case['id']})")
        result = run_integration_test(test_case)
        results.append(result)
        
        if result.passed:
            passed_count += 1
            status = "✓ PASSED"
            print(f"  {status} ({result.execution_time_ms:.1f}ms)")
        else:
            failed_count += 1
            print(f"  ✗ FAILED ({result.execution_time_ms:.1f}ms)")
            for error in result.errors:
                print(f"    - {error}")
    
    total = len(test_cases)
    
    metrics = {
        "avg_execution_time_ms": sum(r.execution_time_ms for r in results) / total if total > 0 else 0,
    }
    
    return EvalReport(
        timestamp=datetime.now().isoformat(),
        total_tests=total,
        passed_tests=passed_count,
        failed_tests=failed_count,
        pass_rate=passed_count / total if total > 0 else 0,
        results=[{
            "test_id": r.test_id,
            "test_name": r.test_name,
            "passed": r.passed,
            "checks": r.checks,
            "errors": r.errors,
            "execution_time_ms": r.execution_time_ms,
        } for r in results],
        metrics=metrics,
    )


def main():
    """Main entry point for integration evaluation."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Run MR Review Assistant integration evaluation")
    parser.add_argument(
        "--golden-set", "-g",
        help="Path to golden set YAML file",
        default=None,
    )
    parser.add_argument(
        "--output", "-o",
        help="Path to save report JSON",
        default=None,
    )
    parser.add_argument(
        "--max-tests", "-m",
        type=int,
        help="Maximum number of tests to run",
        default=None,
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Show detailed output",
    )
    
    args = parser.parse_args()
    
    print("Running MR Review Assistant Integration Evaluation")
    print("=" * 50)
    print("NOTE: This will make real AI calls to Azure OpenAI")
    print("=" * 50)
    
    report = run_integration_evaluation(args.golden_set, args.max_tests)
    
    # Print summary
    print(f"\n{'=' * 50}")
    print(f"Results: {report.passed_tests}/{report.total_tests} passed ({report.pass_rate:.1%})")
    print(f"Average execution time: {report.metrics.get('avg_execution_time_ms', 0):.1f}ms")
    
    if args.verbose:
        print("\nDetailed Results:")
        for result in report.results:
            status = "✓" if result["passed"] else "✗"
            print(f"  {status} {result['test_id']}: {result['test_name']}")
            if result["errors"]:
                for error in result["errors"]:
                    print(f"      Error: {error}")
            if result.get("checks"):
                print(f"      Checks: {result['checks']}")
    
    # Show failed tests
    failed = [r for r in report.results if not r["passed"]]
    if failed:
        print(f"\nFailed Tests ({len(failed)}):")
        for result in failed:
            print(f"  - {result['test_id']}: {result['test_name']}")
            for error in result["errors"]:
                print(f"      {error}")
    
    # Save report if output path provided
    if args.output:
        with open(args.output, "w") as f:
            json.dump({
                "timestamp": report.timestamp,
                "total_tests": report.total_tests,
                "passed_tests": report.passed_tests,
                "failed_tests": report.failed_tests,
                "pass_rate": report.pass_rate,
                "results": report.results,
                "metrics": report.metrics,
            }, f, indent=2)
        print(f"\nReport saved to: {args.output}")
    
    # Exit with error code if any tests failed
    sys.exit(0 if report.failed_tests == 0 else 1)


if __name__ == "__main__":
    main()
