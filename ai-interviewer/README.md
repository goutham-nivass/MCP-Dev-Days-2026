# AI Interview Room — fixed, hardened, improved

This is your original idea, debugged and extended. It's a genuinely good
concept — nobody else on the agenda will show a tool call that becomes a
scored, adaptive, interactive interview instead of a paragraph.

## What was actually broken

**1. The config pointed at a module that doesn't exist.** Your
`claude_desktop_config.snippet.txt` had:
```json
"args": ["-m", "mcpapps.server"]
```
but the real file is a flat `server.py` — there is no `mcpapps` package.
This is almost certainly why nothing rendered: Claude Desktop was likely
failing to even *launch* the process, silently, with a
`ModuleNotFoundError` you'd only see by opening the logs. Fixed to a direct
script path in both configs.

**2. The server never declared its own MCP Apps support back.** Capability
negotiation in MCP is bidirectional: the client says what it supports in
`initialize`, and a compliant server is supposed to confirm what *it*
supports in the `initialize` **response**. The original code only ever read
the client's declaration and never echoed anything back. A strict host may
reasonably decide not to trust `_meta.ui` fields from a server that never
confirmed it understands the extension. Fixed — see `handle_initialize` in
`server.py`.

**3. A malformed line could crash the whole process.** The original
`main()` loop's `except` block referenced a `message` variable that was
undefined if the very first line failed to parse as JSON — one bad frame
from the host and the server dies with a `NameError`, silently, mid-demo.
Fixed by separating parse-errors from handling-errors.

I can't fully verify bug #2 was *the* fix without a real host to render
against — but it's a genuine spec-compliance gap regardless, and I built in
diagnostic logging specifically so you can confirm it yourself (see below).

## What's actually new

**Three real scoring dimensions, not one score copied three times.** Your
original mockup showed Technical / Architecture / Communication bars, but
the scoring function only ever computed one number. Now:
- **Technical** — keyword coverage against each question's own concept list
- **Architecture** — generic systems-thinking vocabulary (trade-offs,
  scaling, cost, reliability), independent of topic
- **Communication** — answer *structure*: length in a sane range, multiple
  sentences, transition words — independent of whether the content is
  actually correct

These are computed independently and the self-test proves a weak answer
scores lower than a strong one across all three, not just coincidentally.

## Verify the plumbing first (no host needed)

```bash
cd ai-interviewer
python3 selftest.py
```

20 checks: capability negotiation, tool visibility, schema validity,
crash-resistance on malformed input, and a full five-question interview
including a deliberately weak answer to confirm scoring actually
discriminates. **This cannot prove the widget renders anywhere** — only a
real host proves that.

## Wire it into Claude Desktop

See `claude_desktop_config.snippet.txt` for the exact block and the bug it
fixes. Fully quit and reopen Claude Desktop after editing.

## If it STILL doesn't render

Don't guess — read the log. Settings → Developer → Open Logs Folder, find
the `ai-interviewer` log. Every diagnostic line is prefixed `[ai-interviewer]`
and includes:
```
[ai-interviewer] client capabilities.extensions = {...}
[ai-interviewer] ui_supported = True
```
- **Nothing in the log at all, or a Python traceback** → the process never
  launched correctly. Check the path in your config is actually absolute
  and correct, and that `python` resolves on your system (try `python3` or
  the full interpreter path if it doesn't).
- **The log looks normal, `ui_supported = True`, but no widget appears** →
  the server side is confirmed working; the gap is specifically in how this
  version of Claude Desktop renders `_meta.ui` results, which is something
  only Anthropic's client team can help further with. Fall back to
  narrating the capability rather than live-rendering it.
- **`ui_supported = False`** → Claude Desktop isn't declaring the extension
  in its own `initialize` request. Check you're on a recent Claude Desktop
  version.

## Staging

```
┌───────────────────────────────┬───────────────────────────┐
│ PANE 1  Claude Desktop —      │ PANE 2                    │
│ the interview room the        │ tail -f wire.log (or       │
│ audience watches               │ Get-Content -Wait on       │
│                                 │ Windows)                   │
└───────────────────────────────┴───────────────────────────┘
```

Ask:
> Start an AI Engineer interview for me at senior level.

Answer a question in the widget itself, watch the score bars fill in three
independent dimensions, click through a couple more, then either finish
early or let it run to the scorecard. Point out, at some point:

> "I never told the model about `submit_answer` or `request_hint` — they're
> declared app-only. Every click in this widget is a real, audited MCP tool
> call the model literally cannot see or trigger itself."

## Files

| File | What it is |
|---|---|
| `server.py` | Fixed server — bidirectional capability negotiation, crash-safe parsing, 3-dimension scoring |
| `widget.html` | Rebuilt interview room — progress bar, live score bars, final scorecard |
| `selftest.py` | 20 protocol-level checks, no host needed |
| `claude_desktop_config.snippet.txt` | Fixed config + the exact bug it corrects |
| `.vscode/mcp.json` | VS Code wiring, same fix applied |
