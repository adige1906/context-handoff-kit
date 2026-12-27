"""Run with python -m examples.usage_adapter from the source directory.

The two field names below form a synthetic host contract. Map a documented
current-window measurement and its actual limit to these names in your own
integration. Per-request token billing, cumulative totals and a model's
advertised maximum alone cannot establish current occupancy. If the host
doesn't expose both values, omit the snapshot. Never send transcripts here.

The caller chooses when to call this function and display its advisory. It
doesn't access a provider, monitor sessions, save files or start an export.
"""

import json
from collections.abc import Mapping

from handoff_kit.budget import evaluate


def advise(snapshot: Mapping[str, int] | None = None) -> dict:
    """Consume explicit current-window telemetry, falling back to unknown."""
    if snapshot is None:
        return evaluate()
    used = snapshot.get("current_context_tokens")
    limit = snapshot.get("current_context_limit")
    if used is None or limit is None:
        return evaluate()
    return evaluate(used, limit, source="provider")


if __name__ == "__main__":
    print(json.dumps(advise()))
    print(json.dumps(advise({"current_context_tokens": 8500, "current_context_limit": 10000})))
