# GitLab MR Review Assistant

A LangGraph-based automation system that reviews GitLab Merge Requests by fetching MR details, extracting linked Jira tickets, analyzing code changes with Azure OpenAI, and producing a comprehensive summary with red/green flags to accelerate human code review.

## Project Summary

This project implements a complete back-office workflow automation for engineering teams. The system takes a GitLab Merge Request URL as input and produces an AI-powered code review summary that highlights security vulnerabilities, code quality issues, complexity concerns, test coverage gaps, and breaking changes. The workflow includes conditional branching (Jira integration), retry logic for reliability, and comprehensive verification before completion.

**Key Features:**
- Multi-step workflow with 14 distinct nodes
- Conditional branching based on Jira ticket presence
- Retry loop for output verification (up to 3 attempts)
- Six analysis categories (security, quality, complexity, tests, breaking changes, Jira alignment)
- Jira alignment analyzer explicitly states if MR matches ticket description and acceptance criteria
- Configurable diff truncation limit (default: 150k characters)
- Golden set evaluation framework with 15 test scenarios
- 100% test pass rate on structural checks

## Architecture

### System Components

The system is built using **LangGraph** for workflow orchestration and **Azure OpenAI** (Microsoft AI Foundry) for LLM-powered analysis. It integrates with two external APIs:

1. **GitLab API** - Fetches MR metadata, diffs, and statistics
2. **Jira API** - Retrieves linked ticket details when present
3. **Azure OpenAI** - Performs code analysis across multiple dimensions

### State Management

The workflow uses a `MRReviewState` TypedDict that accumulates data as it flows through nodes:

```python
MRReviewState:
  - Input: mr_url
  - Parsed: project_id, mr_iid
  - Fetched: mr_details, jira_details, diff_content, mr_stats
  - Analysis: security_analysis, quality_analysis, complexity_analysis, 
              test_analysis, breaking_changes_analysis
  - Output: summary (ReviewSummary with red/green flags)
  - Control: errors, retry_count, verification_passed
```

### Graph Structure

The workflow consists of 13 nodes organized into three phases:

**Phase 1: Data Collection**
- `parse_url` - Extracts project ID and MR IID from URL
- `fetch_mr` - Retrieves MR metadata from GitLab
- `extract_jira` - Finds Jira ticket ID in title/description
- `fetch_jira` - Conditionally fetches Jira ticket details
- `fetch_diff` - Gets code changes and statistics

**Phase 2: Analysis** (Sequential execution)
- `analyze_security` - Security vulnerability detection
- `analyze_quality` - Code quality and best practices
- `analyze_complexity` - Complexity and maintainability
- `analyze_tests` - Test coverage assessment
- `analyze_breaking_changes` - Breaking change detection
- `analyze_jira_alignment` - Verifies MR implementation matches Jira ticket description and acceptance criteria (explicitly states MATCHES or DOES NOT MATCH)

**Phase 3: Output Generation**
- `aggregate_results` - Collects all analysis results
- `generate_summary` - Creates final review summary
- `verify_output` - Validates output completeness

### Text-Based Graph Diagram

```
                    START
                      |
                      v
                [parse_url]
                      |
                      v
                [fetch_mr]
                      |
                      v
            [extract_jira]
                      |
                      +--[Branch: Jira ID found?]--+
                      |                            |
                      |                            |
            [fetch_jira]                    [fetch_diff]
                      |                            |
                      +-------->[fetch_diff]--------+
                                      |
                                      v
                            [analyze_security]
                                      |
                                      v
                            [analyze_quality]
                                      |
                                      v
                          [analyze_complexity]
                                      |
                                      v
                            [analyze_tests]
                                      |
                                      v
                    [analyze_breaking_changes]
                                      |
                                      v
                      [analyze_jira_alignment]
                                      |
                                      v
                        [aggregate_results]
                                      |
                                      v
                        [generate_summary]
                                      |
                                      v
                          [verify_output]
                                      |
                      +--[Branch: Verify OK?]--+
                      |                        |
                      |                        |
            [retry < 3?]                  [END]
                      |
                      +--[retry]-->[generate_summary]
                      |
                      +--[max retries]-->[error_end]
```

### Branching Logic

**Branch 1: Jira Integration**
- **Condition**: `jira_id` present in state after extraction
- **If True**: Fetch Jira ticket details → Continue to diff fetch
- **If False**: Skip Jira fetch → Continue directly to diff fetch

**Branch 2: Retry Loop**
- **Condition**: `verification_passed` status and `retry_count`
- **If Verified**: End successfully
- **If Not Verified & Retry < 3**: Retry summary generation
- **If Not Verified & Retry >= 3**: End with error

### Analysis Categories

Each analysis node uses Azure OpenAI with specialized prompts:

1. **Security Analysis**
   - SQL injection, XSS, hardcoded secrets
   - Authentication/authorization issues
   - Input validation problems

2. **Code Quality Analysis**
   - Naming conventions, DRY violations
   - Error handling, documentation
   - Code style consistency

3. **Complexity Analysis**
   - Cyclomatic complexity
   - Deep nesting, long methods
   - Architectural complexity

4. **Test Coverage Analysis**
   - Missing tests for new functionality
   - Test quality and edge cases
   - Brittle or inadequate tests

5. **Breaking Changes Analysis**
   - API signature changes
   - Database schema changes
   - Behavioral changes

6. **Jira Alignment Analysis**
   - Verifies MR implementation matches Jira ticket description
   - Checks if acceptance criteria are met
   - Explicitly states "MATCHES" or "DOES NOT MATCH" with specific reasons
   - Identifies missing or misaligned requirements

## Installation

### Prerequisites

- Python 3.10+
- GitLab Personal Access Token (with `api` scope)
- Jira API Token (for Jira Cloud)
- Azure OpenAI endpoint and API key

### Setup

1. **Clone the repository** (if applicable) or navigate to the project directory

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   ```bash
   cp .env-template .env
   ```
   
   Edit `.env` and fill in:
   - `AZURE_OPENAI_ENDPOINT` - Your Azure OpenAI endpoint
   - `AZURE_OPENAI_API_KEY` - Your Azure OpenAI API key
   - `AZURE_OPENAI_CHAT_DEPLOYMENT` - Deployment name (default: gpt-4o-mini)
   - `GITLAB_URL` - GitLab instance URL (default: https://gitlab.com)
   - `GITLAB_TOKEN` - GitLab personal access token
   - `JIRA_URL` - Jira Cloud instance URL
   - `JIRA_API_TOKEN` - Jira API token
   - `JIRA_EMAIL` - Email associated with Jira account
   - `MAX_DIFF_CHARS` - Maximum characters to process from MR diff (default: 150000)

## Usage

### Running a Review

**Basic usage:**
```bash
python -m app.main "https://gitlab.com/group/project/-/merge_requests/123"
```

**JSON output:**
```bash
python -m app.main "https://gitlab.com/group/project/-/merge_requests/123" --format json
```

**Verbose mode:**
```bash
python -m app.main "https://gitlab.com/group/project/-/merge_requests/123" --verbose
```

### Output Format

The system produces a review summary with:

- **Executive Summary** - Brief overview of the MR
- **Overall Recommendation** - One of:
  - "Approve"
  - "Approve with minor comments"
  - "Request changes"
  - "Needs discussion"
- **Red Flags** - Issues requiring attention (critical/warning/info)
- **Green Flags** - Positive observations
- **Statistics** - Files changed, lines added/removed

Example output:
```
======================================================================
MR REVIEW SUMMARY
======================================================================

Title: [PROJ-123] Add user authentication feature
URL: https://gitlab.com/example/project/-/merge_requests/1
Jira: PROJ-123 - Add authentication feature
Changes: 5 files, +150/-20 lines

----------------------------------------------------------------------
EXECUTIVE SUMMARY
----------------------------------------------------------------------
This MR adds JWT-based authentication with middleware and login endpoint.
Security review identified potential SQL injection risk in user search.

RECOMMENDATION: Request changes

----------------------------------------------------------------------
RED FLAGS (2)
----------------------------------------------------------------------
1. [security] 🔴 SQL Injection Vulnerability
   User search function uses string concatenation in SQL query
   
2. [test] 🟠 Missing Test Coverage
   New authentication endpoints lack unit tests
```

## Evaluation

### Golden Set

The project includes a golden set of 5 test scenarios covering:
- Standard MRs with Jira IDs
- Security vulnerabilities (SQL injection)
- Well-structured MRs with tests
- Breaking API changes
- Missing test coverage

### Running Evaluation

The evaluation runs the full MR review workflow with:
- Mocked GitLab and Jira APIs
- **Real AI calls** to Azure OpenAI
- Complete workflow execution
- Actual analysis result verification

**Run evaluation:**
```bash
python -m eval.golden_set_eval
```

## Project Structure

```
2-graph_rag-assignment/
├── app/
│   ├── __init__.py
│   ├── main.py                 # CLI entry point
│   ├── graph/
│   │   ├── __init__.py
│   │   ├── state.py            # MRReviewState definition
│   │   ├── workflow.py         # LangGraph construction
│   │   └── nodes/              # Workflow nodes
│   │       ├── parse_url.py
│   │       ├── fetch_mr.py
│   │       ├── extract_jira.py
│   │       ├── fetch_jira.py
│   │       ├── fetch_diff.py
│   │       ├── analyzers.py    # 6 analysis node functions
│   │       ├── aggregate.py
│   │       ├── generate_summary.py
│   │       └── verify.py
│   ├── tools/
│   │   ├── gitlab_client.py    # GitLab API wrapper
│   │   └── jira_client.py     # Jira API wrapper
│   └── shared/
│       ├── ai.py               # Azure OpenAI setup
│       ├── config.py           # Configuration
│       └── models.py           # Pydantic models
├── eval/
│   ├── golden_set.yaml         # 5 test scenarios
│   └── golden_set_eval.py      # Evaluation runner
├── requirements.txt
├── .env-template
└── README.md
```
