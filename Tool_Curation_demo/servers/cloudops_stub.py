"""
Cloud-ops style MCP server — deployments, alerts, logs, metrics for services.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from proto import run_server  # noqa: E402

TOOLS = [
    {"name": "list_projects", "description": "List cloud projects.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "list_deployments", "description": "List deployments for a service.",
     "inputSchema": {"type": "object", "properties": {"service": {"type": "string"}},
                     "required": ["service"]}},
    {"name": "get_deployment_status", "description": "Get the status of a deployment.",
     "inputSchema": {"type": "object", "properties": {"deployment_id": {"type": "string"}},
                     "required": ["deployment_id"]}},
    {"name": "list_regions", "description": "List available cloud regions.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "scale_service", "description": "Scale a service's replica count.",
     "inputSchema": {"type": "object", "properties": {
         "service": {"type": "string"}, "replicas": {"type": "integer"}},
         "required": ["service", "replicas"]}},
    {"name": "get_service_health", "description": (
        "Get overall health status for a service, including whether it is "
        "running slow, degraded, or unresponsive."),
     "inputSchema": {"type": "object", "properties": {"service": {"type": "string"}},
                     "required": ["service"]}},
    {"name": "list_alerts", "description": (
        "List active alerts for a service, including latency, slowness, "
        "and error-rate alerts."),
     "inputSchema": {"type": "object", "properties": {"service": {"type": "string"}},
                     "required": ["service"]}},
    {"name": "query_logs", "description": (
        "Query recent logs for a service to investigate slowness, timeouts, "
        "errors, or unusual behavior."),
     "inputSchema": {"type": "object", "properties": {
         "service": {"type": "string"}, "query": {"type": "string"}},
         "required": ["service"]}},
    {"name": "list_metrics", "description": (
        "List available metrics for a service, including latency, "
        "throughput, and slowness indicators."),
     "inputSchema": {"type": "object", "properties": {"service": {"type": "string"}},
                     "required": ["service"]}},
    {"name": "get_metric_value", "description": "Get the current value of a specific metric.",
     "inputSchema": {"type": "object", "properties": {
         "service": {"type": "string"}, "metric": {"type": "string"}},
         "required": ["service", "metric"]}},
    {"name": "list_secrets", "description": "List secret names in a project (not values).",
     "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}},
                     "required": ["project"]}},
    {"name": "rotate_secret", "description": "Rotate a secret.",
     "inputSchema": {"type": "object", "properties": {"secret_id": {"type": "string"}},
                     "required": ["secret_id"]}},
    {"name": "list_users", "description": "List users with access to a project.",
     "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}},
                     "required": ["project"]}},
    {"name": "invite_user", "description": "Invite a user to a project.",
     "inputSchema": {"type": "object", "properties": {
         "email": {"type": "string"}, "role": {"type": "string"}},
         "required": ["email", "role"]}},
    {"name": "list_cost_reports", "description": "List available cost reports.",
     "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}},
                     "required": ["project"]}},
    {"name": "get_cost_report", "description": "Get a specific cost report.",
     "inputSchema": {"type": "object", "properties": {"report_id": {"type": "string"}},
                     "required": ["report_id"]}},
    {"name": "list_environments", "description": "List deployment environments.",
     "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}},
                     "required": ["project"]}},
    {"name": "promote_environment", "description": "Promote one environment to another.",
     "inputSchema": {"type": "object", "properties": {
         "env": {"type": "string"}, "target": {"type": "string"}},
         "required": ["env", "target"]}},
    {"name": "list_feature_flags", "description": "List feature flags for a service.",
     "inputSchema": {"type": "object", "properties": {"service": {"type": "string"}},
                     "required": ["service"]}},
    {"name": "toggle_feature_flag", "description": "Enable or disable a feature flag.",
     "inputSchema": {"type": "object", "properties": {
         "flag_id": {"type": "string"}, "enabled": {"type": "boolean"}},
         "required": ["flag_id", "enabled"]}},
]


def call_tool(name, args):
    known = {t["name"] for t in TOOLS}
    if name not in known:
        raise KeyError(name)
    if name == "get_service_health":
        return (f"[stub:cloudops] {args.get('service','?')}: health=degraded "
               f"(canned response)", None)
    if name == "list_alerts":
        return (f"[stub:cloudops] {args.get('service','?')}: 1 active alert — "
               f"'elevated p99' (canned response)", None)
    if name == "query_logs":
        return (f"[stub:cloudops] {args.get('service','?')}: 3 matching log "
               f"lines (canned response)", None)
    return (f"[stub:cloudops] {name}({args}) — canned response.", None)


if __name__ == "__main__":
    run_server("cloudops-stub", TOOLS, call_tool)
