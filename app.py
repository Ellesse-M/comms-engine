"""
Comms Engine v3 — Streamlit Dashboard
=======================================
Full gated workflow:
  Phase 1:  Generate comms from a brief
  Gate 1:   Resolve flags + acknowledge risks (simultaneous)
  Phase 2:  Deploy internal comms (Slack + Drive)
  Tracking: Imagery status + spec submission monitoring
  Gate 2:   External draft approval (single approver, per-draft)
  Phase 3:  Deploy external comms (Klaviyo + Canva + Drive)

Run: streamlit run app.py
"""

import streamlit as st
import json
import os
from datetime import datetime

from engine.parser import parse_brief
from engine.scanner import scan_sensitivity
from engine.audience_router import route_audiences
from engine.drafter import draft_all
from engine.checker import cross_check
from engine.sequencer import plan_sequence
from engine.workflow import WorkflowManager, WorkflowState, ImageryStatus, SpecStatus
from engine.slack_integration import (
    deploy_internal_comms, send_launch_at_risk_alert,
    send_approval_request, send_spec_ready_notification
)
from engine.klaviyo_integration import deploy_external_campaigns
from engine.canva_integration import deploy_social_content
from engine.calendar_integration import book_launch_review_meeting
from engine.drive_integration import deploy_documents

CONFIG_DIR = os.path.join(os.path.dirname(__file__), "config")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")


def load_config(filename):
    with open(os.path.join(CONFIG_DIR, filename), encoding="utf-8") as f:
        return json.load(f)


# ── Page Config ──────────────────────────────────────────────────────────────

st.set_page_config(page_title="Comms Engine v3", layout="wide")
st.title("Comms Engine v3")
st.caption("One brief, every audience.")

if "wf_state" not in st.session_state:
    st.session_state.wf_state = None
if "result" not in st.session_state:
    st.session_state.result = None
if "run_id" not in st.session_state:
    st.session_state.run_id = None


# ── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.header("Active workflows")
    active = WorkflowManager.list_active_workflows()
    if active:
        for wf in active:
            rid = wf.get("run_id", "?")
            state = wf.get("workflow_state", "?")
            st.write(f"`{rid}` - {state}")
            if st.button(f"Resume {rid}", key=f"resume_{rid}"):
                mgr = WorkflowManager(rid)
                st.session_state.result = mgr.load()
                st.session_state.wf_state = mgr.get_state().value
                st.session_state.run_id = rid
                st.rerun()
    else:
        st.write("No active workflows.")
    st.divider()

    # State legend
    st.subheader("Workflow stages")
    stages = {
        "Phase 1": "Generate drafts",
        "Gate 1": "Flags + risks",
        "Phase 2": "Internal deploy",
        "Tracking": "Imagery + specs",
        "Gate 2": "External approval",
        "Phase 3": "External deploy"
    }
    for name, desc in stages.items():
        st.caption(f"{name}: {desc}")


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: GENERATE
# ══════════════════════════════════════════════════════════════════════════════

if st.session_state.wf_state is None:
    st.header("Phase 1: Generate comms")

    brief = st.text_area(
        "Paste your situation brief:",
        height=250,
        placeholder="Kanju Interiors is onboarding a new artisan partner..."
    )

    if st.button("Generate comms", type="primary", disabled=not brief.strip()):
        with st.status("Running pipeline...", expanded=True) as status:
            audience_registry = load_config("audiences.json")
            sensitivity_rules = load_config("sensitivity_rules.json")
            timeline_config = load_config("timeline.json")

            st.write("Parsing brief...")
            parsed = parse_brief(brief)
            st.write("Scanning for sensitivity flags...")
            sensitivity_flags = scan_sensitivity(parsed, sensitivity_rules)
            st.write("Routing to audiences...")
            routed = route_audiences(parsed, audience_registry)
            st.write("Generating drafts (parallel)...")
            drafts = draft_all(routed, parsed, sensitivity_flags)
            st.write("Cross-checking consistency...")
            qa_result = cross_check(drafts, parsed, sensitivity_flags)
            st.write("Planning rollout sequence...")
            sequence = plan_sequence(parsed, audience_registry, sensitivity_flags)
            status.update(label="Pipeline complete!", state="complete")

        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        result = {
            "generated_at": datetime.now().isoformat(),
            "run_id": run_id,
            "workflow_state": WorkflowState.GATE_1_REVIEW.value,
            "original_brief": brief,
            "parsed_brief": parsed,
            "sensitivity_flags": sensitivity_flags,
            "drafts": drafts,
            "cross_check": qa_result,
            "rollout_plan": sequence,
            "timeline_config": timeline_config
        }

        mgr = WorkflowManager(run_id)
        mgr.save(result)
        mgr.update_state(WorkflowState.GATE_1_REVIEW)

        st.session_state.result = result
        st.session_state.wf_state = "gate_1_review"
        st.session_state.run_id = run_id
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# GATE 1: RESOLVE FLAGS + ACKNOWLEDGE RISKS (SIMULTANEOUS)
# ══════════════════════════════════════════════════════════════════════════════

elif st.session_state.wf_state == "gate_1_review":
    result = st.session_state.result
    mgr = WorkflowManager(st.session_state.run_id)

    st.header("Gate 1: Resolve flags and acknowledge risks")

    deadline = mgr.get_review_deadline("gate_1")
    hours_left = max(0, (deadline - datetime.now()).total_seconds() / 3600)
    if hours_left > 0:
        st.info(f"Deadline: {deadline.strftime('%I:%M %p CT on %B %d')} ({hours_left:.1f}h remaining)")
    else:
        st.error("Review window has expired.")

    col_flags, col_risks = st.columns(2)

    # ── Left: Confirmation Items ─────────────────────────────────────────
    sensitivity = result.get("sensitivity_flags", {})
    confirm_items = sensitivity.get("confirm_before_send", [])
    resolutions = {}

    with col_flags:
        st.subheader("Confirm before sending")
        if confirm_items:
            for i, item in enumerate(confirm_items):
                st.markdown(f"**{i+1}. {item}**")
                res = st.text_input("Your response:", key=f"confirm_{i}", placeholder="Enter confirmed detail...")
                if res:
                    resolutions[item] = res
                st.divider()
        else:
            st.success("No items need confirmation.")

    # ── Right: Risk Acknowledgments ──────────────────────────────────────
    high_risks = [r for r in sensitivity.get("risks", []) if r.get("severity") == "high"]

    with col_risks:
        st.subheader("Acknowledge risks")
        if high_risks:
            for i, risk in enumerate(high_risks):
                st.markdown(f"**{risk.get('category', '')}**: {risk.get('detail', '')}")
                st.caption(f"Guardrail: {risk.get('guardrail', '')}")
                ack = st.checkbox("Acknowledged", key=f"risk_ack_{i}")
                if ack:
                    resolutions[f"risk_{i}"] = "acknowledged"
                st.divider()
        else:
            st.success("No high-severity risks.")

    # ── Preview Drafts (collapsible) ─────────────────────────────────────
    with st.expander("Preview all drafts"):
        for draft in result.get("drafts", []):
            st.markdown(f"**{draft['audience_label']}** ({draft['format']})")
            st.text(draft["draft"][:300] + "..." if len(draft["draft"]) > 300 else draft["draft"])
            st.divider()

    # ── Approve ──────────────────────────────────────────────────────────
    st.divider()
    all_confirmed = len(resolutions) >= len(confirm_items)
    all_acked = all(st.session_state.get(f"risk_ack_{i}", False) for i in range(len(high_risks))) if high_risks else True
    can_approve = all_confirmed and all_acked and hours_left > 0

    if not can_approve:
        missing = []
        if not all_confirmed:
            missing.append(f"{len(confirm_items) - len([r for r in resolutions if 'risk_' not in r])} confirmations pending")
        if not all_acked:
            missing.append("unacknowledged risks")
        if hours_left <= 0:
            missing.append("review window expired")
        st.warning(f"Cannot approve: {', '.join(missing)}")

    if st.button("Approve and deploy internal comms", type="primary", disabled=not can_approve, use_container_width=True):
        mgr.save_flag_resolutions(resolutions)
        mgr.update_state(WorkflowState.INTERNAL_DEPLOY)
        result["flag_resolutions"] = resolutions
        st.session_state.result = result
        st.session_state.wf_state = "internal_deploy"
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: INTERNAL DEPLOYMENT
# ══════════════════════════════════════════════════════════════════════════════

elif st.session_state.wf_state == "internal_deploy":
    result = st.session_state.result
    mgr = WorkflowManager(st.session_state.run_id)
    resolutions = result.get("flag_resolutions", {})

    st.header("Phase 2: Internal deployment")

    with st.status("Deploying internal comms...", expanded=True) as status:
        st.write("Creating shared documents in Google Drive...")
        drive_results = deploy_documents(result, OUTPUT_DIR)
        st.write("Posting to internal Slack channels...")
        st.write("(includes imagery status question for Marketing, spec assignment for Ops)")
        slack_results = deploy_internal_comms(result.get("drafts", []), resolutions)
        status.update(label="Internal deployment complete!", state="complete")

    col_s, col_d = st.columns(2)
    with col_s:
        st.markdown("**Slack messages**")
        for key, res in slack_results.items():
            icon = "white_check_mark" if res["status"] == "sent" else "x"
            st.write(f":{icon}: {res['audience']}")
    with col_d:
        st.markdown("**Google Drive documents**")
        for key, res in drive_results.items():
            st.write(f":white_check_mark: {key}")

    # Log and transition
    result["internal_deployment"] = {"slack": slack_results, "drive": drive_results, "deployed_at": datetime.now().isoformat()}
    mgr.save(result)
    mgr.update_state(WorkflowState.TRACKING)

    st.divider()
    st.info("Internal comms deployed. Now waiting for Marketing imagery status and Ops spec submission.")

    if st.button("Continue to tracking", type="primary", use_container_width=True):
        st.session_state.result = result
        st.session_state.wf_state = "tracking"
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# TRACKING: IMAGERY STATUS + SPEC SUBMISSION
# ══════════════════════════════════════════════════════════════════════════════

elif st.session_state.wf_state == "tracking":
    result = st.session_state.result
    mgr = WorkflowManager(st.session_state.run_id)

    st.header("Tracking: Imagery and spec status")

    imagery_deadline = mgr.get_imagery_deadline()
    spec_deadline = mgr.get_spec_deadline()

    col_img, col_spec = st.columns(2)

    # ── Imagery Status ───────────────────────────────────────────────────
    with col_img:
        st.subheader("Imagery status")
        st.caption(f"Deadline: {imagery_deadline.strftime('%B %d, %Y')}")
        st.caption("(Marketing lead responds via Slack thread)")

        current_imagery = mgr.get_imagery_status()
        st.write(f"Current status: **{current_imagery.get('status', 'pending')}**")

        imagery_choice = st.radio(
            "Update imagery status (from Marketing lead's reply):",
            options=["pending", "Have images", "Schedule shoot (sample on hand)", "Blocked (no product until inventory)"],
            key="imagery_radio"
        )

        if st.button("Update imagery status", key="update_imagery"):
            if imagery_choice == "Have images":
                mgr.set_imagery_status(ImageryStatus.AVAILABLE)
                st.success("Images available. Proceeding on standard timeline.")
            elif imagery_choice.startswith("Schedule shoot"):
                mgr.set_imagery_status(ImageryStatus.SHOOT_SCHEDULED, {
                    "shoot_deadline": (imagery_deadline).isoformat(),
                    "note": "Sample on hand. Photoshoot must complete 2 weeks before launch."
                })
                st.success("Photoshoot scheduled. Deadline added to tracker.")
            elif imagery_choice.startswith("Blocked"):
                mgr.set_imagery_status(ImageryStatus.BLOCKED)
                st.error("Launch date at risk. Triggering alert and meeting...")

                with st.status("Escalating...", expanded=True):
                    st.write("Sending alert to all team channels...")
                    send_launch_at_risk_alert(result)
                    st.write("Booking launch date review meeting...")
                    meeting = book_launch_review_meeting(result)
                    result["launch_review_meeting"] = meeting

                mgr.save(result)
                mgr.update_state(WorkflowState.IMAGERY_BLOCKED)
                st.session_state.result = result
                st.session_state.wf_state = "imagery_blocked"
                st.rerun()

            st.rerun()

    # ── Spec Status ──────────────────────────────────────────────────────
    with col_spec:
        st.subheader("Spec submission")
        st.caption(f"Deadline: {spec_deadline.strftime('%B %d, %Y')}")
        st.caption("(Ops lead submits via Google Doc or Slack thread)")

        current_specs = mgr.get_spec_status()
        st.write(f"Current status: **{current_specs.get('status', 'pending')}**")

        if st.button("Mark specs as submitted", key="submit_specs"):
            mgr.set_spec_status(SpecStatus.SUBMITTED)
            st.success("Specs submitted. CX/Fulfillment notified.")
            send_spec_ready_notification()
            st.rerun()

    # ── Gate 2 Readiness Check ───────────────────────────────────────────
    st.divider()
    ready = mgr.is_ready_for_gate_2()

    if ready:
        st.success("Both imagery and specs are resolved. Ready for external draft review.")
        if st.button("Proceed to Gate 2: External draft approval", type="primary", use_container_width=True):
            result["gate_2_started_at"] = datetime.now().isoformat()
            mgr.save(result)
            mgr.update_state(WorkflowState.GATE_2_REVIEW)

            send_approval_request(result.get("drafts", []), result)

            st.session_state.result = result
            st.session_state.wf_state = "gate_2_review"
            st.rerun()
    else:
        pending = []
        if mgr.get_imagery_status().get("status") in ("pending",):
            pending.append("imagery status")
        if mgr.get_spec_status().get("status") in ("pending", "overdue"):
            pending.append("spec submission")
        st.warning(f"Waiting on: {', '.join(pending)}")


# ══════════════════════════════════════════════════════════════════════════════
# IMAGERY BLOCKED — LAUNCH DATE REVISION
# ══════════════════════════════════════════════════════════════════════════════

elif st.session_state.wf_state == "imagery_blocked":
    result = st.session_state.result
    mgr = WorkflowManager(st.session_state.run_id)

    st.header("Launch date at risk")
    st.error("Product imagery cannot be obtained before the current launch date.")

    meeting = result.get("launch_review_meeting", {})
    if meeting:
        st.write(f"**Meeting scheduled:** {meeting.get('start', 'TBD')}")
        st.write(f"**Status:** {meeting.get('status', 'unknown')}")
        with st.expander("Meeting agenda"):
            st.text(meeting.get("agenda", ""))

    st.divider()
    st.subheader("Enter revised launch date")
    new_date = st.date_input("New launch date (from meeting decision):")

    if st.button("Confirm new launch date", type="primary"):
        mgr.set_new_launch_date(new_date.isoformat())
        mgr.set_imagery_status(ImageryStatus.RESOLVED, {"new_launch_date": new_date.isoformat()})
        mgr.update_state(WorkflowState.TRACKING)

        st.success(f"Launch date updated to {new_date.strftime('%B %d, %Y')}. Returning to tracking.")
        st.session_state.result = mgr.load()
        st.session_state.wf_state = "tracking"
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# GATE 2: EXTERNAL DRAFT APPROVAL (SINGLE APPROVER)
# ══════════════════════════════════════════════════════════════════════════════

elif st.session_state.wf_state == "gate_2_review":
    result = st.session_state.result
    mgr = WorkflowManager(st.session_state.run_id)

    st.header("Gate 2: External draft approval")

    deadline = mgr.get_review_deadline("gate_2")
    hours_left = max(0, (deadline - datetime.now()).total_seconds() / 3600)
    st.info(f"Deadline: {deadline.strftime('%I:%M %p CT on %B %d')} ({hours_left:.1f}h remaining)")

    # Show flag resolution summary
    resolutions = result.get("flag_resolutions", {})
    if resolutions:
        with st.expander("Flag resolutions applied to these drafts"):
            for item, value in resolutions.items():
                if not item.startswith("risk_"):
                    st.write(f"- {item}: **{value}**")

    # Per-draft approval
    external_drafts = [d for d in result.get("drafts", []) if d.get("format") in ("email", "social_copy")]
    approvals = {}

    for draft in external_drafts:
        key = draft["audience_key"]
        with st.expander(f"{draft['audience_label']} ({draft['format']})", expanded=True):
            st.markdown(draft["draft"])

            if draft.get("manually_edited"):
                st.caption(f"Manually edited at {draft.get('edited_at', 'unknown')}")

            decision = st.radio(
                "Decision:",
                options=["Approve", "Reject (manual edit needed)"],
                key=f"approval_{key}",
                horizontal=True
            )
            approvals[key] = "approved" if decision == "Approve" else "rejected"

    st.divider()

    all_approved = all(v == "approved" for v in approvals.values())
    any_rejected = any(v == "rejected" for v in approvals.values())

    if all_approved:
        if st.button("Approve all and deploy externally", type="primary", use_container_width=True):
            mgr.save_draft_approvals(approvals)
            mgr.update_state(WorkflowState.EXTERNAL_DEPLOY)
            st.session_state.result = mgr.load()
            st.session_state.wf_state = "external_deploy"
            st.rerun()
    elif any_rejected:
        st.warning("Rejected drafts will be returned for manual editing. Edit the text below and resubmit.")
        for draft in external_drafts:
            key = draft["audience_key"]
            if approvals.get(key) == "rejected":
                edited = st.text_area(
                    f"Edit {draft['audience_label']} draft:",
                    value=draft["draft"],
                    height=300,
                    key=f"edit_{key}"
                )
                if st.button(f"Save edits for {draft['audience_label']}", key=f"save_{key}"):
                    mgr.save_edited_draft(key, edited)
                    st.success(f"Edits saved for {draft['audience_label']}. Change decision to Approve above.")
                    st.session_state.result = mgr.load()
                    st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: EXTERNAL DEPLOYMENT
# ══════════════════════════════════════════════════════════════════════════════

elif st.session_state.wf_state == "external_deploy":
    result = st.session_state.result
    mgr = WorkflowManager(st.session_state.run_id)
    resolutions = result.get("flag_resolutions", {})

    st.header("Phase 3: External deployment")

    with st.status("Deploying external comms...", expanded=True) as status:
        # Klaviyo
        st.write("Creating Klaviyo draft campaigns (wholesale + trade)...")
        klaviyo_results = deploy_external_campaigns(result.get("drafts", []), resolutions)

        # Canva
        st.write("Creating Canva designs (social content)...")
        social_draft = next((d for d in result.get("drafts", []) if d.get("format") == "social_copy"), None)
        canva_results = {}
        if social_draft:
            canva_results = deploy_social_content(social_draft, resolutions)

        # Drive — line sheets and spec sheets
        st.write("Uploading supporting documents to Google Drive...")
        drive_results = deploy_documents(result, OUTPUT_DIR)

        status.update(label="External deployment complete!", state="complete")

    # Results display
    col_k, col_c, col_d = st.columns(3)

    with col_k:
        st.markdown("**Klaviyo campaigns**")
        for key, res in klaviyo_results.items():
            status_icon = "white_check_mark" if "created" in res.get("status", "") else "x"
            st.write(f":{status_icon}: {res.get('audience', key)}")
            st.caption(f"Subject: {res.get('subject', 'N/A')}")

    with col_c:
        st.markdown("**Canva designs**")
        for key, res in canva_results.items():
            status_icon = "white_check_mark" if "created" in res.get("status", "") else "x"
            st.write(f":{status_icon}: {res.get('design_name', key)}")
            if res.get("edit_url"):
                st.caption(res["edit_url"])

    with col_d:
        st.markdown("**Google Drive**")
        for key, res in drive_results.items():
            st.write(f":white_check_mark: {key}")

    # Final state
    result["external_deployment"] = {
        "klaviyo": klaviyo_results,
        "canva": canva_results,
        "drive": drive_results,
        "deployed_at": datetime.now().isoformat()
    }
    mgr.save(result)
    mgr.update_state(WorkflowState.COMPLETE)

    st.divider()
    st.success("All phases complete. Full deployment log saved.")
    st.balloons()

    if st.button("Start new workflow", use_container_width=True):
        st.session_state.wf_state = None
        st.session_state.result = None
        st.session_state.run_id = None
        st.rerun()
