"""
Reminder Scheduler — v3
========================
Monitors active workflows and sends reminders for:
  - Gate 1/Gate 2 review deadlines (30-min cadence)
  - Imagery status deadline (Marketing)
  - Spec submission deadline (Ops)

Run modes:
  python scheduler.py          # Continuous (Ctrl+C to stop)
  python scheduler.py --once   # Single check (for Task Scheduler / cron)
"""

import argparse
import time
from datetime import datetime

from engine.workflow import WorkflowManager, WorkflowState
from engine.slack_integration import send_review_reminder


def check_and_remind():
    active = WorkflowManager.list_active_workflows()
    if not active:
        return

    now = datetime.now()

    for wf_data in active:
        run_id = wf_data.get("run_id", "unknown")
        state = wf_data.get("workflow_state")
        mgr = WorkflowManager(run_id)

        # Gate 1 review reminders
        if state == "gate_1_review":
            if mgr.is_review_expired("gate_1"):
                print(f"[{now.strftime('%H:%M')}] {run_id}: Gate 1 expired.")
                mgr.update_state(WorkflowState.EXPIRED)
                continue

            next_reminder = mgr.get_next_reminder_time()
            if now >= next_reminder:
                deadline = mgr.get_review_deadline("gate_1")
                hours_left = (deadline - now).total_seconds() / 3600
                print(f"[{now.strftime('%H:%M')}] {run_id}: Gate 1 reminder ({hours_left:.1f}h left)")
                send_review_reminder({
                    "run_id": run_id,
                    "review_deadline": deadline.strftime("%I:%M %p CT on %B %d")
                }, gate="gate_1")
                mgr.record_reminder_sent()

        # Tracking phase — imagery and spec deadline reminders
        elif state == "tracking":
            imagery = mgr.get_imagery_status()
            specs = mgr.get_spec_status()

            if imagery.get("status") == "pending":
                img_deadline = mgr.get_imagery_deadline()
                if now > img_deadline:
                    print(f"[{now.strftime('%H:%M')}] {run_id}: Imagery deadline passed - escalating")
                    # Send escalation via Slack

            if specs.get("status") == "pending":
                spec_deadline = mgr.get_spec_deadline()
                if now > spec_deadline:
                    print(f"[{now.strftime('%H:%M')}] {run_id}: Spec deadline passed - escalating")

        # Gate 2 review reminders
        elif state == "gate_2_review":
            if mgr.is_review_expired("gate_2"):
                print(f"[{now.strftime('%H:%M')}] {run_id}: Gate 2 expired.")
                mgr.update_state(WorkflowState.EXPIRED)
                continue

            next_reminder = mgr.get_next_reminder_time()
            if now >= next_reminder:
                deadline = mgr.get_review_deadline("gate_2")
                hours_left = (deadline - now).total_seconds() / 3600
                print(f"[{now.strftime('%H:%M')}] {run_id}: Gate 2 reminder ({hours_left:.1f}h left)")
                send_review_reminder({
                    "run_id": run_id,
                    "review_deadline": deadline.strftime("%I:%M %p CT on %B %d")
                }, gate="gate_2")
                mgr.record_reminder_sent()

        # Imagery blocked — daily reminder until new date is entered
        elif state == "imagery_blocked":
            print(f"[{now.strftime('%H:%M')}] {run_id}: Imagery blocked - awaiting new launch date")


def main():
    parser = argparse.ArgumentParser(description="Comms Engine Reminder Scheduler")
    parser.add_argument("--once", action="store_true", help="Run once and exit")
    args = parser.parse_args()

    if args.once:
        print(f"[{datetime.now().strftime('%H:%M')}] Checking active workflows...")
        check_and_remind()
    else:
        print("Scheduler running (Ctrl+C to stop)...\n")
        try:
            while True:
                check_and_remind()
                time.sleep(300)
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    main()
