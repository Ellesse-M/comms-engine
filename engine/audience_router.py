"""
Audience Router — Step 3

This step is INTENTIONALLY not an LLM call.
Routing logic is deterministic and configurable. Using an LLM here would add
latency, cost, and non-determinism for zero benefit. This is a key design
decision: know when NOT to use AI.
"""


def route_audiences(parsed_brief: dict, audience_registry: dict) -> list:
    """
    Determine which audiences need comms and build their draft configs.
    Returns a list of audience configs sorted by sequencing priority.
    """
    print("③ Routing to audiences...")

    audiences = audience_registry.get("audiences", {})
    global_settings = audience_registry.get("global_settings", {})

    # Extract stakeholder groups from the parsed brief
    brief_groups = {
        s["group"].lower().replace(" ", "_"): s
        for s in parsed_brief.get("stakeholders", [])
    }

    routed = []
    for key, config in audiences.items():
        # Build the draft config for each audience
        draft_config = {
            "audience_key": key,
            "audience_label": config["label"],
            "tone": config["tone"],
            "detail_level": config["detail_level"],
            "cares_about": "\n".join(f"- {item}" for item in config["cares_about"]),
            "omit": "\n".join(f"- {item}" for item in config["omit"]),
            "format": config["format"],
            "audience_notes": config.get("notes", ""),
            "sequencing_priority": config.get("sequencing_priority", 99),
            "brand_voice": global_settings.get("brand_voice", ""),
            # Pull responsibilities from brief if this audience was mentioned
            "responsibilities": brief_groups.get(key, {}).get("responsibilities", [])
        }
        routed.append(draft_config)
        print(f"   → Routed: {config['label']} (priority {config.get('sequencing_priority', 99)}, {config['format']})")

    # Sort by sequencing priority
    routed.sort(key=lambda x: x["sequencing_priority"])

    print(f"   → {len(routed)} audiences routed")
    return routed
