"""Finite owned points and exact paid-face envelope; no policy or owner authority."""
from dataclasses import dataclass, field

VERSION = "PAID_FACE_VERTEX_BUNDLE_V1"


@dataclass(frozen=True)
class Query:
    weights: tuple
    point_id: str


@dataclass(frozen=True)
class Cut:
    point_index: int
    point: object
    weight_denominator: int
    denominator: int
    coefficients: tuple
    original_vertices: tuple


@dataclass(frozen=True)
class Result:
    base_source: object
    expected_scope: object
    epsilon: object
    queries: tuple
    points: tuple
    cuts: tuple
    selected_point: int
    lower: object
    scalar_upper: object
    raw_lp_upper: object
    upper: object
    gap: object
    upper_p256_units: int
    witness: object
    basis_records: tuple
    stages: tuple
    work_before: dict
    work_after: dict
    thin_reserved_units: int
    method_version: str = VERSION
    target: str = "FIXED_GRAPH_FIXED_PAID_FACE_W_INDEPENDENT_PRODUCT_TV"
    witness_is_evaluated_point: bool = False
    global_policy_gap: object = None
    cross_paid_set_gap: object = None
    physical_cost: object = None
    calibration_coverage: object = None
    representation_error: object = None
    execution_permission: str = "DENY_ALL"


@dataclass
class Progress:
    entered: bool = False
    returned: bool = False
    source: object = None
    expected_scope: object = None
    epsilon: object = None
    queries: object = None
    work: object = None
    work_before: object = None
    phase: str = ""
    stages: list = field(default_factory=list)
    point_records: list = field(default_factory=list)
    points: list = field(default_factory=list)
    cuts: list = field(default_factory=list)
    edge_count: int = 0
    point_attempts: int = 0
    point_returns: int = 0
    lower_units: object = None
    selected_point: object = None
    scalar_upper: object = None
    lp_state: dict = field(default_factory=dict)
    basis_records: list = field(default_factory=list)
    completed_lp_upper: object = None
    provisional: object = None
    primary: object = None
    primary_traceback: object = None


def fresh(value):
    if type(value) is not Progress:
        return False
    defaults = Progress().__dict__
    return value.__dict__.keys() == defaults.keys() and all(
        type(value.__dict__[key]) is type(item) and value.__dict__[key] == item
        for key, item in defaults.items())
