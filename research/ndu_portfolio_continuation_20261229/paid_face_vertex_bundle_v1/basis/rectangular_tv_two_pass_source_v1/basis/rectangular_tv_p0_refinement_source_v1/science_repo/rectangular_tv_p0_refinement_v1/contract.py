"""One complete lower-row model, re-evaluated at the unchanged weight point."""
from dataclasses import dataclass, field
from joint_bounded_dag_v1.contract import Progress as DagProgress

VERSION = "RECTANGULAR_TV_P0_REFINEMENT_V1"


@dataclass(frozen=True)
class RowSelection:
    node_index: int
    original_law: object
    prepared_law: object
    expected_scope: object
    original_enclosure: object
    extrema_result: object


@dataclass(frozen=True)
class ModelBinding:
    original_bound: object
    problem: object
    row_selections: tuple
    role: str = "COMPLETE_LOWER_ENDPOINT_ROW_MODEL"


@dataclass(frozen=True)
class ModelPoint:
    role: str
    evaluation: object
    gap: object
    gap_accounting: tuple


@dataclass(frozen=True)
class Result:
    baseline: object
    model: ModelBinding
    lower_enclosures: tuple
    points: tuple
    inner_selected_index: int
    inner_error: object
    gap_selected_index: int
    gap_upper: object
    value_upper: object
    planned: tuple
    completed: tuple
    work_before: dict
    work_snapshot: dict
    method_version: str = VERSION
    target: str = "FIXED_GRAPH_PRODUCT_TV_PAID_FACE_WEIGHT_GAP"
    global_policy_gap: object = None
    coupled_target_gap: object = None
    cross_paid_set_gap: object = None
    calibration_coverage: object = None
    physical_cost: object = None
    representation_error: object = None
    execution_permission: str = "DENY_ALL"


@dataclass
class Progress(DagProgress):
    epsilon: object = None
    baseline_progress: object = None
    baseline: object = None
    replacement_nodes: list = field(default_factory=list)
    row_selections: list = field(default_factory=list)
    model: object = None
    reevaluation_progress: object = None
    reevaluation: object = None
    gap_input: object = None
    gap_work: object = None
    gap_result: object = None
    gap_accounting: object = None
    gap_outer_completed: bool = False
