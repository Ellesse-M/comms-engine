"""
Google Calendar Integration
=============================
Auto-books meetings when triggered by the imagery decision tree.

Primary use case:
  Path C (imagery blocked) -> Book "Launch Date Review - Imagery Dependency"
  meeting with all team leads within 48 hours.

Setup:
  Same Google Cloud project as Drive. Enable Calendar API.
  Add attendee emails to config/integrations.json.
"""

import json
import os
from datetime import datetime, timedelta

try:
    from googleapiclient.discovery import build
    from google.oauth2.service_account import Credentials
    HAS_GOOGLE = True
except ImportError:
    HAS_GOOGLE = False


def _load_config() -> dict:
    config_path = os.path.join(os.path.dirname(__file__), "..", "config", "integrations.json")
    if not os.path.exists(config_path):
        return {}
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f).get("google_calendar", {})


def _load_timeline_config() -> dict:
    config_path = os.path.join(os.path.dirname(__file__), "..", "config", "timeline.json")
    if not os.path.exists(config_path):
        return {}
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _get_next_available_slot(within_hours: int = 48) -> dict:
    """Find next available 30-min slot during business hours (9am-5pm CT)."""
    now = datetime.now()
    candidate = now.replace(hour=10, minute=0, second=0, microsecond=0)

    if candidate <= now:
        candidate += timedelta(days=1)

    # Skip weekends
    while candidate.weekday() >= 5:
        candidate += timedelta(days=1)

    deadline = now + timedelta(hours=within_hours)
    if candidate > deadline:
        candidate = deadline.replace(hour=10, minute=0)

    return {
        "start": candidate.isoformat(),
        "end": (candidate + timedelta(minutes=30)).isoformat()
    }


def book_launch_review_meeting(workflow_data: dict) -> dict:
    """
    Book a Launch Date Review meeting when imagery is blocked (Path C).
    Includes all team leads and pre-filled agenda.
    """
    config = _load_config()
    timeline = _load_timeline_config()
    attendees_config = config.get("attendees", {})
    credentials_path = config.get("credentials_path")
    calendar_id = config.get("calendar_id", "primary")
    within_hours = timeline.get("meeting_scheduling_window_hours", 48)
    duration = timeline.get("meeting_duration_minutes", 30)

    # Build attendee list
    attendee_emails = [
        email for email in attendees_config.values() if email
    ]

    # Build agenda
    launch_date = workflow_data.get("original_launch_date", "TBD")
    inventory_arrival = "Week 3"
    photo_lead = timeline.get("photoshoot_lead_time_weeks", 2)

    agenda = (
        "AGENDA: Launch Date Review - Imagery Dependency\n\n"
        f"1. Current launch date: {launch_date}\n"
        f"2. Why it is at risk: Product imagery cannot be obtained before launch.\n"
        f"   - Product not available for photography until inventory arrives ({inventory_arrival}).\n"
        f"   - Photoshoot + editing requires {photo_lead} weeks after product is in hand.\n"
        f"   - This pushes imagery readiness past the current launch date.\n"
        f"3. Proposed new launch date: [TO BE DISCUSSED]\n"
        f"   - Earliest: inventory arrival + {photo_lead} weeks for shoot + edit + 1 week buffer.\n"
        f"4. Impact on wholesale/trade notification timing.\n"
        f"5. Decision needed: confirm new date OR find alternate imagery solution.\n"
    )

    slot = _get_next_available_slot(within_hours)

    if not HAS_GOOGLE or not credentials_path:
        print(f"   [MOCK] Calendar: Launch Date Review meeting")
        print(f"   Time: {slot['start']}")
        print(f"   Attendees: {attendee_emails or ['no emails configured']}")
        print(f"   Duration: {duration} min")
        return {
            "status": "mock_booked",
            "title": "Launch Date Review - Imagery Dependency",
            "start": slot["start"],
            "end": slot["end"],
            "attendees": attendee_emails,
            "agenda": agenda,
            "booked_at": datetime.now().isoformat()
        }

    try:
        creds = Credentials.from_service_account_file(
            credentials_path,
            scopes=["https://www.googleapis.com/auth/calendar"]
        )
        service = build("calendar", "v3", credentials=creds)

        event = {
            "summary": "Launch Date Review - Imagery Dependency",
            "description": agenda,
            "start": {
                "dateTime": slot["start"],
                "timeZone": "America/Chicago"
            },
            "end": {
                "dateTime": slot["end"],
                "timeZone": "America/Chicago"
            },
            "attendees": [{"email": e} for e in attendee_emails],
            "reminders": {
                "useDefault": False,
                "overrides": [
                    {"method": "email", "minutes": 60},
                    {"method": "popup", "minutes": 15}
                ]
            }
        }

        result = service.events().insert(
            calendarId=calendar_id,
            body=event,
            sendUpdates="all"
        ).execute()

        return {
            "status": "booked",
            "title": "Launch Date Review - Imagery Dependency",
            "event_id": result.get("id"),
            "event_link": result.get("htmlLink"),
            "start": slot["start"],
            "end": slot["end"],
            "attendees": attendee_emails,
            "agenda": agenda,
            "booked_at": datetime.now().isoformat()
        }
    except Exception as e:
        print(f"   [ERROR] Calendar: {e}")
        return {
            "status": "failed",
            "error": str(e),
            "booked_at": datetime.now().isoformat()
        }
