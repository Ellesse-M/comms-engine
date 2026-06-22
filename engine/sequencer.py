import json
from engine.api_client import call_claude_json
from prompts.sequencing import SEQUENCING_SYSTEM, SEQUENCING_USER


def plan_sequence(parsed_brief: dict, audience_registry: dict, sensitivity_flags: dict) -> dict:
    """Recommend rollout sequencing for all comms."""
    print("⑥ Planning rollout sequence...")

    user_prompt = SEQUENCING_USER.format(
        parsed_brief=json.dumps(parsed_brief, indent=2),
        audience_registry=json.dumps(audience_registry, indent=2),
        sensitivity_flags=json.dumps(sensitivity_flags, indent=2)
    )

    result = call_claude_json(SEQUENCING_SYSTEM, user_prompt)
    phases = result.get("total_phases", 0)
    print(f"   → {phases}-phase rollout planned")
    return result
