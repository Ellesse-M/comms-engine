import os
import json
import time
from anthropic import Anthropic

client = Anthropic()

DEFAULT_MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 4096


def call_claude(system_prompt: str, user_prompt: str, model: str = DEFAULT_MODEL) -> str:
    """Single Claude API call with retry logic."""
    for attempt in range(3):
        try:
            response = client.messages.create(
                model=model,
                max_tokens=MAX_TOKENS,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}]
            )
            return response.content[0].text
        except Exception as e:
            if attempt == 2:
                raise
            print(f"  [retry {attempt + 1}] {e}")
            time.sleep(2 ** attempt)


def call_claude_json(system_prompt: str, user_prompt: str, model: str = DEFAULT_MODEL) -> dict:
    """Claude API call that parses the response as JSON."""
    raw = call_claude(system_prompt, user_prompt, model)
    # Strip markdown fences if present
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()
    return json.loads(cleaned)
