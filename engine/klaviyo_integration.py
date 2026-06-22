"""
Klaviyo Integration
====================
Creates draft email campaigns in Klaviyo for external audience deployment.
Replaces direct email sending — gives the team Klaviyo's deliverability,
tracking, and unsubscribe handling.

Setup:
  1. Go to Klaviyo > Settings > API Keys
  2. Create private API key with Campaigns + Lists write access
  3. Add to config/integrations.json under klaviyo.api_key
  4. Add segment IDs for wholesale and trade lists
"""

import json
import os
from datetime import datetime

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

KLAVIYO_API_BASE = "https://a.]klaviyo.com/api"


def _load_config() -> dict:
    config_path = os.path.join(os.path.dirname(__file__), "..", "config", "integrations.json")
    if not os.path.exists(config_path):
        return {}
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f).get("klaviyo", {})


def _extract_subject_and_body(draft_text: str) -> tuple:
    lines = draft_text.strip().split("\n")
    subject = "New from Kanju Interiors"
    body = draft_text
    for i, line in enumerate(lines):
        if line.lower().startswith("subject:"):
            subject = line.split(":", 1)[1].strip()
            body = "\n".join(lines[i + 1:]).strip()
            break
    return subject, body


def create_draft_campaign(audience_key: str, draft_text: str, flag_resolutions: dict) -> dict:
    """Create a draft campaign in Klaviyo for a specific audience segment."""
    config = _load_config()
    api_key = config.get("api_key")
    segment_id = config.get("segments", {}).get(
        audience_key.replace("_accounts", ""), ""
    )

    # Apply flag resolutions
    final_text = draft_text
    for placeholder, value in flag_resolutions.items():
        final_text = final_text.replace(f"[CONFIRM: {placeholder}]", value)
        final_text = final_text.replace("[CONFIRM]", value, 1)

    subject, body = _extract_subject_and_body(final_text)

    if not api_key or not HAS_REQUESTS:
        print(f"   [MOCK] Klaviyo draft campaign: {audience_key}")
        print(f"   Subject: {subject}")
        print(f"   Segment: {segment_id or 'not configured'}")
        print(f"   Body preview: {body[:100]}...")
        return {
            "audience": audience_key,
            "status": "mock_created",
            "subject": subject,
            "segment_id": segment_id,
            "campaign_id": f"mock_{audience_key}_{datetime.now().strftime('%Y%m%d')}",
            "created_at": datetime.now().isoformat()
        }

    # Klaviyo API v2024-02-15+ campaign creation
    headers = {
        "Authorization": f"Klaviyo-API-Key {api_key}",
        "Content-Type": "application/json",
        "revision": "2024-02-15"
    }

    # Step 1: Create campaign
    campaign_payload = {
        "data": {
            "type": "campaign",
            "attributes": {
                "name": f"Kanju Launch - {audience_key.replace('_', ' ').title()}",
                "audiences": {
                    "included": [{"id": segment_id}]
                },
                "send_strategy": {
                    "method": "static",
                    "options_static": {"send_time": None}  # Draft, no send time
                },
                "channel": "email"
            }
        }
    }

    try:
        resp = requests.post(
            f"{KLAVIYO_API_BASE}/campaigns/",
            headers=headers,
            json=campaign_payload,
            timeout=15
        )
        if resp.status_code in (200, 201):
            campaign_data = resp.json()
            campaign_id = campaign_data["data"]["id"]
            print(f"   -> Klaviyo campaign created: {campaign_id}")

            # Step 2: Create campaign message with content
            message_payload = {
                "data": {
                    "type": "campaign-message",
                    "attributes": {
                        "label": "Main",
                        "content": {
                            "subject": subject,
                            "body": f"<html><body>{body}</body></html>"
                        },
                        "render_options": {"shorten_links": True}
                    },
                    "relationships": {
                        "campaign": {"data": {"type": "campaign", "id": campaign_id}}
                    }
                }
            }

            msg_resp = requests.post(
                f"{KLAVIYO_API_BASE}/campaign-messages/",
                headers=headers,
                json=message_payload,
                timeout=15
            )

            return {
                "audience": audience_key,
                "status": "draft_created",
                "subject": subject,
                "campaign_id": campaign_id,
                "segment_id": segment_id,
                "created_at": datetime.now().isoformat()
            }
        else:
            print(f"   [ERROR] Klaviyo {resp.status_code}: {resp.text[:200]}")
            return {
                "audience": audience_key,
                "status": "failed",
                "error": resp.text[:200],
                "created_at": datetime.now().isoformat()
            }
    except Exception as e:
        print(f"   [ERROR] Klaviyo: {e}")
        return {
            "audience": audience_key,
            "status": "failed",
            "error": str(e),
            "created_at": datetime.now().isoformat()
        }


def deploy_external_campaigns(drafts: list, flag_resolutions: dict) -> dict:
    """Create draft campaigns for all external email audiences."""
    results = {}
    email_drafts = [d for d in drafts if d.get("format") == "email"]

    for draft in email_drafts:
        key = draft["audience_key"]
        print(f"   Creating Klaviyo draft: {draft['audience_label']}...")
        result = create_draft_campaign(key, draft["draft"], flag_resolutions)
        results[key] = result

    return results
