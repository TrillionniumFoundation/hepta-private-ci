"""Nominal evidence for a terminal envelope and a second fixed-weight point."""
from dataclasses import dataclass
from h36_weight_terminal_v1.common import S, T, need
from h36_weight_terminal_v1.contract import require_family
from h36_weight_table_v1.contract import require_session

VERSION = "hepta.h36-terminal-envelope.v1"
Q = 1 << 127
INTENT = "joint_envelope.intent.json"
SELECTOR = "joint_envelope.selector.json"
RESULT = "joint_envelope.result.json"
SHARED_PACKET = "e5883374fb17e9ef47afd569a09973c156ef2673"
SHARED_GENERATION = "2537525c8bbf87da411e401caf7d6f0f3bf302643a6cf46331ed305402c89b6b"
THEORY = "bcf27b960d67cd6d13bbb68f33f4c0fc5402da0f"
_TOKEN = object()


@dataclass(frozen=True)
class MaskChoice:
    mask: int
    k: int
    weights: tuple
    integers: tuple
    denominator: int
    all_masks: tuple


@dataclass(frozen=True, init=False)
class Selection:
    session: object
    choices: tuple
    masks: tuple
    raw: bytes
    digest: str
    _token: object

    def __init__(self, *args, **kwargs):
        raise TypeError("selection is derived internally from the original Gram")


@dataclass(frozen=True, init=False)
class EnvelopeEvidence:
    session: object
    selection: Selection
    scope_digest: str
    nodes: tuple
    values: tuple
    tick_value: object
    cn_upper_units: int
    terminal_correction: int
    grid_correction: int
    raw_upper_units: int
    current_path: tuple
    final_progress: tuple
    terminal_mask: int
    selected_weights: tuple
    final_terminal_ticks: int
    complete_policy: tuple
    terminal_record: bytes
    numeric_record: bytes
    result_record: bytes
    originals: tuple
    work_snapshot: dict
    _token: object

    def __init__(self, *args, **kwargs):
        raise TypeError("not a fixed-weight PointEvidence")


@dataclass(frozen=True, init=False)
class JointEvidence:
    session: object
    envelope: EnvelopeEvidence
    point: object
    weights: tuple
    lower_units: int
    upper_units: int
    gap_units: int
    width_bound_units: int
    record: bytes
    digest: str
    originals: tuple
    work_snapshot: dict
    _token: object

    def __init__(self, *args, **kwargs):
        raise TypeError("use solve_joint; no owner authority")


def _issue(kind, **fields):
    value = object.__new__(kind)
    for key, item in fields.items():
        object.__setattr__(value, key, item)
    object.__setattr__(value, "_token", _TOKEN)
    return value


def require_selection(value, session, work):
    require_session(session, work)
    need(type(value) is Selection and value._token is _TOKEN
         and value.session is session and len(value.choices) == len(value.masks) == 4,
         "SAME_PRIVATE_ENVELOPE_SELECTION")
    require_family(session.family, work)


def require_envelope(value, session, work):
    need(type(value) is EnvelopeEvidence and value._token is _TOKEN
         and value.session is session, "SAME_PRIVATE_ENVELOPE")
    require_selection(value.selection, session, work)
