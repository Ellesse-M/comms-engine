import json
from engine.api_client import call_claude_json
from prompts.cross_check import CROSS_CHECK_SYSTEM, CROSS_CHECK_USER


def cross_check(drafts: list, parsed_brief: dict, sensitivity_flags: dict) -> dict:
    """Review all drafts for cross-audience consistency."""
    print("⑤ Cross-checking drafts...")

    # Format drafts for the reviewer
    drafts_text = ""
    for d in drafts:
        drafts_text += f"\n--- DRAFT: {d['audience_label']} ({d['format']}) ---\n"
        drafts_text += d["draft"]
        drafts_text += "\n"

    user_prompt = CROSS_CHECK_USER.format(
        parsed_brief=json.dumps(parsed_brief, indent=2),
        sensitivity_flags=json.dumps(sensitivity_flags, indent=2),
        all_drafts=drafts_text
    )

    result = call_claude_json(CROSS_CHECK_SYSTEM, user_prompt)
    issue_count = len(result.get("issues", []))
    status = result.get("overall_status", "unknown")
    print(f"   → {issue_count} issues found. Status: {status}")
    return result
