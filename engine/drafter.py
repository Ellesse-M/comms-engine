import json
import asyncio
from concurrent.futures import ThreadPoolExecutor
from engine.api_client import call_claude
from prompts.draft_comms import DRAFT_COMMS_SYSTEM, DRAFT_COMMS_USER


def _build_system_prompt(audience_config: dict, guardrails: list, global_guardrails: list) -> str:
    """Build an audience-specific system prompt."""
    return DRAFT_COMMS_SYSTEM.format(
        brand_voice=audience_config["brand_voice"],
        format=audience_config["format"],
        audience_label=audience_config["audience_label"],
        tone=audience_config["tone"],
        detail_level=audience_config["detail_level"],
        cares_about=audience_config["cares_about"],
        omit=audience_config["omit"],
        audience_notes=audience_config["audience_notes"],
        guardrails="\n".join(f"- {g}" for g in guardrails) if guardrails else "None",
        global_guardrails="\n".join(f"- {g}" for g in global_guardrails) if global_guardrails else "None"
    )


def _build_user_prompt(audience_config: dict, parsed_brief: dict, sensitivity_flags: dict) -> str:
    """Build the user prompt for a draft."""
    return DRAFT_COMMS_USER.format(
        parsed_brief=json.dumps(parsed_brief, indent=2),
        sensitivity_flags=json.dumps(sensitivity_flags, indent=2),
        format=audience_config["format"],
        audience_label=audience_config["audience_label"]
    )


def _get_audience_guardrails(audience_key: str, sensitivity_flags: dict) -> list:
    """Extract guardrails specific to this audience from sensitivity scan."""
    guardrails = []
    for risk in sensitivity_flags.get("risks", []):
        if audience_key in risk.get("affected_audiences", []):
            guardrails.append(risk["guardrail"])
    return guardrails


def _draft_single(audience_config: dict, parsed_brief: dict, sensitivity_flags: dict) -> dict:
    """Generate a single audience draft."""
    key = audience_config["audience_key"]
    label = audience_config["audience_label"]
    print(f"   ✍ Drafting for {label}...")

    guardrails = _get_audience_guardrails(key, sensitivity_flags)
    global_guardrails = sensitivity_flags.get("global_guardrails", [])

    system_prompt = _build_system_prompt(audience_config, guardrails, global_guardrails)
    user_prompt = _build_user_prompt(audience_config, parsed_brief, sensitivity_flags)

    draft_text = call_claude(system_prompt, user_prompt)

    return {
        "audience_key": key,
        "audience_label": label,
        "format": audience_config["format"],
        "draft": draft_text,
        "guardrails_applied": guardrails + global_guardrails
    }


def draft_all(routed_audiences: list, parsed_brief: dict, sensitivity_flags: dict) -> list:
    """Generate drafts for all audiences (parallel via thread pool)."""
    print("④ Generating drafts...")

    # Use ThreadPoolExecutor for parallel API calls
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [
            executor.submit(_draft_single, config, parsed_brief, sensitivity_flags)
            for config in routed_audiences
        ]
        drafts = [f.result() for f in futures]

    print(f"   → {len(drafts)} drafts generated")
    return drafts
