# Split-screen Agent Journey — setup and answers to your questions

## Your two-window question — yes, it will work, with one setup requirement

You **cannot** have one `tool-curation-STAGE` folder open in two VS Code
windows with two different `mcp.json` states at once — there's only one file
on disk, so both windows will always see whichever version was saved last.

**What you need instead: two separate folder copies.** Duplicate the folder,
fix one copy permanently to uncurated, the other permanently to curated:

```
tool-curation-uncurated/     ← mcp.json is ALWAYS the uncurated one, never swapped
tool-curation-curated/       ← mcp.json is ALWAYS the curated one, never swapped
visual-monitor/              ← this folder (monitor.py, dashboard.html)
```

Put all three as sibling folders under one parent directory. This works
cleanly because:
- Each window's `${workspaceFolder}` resolves to its own copy, so nothing
  collides.
- The MCP servers are stdio subprocesses (not networked), so there's no port
  conflict between the two windows' servers.
- Each copy gets its **own** `wire.log`, written by servers running inside
  that copy — which is exactly what the split dashboard needs: two
  independent logs to watch side by side.

Set this up once with:
```bash
cp -r tool-curation-STAGE tool-curation-uncurated
cp -r tool-curation-STAGE tool-curation-curated
cp tool-curation-uncurated/.vscode/mcp.uncurated.json tool-curation-uncurated/.vscode/mcp.json
cp tool-curation-curated/.vscode/mcp.curated.json tool-curation-curated/.vscode/mcp.json
```
Open each folder in its own VS Code window. Never swap either one's
`mcp.json` again — that's what makes "two windows" work instead of one
window you keep reconfiguring.

## What this fixes about your original build

**The "already marked correct" problem** was staleness, not a design flaw:
your `CORRECT_TOOLS` check fires the instant `get_slo` appears anywhere in
`wire.log` — including leftover lines from a rehearsal run an hour earlier,
since the log only resets when the file shrinks. This monitor fast-forwards
past everything already in each log **the moment it starts**, and adds a
**Reset button** in the dashboard itself so you can clear the board between
takes without restarting anything. Verified directly: a log pre-populated
with `get_slo` shows **zero** events until something new is written after
startup.

**The reveal was too cheap.** Marking every appearance as "correct" means if
the agent touches the right tool early and keeps exploring, the moment is
already spent by the time it actually settles. Now only the **last**
correct-tool call gets the big pulsing "🎯 FINAL ANSWER" treatment; an
earlier hit (rare, but possible) shows as a smaller amber "correct tool —
still exploring" card instead.

**It's a race now, not two separate readouts.** Both journeys animate in
real time, side by side, in one browser tab — the audience watches the gap
between columns widen live instead of you narrating "this one took more
hops" after the fact. Once both sides reach their final answer, a winner
banner computes and displays automatically.

## Running it

```bash
cd visual-monitor
python3 monitor.py \
  --uncurated-log ../tool-curation-uncurated/wire.log \
  --curated-log   ../tool-curation-curated/wire.log
```
Open `http://127.0.0.1:8765`. Click **Reset** right before you ask your live
question in either VS Code window — this guarantees a clean start regardless
of anything you tested earlier.

## Rehearse the visuals without burning real Copilot calls

```bash
python3 rehearse_replay.py \
  --uncurated-log ../tool-curation-uncurated/wire.log \
  --curated-log   ../tool-curation-curated/wire.log
```
Writes a fake "wanders through decoys" sequence to the uncurated log and a
fake "straight there" sequence to the curated log, with realistic delays, so
you can check timing and animation before spending a real run on it. This
writes to the same log files your real servers write to — click **Reset**
afterward before your actual live run.

## Your question about asking different questions in each window

**Short answer: keep it the same question.** The entire point of this demo
is holding one variable constant (tool count) and changing nothing else —
that's what makes "curated reached it in 1 step, uncurated took 4" a real
comparison instead of an apples-to-oranges anecdote. Two different questions
means two different investigations, and the audience has no way to know
whether the gap was caused by curation or just by one question being harder.

**Recommended, same question both windows:**
> Checkout felt off yesterday, can you take a look?

**If you want variety across separate rehearsals or a second showing of the
talk** (not within the same live demo), here are two comparable alternates —
still oblique, still pointing at the same latency scenario, just reworded so
it doesn't feel like the identical line every time you present it:

- *"Something's not right with checkout since yesterday — can you dig in?"*
- *"A few users are saying checkout feels sluggish today. What's going on?"*

Pick ONE of these three and use it in **both** windows for any given
performance of the talk.

## Files

| File | What it is |
|---|---|
| `monitor.py` | Watches both wire logs, serves the dashboard, exposes `/reset` |
| `dashboard.html` | Split-screen live visualization |
| `rehearse_replay.py` | Fake agent runs for rehearsing the visuals offline |
