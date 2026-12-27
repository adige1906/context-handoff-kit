"""Classify a single caller-supplied snapshot of current context use."""

import re

_MESSAGES = {
    "unknown": "Usage unknown. Checkpoint at milestones or supply both current counters.",
    "normal": "Continue work. Update the project notes after each milestone.",
    "prepare": "Prepare a checkpoint. Review decisions, evidence and open questions.",
    "checkpoint": "Checkpoint now. Validate the saved state before starting more work.",
    "handoff": "Stop new work. Checkpoint, validate and review the export for a new session.",
}


def _thresholds(value: str) -> list[int]:
    if not isinstance(value, str) or not re.fullmatch(
        r" *[0-9]{1,3} *(, *[0-9]{1,3} *){2}", value
    ):
        raise ValueError("Supply three whole percentage thresholds, e.g. 70,85,95.")
    low, middle, high = map(int, value.split(","))
    if not 1 <= low < middle < high <= 100:
        raise ValueError("Thresholds must increase strictly from 1 to 100.")
    return [low, middle, high]


def evaluate(
    used: int | None = None,
    limit: int | None = None,
    thresholds: str = "70,85,95",
    source: str = "manual",
) -> dict:
    """Return a JSON-ready advisory. No provider calls, persistence or background work.

    Both counts must refer to the same current window and use the same units.
    Source is a caller declaration. The reported percent is truncated to two
    decimal places. The level is decided with exact integer comparisons.
    """
    cutoffs = _thresholds(thresholds)
    if source not in ("manual", "provider"):
        raise ValueError("Source must be manual or provider.")
    if used is None and limit is None:
        level, source, percent = "unknown", "unknown", None
    else:
        if type(used) is not int or type(limit) is not int:
            raise ValueError("Supply used and limit together as integers.")
        if limit <= 0 or not 0 <= used <= limit:
            raise ValueError("Limit must be positive and used must be between 0 and limit.")
        crossed = sum(used * 100 >= limit * cutoff for cutoff in cutoffs)
        level = ("normal", "prepare", "checkpoint", "handoff")[crossed]
        percent = (used * 10_000 // limit) / 100
    return {
        "level": level,
        "message": _MESSAGES[level],
        "used": used,
        "limit": limit,
        "percent": percent,
        "source": source,
        "thresholds": cutoffs,
    }
