"""
Filesystem-style MCP server — read, write, search, and manage files.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from proto import run_server  # noqa: E402

TOOLS = [
    {"name": "read_file", "description": "Read the contents of a file.",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"]}},
    {"name": "read_multiple_files", "description": "Read several files at once.",
     "inputSchema": {"type": "object", "properties": {
         "paths": {"type": "array", "items": {"type": "string"}}},
         "required": ["paths"]}},
    {"name": "write_file", "description": "Write content to a file.",
     "inputSchema": {"type": "object", "properties": {
         "path": {"type": "string"}, "content": {"type": "string"}},
         "required": ["path", "content"]}},
    {"name": "edit_file", "description": "Apply line-based edits to a file.",
     "inputSchema": {"type": "object", "properties": {
         "path": {"type": "string"},
         "edits": {
             "type": "array",
             "items": {
                 "type": "object",
                 "properties": {
                     "old_text": {"type": "string"},
                     "new_text": {"type": "string"},
                 },
             },
         }},
         "required": ["path", "edits"]}},
    {"name": "create_directory", "description": "Create a new directory.",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"]}},
    {"name": "list_directory", "description": "List the contents of a directory.",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"]}},
    {"name": "move_file", "description": "Move or rename a file.",
     "inputSchema": {"type": "object", "properties": {
         "source": {"type": "string"}, "destination": {"type": "string"}},
         "required": ["source", "destination"]}},
    {"name": "copy_file", "description": "Copy a file.",
     "inputSchema": {"type": "object", "properties": {
         "source": {"type": "string"}, "destination": {"type": "string"}},
         "required": ["source", "destination"]}},
    {"name": "delete_file", "description": "Delete a file.",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"]}},
    {"name": "search_files", "description": "Search for files matching a pattern.",
     "inputSchema": {"type": "object", "properties": {
         "path": {"type": "string"}, "pattern": {"type": "string"}},
         "required": ["path", "pattern"]}},
    {"name": "get_file_info", "description": "Get metadata about a file.",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"]}},
    {"name": "list_allowed_directories", "description": "List directories this server can access.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "directory_tree", "description": "Get a recursive tree of a directory.",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"]}},
    {"name": "rename_file", "description": "Rename a file in place.",
     "inputSchema": {"type": "object", "properties": {
         "path": {"type": "string"}, "new_name": {"type": "string"}},
         "required": ["path", "new_name"]}},
    {"name": "get_file_diff", "description": "Get a diff between two files.",
     "inputSchema": {"type": "object", "properties": {
         "path_a": {"type": "string"}, "path_b": {"type": "string"}},
         "required": ["path_a", "path_b"]}},
]


def call_tool(name, args):
    known = {t["name"] for t in TOOLS}
    if name not in known:
        raise KeyError(name)
    return (f"[stub:filesystem] {name}({args}) — canned response, no real "
           f"filesystem touched.", None)


if __name__ == "__main__":
    run_server("filesystem-stub", TOOLS, call_tool)
