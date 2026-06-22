"""
Slack Integration — v3
=======================
Handles:
1. Internal comms deployment (Phase 2)
2. Review reminders (Gate 1 + Gate 2)
3. Imagery status collection (Marketing reply)
4. Spec submission notifications
5. Launch-at-risk alerts (all channels)
6. Gate 2 approval routing (DM to approver)
"""

import json
import os
from datetime import datetime

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


def _load_config() -> dict:
    config_path = os.path.join(os.path.dirname(__file__), "..", "config", "integrations.json")
    if not os.path.exists(config_path):
        return {}
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f).get("slack", {})


def send_slack_message(webhook_url: str, message: str, channel_name: str = "") -> bool:
    if not HAS_REQUESTS or not webhook_url:
        print(f"   [MOCK] Slack -> {channel_name}: {message[:100]}...")
        return True
    try:
        response = requests.post(webhook_url, json={"text": message}, timeout=10)
        if response.status_code == 200:
            print(f"   -> Posted to Slack {channel_name}")
            return True
        print(f"   [ERROR] Slack {response.status_code}: {response.text}")
        return False
    except Exception as e:
        print(f"   [ERROR] Slack: {e}")
        return False


def deploy_internal_comms(drafts: list, flag_resolutions: dict) -> dict:
    """Phase 2: Post internal Slack briefs with imagery question and spec assignment."""
    config = _load_config()
    channel_map = config.get("channels", {})
    results = {}

    internal_drafts = [d for d in drafts if d.get("format") == "slack_message"]

    for draft in internal_drafts:
        key = draft["audience_key"]
        label = draft["audience_label"]
        webhook = channel_map.get(key)

        final_text = _apply_resolutions(draft["draft"], flag_resolutions)

        # Append imagery status question for marketing
        if key == "marketing":
            final_text += _imagery_status_prompt()

        # Append spec submission reminder for ops
        if key == "operations":
            final_text += _spec_submission_prompt()

        success = send_slack_message(webhook, final_text, label)
        results[key] = {
            "audience": label,
            "channel": "slack",
            "status": "sent" if success else "failed",
            "sent_at": datetime.now().isoformat()
        }

    return results


def send_launch_at_risk_alert(workflow_data: dict) -> bool:
    """Path C: Alert all team members that launch date is at risk due to imagery."""
    config = _load_config()
    channels = config.get("channels", {})

    launch_date = workflow_data.get("original_launch_date", "TBD")
    inventory_week = "Week 3"

    message = (
        "*LAUNCH DATE AT RISK*\n\n"
        "Product imagery cannot be obtained before the current launch date. "
        f"The earliest a photoshoot can happen is when inventory arrives ({inventory_week}), "
        "and edited assets require 2 weeks after that — pushing imagery readiness "
        f"past the current launch date ({launch_date}).\n\n"
        "A meeting has been scheduled to discuss a revised launch date.\n\n"
        "Check your calendar for: *Launch Date Review - Imagery Dependency*"
    )

    success = True
    for channel_name, webhook in channels.items():
        if not send_slack_message(webhook, message, channel_name):
            success = False

    # Also DM the approver
    approver_id = config.get("approver_slack_id")
    if approver_id:
        send_slack_message("", f"[DM to approver] {message}", "approver")

    return success


def send_approval_request(drafts: list, workflow_data: dict) -> bool:
    """Gate 2: Send external drafts to approver for review."""
    config = _load_config()

    external_drafts = [d for d in drafts if d.get("format") in ("email", "social_copy")]

    message = "*External Comms — Ready for Review*\n\n"
    message += f"Run: `{workflow_data.get('run_id', 'unknown')}`\n"
    message += f"{len(external_drafts)} drafts ready for approval.\n\n"

    for draft in external_drafts:
        message += f"---\n*{draft['audience_label']}* ({draft['format']})\n"
        message += draft["draft"][:500]
        if len(draft["draft"]) > 500:
            message += "\n[truncated — full draft in dashboard]"
        message += "\n\n"

    message += "Open the dashboard to approve or reject each draft."

    webhook = config.get("review_channel_webhook")
    return send_slack_message(webhook, message, "approver")


def send_spec_ready_notification() -> bool:
    """Notify CX/Fulfillment that product specs are now available."""
    config = _load_config()
    webhook = config.get("channels", {}).get("cx_fulfillment")

    message = (
        "*Product specs are now available*\n\n"
        "Operations has submitted the product specifications to the shared doc. "
        "You can now begin preparing the fulfillment info packet, FAQ, and "
        "packaging requirements.\n\n"
        "Check the shared Google Drive folder for the updated spec document."
    )

    return send_slack_message(webhook, message, "CX/Fulfillment")


def send_review_reminder(workflow_data: dict, gate: str = "gate_1") -> bool:
    config = _load_config()
    webhook = config.get("review_channel_webhook")

    run_id = workflow_data.get("run_id", "unknown")
    deadline = workflow_data.get("review_deadline", "unknown")
    gate_label = "Flag Resolution" if gate == "gate_1" else "External Draft Approval"

    message = (
        f"*Comms Engine - {gate_label} Reminder*\n\n"
        f"Run: `{run_id}`\n"
        f"Deadline: {deadline}\n\n"
        "Open the dashboard to complete your review."
    )

    return send_slack_message(webhook, message, "#review")


def _imagery_status_prompt() -> str:
    return (
        "\n\n---\n"
        "*ACTION REQUIRED: Imagery Status*\n\n"
        "Reply in this thread with your imagery status:\n"
        "1. *Have images* — product images are available\n"
        "2. *Schedule shoot* — sample product on hand, photoshoot needed\n"
        "3. *Blocked* — product not available until inventory arrives\n\n"
        "This response is needed by the imagery deadline shown in "
        "the campaign tracker. If no response by deadline, you will "
        "receive escalation reminders."
    )


def _spec_submission_prompt() -> str:
    return (
        "\n\n---\n"
        "*ACTION REQUIRED: Product Specs*\n\n"
        "Reach out to the supplier and acquire:\n"
        "- Product dimensions\n"
        "- Materials\n"
        "- Care instructions\n"
        "- Lead times\n\n"
        "Submit by updating the shared Google Doc in the launch folder, "
        "or reply in this thread with the details. Deadline is shown "
        "in the campaign tracker."
    )


def _apply_resolutions(draft_text: str, resolutions: dict) -> str:
    text = draft_text
    for placeholder, value in resolutions.items():
        text = text.replace(f"[CONFIRM: {placeholder}]", value)
        text = text.replace("[CONFIRM]", value, 1)
    return text
