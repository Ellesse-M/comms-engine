"""
Workflow State Machine — v3
============================
Manages the full gated workflow:

  GENERATED       -> Phase 1 complete, drafts ready
  GATE_1_REVIEW   -> Resolving flags + acknowledging risks
  INTERNAL_DEPLOY -> Phase 2: Slack posts + Drive docs
  TRACKING        -> Awaiting imagery status + spec submission
  IMAGERY_BLOCKED -> Path C: launch date at risk, meeting booked
  GATE_2_REVIEW   -> External draft approval (single approver)
  EXTERNAL_DEPLOY -> Phase 3: Klaviyo + Canva + Drive
  COMPLETE        -> All phases done
  EXPIRED         -> Review window closed without action
"""

import json
import os
from datetime import datetime, timedelta
from enum import Enum


class WorkflowState(Enum):
    GENERATED = "generated"
    GATE_1_REVIEW = "gate_1_review"
    INTERNAL_DEPLOY = "internal_deploy"
    TRACKING = "tracking"
    IMAGERY_BLOCKED = "imagery_blocked"
    GATE_2_REVIEW = "gate_2_review"
    EXTERNAL_DEPLOY = "external_deploy"
    COMPLETE = "complete"
    EXPIRED = "expired"


class ImageryStatus(Enum):
    PENDING = "pending"
    AVAILABLE = "available"
    SHOOT_SCHEDULED = "shoot_scheduled"
    BLOCKED = "blocked"
    RESOLVED = "resolved"


class SpecStatus(Enum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    OVERDUE = "overdue"


class WorkflowManager:
    """Persist and manage workflow state across sessions."""

    STATE_DIR = os.path.join(os.path.dirname(__file__), "..", "state")

    def __init__(self, run_id: str):
        self.run_id = run_id
        self.state_file = os.path.join(self.STATE_DIR, f"{run_id}.json")
        os.makedirs(self.STATE_DIR, exist_ok=True)

    def save(self, data: dict):
        data["run_id"] = self.run_id
        data["last_updated"] = datetime.now().isoformat()
        with open(self.state_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)

    def load(self) -> dict:
        with open(self.state_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def exists(self) -> bool:
        return os.path.exists(self.state_file)

    def update_state(self, new_state: WorkflowState):
        data = self.load()
        data["workflow_state"] = new_state.value
        data["state_history"] = data.get("state_history", [])
        data["state_history"].append({
            "state": new_state.value,
            "timestamp": datetime.now().isoformat()
        })
        self.save(data)

    def get_state(self) -> WorkflowState:
        data = self.load()
        return WorkflowState(data.get("workflow_state", "generated"))

    # ── Gate 1: Flag Resolution ──────────────────────────────────────────

    def save_flag_resolutions(self, resolutions: dict):
        data = self.load()
        data["flag_resolutions"] = resolutions
        data["gate_1_resolved_at"] = datetime.now().isoformat()
        self.save(data)

    def get_pending_flags(self) -> dict:
        data = self.load()
        sensitivity = data.get("sensitivity_flags", {})
        cross_check = data.get("cross_check", {})
        return {
            "confirm_before_send": sensitivity.get("confirm_before_send", []),
            "risks_needing_action": [
                r for r in sensitivity.get("risks", [])
                if r.get("severity") == "high"
            ],
            "qa_issues": [
                i for i in cross_check.get("issues", [])
                if i.get("severity") == "high"
            ]
        }

    # ── Imagery Tracking ─────────────────────────────────────────────────

    def set_imagery_status(self, status: ImageryStatus, details: dict = None):
        data = self.load()
        data["imagery"] = {
            "status": status.value,
            "updated_at": datetime.now().isoformat(),
            "details": details or {}
        }
        self.save(data)

    def get_imagery_status(self) -> dict:
        data = self.load()
        return data.get("imagery", {"status": "pending"})

    # ── Spec Tracking ────────────────────────────────────────────────────

    def set_spec_status(self, status: SpecStatus, details: dict = None):
        data = self.load()
        data["specs"] = {
            "status": status.value,
            "updated_at": datetime.now().isoformat(),
            "details": details or {}
        }
        self.save(data)

    def get_spec_status(self) -> dict:
        data = self.load()
        return data.get("specs", {"status": "pending"})

    # ── Gate 2: External Draft Approval ──────────────────────────────────

    def save_draft_approvals(self, approvals: dict):
        """Save per-draft approve/reject decisions.
        approvals = {"wholesale_accounts": "approved", "trade_accounts": "rejected", ...}
        """
        data = self.load()
        data["draft_approvals"] = approvals
        data["gate_2_reviewed_at"] = datetime.now().isoformat()
        self.save(data)

    def get_draft_approvals(self) -> dict:
        data = self.load()
        return data.get("draft_approvals", {})

    def all_external_drafts_approved(self) -> bool:
        approvals = self.get_draft_approvals()
        external_keys = ["wholesale_accounts", "trade_accounts", "social_content"]
        return all(approvals.get(k) == "approved" for k in external_keys if k in approvals)

    def save_edited_draft(self, audience_key: str, edited_text: str):
        data = self.load()
        for draft in data.get("drafts", []):
            if draft["audience_key"] == audience_key:
                draft["draft"] = edited_text
                draft["manually_edited"] = True
                draft["edited_at"] = datetime.now().isoformat()
        self.save(data)

    # ── Launch Date ──────────────────────────────────────────────────────

    def set_new_launch_date(self, new_date: str):
        data = self.load()
        data["revised_launch_date"] = new_date
        data["launch_date_revised_at"] = datetime.now().isoformat()
        self.save(data)

    def get_launch_date(self) -> str:
        data = self.load()
        return data.get("revised_launch_date", data.get("original_launch_date", "TBD"))

    # ── Deadlines ────────────────────────────────────────────────────────

    def get_review_deadline(self, gate: str = "gate_1") -> datetime:
        data = self.load()
        timeline = data.get("timeline_config", {})
        window_hours = timeline.get("review_window_hours", 12)

        if gate == "gate_1":
            ref = data.get("generated_at", datetime.now().isoformat())
        else:
            ref = data.get("gate_2_started_at", datetime.now().isoformat())

        return datetime.fromisoformat(ref) + timedelta(hours=window_hours)

    def get_imagery_deadline(self) -> datetime:
        data = self.load()
        timeline = data.get("timeline_config", {})
        launch_weeks = data.get("parsed_brief", {}).get("timeline", {}).get("total_weeks", 6)
        photo_lead = timeline.get("photoshoot_lead_time_weeks", 2)
        generated = datetime.fromisoformat(data.get("generated_at", datetime.now().isoformat()))
        deadline_week = launch_weeks - photo_lead - photo_lead  # need images ready 2 weeks before launch, shoot takes 2 weeks
        return generated + timedelta(weeks=max(1, deadline_week))

    def get_spec_deadline(self) -> datetime:
        data = self.load()
        timeline = data.get("timeline_config", {})
        buffer = timeline.get("spec_submission_buffer_weeks", 1)
        # Specs due before inventory arrives
        inventory_week = 3  # default
        for m in data.get("parsed_brief", {}).get("timeline", {}).get("key_milestones", []):
            if "inventory" in m.get("event", "").lower():
                inventory_week = m.get("week", 3)
        generated = datetime.fromisoformat(data.get("generated_at", datetime.now().isoformat()))
        return generated + timedelta(weeks=max(1, inventory_week - buffer))

    # ── Reminders ────────────────────────────────────────────────────────

    def get_next_reminder_time(self) -> datetime:
        data = self.load()
        timeline = data.get("timeline_config", {})
        interval = timeline.get("reminder_interval_minutes", 30)
        last = data.get("last_reminder_sent")
        if last:
            return datetime.fromisoformat(last) + timedelta(minutes=interval)
        generated = datetime.fromisoformat(data.get("generated_at", datetime.now().isoformat()))
        return generated + timedelta(minutes=interval)

    def record_reminder_sent(self):
        data = self.load()
        data["last_reminder_sent"] = datetime.now().isoformat()
        data["reminders_sent"] = data.get("reminders_sent", 0) + 1
        self.save(data)

    def is_review_expired(self, gate: str = "gate_1") -> bool:
        return datetime.now() > self.get_review_deadline(gate)

    # ── Readiness Checks ─────────────────────────────────────────────────

    def is_ready_for_gate_2(self) -> bool:
        """Gate 2 unlocks when imagery path is clear AND specs are submitted."""
        imagery = self.get_imagery_status()
        specs = self.get_spec_status()

        imagery_clear = imagery.get("status") in ("available", "shoot_scheduled", "resolved")
        specs_in = specs.get("status") == "submitted"

        return imagery_clear and specs_in

    # ── Deployment Logs ──────────────────────────────────────────────────

    def log_deployment(self, phase: str, results: dict):
        data = self.load()
        data[f"{phase}_deployment"] = {
            "results": results,
            "deployed_at": datetime.now().isoformat()
        }
        self.save(data)

    # ── Class Methods ────────────────────────────────────────────────────

    @classmethod
    def list_active_workflows(cls) -> list:
        os.makedirs(cls.STATE_DIR, exist_ok=True)
        active = []
        terminal_states = {"complete", "expired"}
        for f in os.listdir(cls.STATE_DIR):
            if f.endswith(".json"):
                path = os.path.join(cls.STATE_DIR, f)
                with open(path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                    if data.get("workflow_state") not in terminal_states:
                        active.append(data)
        return active
