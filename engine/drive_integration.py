"""
Google Drive Integration
========================
Creates documents in a shared Google Drive folder from pipeline output.

Documents created:
  - Product Launch Brief (internal reference doc)
  - Individual audience drafts as Google Docs
  - QA Report
  - Rollout Plan with timeline

Setup:
  1. Enable Google Drive API in Google Cloud Console
  2. Create OAuth 2.0 credentials or Service Account
  3. Share a Drive folder with the service account email
  4. Add folder ID and credentials path to config/integrations.json

For the portfolio demo, this creates local files that mirror what would
be uploaded to Drive — proving the document generation works without
requiring API credentials.
"""

import json
import os
from datetime import datetime


def _load_drive_config() -> dict:
    """Load Google Drive config from integrations."""
    config_path = os.path.join(os.path.dirname(__file__), "..", "config", "integrations.json")
    if not os.path.exists(config_path):
        return {}
    with open(config_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("google_drive", {})


def create_launch_brief_doc(workflow_data: dict, output_dir: str) -> str:
    """
    Create a formatted launch brief document from pipeline data.
    This is the master reference doc the team works from.
    """
    parsed = workflow_data.get("parsed_brief", {})
    sensitivity = workflow_data.get("sensitivity_flags", {})
    sequence = workflow_data.get("rollout_plan", {})
    resolutions = workflow_data.get("flag_resolutions", {})

    doc_lines = [
        "# Product Launch Brief",
        f"Generated: {workflow_data.get('generated_at', 'N/A')}",
        f"Run ID: {workflow_data.get('run_id', 'N/A')}",
        "",
        "---",
        "",
        "## Summary",
        parsed.get("summary", "No summary available."),
        "",
        "## Products",
    ]

    for product in parsed.get("products", []):
        name = product.get("name", "TBD")
        sku_count = product.get("sku_count", "?")
        confirmed = "Confirmed" if product.get("details_confirmed") else "Pending confirmation"
        doc_lines.append(f"- {name} ({sku_count} SKUs) - {confirmed}")

    doc_lines.extend([
        "",
        "## Timeline",
        f"Total duration: {parsed.get('timeline', {}).get('total_weeks', '?')} weeks",
        "",
        "### Key Milestones",
    ])

    for milestone in parsed.get("timeline", {}).get("key_milestones", []):
        deadline = " [HARD DEADLINE]" if milestone.get("hard_deadline") else ""
        doc_lines.append(f"- Week {milestone.get('week', '?')}: {milestone.get('event', '')}{deadline}")

    doc_lines.extend([
        "",
        "## Stakeholders",
    ])

    for stakeholder in parsed.get("stakeholders", []):
        doc_lines.append(f"### {stakeholder.get('group', 'Unknown')} ({stakeholder.get('type', '')})")
        doc_lines.append(f"Size: {stakeholder.get('size', '?')}")
        for r in stakeholder.get("responsibilities", []):
            doc_lines.append(f"  - {r}")
        doc_lines.append("")

    doc_lines.extend([
        "## Sensitivity Flags",
    ])

    for risk in sensitivity.get("risks", []):
        doc_lines.append(f"- [{risk.get('severity', '').upper()}] {risk.get('detail', '')}")
        doc_lines.append(f"  Guardrail: {risk.get('guardrail', '')}")

    if resolutions:
        doc_lines.extend([
            "",
            "## Resolved Confirmations",
        ])
        for item, resolution in resolutions.items():
            doc_lines.append(f"- {item}: {resolution}")

    doc_lines.extend([
        "",
        "## Rollout Plan",
    ])

    for phase in sequence.get("rollout_plan", []):
        doc_lines.append(f"### Phase {phase.get('phase', '?')}: {phase.get('phase_name', '')}")
        doc_lines.append(f"Timing: {phase.get('timing', '')}")
        doc_lines.append(f"Audiences: {', '.join(phase.get('audiences', []))}")
        doc_lines.append(f"Rationale: {phase.get('rationale', '')}")
        doc_lines.append("")

    # Write local file
    doc_text = "\n".join(doc_lines)
    filename = f"launch_brief_{workflow_data.get('run_id', 'unknown')}.md"
    filepath = os.path.join(output_dir, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(doc_text)

    print(f"   -> Launch brief created: {filepath}")
    return filepath


def upload_to_drive(local_path: str, drive_folder_id: str = None) -> str:
    """
    Upload a local file to Google Drive.
    Returns the Drive file URL (or mock URL if not configured).
    """
    config = _load_drive_config()
    folder_id = drive_folder_id or config.get("folder_id")

    if not folder_id or not config.get("credentials_path"):
        print(f"   [MOCK] Would upload {os.path.basename(local_path)} to Google Drive")
        return f"https://drive.google.com/mock/{os.path.basename(local_path)}"

    # Real Google Drive upload would go here using google-api-python-client
    # from googleapiclient.discovery import build
    # service = build('drive', 'v3', credentials=creds)
    # file_metadata = {'name': filename, 'parents': [folder_id]}
    # media = MediaFileUpload(local_path, mimetype='text/markdown')
    # file = service.files().create(body=file_metadata, media_body=media).execute()

    print(f"   [MOCK] Would upload {os.path.basename(local_path)} to folder {folder_id}")
    return f"https://drive.google.com/mock/{os.path.basename(local_path)}"


def deploy_documents(workflow_data: dict, output_dir: str) -> dict:
    """
    Create all launch documents and upload to shared Drive folder.
    """
    print("   Creating shared documents...")
    results = {}

    # Create the master launch brief
    brief_path = create_launch_brief_doc(workflow_data, output_dir)
    brief_url = upload_to_drive(brief_path)
    results["launch_brief"] = {
        "local_path": brief_path,
        "drive_url": brief_url,
        "created_at": datetime.now().isoformat()
    }

    # Upload individual drafts
    drafts = workflow_data.get("drafts", [])
    for draft in drafts:
        key = draft["audience_key"]
        filename = f"draft_{key}_{workflow_data.get('run_id', 'unknown')}.md"
        filepath = os.path.join(output_dir, filename)

        # Write draft to file if not already there
        if not os.path.exists(filepath):
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(f"# {draft['audience_label']} - {draft['format'].upper()}\n\n")
                f.write(draft["draft"])

        url = upload_to_drive(filepath)
        results[f"draft_{key}"] = {
            "local_path": filepath,
            "drive_url": url,
            "created_at": datetime.now().isoformat()
        }

    # Upload rollout plan
    plan_filename = f"rollout_plan_{workflow_data.get('run_id', 'unknown')}.json"
    plan_path = os.path.join(output_dir, plan_filename)
    if os.path.exists(plan_path):
        url = upload_to_drive(plan_path)
        results["rollout_plan"] = {
            "local_path": plan_path,
            "drive_url": url,
            "created_at": datetime.now().isoformat()
        }

    print(f"   -> {len(results)} documents created and uploaded")
    return results
