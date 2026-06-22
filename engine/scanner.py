import json
from engine.api_client import call_claude_json
from prompts.sensitivity_scan import SENSITIVITY_SCAN_SYSTEM, SENSITIVITY_SCAN_USER


def scan_sensitivity(parsed_brief: dict, sensitivity_rules: dict) -> dict:
    """Scan parsed brief for communications risks."""
    print("② Scanning for sensitivity flags...")
    user_prompt = SENSITIVITY_SCAN_USER.format(
        parsed_brief=json.dumps(parsed_brief, indent=2),
        sensitivity_rules=json.dumps(sensitivity_rules, indent=2)
    )
    result = call_claude_json(SENSITIVITY_SCAN_SYSTEM, user_prompt)
    risk_count = len(result.get("risks", []))
    confirm_count = len(result.get("confirm_before_send", []))
    print(f"   → {risk_count} risks flagged, {confirm_count} items need confirmation")
    return result
