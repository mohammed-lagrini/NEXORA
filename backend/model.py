"""Optional local-only intent classification. Never send retrieved material here."""
import json
import os
from pathlib import Path
import subprocess

_CATEGORY_TAGS = {
    "funding": ["funding"], "events": ["founder"],
    "learning": ["student"], "research": ["research"],
    "acceleration": ["accelerator"], "general": [],
}


def classify_details(query: str) -> dict | None:
    runtime = os.environ.get("NEXORA_MODEL_RUNTIME", "")
    if not Path(runtime).is_absolute() or not isinstance(query, str) or not 1 <= len(query.strip()) <= 500:
        return None
    try:
        result = subprocess.run(
            ["node", str(Path(__file__).resolve().parents[1] / "inference" / "run.mjs")],
            input=json.dumps({"query": query}, ensure_ascii=False),
            capture_output=True, text=True, check=True, timeout=8,
            env={**os.environ, "NODE_OPTIONS": ""},
        )
        if len(result.stdout) > 256:
            return None
        data = json.loads(result.stdout)
        if (
            type(data) is not dict or set(data) != {"category", "model", "tokens"}
            or type(data["category"]) is not str or data["category"] not in _CATEGORY_TAGS
            or data["model"] != "SmolLM2-135M-Instruct"
            or type(data["tokens"]) is not int or not 1 <= data["tokens"] <= 512
        ):
            return None
        return data
    except (OSError, UnicodeError, ValueError, subprocess.SubprocessError):
        return None


def classify(query: str) -> list[str] | None:
    data = classify_details(query)
    return list(_CATEGORY_TAGS[data["category"]]) if data is not None else None
