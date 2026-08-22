"""
AI Interview Room — MCP Apps (SEP-1865) demo.

    start_interview     visible to model + app; renders the interview room
    submit_answer       app-only; a click in the widget fires a real tools/call
    request_hint        app-only; same mechanism
    finish_interview    app-only; ends the session early

Scoring is deterministic and stdlib-only (no external API, no network) so a
live demo never depends on venue wifi. It measures three independent
dimensions per answer:

    Technical      keyword coverage against the question's own concept list
    Architecture   generic systems-thinking vocabulary (trade-offs, scaling,
                  cost, reliability) — present or absent regardless of topic
    Communication  answer STRUCTURE — length in a sane range, multiple
                  sentences, use of transition words — independent of
                  whether the content itself is correct

These are three real, independently-computed signals, not the same score
copied three times — that was the gap in the first draft of this file.

Run directly for a smoke test:  python3 server.py
Your MCP host launches this as a subprocess — see README.md for wiring.
"""

import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WIDGET_PATH = os.path.join(HERE, "widget.html")
WIRE_LOG = os.environ.get("MCP_WIRE_LOG", "wire.log")

SERVER_NAME = "ai-interviewer"
UI_EXTENSION_ID = "io.modelcontextprotocol/ui"
UI_MIME_TYPE = "text/html;profile=mcp-app"
UI_RESOURCE_URI = "ui://ai-interviewer/interview-room"
# Core MCP protocol version supported by Claude Desktop and VS Code.
# This is not the MCP Apps extension's spec date.
PROTOCOL_VERSION = "2025-11-25"

# ----------------------------------------------------------------------------
# Scoring vocabulary
# ----------------------------------------------------------------------------

ARCHITECTURE_WORDS = [
    "trade-off", "tradeoff", "scalab", "reliab", "latency", "throughput",
    "cost", "maintain", "architecture", "component", "capacity", "resilien",
    "availab", "consist",
]

TRANSITION_WORDS = [
    "first", "second", "third", "then", "next", "because", "therefore",
    "however", "additionally", "finally", "so that", "in order to",
    "for example", "specifically",
]

QUESTION_BANK = {
    "AI Engineer": [
        {"id": "Q1", "topic": "Python", "difficulty": "Warm-up",
         "question": "You have a Python API that suddenly becomes slow under "
                    "concurrent load. How would you investigate it?",
         "keywords": ["profil", "concurr", "latency", "async", "thread",
                     "database", "monitor"],
         "hint": "Think about measuring first: latency breakdown, CPU/I-O, "
                "concurrency and downstream calls."},
        {"id": "Q2", "topic": "LLM Systems", "difficulty": "Intermediate",
         "question": "Design a RAG system that must answer from 100,000 "
                    "internal documents. What would your architecture look "
                    "like?",
         "keywords": ["chunk", "embedding", "vector", "retriev", "rerank",
                     "llm", "metadata", "evaluation"],
         "hint": "Walk through ingestion, chunking, embeddings, retrieval, "
                "reranking and generation."},
        {"id": "Q3", "topic": "MCP", "difficulty": "Intermediate",
         "question": "An MCP server exposes 30 tools to an agent. What "
                    "problems can this create, and how would you design "
                    "around them?",
         "keywords": ["tool", "context", "permission", "schema", "discover",
                     "latency", "security", "select"],
         "hint": "Consider tool discoverability, context size, permissions, "
                "schemas and unnecessary tool calls."},
        {"id": "Q4", "topic": "Production", "difficulty": "Advanced",
         "question": "Your MCP tool works locally but becomes unreliable "
                    "with 500 concurrent users. What would you change "
                    "before production?",
         "keywords": ["timeout", "retry", "rate", "pool", "cache", "observ",
                     "scale", "queue", "circuit"],
         "hint": "Think reliability and capacity: timeouts, retries, rate "
                "limits, pooling, caching and observability."},
        {"id": "Q5", "topic": "System Design", "difficulty": "Advanced",
         "question": "Design an AI interview platform where the interviewer "
                    "adapts the next question based on the candidate's "
                    "previous answer.",
         "keywords": ["state", "score", "feedback", "adaptive", "session",
                     "model", "rubric", "history"],
         "hint": "The key is maintaining interview state and using a "
                "rubric/score to choose the next question."},
    ],
    "MCP Engineer": [
        {"id": "Q1", "topic": "MCP", "difficulty": "Warm-up",
         "question": "What is the difference between an MCP client, MCP "
                    "server and an MCP host?",
         "keywords": ["client", "server", "host", "tool", "resource",
                     "model"],
         "hint": "Describe who owns the conversation, who connects, and who "
                "exposes capabilities."},
        {"id": "Q2", "topic": "MCP Apps", "difficulty": "Intermediate",
         "question": "What changes when an MCP tool returns an interactive "
                    "UI instead of plain text?",
         "keywords": ["ui", "resource", "widget", "host", "sandbox",
                     "tools/call", "app"],
         "hint": "Think about the ui:// resource, host-rendered view and a "
                "UI-triggered tools/call."},
        {"id": "Q3", "topic": "Security", "difficulty": "Intermediate",
         "question": "Why might an MCP tool be visible to the app but "
                    "intentionally hidden from the model?",
         "keywords": ["visibility", "app", "permission", "approval",
                     "human", "security"],
         "hint": "Think about actions that require deliberate human "
                "interaction."},
        {"id": "Q4", "topic": "Production", "difficulty": "Advanced",
         "question": "How would you make an MCP server reliable under high "
                    "concurrency?",
         "keywords": ["timeout", "retry", "rate", "pool", "cache", "observ",
                     "scale", "queue"],
         "hint": "Cover resilience, capacity, observability and graceful "
                "failure."},
        {"id": "Q5", "topic": "Architecture", "difficulty": "Advanced",
         "question": "Design an enterprise MCP gateway for multiple teams, "
                    "tenants and backend systems.",
         "keywords": ["tenant", "auth", "gateway", "policy", "route",
                     "audit", "isolation", "rate"],
         "hint": "Start with identity, tenancy, policy, routing and "
                "auditability."},
    ],
}

# ----------------------------------------------------------------------------
# Session state. One process per host connection, so module-level is fine.
# ----------------------------------------------------------------------------

STATE = {
    "role": "AI Engineer",
    "difficulty": "Mixed",
    "questions": QUESTION_BANK["AI Engineer"],
    "index": 0,
    "scores": [],    # list of per-answer score dicts (see score_answer)
    "answers": [],   # transcript: [{questionId, answer, overall}]
    "active": False,
}

_ui_supported = {"value": False}


def current_question():
    if not STATE["questions"] or STATE["index"] >= len(STATE["questions"]):
        return None
    return STATE["questions"][STATE["index"]]


# ----------------------------------------------------------------------------
# Scoring — three independent dimensions
# ----------------------------------------------------------------------------

def score_technical(answer_lower, keywords):
    hits = [k for k in keywords if k in answer_lower]
    return min(10, round(3 + 1.4 * len(hits))), hits


def score_architecture(answer_lower):
    hits = [w for w in ARCHITECTURE_WORDS if w in answer_lower]
    return min(10, round(3 + 1.3 * len(hits))), hits


def score_communication(answer, answer_lower):
    words = answer.split()
    sentences = [s for s in re.split(r"[.!?]+", answer) if s.strip()]
    transitions = [t for t in TRANSITION_WORDS if t in answer_lower]
    score = 4
    if 20 <= len(words) <= 220:
        score += 2
    if len(sentences) >= 3:
        score += 2
    if transitions:
        score += 2
    return min(10, score)


def score_answer(answer, question):
    text = answer.lower()

    if len(answer.strip()) < 10:
        return {
            "technical": 1, "architecture": 1, "communication": 1,
            "overall": 1.0, "verdict": "Too short to evaluate",
            "feedback": "That answer is too brief to assess. Try walking "
                       "through your reasoning step by step.",
        }

    technical, tech_hits = score_technical(text, question["keywords"])
    architecture, arch_hits = score_architecture(text)
    communication = score_communication(answer, text)
    overall = round((technical + architecture + communication) / 3, 1)

    strengths = ", ".join((tech_hits + arch_hits)[:4]) or None
    if overall >= 8:
        verdict = "Strong answer"
        feedback = (f"Good coverage — you touched: {strengths}."
                    if strengths else "Well-structured and on target.")
    elif overall >= 6:
        verdict = "Good, but incomplete"
        feedback = (f"Solid direction. Strengthen the parts around: "
                   f"{strengths}." if strengths else
                   "Solid structure — add more specific technical detail.")
    else:
        verdict = "Needs more depth"
        core = ", ".join(question["keywords"][:4])
        feedback = f"Try structuring the answer around: {core}."

    return {
        "technical": technical, "architecture": architecture,
        "communication": communication, "overall": overall,
        "verdict": verdict, "feedback": feedback,
    }


def dimension_averages():
    scores = STATE["scores"]
    if not scores:
        return {"technical": 0, "architecture": 0, "communication": 0,
                "overall": 0}
    keys = ("technical", "architecture", "communication", "overall")
    return {k: round(sum(s[k] for s in scores) / len(scores), 1) for k in keys}


# ----------------------------------------------------------------------------
# Wire logging
# ----------------------------------------------------------------------------

def log_wire(direction, message):
    try:
        with open(WIRE_LOG, "a", encoding="utf-8") as fh:
            fh.write(f"[{time.strftime('%H:%M:%S')}] {direction} "
                     f"{json.dumps(message)}\n")
            fh.flush()
    except OSError:
        pass


def diag(text):
    """Diagnostic line to stderr — visible in Claude Desktop's MCP log viewer
    (Settings -> Developer -> Open Logs Folder) and in VS Code's server
    Output panel. Use this, not print(), for anything you want to see while
    debugging why rendering isn't happening."""
    print(f"[{SERVER_NAME}] {text}", file=sys.stderr, flush=True)


# ----------------------------------------------------------------------------
# Tool declarations
# ----------------------------------------------------------------------------

def build_tools():
    start = {
        "name": "start_interview",
        "description": (
            "Start an interactive AI engineering interview. The result "
            "renders as a live interview room UI inside the chat."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "role": {"type": "string",
                        "description": "'AI Engineer' or 'MCP Engineer'"},
                "difficulty": {"type": "string",
                              "description": "Mixed, Junior, Mid, or Senior"},
            },
        },
        "_meta": {"ui": {"resourceUri": UI_RESOURCE_URI,
                        "visibility": ["model", "app"]}},
    }
    submit = {
        "name": "submit_answer",
        "description": (
            "Evaluate the candidate's current answer and advance the "
            "interview. App-only — callable from the interview UI, never "
            "by the model directly."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"answer": {"type": "string"}},
            "required": ["answer"],
        },
        "_meta": {"ui": {"resourceUri": UI_RESOURCE_URI, "visibility": ["app"]}},
    }
    hint = {
        "name": "request_hint",
        "description": "Give the candidate a hint for the current question. "
                       "App-only.",
        "inputSchema": {"type": "object", "properties": {}},
        "_meta": {"ui": {"resourceUri": UI_RESOURCE_URI, "visibility": ["app"]}},
    }
    finish = {
        "name": "finish_interview",
        "description": "End the interview early and generate a scorecard. "
                       "App-only.",
        "inputSchema": {"type": "object", "properties": {}},
        "_meta": {"ui": {"resourceUri": UI_RESOURCE_URI, "visibility": ["app"]}},
    }
    return [start, submit, hint, finish]


def structured_state(extra=None):
    q = current_question()
    total = len(STATE["questions"])
    answered = len(STATE["scores"])
    payload = {
        "role": STATE["role"],
        "difficulty": STATE["difficulty"],
        "active": STATE["active"],
        "questionIndex": STATE["index"] + 1 if STATE["active"] and q else total,
        "totalQuestions": total,
        "answered": answered,
        "averages": dimension_averages(),
        "answers": STATE["answers"],
        "question": q,
    }
    if extra:
        payload.update(extra)
    return payload


# ----------------------------------------------------------------------------
# JSON-RPC plumbing
# ----------------------------------------------------------------------------

def send(message):
    log_wire("<-", message)
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def result(request_id, payload):
    body = dict(payload)
    body["resultType"] = "complete"
    return {"jsonrpc": "2.0", "id": request_id, "result": body}


def error(request_id, code, message_text):
    return {"jsonrpc": "2.0", "id": request_id,
            "error": {"code": code, "message": message_text}}


def handle_initialize(request_id, params):
    client_caps = (params or {}).get("capabilities") or {}
    extensions = client_caps.get("extensions") or {}
    ui_ext = extensions.get(UI_EXTENSION_ID)

    diag(f"client capabilities.extensions = {json.dumps(extensions)}")

    # Lenient detection on purpose: accept either an exact mimeType match, or
    # simply the presence of the extension key at all. A too-strict check
    # here is a plausible reason a real host's UI never renders even though
    # everything else works — better to be generous on the way in.
    if ui_ext and UI_MIME_TYPE in (ui_ext.get("mimeTypes") or []):
        _ui_supported["value"] = True
    elif ui_ext is not None:
        diag("client declared the ui extension but without our exact "
            "mimeType — treating as supported anyway")
        _ui_supported["value"] = True
    else:
        _ui_supported["value"] = False

    diag(f"ui_supported = {_ui_supported['value']}")

    caps = {"tools": {}, "resources": {}}
    if _ui_supported["value"]:
        # Capability negotiation is bidirectional — declaring the client's
        # support back to it is what a compliant server is supposed to do.
        # Omitting this is the single most likely reason a host renders
        # nothing despite everything else being correct.
        caps["extensions"] = {UI_EXTENSION_ID: {"mimeTypes": [UI_MIME_TYPE]}}

    send(result(request_id, {
        "protocolVersion": PROTOCOL_VERSION,
        "capabilities": caps,
        "serverInfo": {"name": SERVER_NAME, "version": "0.2.0"},
    }))


def handle_resources_list(request_id):
    send(result(request_id, {
        "resources": [{
            "uri": UI_RESOURCE_URI,
            "name": "ai_interview_room",
            "description": "Interactive AI interview room",
            "mimeType": UI_MIME_TYPE,
        }],
        "ttlMs": 60_000, "cacheScope": "public",
    }))


def handle_resources_read(request_id, params):
    uri = (params or {}).get("uri")
    if uri != UI_RESOURCE_URI:
        return send(error(request_id, -32602, f"Unknown resource: {uri}"))
    try:
        with open(WIDGET_PATH, "r", encoding="utf-8") as fh:
            html = fh.read()
    except OSError as exc:
        return send(error(request_id, -32603, f"Could not read widget: {exc}"))
    send(result(request_id, {
        "contents": [{
            "uri": UI_RESOURCE_URI,
            "mimeType": UI_MIME_TYPE,
            "text": html,
            "_meta": {"ui": {"prefersBorder": True}},
        }],
    }))


def handle_tools_list(request_id):
    send(result(request_id, {"tools": build_tools(),
                             "ttlMs": 0, "cacheScope": "private"}))


def handle_tools_call(request_id, params):
    name = (params or {}).get("name")
    args = (params or {}).get("arguments") or {}

    if name == "start_interview":
        role = args.get("role") or "AI Engineer"
        if role not in QUESTION_BANK:
            role = "AI Engineer"
        STATE.update({
            "role": role,
            "difficulty": args.get("difficulty") or "Mixed",
            "questions": QUESTION_BANK[role],
            "index": 0, "scores": [], "answers": [], "active": True,
        })
        q = current_question()
        return send(result(request_id, {
            "content": [{"type": "text",
                        "text": f"Interview started for {role}. "
                               f"Question 1 of {len(STATE['questions'])}: "
                               f"{q['question']}"}],
            "structuredContent": structured_state(),
        }))

    if name == "submit_answer":
        if not STATE["active"] or not current_question():
            return send(error(request_id, -32602, "No active interview"))
        answer = str(args.get("answer") or "").strip()
        if not answer:
            return send(error(request_id, -32602, "Answer cannot be empty"))

        q = current_question()
        scored = score_answer(answer, q)
        STATE["scores"].append(scored)
        STATE["answers"].append({"questionId": q["id"], "answer": answer,
                                 "overall": scored["overall"]})
        STATE["index"] += 1
        finished = STATE["index"] >= len(STATE["questions"])

        extra = {"feedback": scored, "finished": finished}
        if finished:
            STATE["active"] = False
            extra["finalAverages"] = dimension_averages()

        return send(result(request_id, {
            "content": [{"type": "text",
                        "text": f"{scored['verdict']}. Overall "
                               f"{scored['overall']}/10."}],
            "structuredContent": structured_state(extra),
        }))

    if name == "request_hint":
        q = current_question()
        if not STATE["active"] or not q:
            return send(error(request_id, -32602, "No active interview"))
        return send(result(request_id, {
            "content": [{"type": "text", "text": f"Hint: {q['hint']}"}],
            "structuredContent": structured_state({"hint": q["hint"]}),
        }))

    if name == "finish_interview":
        STATE["active"] = False
        return send(result(request_id, {
            "content": [{"type": "text",
                        "text": f"Interview ended. Overall "
                               f"{dimension_averages()['overall']}/10."}],
            "structuredContent": structured_state({
                "finished": True, "finalAverages": dimension_averages()}),
        }))

    send(error(request_id, -32602, f"Unknown tool: {name}"))


def handle(message):
    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params") or {}

    if method == "initialize":
        return handle_initialize(request_id, params)
    if method == "notifications/initialized":
        return
    if method == "resources/list":
        return handle_resources_list(request_id)
    if method == "resources/read":
        return handle_resources_read(request_id, params)
    if method == "tools/list":
        return handle_tools_list(request_id)
    if method == "tools/call":
        return handle_tools_call(request_id, params)

    if request_id is not None:
        send(error(request_id, -32601, f"Unknown method: {method}"))


def main():
    diag(f"reading stdio, logging wire to {WIRE_LOG}")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            diag(f"bad frame (not valid JSON): {line!r}")
            continue
        log_wire("->", message)
        try:
            handle(message)
        except Exception as exc:
            request_id = message.get("id")
            if request_id is not None:
                send(error(request_id, -32603, f"{type(exc).__name__}: {exc}"))
            diag(f"unhandled exception on {message.get('method')}: {exc}")


if __name__ == "__main__":
    main()
