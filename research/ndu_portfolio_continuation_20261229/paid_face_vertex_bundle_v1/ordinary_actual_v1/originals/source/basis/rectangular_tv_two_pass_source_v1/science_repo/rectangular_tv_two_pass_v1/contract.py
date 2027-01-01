"""One complete selected model; no claim to the parent's two-plane minimum."""
from dataclasses import dataclass, field
from joint_bounded_dag_v1.contract import Progress as DagProgress

VERSION = "RECTANGULAR_TV_TWO_PASS_V1"


@dataclass(frozen=True)
class RowSelection:
    node_index: int
    source_law: object
    prepared_law: object
    expected_scope: object
    enclosure: object
    extrema_result: object


@dataclass(frozen=True)
class CompleteModelValue:
    source: object
    tv_laws: tuple
    leaves: tuple
    nodes: tuple
    value: object
    gradient: tuple
    role: str = "COMPLETE_SELECTED_ROWS_WITH_SAME_CALL_SHARED_LEAVES"


@dataclass(frozen=True)
class Result:
    original_source: object
    expected_scope: object
    uncertainty_spec: tuple
    model: object
    row_selections: tuple
    nominal_rows: tuple
    lower_nodes: tuple
    lower_records: tuple
    point: CompleteModelValue
    face: object
    gap: object
    gap_accounting: tuple
    planned: tuple
    completed: tuple
    work_before: dict
    work_snapshot: dict
    thin_reserved_units: int
    method_version: str = VERSION
    target: str = "SINGLE_COMPLETE_PSTAR_FIXED_GRAPH_PRODUCT_TV_PAID_FACE"
    two_model_minimum_gap: object = None
    global_policy_gap: object = None
    coupled_target_gap: object = None
    cross_paid_set_gap: object = None
    physical_cost: object = None
    calibration_coverage: object = None
    representation_error: object = None
    execution_permission: str = "DENY_ALL"


@dataclass
class Progress(DagProgress):
    epsilon: object = None
    original_plan: dict = field(default_factory=dict)
    row_ids: dict = field(default_factory=dict)
    nominal_rows: dict = field(default_factory=dict)
    extrema_rows: dict = field(default_factory=dict)
    lower_units: dict = field(default_factory=dict)
    lower_records: dict = field(default_factory=dict)
    uncertainty_spec: tuple = ()
    inverse_constant: object = None
    extrema_reservation: int = 0
    replacement_nodes: list = field(default_factory=list)
    row_selections: list = field(default_factory=list)
    model: object = None
    point: object = None
    face: object = None
    caller_scope: object = None
    gap_input: object = None
    gap_work: object = None
    gap_result: object = None
    gap_accounting: object = None
    gap_outer_completed: bool = False
    thin_reserved_units: object = None
