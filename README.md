# Comms Engine v3 — One Brief, Every Audience

A multi-audience communications system with a gated workflow, human-in-the-loop approval, dependency tracking, and automated deployment to Slack, Klaviyo, Canva, and Google Drive.

## The Problem

When a company launches a product, someone (usually a Chief of Staff or ops lead) has to coordinate a cascading sequence across internal teams and external audiences: figure out who needs to know, decide what each group should and should not hear, write tailored versions for each, verify none of them contradict each other, track dependencies between teams, and sequence the rollout so nothing leaks early or deploys before it is ready.

This takes hours per launch. The judgment is high-value; the execution is repetitive. This system automates the execution while keeping the judgment in human hands.

## What This Does

A single situation brief enters the pipeline. The system generates tailored drafts for every audience, runs a sensitivity scan and cross-audience consistency check, surfaces items that need human confirmation, tracks real-world dependencies (product specs, photography), and deploys approved comms through the channels the team already uses.

### The Workflow

```
PHASE 1: Generate (automated, ~60 sec, ~$0.12)
    |
GATE 1: Resolve flags + acknowledge risks (simultaneous, human)
    |
PHASE 2: Internal deploy -> Slack channels + Google Drive (automated)
    |
TRACKING: Marketing imagery status + Ops spec submission (async, human)
    |   - Path A: Images available -> proceed
    |   - Path B: Sample on hand -> photoshoot deadline set
    |   - Path C: No product -> ALERT all team + auto-book meeting + HOLD
    |
GATE 2: Single approver reviews all external drafts (per-draft accept/reject)
    |
PHASE 3: External deploy -> Klaviyo + Canva + Google Drive (automated)
```

### Architecture Decisions

| Step | Uses LLM? | Why |
|------|-----------|-----|
| Parse brief | Yes | Freeform text to structured data requires language understanding |
| Sensitivity scan | Yes | Risk assessment requires contextual judgment |
| Audience routing | No | Deterministic mapping from config. Using an LLM here adds cost and non-determinism for zero benefit. |
| Draft generation | Yes | Audience-calibrated writing is the core LLM strength |
| Cross-check | Yes | Multi-document comparison requires reading comprehension |
| Sequencing | Yes | Rollout planning requires strategic reasoning |
| Imagery decision tree | No | Branching logic with clear rules. Python, not AI. |
| Deadline tracking | No | Date math. Python, not AI. |

Knowing when not to use AI is part of the skill.

## Key Features

**Dual-gate approval workflow.** Gate 1 handles fact verification (confirming unfinished details, acknowledging risks). Gate 2 handles content approval (reviewing external drafts before they reach customers). Internal comms deploy between the gates so the team can start working immediately.

**Imagery dependency tracking.** The system asks Marketing for imagery status after they receive their brief. If product images are blocked until inventory arrives, the system alerts all team members, auto-books a meeting via Google Calendar, and holds Phase 3 until a new launch date is confirmed. The 2-week photoshoot lead time drives the point-of-no-return deadline math.

**Spec submission tracking.** Operations is assigned to acquire product specs from the supplier. The system tracks the submission deadline (tied to inventory arrival) and notifies CX/Fulfillment when specs are available in the shared Drive doc.

**Configurable audience registry.** Add or remove audiences without touching code. Each audience entry defines tone, detail level, information boundaries, channel, and sequencing priority.

**Cross-audience QA.** A dedicated verification step catches contradictions between drafts, information leaks (internal details appearing in external comms), and tone mismatches before anything ships.

**Mock mode by default.** Every integration runs in mock mode until credentials are configured. The full workflow is demonstrable without any external API keys.

## Quick Start

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=your-key-here

# Run Phase 1 (CLI)
python main.py

# Run full workflow (dashboard)
streamlit run app.py
```

On Windows, replace `export` with `$env:ANTHROPIC_API_KEY = "your-key-here"` in PowerShell.

## Project Structure

```
comms-engine-v3/
|-- main.py                          # CLI entry point (Phase 1)
|-- app.py                           # Streamlit dashboard (full workflow)
|-- scheduler.py                     # Background reminder service
|-- requirements.txt
|-- config/
|   |-- audiences.json               # Audience registry (6 audiences)
|   |-- sensitivity_rules.json       # Risk categories and enforcement
|   |-- integrations.json            # API keys, webhooks, folder IDs
|   |-- timeline.json                # Deadline math parameters
|-- prompts/
|   |-- parse_brief.py               # Brief -> structured JSON
|   |-- sensitivity_scan.py          # Risk analysis
|   |-- draft_comms.py               # Audience-aware draft generation
|   |-- cross_check.py               # Multi-draft consistency QA
|   |-- sequencing.py                # Rollout planning
|-- engine/
|   |-- api_client.py                # Claude API wrapper with retry logic
|   |-- parser.py                    # Step 1: parse
|   |-- scanner.py                   # Step 2: sensitivity scan
|   |-- audience_router.py           # Step 3: route (no LLM)
|   |-- drafter.py                   # Step 4: parallel draft generation
|   |-- checker.py                   # Step 5: cross-check
|   |-- sequencer.py                 # Step 6: rollout plan
|   |-- workflow.py                  # State machine (dual gates, tracking)
|   |-- slack_integration.py         # Internal deploy + alerts + reminders
|   |-- klaviyo_integration.py       # External email campaigns
|   |-- canva_integration.py         # Social content from brand templates
|   |-- calendar_integration.py      # Auto-book meetings
|   |-- drive_integration.py         # Shared documents
|-- examples/
|   |-- kanju_launch.md              # Demo scenario with commentary
|-- docs/
|-- output/                          # Generated at runtime
|-- state/                           # Workflow persistence (generated)
```

## Integrations

| Service | Purpose | Auth | Status |
|---------|---------|------|--------|
| Slack | Internal comms, alerts, reminders, approval routing | Incoming webhooks + bot token | Mock until configured |
| Klaviyo | Wholesale + trade email campaigns | Private API key | Mock until configured |
| Canva Connect | Social post designs from brand templates | OAuth token | Mock until configured |
| Google Drive | Shared docs (launch briefs, specs, line sheets) | Service account | Mock until configured |
| Google Calendar | Auto-book meetings (imagery blocked) | Same service account | Mock until configured |

All integrations degrade gracefully to mock mode. Configure by adding credentials to `config/integrations.json`.

## Demo Scenario

The included example is a new artisan partner launch for Kanju Interiors (luxury home goods), with 6 audiences spanning 3 internal teams and 3 external channels. A 6-week timeline with week-3 inventory dependency creates a real sequencing constraint. The imagery decision tree and spec submission tracking demonstrate the system's ability to handle async dependencies across a small team.

See `examples/kanju_launch.md` for the full scenario and design rationale.

## Cost

Phase 1 generation (8 API calls to Claude Sonnet 4.6) costs approximately $0.10-0.20 per run. At 10 runs per month, total API cost is $1-2/month. The time this replaces is 2-4 hours of senior ops labor per launch.

## Built With

- Python 3.10+
- Anthropic Claude API (claude-sonnet-4-6)
- Streamlit (dashboard)
- No frameworks. No vector databases. No unnecessary complexity.

## Author

Maya Crawford — [linkedin.com/in/maya-crawford-ops](https://www.linkedin.com/in/maya-crawford-ops/)
