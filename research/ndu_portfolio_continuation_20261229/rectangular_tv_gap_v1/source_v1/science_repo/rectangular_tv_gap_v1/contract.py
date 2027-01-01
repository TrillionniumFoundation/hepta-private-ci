"""Same-point rectangular bound and exact Gap22 on an explicit paid face."""
from dataclasses import dataclass
from joint_bounded_dag_v1.contract import Progress as DagProgress

VERSION = "RECTANGULAR_TV_GAP_V1"


@dataclass(frozen=True)
class PaidFace:
    full_model_ids: tuple
    paid_mask: int
    indices: tuple
    model_ids: tuple
    full_weights: tuple
    weights: tuple
    epsilon: object
    domain: str = "FIXED_PAID_FACE_EPSILON_SIMPLEX"


@dataclass(frozen=True)
class Result:
    bound: object
    face: PaidFace
    gap: object
    gap_accounting: tuple
    planned: tuple
    completed: tuple
    work_before: dict
    work_snapshot: dict
    method_version: str = VERSION
    target: str = "FIXED_GRAPH_PRODUCT_TV_PAID_FACE_WEIGHT_GAP"
    global_policy_gap: object = None
    cross_paid_set_gap: object = None
    coupled_target_gap: object = None
    physical_cost: object = None
    calibration_coverage: object = None
    representation_error: object = None
    execution_permission: str = "DENY_ALL"


@dataclass
class Progress(DagProgress):
    epsilon: object = None
    bound_progress: object = None
    bound_result: object = None
    face: object = None
    gap_input: object = None
    gap_work: object = None
    gap_result: object = None
    gap_accounting: object = None
    gap_outer_completed: bool = False
