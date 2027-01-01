"""One fixed finite history problem; physical ticks are not NDU step lengths."""
from dataclasses import dataclass
from fractions import Fraction

VERSION = "gamma-history-control-v1"
WEIGHTS_SHA = "e26f498a27904255cc8f620e459def05095633b28cb6f008e7c8e434be853b9b"
WEIGHTS_BYTES = 477
CAP = 24
SENSORS = (0, 2)
DURATIONS = (1, 4)
OUTCOMES = (-1, 1)
OBSERVATIONS = ((0, 1), (0, 4), (2, 1), (2, 4))
ACTION_IDS = ("STOP_MINUS", "STOP_PLUS", "OBS_0_1", "OBS_0_4",
              "OBS_2_1", "OBS_2_4")
WORDS = {
    "delta": "3ff0000000000000", "rho": "3f947ae147ae147b",
    "lambda": "3f747ae147ae147b", "beta": "3fb999999999999a",
    "M": "4022000000000000", "rate": "3fa0000000000000",
}
STATE_COUNT = 91
HISTORY_COUNT = 73
BACKUP_COUNT = 182
COMPLETE_RESERVATION = 79661904
OUTPUT_BYTES = 8 * 1024 * 1024
STATE_BYTES = 1640


def histories():
    rows = [()]
    for depth in range(2):
        parents = tuple(h for h in rows if len(h) == depth)
        for parent in parents:
            for sensor, duration in OBSERVATIONS:
                for outcome in OUTCOMES:
                    rows.append(parent + ((sensor, duration, outcome),))
    return tuple(rows)


def legal_actions(history):
    return ACTION_IDS if len(history) < 2 else ACTION_IDS[:2]


def observation(action_id):
    if action_id not in ACTION_IDS[2:]:
        raise ValueError("fixed observation action required")
    return OBSERVATIONS[ACTION_IDS.index(action_id) - 2]


def observation_fee(sensor, duration):
    if type(sensor) is not int or type(duration) is not int:
        raise TypeError("exact integer sensor/duration required")
    if (sensor, duration) not in OBSERVATIONS:
        raise ValueError("action outside fixed observation catalog")
    return Fraction(duration, 256) + (Fraction(1, 64) if sensor == 2 else 0)


def ratio(value):
    return (str(value.numerator), str(value.denominator))


@dataclass(frozen=True)
class HistoryControlResult:
    problem_id: str
    document: bytes
    selected: tuple
    root_bounds: tuple
    root_gap_units: int
    retained_state_count: int
    action_count: int
