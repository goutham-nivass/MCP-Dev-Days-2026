"""
GitHub-style MCP server — issues, pull requests, commits, files, releases.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from proto import run_server  # noqa: E402

TOOLS = [
    {"name": "get_file_contents", "description": "Get the contents of a file in a repository.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"},
         "path": {"type": "string"}}, "required": ["owner", "repo", "path"]}},
    {"name": "create_or_update_file", "description": "Create or update a file in a repository.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"},
         "path": {"type": "string"}, "content": {"type": "string"},
         "message": {"type": "string"}}, "required": ["owner", "repo", "path"]}},
    {"name": "search_code", "description": "Search for code across repositories.",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}},
                     "required": ["query"]}},
    {"name": "search_repositories", "description": "Search for GitHub repositories.",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}},
                     "required": ["query"]}},
    {"name": "list_commits", "description": "List commits in a repository branch.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"}},
         "required": ["owner", "repo"]}},
    {"name": "get_commit", "description": "Get details of a specific commit.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"}, "sha": {"type": "string"}},
         "required": ["owner", "repo", "sha"]}},
    {"name": "create_issue", "description": "Create a new issue in a repository.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"},
         "title": {"type": "string"}, "body": {"type": "string"}},
         "required": ["owner", "repo", "title"]}},
    {"name": "list_issues", "description": "List issues in a repository.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"},
         "state": {"type": "string"}}, "required": ["owner", "repo"]}},
    {"name": "get_issue", "description": "Get details of a specific issue.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"},
         "issue_number": {"type": "integer"}}, "required": ["owner", "repo", "issue_number"]}},
    {"name": "add_issue_comment", "description": "Add a comment to an issue.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"},
         "issue_number": {"type": "integer"}, "body": {"type": "string"}},
         "required": ["owner", "repo", "issue_number", "body"]}},
    {"name": "create_pull_request", "description": "Create a new pull request.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"},
         "title": {"type": "string"}, "head": {"type": "string"},
         "base": {"type": "string"}}, "required": ["owner", "repo", "title", "head", "base"]}},
    {"name": "list_pull_requests", "description": "List pull requests in a repository.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"}},
         "required": ["owner", "repo"]}},
    {"name": "merge_pull_request", "description": "Merge a pull request.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"},
         "pull_number": {"type": "integer"}}, "required": ["owner", "repo", "pull_number"]}},
    {"name": "list_branches", "description": "List branches in a repository.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"}},
         "required": ["owner", "repo"]}},
    {"name": "create_branch", "description": "Create a new branch.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"},
         "branch": {"type": "string"}, "from_branch": {"type": "string"}},
         "required": ["owner", "repo", "branch"]}},
    {"name": "list_releases", "description": "List releases in a repository.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"}},
         "required": ["owner", "repo"]}},
    {"name": "create_release", "description": "Create a new release.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"},
         "tag_name": {"type": "string"}}, "required": ["owner", "repo", "tag_name"]}},
    {"name": "list_workflow_runs", "description": "List CI workflow runs for a repository.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"}},
         "required": ["owner", "repo"]}},
    {"name": "get_workflow_run", "description": "Get details of a specific workflow run.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"},
         "run_id": {"type": "integer"}}, "required": ["owner", "repo", "run_id"]}},
    {"name": "list_collaborators", "description": "List collaborators on a repository.",
     "inputSchema": {"type": "object", "properties": {
         "owner": {"type": "string"}, "repo": {"type": "string"}},
         "required": ["owner", "repo"]}},
]


def call_tool(name, args):
    known = {t["name"] for t in TOOLS}
    if name not in known:
        raise KeyError(name)
    return (f"[stub:github] {name}({args}) — canned response, no network call made.",
           None)


if __name__ == "__main__":
    run_server("github-stub", TOOLS, call_tool)
