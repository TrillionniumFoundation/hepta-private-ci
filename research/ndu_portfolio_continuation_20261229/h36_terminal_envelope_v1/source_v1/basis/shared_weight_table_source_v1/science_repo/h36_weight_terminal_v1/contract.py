"""Finite arithmetic evidence; these objects never grant owner authority."""
from dataclasses import dataclass

from .common import need

VERSION = "hepta.h36-weight-terminal.v1"
PARENT_GENERATION = "976f80d30bbcec7e7c803e2a39b7925ad0f02d7cc33128416d44613075885124"
MAX_POINTS = 4
MAX_CELLS = 32
MAX_COVER_EVENTS = 64
_TOKEN = object()


@dataclass(frozen=True)
class Binding:
    raw: bytes
    digest: str
    evidence_kind: str
    slot: int
    progress: tuple
    tail_mode: bool
    paid: tuple
    epsilon: object
    member_ids: tuple
    member_digests: tuple


@dataclass(frozen=True, init=False)
class PreparedFamily:
    binding: Binding
    members: tuple
    grams: tuple
    denominators: tuple
    nodes: tuple
    ids: object
    digest: str
    work: object
    work_binding: tuple
    journal: object
    _token: object

    def __init__(self, *args, **kwargs):
        raise TypeError("use prepare_recorded_family; no owner authority is implied")


@dataclass(frozen=True, init=False)
class PointEvidence:
    family: PreparedFamily
    point_digest: str
    weights: tuple
    common_denominator: int
    integer_weights: tuple
    tick_value: object
    cn_upper_units: int
    raw_upper_units: int
    complete_policy: tuple
    current_path: tuple
    terminal_record: bytes
    numeric_record: bytes
    result_record: bytes
    originals: tuple
    work_snapshot: dict
    _token: object

    def __init__(self, *args, **kwargs):
        raise TypeError("point evidence is produced by evaluate_point only")


@dataclass(frozen=True)
class Cell:
    index: int
    bounds: tuple
    upper_units: int
    status: str
    empty_certificate: object = None


@dataclass(frozen=True, init=False)
class CoverState:
    family: PreparedFamily
    cells: tuple
    parents: tuple
    points: tuple
    best_point: object
    events: int
    record: bytes
    digest: str
    _token: object

    def __init__(self, *args, **kwargs):
        raise TypeError("use new_cover and its version-preserving operations")


def _issue(kind, **fields):
    """Private construction after validation, not a security/authentication token."""
    value = object.__new__(kind)
    for name, item in fields.items():
        object.__setattr__(value, name, item)
    object.__setattr__(value, "_token", _TOKEN)
    return value


def require_family(value, work):
    need(type(value) is PreparedFamily and value._token is _TOKEN
         and value.work is work and value.journal.work is work, "LOCAL_FAMILY_AND_WORK")
    need(value.work_binding == (work.limit, work.deadline_ns, work.started_ns),
         "FROZEN_WORK_LIMIT_AND_DEADLINE")


def require_cover(value, work):
    need(type(value) is CoverState and value._token is _TOKEN, "LOCAL_COVER")
    require_family(value.family, work)


def require_point(value, family):
    need(type(value) is PointEvidence and value._token is _TOKEN
         and value.family is family, "SAME_LOCAL_POINT_FAMILY")
