from engine.api_client import call_claude_json
from prompts.parse_brief import PARSE_BRIEF_SYSTEM, PARSE_BRIEF_USER


def parse_brief(raw_brief: str) -> dict:
    """Parse a freeform situation brief into structured JSON."""
    print("① Parsing brief...")
    user_prompt = PARSE_BRIEF_USER.format(brief=raw_brief)
    result = call_claude_json(PARSE_BRIEF_SYSTEM, user_prompt)
    print(f"   → Extracted {len(result.get('stakeholders', []))} stakeholder groups, "
          f"{len(result.get('timeline', {}).get('key_milestones', []))} milestones, "
          f"{len(result.get('open_questions', []))} open questions")
    return result
