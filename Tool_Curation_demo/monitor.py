"""
Split-screen agent journey monitor.

Watches TWO wire logs at once — one from an uncurated VS Code window, one
from a curated one — and serves a single dashboard that animates both
journeys side by side, live, as they happen.

Two things this fixes versus a single-log version:

  1. STALENESS. A log from a previous rehearsal run sitting on disk would
    get read on startup and instantly mark "correct" before your actual
    live question even started. This monitor fast-forwards past everything
    already in each log at startup, and exposes a /reset endpoint (wired to
    a button in the dashboard) so you can clear the board between takes
    without restarting anything.

  2. THE REVEAL WAS TOO CHEAP. Marking every appearance of the correct tool
    as "correct" makes the reveal meaningless if the agent calls it, moves
    on, and comes back to it. Only the LAST occurrence of a correct tool
    gets the big "final answer" treatment; earlier ones (if any) are shown
    as a lighter, no-fanfare hit — correct, but not yet the one the agent
    settled on.

Run:
    python3 monitor.py \
        --uncurated-log ../tool-curation-uncurated/wire.log \
        --curated-log   ../tool-curation-curated/wire.log \
        --correct-tool  get_slo \
        --port 8765

Then open http://127.0.0.1:8765
"""

import argparse
import json
import os
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DASHBOARD = os.path.join(BASE_DIR, "dashboard.html")

LINE_RE = re.compile(r"\[(\d\d:\d\d:\d\d)\]\s+(.+?)\s+(->|<-)\s+(.*)")
TOOL_CALL_RE = re.compile(r"tools/call\s+([A-Za-z0-9_\-]+)")

# server key (as used in mcp.json) -> filename in the servers/ folder
SERVER_FILES = {
    "incidents": "incidents.py",
    "github-stub": "github_stub.py",
    "filesystem-stub": "filesystem_stub.py",
    "cloudops-stub": "cloudops_stub.py",
}

# Fallback numbers if --servers-dir / --curated-config aren't found — these
# are the real measured values from the reference tool-curation build, so
# the panel still shows something true even if the paths are wrong.
FALLBACK_SURFACE = {
    "uncurated": {"tools": 58, "chars": 12850, "tokens": 3212},
    "curated": {"tools": 8, "chars": 1833, "tokens": 458},
}


def _load_tools(py_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("srv", py_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, "TOOLS", [])


def _read_curated_filters(curated_config_path):
    """Parses the curated mcp.json and returns {server_key: set(tool_names)}
    for any server that has a TOOLS_FILTER env var — mirrors exactly what
    proto.py's run_server() does at runtime, so this can never silently
    drift from the servers' actual behavior."""
    filters = {}
    if not curated_config_path or not os.path.exists(curated_config_path):
        return filters
    with open(curated_config_path) as fh:
        config = json.load(fh)
    for key, entry in (config.get("servers") or {}).items():
        raw = (entry.get("env") or {}).get("TOOLS_FILTER")
        if raw:
            filters[key] = {name.strip() for name in raw.split(",") if name.strip()}
    return filters


def compute_tool_surface(servers_dir, curated_config_path):
    if not servers_dir or not os.path.isdir(servers_dir):
        return FALLBACK_SURFACE
    try:
        filters = _read_curated_filters(curated_config_path)
        uncurated_tools, curated_tools = [], []
        for key, filename in SERVER_FILES.items():
            path = os.path.join(servers_dir, filename)
            if not os.path.exists(path):
                continue
            tools = _load_tools(path)
            uncurated_tools += tools
            keep = filters.get(key)
            curated_tools += tools if keep is None else \
                [t for t in tools if t["name"] in keep]

        u_json = json.dumps(uncurated_tools)
        c_json = json.dumps(curated_tools)
        return {
            "uncurated": {"tools": len(uncurated_tools), "chars": len(u_json),
                         "tokens": len(u_json) // 4},
            "curated": {"tools": len(curated_tools), "chars": len(c_json),
                       "tokens": len(c_json) // 4},
        }
    except Exception as exc:
        print(f"[monitor] could not compute live tool surface ({exc}), "
             f"using fallback numbers", flush=True)
        return FALLBACK_SURFACE


class Side:
    """Independent read-state for one wire log (one VS Code window)."""

    def __init__(self, name, log_path, correct_tools):
        self.name = name
        self.log_path = log_path
        self.correct_tools = correct_tools
        self.events = []
        self.pending = {}   # server_name -> list of in-flight events
        self.last_position = 0
        self.next_id = 1
        self.reset(seek_to_end=True)  # never show stale history on startup

    def reset(self, seek_to_end):
        """
        seek_to_end=True: forget history, start counting only NEW lines from
        this moment on — this is what makes a run feel genuinely live.
        seek_to_end=False: also used internally when a log file shrinks
        (recreated), where starting from 0 is correct instead.
        """
        self.events = []
        self.pending = {}
        self.next_id = 1
        if seek_to_end and os.path.exists(self.log_path):
            self.last_position = os.path.getsize(self.log_path)
        else:
            self.last_position = 0

    def _extract_tool(self, payload):
        match = TOOL_CALL_RE.search(payload)
        if match:
            return match.group(1)
        try:
            obj = json.loads(payload)
            params = obj.get("params", {})
            if params.get("method") == "tools/call" or obj.get("method") == "tools/call":
                return params.get("name")
        except Exception:
            pass
        return None

    def poll(self):
        if not os.path.exists(self.log_path):
            return
        size = os.path.getsize(self.log_path)
        if size < self.last_position:
            # Log was truncated/recreated — genuinely start over.
            self.reset(seek_to_end=False)

        with open(self.log_path, "r", encoding="utf-8", errors="ignore") as fh:
            fh.seek(self.last_position)
            for raw in fh:
                match = LINE_RE.match(raw.strip())
                if not match:
                    continue
                timestamp, server, direction, payload = match.groups()
                server = server.strip()
                payload = payload.strip()

                if direction == "->":
                    tool = self._extract_tool(payload)
                    if not tool:
                        continue
                    event = {
                        "id": self.next_id, "timestamp": timestamp,
                        "server": server, "tool": tool,
                        "correct": tool in self.correct_tools,
                        "final": False,  # decided below, once we know it's the LAST hit
                    }
                    self.next_id += 1
                    self.events.append(event)
                    self.pending.setdefault(server, []).append(event)
                elif direction == "<-":
                    queue = self.pending.get(server)
                    if queue:
                        queue.pop(0)
            self.last_position = fh.tell()

        # Only the LAST correct-tool event gets the "final answer" reveal.
        last_correct = None
        for event in self.events:
            event["final"] = False
            if event["correct"]:
                last_correct = event
        if last_correct:
            last_correct["final"] = True

    def new_events_since(self, since_id):
        return [e for e in self.events if e["id"] > since_id]

    def last_id(self, fallback=0):
        return self.events[-1]["id"] if self.events else fallback


class Monitor:
    def __init__(self, uncurated_log, curated_log, correct_tools, surface):
        self.sides = {
            "uncurated": Side("uncurated", uncurated_log, correct_tools),
            "curated": Side("curated", curated_log, correct_tools),
        }
        self.surface = surface

    def poll_all(self):
        for side in self.sides.values():
            side.poll()

    def reset_all(self):
        for side in self.sides.values():
            side.reset(seek_to_end=True)


def make_handler(monitor):
    class Handler(BaseHTTPRequestHandler):
        def send_json(self, data, status=200):
            body = json.dumps(data).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            parsed = urlparse(self.path)

            if parsed.path == "/":
                with open(DASHBOARD, "rb") as fh:
                    body = fh.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if parsed.path == "/events":
                monitor.poll_all()
                query = parse_qs(parsed.query)
                since_u = int(query.get("sinceU", ["0"])[0])
                since_c = int(query.get("sinceC", ["0"])[0])
                u = monitor.sides["uncurated"]
                c = monitor.sides["curated"]
                self.send_json({
                    "uncurated": {"events": u.new_events_since(since_u),
                                 "last": u.last_id(since_u)},
                    "curated": {"events": c.new_events_since(since_c),
                               "last": c.last_id(since_c)},
                })
                return

            if parsed.path == "/surface":
                self.send_json(monitor.surface)
                return

            if parsed.path == "/reset":
                monitor.reset_all()
                self.send_json({"ok": True})
                return

            self.send_error(404)

        def log_message(self, fmt, *args):
            pass

    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--uncurated-log",
                        default="../tool-curation-uncurated/wire.log")
    parser.add_argument("--curated-log",
                        default="../tool-curation-curated/wire.log")
    parser.add_argument("--correct-tool", action="append",
                        default=None,
                        help="repeatable; defaults to get_slo")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--servers-dir", default=None,
                        help="path to the servers/ folder, for computing the "
                             "real tool-surface size (character/token count). "
                             "If omitted, falls back to reference numbers.")
    parser.add_argument("--curated-config", default=None,
                        help="path to mcp.curated.json, to know which tools "
                             "the curated side actually keeps")
    args = parser.parse_args()

    correct_tools = set(args.correct_tool) if args.correct_tool else {"get_slo"}
    surface = compute_tool_surface(args.servers_dir, args.curated_config)

    uncurated_path = os.path.abspath(os.path.join(BASE_DIR, args.uncurated_log))
    curated_path = os.path.abspath(os.path.join(BASE_DIR, args.curated_log))

    monitor = Monitor(uncurated_path, curated_path, correct_tools, surface)

    print()
    print("=" * 50)
    print(" MCP Agent Journey Monitor — split screen")
    print("=" * 50)
    print()
    print(f"  uncurated log : {uncurated_path}"
         f"  {'(missing)' if not os.path.exists(uncurated_path) else ''}")
    print(f"  curated log   : {curated_path}"
         f"  {'(missing)' if not os.path.exists(curated_path) else ''}")
    print(f"  correct tool(s): {sorted(correct_tools)}")
    print()
    print(f"  tool surface — uncurated: {surface['uncurated']['tools']} tools, "
         f"{surface['uncurated']['chars']} chars, ~{surface['uncurated']['tokens']} tokens")
    print(f"  tool surface — curated:   {surface['curated']['tools']} tools, "
         f"{surface['curated']['chars']} chars, ~{surface['curated']['tokens']} tokens")
    print()
    print(f"  Open: http://127.0.0.1:{args.port}")
    print()
    print("  Both logs are read from THIS MOMENT forward — anything already")
    print("  in them is ignored. Use the Reset button before each live take.")
    print()

    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(monitor))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
