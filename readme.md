# 🚀 MCP Dev Days Coimbatore 2026 — Building MCP Servers That Survive Real Users

Welcome to the official repository for my session at **MCP Dev Days Coimbatore 2026**.

This session explores what happens when MCP moves beyond the quickstart and real AI agents start using your tools — from tool design and curation to interactive MCP applications and production considerations.

---

## 📁 What's Inside This Repo

| Folder / File | Description |
|---|---|
| `slides/` | 📊 PowerPoint presentation used in the session |
| `ai-interviewer/` | 🎯 Interactive AI Interview Room built with MCP |
| `tool-curation/` | 🧠 Curated vs Uncurated MCP agent demo |
| `tool-curation/monitor/` | 📡 Live visualization of agent tool journeys |
| `README.md` | 📘 This file |

---

## 🎯 Demos

### 🔹 AI Interview Room

An interactive AI-powered interview experience built using MCP.

The demo shows how an MCP server can provide an interactive UI and workflow rather than simply returning text from a tool call.

### 🔹 Curated vs Uncurated MCP

A live demonstration of how the **tool surface exposed to an agent** can affect tool selection.

The same question is given to two agents:

- 🔴 **Uncurated MCP** — larger toolset with multiple possible choices
- 🟢 **Curated MCP** — focused toolset designed for the task

The included live monitor visualizes the agent's tool journey in real time.

```text
Same Model
     │
     ├── 🔴 Uncurated → More tools → More exploration
     │
     └── 🟢 Curated   → Fewer tools → Focused selection

📚 What You'll Learn

✅ MCP architecture and core primitives
✅ How to build your own MCP server
✅ Designing tools that agents can choose correctly
✅ Why tool sprawl can affect agent behavior and context
✅ How tool curation reduces the agent's search space
✅ MCP observability and live tool-call tracing
✅ Moving MCP beyond local development toward production

🎤 Session

MCP: The Part After “It Works”

📅 22 August 2026
📍 SIEMA & COINDIA, Race Course, Coimbatore
👤 Goutham Nivass

🔗 Resources

📊 Slides: slides/
💻 Demo Code: Available in the demo folders above
👨‍💻 GitHub: Goutham Nivass