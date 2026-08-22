"""
Shared stdio JSON-RPC plumbing used by the servers in this folder.
"""

import json
import os
import sys
import time

WIRE_LOG = os.environ.get("MCP_WIRE_LOG", "wire.log")


def log_wire(server_name, direction, message):
    try:
        with open(WIRE_LOG, "a") as fh:
            fh.write(f"[{time.strftime('%H:%M:%S')}] {server_name:<12} "
                     f"{direction} {message.get('method') or 'response'}"
                     f"{'  ' + message['params']['name'] if message.get('params', {}).get('name') else ''}\n")
            fh.flush()
    except OSError:
        pass


def run_server(server_name, tools, call_tool):
    """
    tools: list of tool dicts (name, description, inputSchema)
    call_tool(name, arguments) -> (content_text, structured_content | None)

    If the TOOLS_FILTER env var is set (comma-separated tool names), only
    those tools are advertised via tools/list.
    tools/call still works for anything defined, same as real hosts that
    filter what the MODEL sees without removing what the APP can invoke.
    """
    filter_env = os.environ.get("TOOLS_FILTER", "").strip()
    if filter_env:
        allowed = {name.strip() for name in filter_env.split(",") if name.strip()}
        advertised = [t for t in tools if t["name"] in allowed]
    else:
        advertised = tools

    def send(message):
        log_wire(server_name, "<-", message)
        sys.stdout.write(json.dumps(message) + "\n")
        sys.stdout.flush()

    def result(request_id, payload):
        body = dict(payload)
        body["resultType"] = "complete"
        body["_meta"] = {"io.modelcontextprotocol/serverInfo": {"name": server_name}}
        return {"jsonrpc": "2.0", "id": request_id, "result": body}

    def error(request_id, code, message_text):
        return {"jsonrpc": "2.0", "id": request_id,
                "error": {"code": code, "message": message_text,
                         "data": {"servedBy": server_name}}}

    def handle(message):
        method = message.get("method")
        request_id = message.get("id")
        params = message.get("params") or {}

        if method == "initialize":
            return send(result(request_id, {
                "protocolVersion": "2026-07-28",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": server_name, "version": "0.1.0"},
            }))
        if method == "notifications/initialized":
            return
        if method == "tools/list":
            return send(result(request_id, {"tools": advertised,
                                             "ttlMs": 60_000,
                                             "cacheScope": "public"}))
        if method == "tools/call":
            name = params.get("name")
            args = params.get("arguments") or {}
            try:
                text, structured = call_tool(name, args)
            except KeyError:
                return send(error(request_id, -32602, f"Unknown tool: {name}"))
            payload = {"content": [{"type": "text", "text": text}]}
            if structured is not None:
                payload["structuredContent"] = structured
            return send(result(request_id, payload))

        if request_id is not None:
            send(error(request_id, -32601, f"Unknown method: {method}"))

    print(f"[{server_name}] {len(advertised)}/{len(tools)} tools advertised "
          f"(filter={'on' if filter_env else 'off'}), logging wire to {WIRE_LOG}",
          file=sys.stderr, flush=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            print(f"[{server_name}] bad frame: {line!r}", file=sys.stderr)
            continue
        log_wire(server_name, "->", message)
        try:
            handle(message)
        except Exception as exc:
            request_id = message.get("id")
            if request_id is not None:
                send(error(request_id, -32603, f"{type(exc).__name__}: {exc}"))
