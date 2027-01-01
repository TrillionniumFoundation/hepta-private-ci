"""Read-only selection increment; no replacement controller is installed."""
from .selection import ActionValue, Target, Snapshot, Decision, select, replay
from .owner_observation import capture, require_current

__all__ = ("ActionValue", "Target", "Snapshot", "Decision",
           "select", "replay", "capture", "require_current")
