#!/usr/bin/env python3
"""
Protocol self-test for the AI Interview Room MCP Apps server.

Specifically checks the three bugs found in the first draft of this demo:

  1. Bidirectional capability negotiation — the server must declare its OWN
    extensions.io.modelcontextprotocol/ui support back in the initialize
    RESPONSE, not just read the client's declaration.
  2. Malformed-JSON robustness — a bad frame must not crash the process
    (the original main() loop could NameError on the very first bad line).
  3. Every tool schema is valid JSON Schema (no array without items) — the
    same class of bug that broke the tool-curation demo in VS Code.

Also exercises the full interview flow end to end, including the new
three-dimension scoring, and confirms app-only visibility is declared
correctly on all three interactive tools.

This CANNOT prove the widget actually renders in a real host — only Claude
Desktop or VS Code can prove that. See README.md.

    python3 selftest.py
"""

import json
import os
import subprocess
import sys

RED, GREEN, DIM, BOLD, RESET = "\033[31m", "\033[32m", "\033[2m", "\033[1m", "\033[0m"
HERE = os.path.dirname(os.path.abspath(__file__))
failures = []


def check(label, condition, detail=""):
    if condition:
        print(f"  {GREEN}✓{RESET} {label}")
    else:
        print(f"  {RED}✗ {label}{RESET}  {DIM}{detail}{RESET}")
        failures.append(label)


class Session:
    def __init__(self, wire_log):
        env = dict(os.environ)
        env["MCP_WIRE_LOG"] = wire_log
        self.proc = subprocess.Popen(
            [sys.executable, "server.py"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, cwd=HERE, text=True, bufsize=1, env=env,
        )
        self._id = 0

    def send_raw(self, raw_line):
        self.proc.stdin.write(raw_line + "\n")
        self.proc.stdin.flush()

    def send(self, method, params=None):
        self._id += 1
        msg = {"jsonrpc": "2.0", "id": self._id, "method": method,
              "params": params or {}}
        self.send_raw(json.dumps(msg))
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError(f"no response. stderr: {self.proc.stderr.read()}")
        return json.loads(line)

    def close(self):
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def find_tool(listing, name):
    for tool in listing["result"]["tools"]:
        if tool["name"] == name:
            return tool
    return None


def check_schema_validity(tools):
    problems = []

    def walk(node, path):
        if not isinstance(node, dict):
            return
        if node.get("type") == "array" and "items" not in node:
            problems.append(path)
        for prop_name, prop_schema in (node.get("properties") or {}).items():
            walk(prop_schema, f"{path}.{prop_name}")
        if "items" in node:
            walk(node["items"], f"{path}.items")

    for tool in tools:
        walk(tool.get("inputSchema", {}), tool["name"])
    return problems


def main():
    import tempfile
    print(f"{BOLD}ai-interview-room: protocol self-test{RESET}")
    print(f"{DIM}(server-side plumbing only — real rendering needs a real "
          f"host, see README){RESET}")

    with tempfile.TemporaryDirectory() as tmp:
        wire_log = os.path.join(tmp, "wire.log")

        # ---- Bug 1: bidirectional capability negotiation -------------------
        print(f"\n{BOLD}capability negotiation{RESET}")
        s = Session(wire_log)
        try:
            init = s.send("initialize", {"capabilities": {"extensions": {
                "io.modelcontextprotocol/ui": {
                    "mimeTypes": ["text/html;profile=mcp-app"]},
            }}})
            server_caps = init.get("result", {}).get("capabilities", {})
            check("server declares its OWN ui extension support back",
                  "io.modelcontextprotocol/ui" in (server_caps.get("extensions") or {}),
                  json.dumps(server_caps))
            check("protocolVersion is the core MCP version, not the "
                  "extension's spec date",
                init.get("result", {}).get("protocolVersion") == "2025-11-25",
                  init.get("result", {}).get("protocolVersion"))

            listing = s.send("tools/list")
            start = find_tool(listing, "start_interview")
            submit = find_tool(listing, "submit_answer")
            hint = find_tool(listing, "request_hint")
            finish = find_tool(listing, "finish_interview")

            check("start_interview has _meta.ui.resourceUri",
                  start["_meta"]["ui"]["resourceUri"] ==
                  "ui://ai-interviewer/interview-room")
            check("submit_answer is visibility=['app'] (hidden from model)",
                  submit["_meta"]["ui"]["visibility"] == ["app"])
            check("request_hint is visibility=['app']",
                  hint["_meta"]["ui"]["visibility"] == ["app"])
            check("finish_interview is visibility=['app']",
                  finish["_meta"]["ui"]["visibility"] == ["app"])

            problems = check_schema_validity(listing["result"]["tools"])
            check("no array-without-items in any tool schema",
                  not problems, str(problems))

            resource = s.send("resources/read",
                              {"uri": "ui://ai-interviewer/interview-room"})
            content = resource["result"]["contents"][0]
            check("resource mimeType is exactly text/html;profile=mcp-app",
                  content["mimeType"] == "text/html;profile=mcp-app")
            html = content["text"]
            check("widget performs the ui/initialize handshake",
                  "ui/initialize" in html and "ui/notifications/initialized" in html)
            check("widget can call all three app-only tools",
                  all(name in html for name in
                      ["submit_answer", "request_hint", "finish_interview"]))
        finally:
            s.close()

        # ---- Bug 2: malformed JSON must not crash the process --------------
        print(f"\n{BOLD}robustness{RESET}")
        s = Session(wire_log)
        try:
            s.send("initialize")
            s.send_raw("this is not json at all { [ }")
            still_alive = s.send("tools/list")
            check("malformed frame does not crash the server",
                  "result" in still_alive, json.dumps(still_alive)[:150])
        finally:
            s.close()

        # ---- Full interview flow, three-dimension scoring -------------------
        print(f"\n{BOLD}full interview flow{RESET}")
        s = Session(wire_log)
        try:
            s.send("initialize", {"capabilities": {"extensions": {
                "io.modelcontextprotocol/ui": {
                    "mimeTypes": ["text/html;profile=mcp-app"]},
            }}})

            started = s.send("tools/call", {"name": "start_interview",
                                            "arguments": {"role": "AI Engineer",
                                                         "difficulty": "Senior"}})
            sc = started["result"]["structuredContent"]
            check("interview starts on question 1 of 5",
                  sc["question"]["id"] == "Q1" and sc["totalQuestions"] == 5,
                  json.dumps(sc)["question"] if False else json.dumps(sc)[:150])

            hint = s.send("tools/call", {"name": "request_hint", "arguments": {}})
            check("request_hint returns a hint",
                  bool(hint["result"]["structuredContent"].get("hint")))

            empty = s.send("tools/call", {"name": "submit_answer",
                                          "arguments": {"answer": ""}})
            check("empty answer is rejected with an error, not a crash",
                  "error" in empty, json.dumps(empty))

            good_answer = (
                "First I'd profile the request path to find where latency "
                "is concentrated, then check concurrency and thread pool "
                "saturation. Because the bottleneck could be database calls, "
                "I would add monitoring and tracing, and consider async "
                "processing and caching to reduce load, weighing the "
                "trade-off between complexity and reliability."
            )
            answered = s.send("tools/call", {"name": "submit_answer",
                                             "arguments": {"answer": good_answer}})
            fb = answered["result"]["structuredContent"]["feedback"]
            check("a substantive answer scores reasonably across all 3 dimensions",
                  fb["technical"] >= 5 and fb["architecture"] >= 5
                  and fb["communication"] >= 6,
                  json.dumps(fb))
            check("advanced to question 2",
                  answered["result"]["structuredContent"]["question"]["id"] == "Q2")

            weak_answer = "idk maybe check logs"
            weak_result = s.send("tools/call", {"name": "submit_answer",
                                                "arguments": {"answer": weak_answer}})
            weak_fb = weak_result["result"]["structuredContent"]["feedback"]
            check("a weak answer scores meaningfully lower than a strong one",
                  weak_fb["overall"] < fb["overall"], json.dumps(weak_fb))

            # Fast-forward through the remaining questions.
            final = None
            for _ in range(10):
                r = s.send("tools/call", {"name": "submit_answer",
                                          "arguments": {"answer": good_answer}})
                if r["result"]["structuredContent"].get("finished"):
                    final = r
                    break
            check("interview reaches a finished state", final is not None)
            if final:
                avgs = final["result"]["structuredContent"]["finalAverages"]
                check("final averages include all three dimensions",
                      all(k in avgs for k in
                          ("technical", "architecture", "communication", "overall")),
                      json.dumps(avgs))

            unknown = s.send("tools/call", {"name": "submit_answer",
                                            "arguments": {"answer": "late answer"}})
            check("submitting after the interview ends returns an error",
                  "error" in unknown)
        finally:
            s.close()

        check("wire log was written", os.path.exists(wire_log)
              and os.path.getsize(wire_log) > 0)

    print()
    if failures:
        print(f"{RED}{BOLD}{len(failures)} check(s) failed:{RESET}")
        for name in failures:
            print(f"  - {name}")
        sys.exit(1)

    print(f"{GREEN}{BOLD}All server-side checks passed.{RESET}")
    print(f"{DIM}This does not prove the widget renders anywhere. Load it in "
          f"a real host and verify with your own eyes — see README.{RESET}")


if __name__ == "__main__":
    main()
