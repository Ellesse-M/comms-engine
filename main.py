"""
Comms Engine v3 — One Brief, Every Audience
=============================================
Multi-audience communications system with gated workflow,
human-in-the-loop approval, and automated deployment to
Slack, Klaviyo, Canva, and Google Drive.

CLI Usage:
    python main.py                            # Run Phase 1 with demo scenario
    python main.py --brief path/to/brief.txt  # Run Phase 1 with custom brief

For the full gated workflow with approval gates and deployment:
    streamlit run app.py

Author: Maya Crawford
"""

import json
import os
import argparse
from datetime import datetime

from engine.parser import parse_brief
from engine.scanner import scan_sensitivity
from engine.audience_router import route_audiences
from engine.drafter import draft_all
from engine.checker import cross_check
from engine.sequencer import plan_sequence
from engine.workflow import WorkflowManager, WorkflowState

CONFIG_DIR = os.path.join(os.path.dirname(__file__), "config")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")


def load_config(filename: str) -> dict:
    path = os.path.join(CONFIG_DIR, filename)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


DEMO_BRIEF = """Kanju Interiors is onboarding a new artisan partner with 4 initial SKUs.

Stakeholders & Responsibilities:

- Marketing (1 person): Artisan story/background blog, photoshoot (if needed),
  social launch campaign, DTC email campaign, B2B email campaign, all supporting collateral.

- Operations (1 person): ERP vendor and product entry, site readiness (PDP build),
  product FAQs, lead time documentation, material & care brief, product dimensions.

- CX & Fulfillment (1 person): Launch date awareness, full product information packet,
  special fulfillment requirements (packaging, fragility, shipping class).

- Wholesale accounts (40+): New product availability, ordering details, pricing, imagery assets.

- Trade accounts (60+): New product availability, lead times, spec sheets,
  designer-facing positioning.

Timeline: 6 weeks to launch. Inventory arrives in 3 weeks (week 3).
All internal prep must be complete before inventory lands.
External comms go live at launch."""


def run_phase_1(brief: str, output_dir: str = OUTPUT_DIR) -> dict:
    """Execute Phase 1: Generate all comms drafts."""

    print("=" * 60)
    print("  COMMS ENGINE v3 — One Brief, Every Audience")
    print("  Phase 1: Generate")
    print("=" * 60)
    print()

    audience_registry = load_config("audiences.json")
    sensitivity_rules = load_config("sensitivity_rules.json")
    timeline_config = load_config("timeline.json")

    parsed = parse_brief(brief)
    print()

    sensitivity_flags = scan_sensitivity(parsed, sensitivity_rules)
    print()

    routed = route_audiences(parsed, audience_registry)
    print()

    drafts = draft_all(routed, parsed, sensitivity_flags)
    print()

    qa_result = cross_check(drafts, parsed, sensitivity_flags)
    print()

    sequence = plan_sequence(parsed, audience_registry, sensitivity_flags)
    print()

    # Assemble and save
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    result = {
        "generated_at": datetime.now().isoformat(),
        "run_id": run_id,
        "workflow_state": WorkflowState.GATE_1_REVIEW.value,
        "original_brief": brief,
        "parsed_brief": parsed,
        "sensitivity_flags": sensitivity_flags,
        "drafts": drafts,
        "cross_check": qa_result,
        "rollout_plan": sequence,
        "timeline_config": timeline_config
    }

    # Save workflow state
    manager = WorkflowManager(run_id)
    manager.save(result)
    manager.update_state(WorkflowState.GATE_1_REVIEW)

    # Save output files
    os.makedirs(output_dir, exist_ok=True)
    timestamp = run_id

    json_path = os.path.join(output_dir, f"comms_run_{timestamp}.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, default=str)
    print(f"Full output: {json_path}")

    for draft in drafts:
        filename = f"draft_{draft['audience_key']}_{timestamp}.md"
        draft_path = os.path.join(output_dir, filename)
        with open(draft_path, "w", encoding="utf-8") as f:
            f.write(f"# {draft['audience_label']} -- {draft['format'].upper()}\n\n")
            f.write(draft["draft"])
            guardrails = draft.get("guardrails_applied", [])
            f.write(f"\n\n---\n*Guardrails applied: {', '.join(guardrails) if guardrails else 'None'}*\n")
        print(f"   {draft_path}")

    print()
    print("=" * 60)
    print(f"  Phase 1 complete -- {len(drafts)} drafts generated")
    print(f"  QA Status: {qa_result.get('overall_status', 'unknown')}")
    print(f"  Rollout: {sequence.get('total_phases', '?')}-phase plan")
    print(f"  Run ID: {run_id}")
    print()
    print("  Next: Open the dashboard to complete Gate 1 review")
    print("    streamlit run app.py")
    print("=" * 60)

    return result


def main():
    parser = argparse.ArgumentParser(description="Comms Engine v3")
    parser.add_argument("--brief", type=str, help="Path to situation brief .txt file")
    parser.add_argument("--output", type=str, default=OUTPUT_DIR, help="Output directory")
    args = parser.parse_args()

    if args.brief:
        with open(args.brief, encoding="utf-8") as f:
            brief = f.read()
    else:
        brief = DEMO_BRIEF
        print("[Using demo scenario -- pass --brief path/to/brief.txt for custom input]\n")

    run_phase_1(brief, args.output)


if __name__ == "__main__":
    main()
