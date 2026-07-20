# Comms Engine v3 — One Brief, Every Audience

A multi-audience communications system with a gated workflow, human-in-the-loop approval, and automated deployment to Slack, Klaviyo, Canva, and Google Drive. Runs concurrently with the [Product Onboarding Pipeline](https://github.com/Ellesse-M/product-onboarding) as part of a unified product launch system.

## The Problem

When a company launches a product, someone (usually a Chief of Staff or ops lead) has to coordinate a cascading sequence across internal teams and external audiences: figure out who needs to know, decide what each group should and should not hear, write tailored versions for each, verify none of them contradict each other, track dependencies between teams, and sequence the rollout so nothing leaks early or deploys before it is ready.

This takes hours per launch. The judgment is high-value; the execution is repetitive. This system automates the execution while keeping the judgment in human hands.

## What This Does

A single situation brief enters the pipeline. The system generates tailored drafts for every audience, runs a sensitivity scan and cross-audience consistency check, surfaces items that need human confirmation, tracks real-world dependencies (product specs, photography, import logistics), and deploys approved comms through the channels the team already uses.

## Unified Launch Workflow

The Comms Engine and the [Product Onboarding Pipeline](https://github.com/Ellesse-M/product-onboarding) run as one integrated system. Communications and product operations launch simultaneously after Gate 1, with Marketing and Ops working in parallel on different tracks.

```
PHASE 1: Generate (automated, ~60 sec, ~$0.12)
    Comms Engine drafts all 6 audiences
    Product Onboarding record created
    |
GATE 1: Resolve flags + acknowledge risks (human)
    Confirm details, acknowledge risks
    |
PHASE 2: Internal deploy + parallel workstreams
    Slack briefs to all 3 teams + Drive docs created
    |
    +-------------------------------------------------------------+
    |              TWO PARALLEL TRACKS                             |
    |                                                              |
    |  TRACK A: MARKETING              TRACK B: OPS               |
    |  (Comms Engine scope)            (Onboarding Pipeline scope) |
    |                                                              |
    |  A1. Imagery status              B1. Vendor setup            |
    |      +-- Path A: have images         ERP record, contacts,   |
    |      +-- Path B: schedule shoot      payment terms           |
    |      +-- Path C: BLOCKED ->                                  |
    |          ALERT + meeting + HOLD  B2. Spec collection         |
    |                                      from supplier           |
    |  A2. Photography & assets                                    |
    |      (if Path B: 2-week          B3. Landed cost calc        |
    |       lead time)                     90-day avg ZAR/USD      |
    |                                      Provisional flag        |
    |                                                              |
    |                                  B4. Pricing & margin        |
    |                                      Retail/WS/Trade         |
    |                                      auto-calculated         |
    |                                                              |
    |                                  B5. ERP product entry       |
    |                                      Provisional pricing     |
    +-------------------------------------------------------------+
    | Both tracks must complete before continuing
    +-------------------------------------------------------------+
    |  CONVERGENCE: Pre-inventory requirements                     |
    |                                                              |
    |  C1. PDP Build (specs from B2 + photos from A2)              |
    |      PDP completeness score >= 90%                           |
    |                                                              |
    |  C2. Import & Logistics (6 milestones)                       |
    |      Supplier invoice -> collection -> booked ->             |
    |      ship date -> arrival date -> broker invoices             |
    |                                                              |
    |      IF arrival date conflicts with campaign launch date     |
    |      -> ALERT all team + auto-book meeting + HOLD            |
    |                                                              |
    |  C3. Price revaluation (when broker invoices arrive)          |
    |      Recalculate landed cost with actuals                    |
    |      Update retail/WS/trade if delta > 5%                   |
    |      Remove PROVISIONAL flag                                 |
    +-------------------------------------------------------------+
    |
    +-------------------------------------------------------------+
    |  POST-INVENTORY                                              |
    |                                                              |
    |  D1. Inventory receipt & QC                                  |
    |      (blocked until arrival date confirmed)                  |
    |                                                              |
    |  D2. Site QA                                                 |
    |      Test purchase, verify FINAL pricing                     |
    |      (blocked until revaluation complete)                    |
    |                                                              |
    |  -> CX/Fulfillment notified when both complete               |
    +-------------------------------------------------------------+
    | All complete + imagery clear + pricing final
    |
GATE 2: External draft review (single approver)
    Per-draft accept/reject (wholesale, trade, social)
    Manual edit loop for rejected drafts
    |
PHASE 3: External deploy (automated)
    +-- Klaviyo -> wholesale + trade draft campaigns
    +-- Canva -> social posts + visual assets from brand templates
    +-- Drive -> line sheets, spec sheets, content calendar
    |
GO-LIVE
    All gates passed, pricing is FINAL, inventory on hand
    |
DONE
```

### Two Alert Triggers

**Imagery blocked (Path C):** Marketing reports that product imagery cannot be obtained before launch. System alerts all team members, auto-books a meeting via Google Calendar within 48 hours, and holds Phase 3 until a new launch date is confirmed.

**Arrival date conflict:** When the import arrival date is entered and it falls after the campaign launch date, the system fires the same escalation: alert all teams, auto-book a meeting, hold Phase 3, recalculate all downstream dates when a new launch date is set.

## Architecture Decisions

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
comms-engine/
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
| Google Calendar | Auto-book meetings (imagery blocked, arrival conflict) | Same service account | Mock until configured |

All integrations degrade gracefully to mock mode. Configure by adding credentials to `config/integrations.json`.

## Demo Scenario

The included example is a new artisan partner launch for Kanju Interiors (luxury home goods), with 6 audiences spanning 3 internal teams and 3 external channels. A 6-week timeline with week-3 inventory dependency creates a real sequencing constraint. The imagery decision tree, spec submission tracking, and arrival date conflict detection demonstrate the system's ability to handle async dependencies across a small team.

See `examples/kanju_launch.md` for the full scenario and design rationale.

## Cost

Phase 1 generation (8 API calls to Claude Sonnet 4.6) costs approximately $0.10-0.20 per run. At 10 runs per month, total API cost is $1-2/month. The time this replaces is 2-4 hours of senior ops labor per launch.

## Related

This system is one half of a unified product launch engine:

- **Comms Engine v3** (this repo) — handles communications: audience-specific drafts, sensitivity scanning, cross-audience QA, approval gates, and deployment to Slack/Klaviyo/Canva
- **[Product Onboarding Pipeline](https://github.com/Ellesse-M/product-onboarding)** — handles product operations: landed cost calculation (with live 90-day ZAR/USD rates), two-pass pricing, 11-stage onboarding lifecycle, import logistics, PDP scoring, vendor scorecards

The two systems run concurrently. Marketing and Ops work in parallel after internal deploy. Go-live in the Onboarding Pipeline auto-generates a brief that feeds back into the Comms Engine.

## Built With

- Python 3.10+
- Anthropic Claude API (claude-sonnet-4-6)
- Streamlit (dashboard)
- No frameworks. No vector databases. No unnecessary complexity.

## Author

Maya Crawford — [linkedin.com/in/maya-crawford-ops](https://www.linkedin.com/in/maya-crawford-ops/)
