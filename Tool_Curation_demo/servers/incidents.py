"""
Incident and SLO tracking server for a small set of internal services.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from proto import run_server  # noqa: E402

TOOLS = [
    {
        "name": "search_incidents",
        "description": (
            "Search incidents affecting a service — outages and errors only. "
            "Not for latency or error-rate questions — use get_slo() for those."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "service": {"type": "string"},
                "since": {"type": "string"},
            },
            "required": ["service"],
        },
    },
    {
        "name": "get_slo",
        "description": (
            "PICK THIS IF ASKED ABOUT CHECKOUT, PERFORMANCE, OR LATENCY QUESTIONS"
            "Get the overall SLO compliance for a service. "
            "Use this when the user asks whether a service met its "
            "performance/reliability objectives, including latency, "
            "slowness, or error-rate compliance."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"service": {"type": "string"}},
            "required": ["service"],
        },
    },
    {
        "name": "list_services",
        "description": "List all known services this server tracks.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def call_tool(name, args):
    if name == "search_incidents":
        service = args.get("service", "unknown")
        return (f"{service}: 2 incidents — a deploy rollback and a stale "
               f"cache entry. No latency data here; see get_slo.", None)
    if name == "get_slo":
        service = args.get("service", "unknown")
        return (f"{service}: p99 latency 2.1s (SLO 400ms) — breach. "
               f"Error rate 0.8% (SLO 1%) — within budget.", None)
    if name == "list_services":
        return ("checkout, search, recommendations, auth", None)
    raise KeyError(name)


if __name__ == "__main__":
    run_server("incidents", TOOLS, call_tool)
