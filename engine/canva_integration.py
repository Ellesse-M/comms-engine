"""
Canva Integration (via Canva Connect API)
==========================================
Creates designs from existing Kanju brand templates with copy pre-filled.
Marketing lead finishes visual design (photography swap, layout) in Canva.

Setup:
  1. Requires Canva for Teams plan
  2. Go to canva.com/developers > Create App > generate API token
  3. Add token and template IDs to config/integrations.json

Limitations:
  - Canva Connect API supports creating designs from templates and
    populating text fields. Complex layout still happens in Canva's editor.
  - The system pre-fills copy; human handles visual finishing.
"""

import json
import os
from datetime import datetime

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

CANVA_API_BASE = "https://api.canva.com/rest/v1"


def _load_config() -> dict:
    config_path = os.path.join(os.path.dirname(__file__), "..", "config", "integrations.json")
    if not os.path.exists(config_path):
        return {}
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f).get("canva", {})


def _parse_social_copy(draft_text: str) -> list:
    """Parse the social_copy draft into individual post objects."""
    posts = []
    current_post = {"headline": "", "caption": "", "hashtags": "", "imagery_note": ""}
    current_field = None

    for line in draft_text.split("\n"):
        line = line.strip()
        if not line:
            if current_post.get("headline"):
                posts.append(current_post)
                current_post = {"headline": "", "caption": "", "hashtags": "", "imagery_note": ""}
            continue

        lower = line.lower()
        if "headline" in lower or "hook" in lower:
            current_field = "headline"
        elif "caption" in lower or "body" in lower:
            current_field = "caption"
        elif "hashtag" in lower:
            current_field = "hashtags"
        elif "imagery" in lower or "image" in lower or "visual" in lower:
            current_field = "imagery_note"
        elif current_field:
            current_post[current_field] += line + " "

    if current_post.get("headline"):
        posts.append(current_post)

    return posts


def create_design_from_template(template_id: str, text_fields: dict, design_name: str) -> dict:
    """Create a Canva design from a brand template with pre-filled text."""
    config = _load_config()
    api_token = config.get("api_token")

    if not api_token or not HAS_REQUESTS:
        print(f"   [MOCK] Canva design: {design_name}")
        for field, value in text_fields.items():
            print(f"     {field}: {value[:60]}...")
        return {
            "design_name": design_name,
            "template_id": template_id,
            "status": "mock_created",
            "text_fields": text_fields,
            "edit_url": f"https://canva.com/mock/edit/{design_name}",
            "created_at": datetime.now().isoformat()
        }

    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json"
    }

    payload = {
        "template_id": template_id,
        "title": design_name,
        "text_merge_fields": {k: {"text": v} for k, v in text_fields.items()}
    }

    try:
        resp = requests.post(
            f"{CANVA_API_BASE}/autofills",
            headers=headers,
            json=payload,
            timeout=15
        )
        if resp.status_code in (200, 201):
            data = resp.json()
            return {
                "design_name": design_name,
                "status": "created",
                "design_id": data.get("design", {}).get("id"),
                "edit_url": data.get("design", {}).get("url"),
                "created_at": datetime.now().isoformat()
            }
        else:
            return {
                "design_name": design_name,
                "status": "failed",
                "error": resp.text[:200],
                "created_at": datetime.now().isoformat()
            }
    except Exception as e:
        return {
            "design_name": design_name,
            "status": "failed",
            "error": str(e),
            "created_at": datetime.now().isoformat()
        }


def deploy_social_content(social_draft: dict, flag_resolutions: dict) -> dict:
    """Create Canva designs for social launch content."""
    config = _load_config()
    templates = config.get("brand_templates", {})
    social_template = templates.get("social_post", "")

    results = {}

    # Apply flag resolutions to social copy
    draft_text = social_draft.get("draft", "")
    for placeholder, value in flag_resolutions.items():
        draft_text = draft_text.replace(f"[CONFIRM: {placeholder}]", value)
        draft_text = draft_text.replace("[CONFIRM]", value, 1)

    # Parse into individual posts
    posts = _parse_social_copy(draft_text)

    if not posts:
        # Fallback: treat entire draft as single post
        posts = [{"headline": "New artisan launch", "caption": draft_text[:300], "hashtags": "", "imagery_note": ""}]

    for i, post in enumerate(posts):
        design_name = f"Kanju Launch - Social Post {i + 1}"
        text_fields = {
            "headline": post.get("headline", "").strip(),
            "body": post.get("caption", "").strip(),
            "hashtags": post.get("hashtags", "").strip()
        }

        result = create_design_from_template(social_template, text_fields, design_name)
        result["imagery_direction"] = post.get("imagery_note", "").strip()
        results[f"social_post_{i + 1}"] = result

    print(f"   -> {len(results)} Canva designs created")
    return results
