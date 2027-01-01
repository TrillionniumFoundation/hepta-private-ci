"""Conditional lower bound for one fixed graph and a product of node TV balls."""
from dataclasses import dataclass, field
from fractions import Fraction
from joint_bounded_dag_v1.contract import Progress as DagProgress

VERSION = "RECTANGULAR_TV_JOINT_BOUNDED_V1"


@dataclass(frozen=True)
class RowSet:
    node_index: int
    children: tuple
    kind: str
    law_scope: object
    counts: object
    sample_count: object
    radius_numerator: object
    radius_denominator: object
    fixed_probabilities: object


@dataclass(frozen=True)
class Bound:
    source: object
    expected_scope: object
    uncertainty_spec: tuple
    fixed_p0: object
    lower_nodes: tuple
    lower_units: int
    fixed_upper_units: int
    fixed_gradient: tuple
    inner_gap: Fraction
    extrema_rows: tuple
    planned: tuple
    completed: tuple
    work_before: dict
    work_snapshot: dict
    method_version: str = VERSION
    target: str = "FIXED_GRAPH_PRODUCT_OF_NODE_TV_BALLS"
    robust_gradient: object = None
    global_policy_gap: object = None
    coupled_target_gap: object = None
    physical_cost: object = None
    calibration_coverage: object = None
    execution_permission: str = "DENY_ALL"


@dataclass
class Progress(DagProgress):
    fixed_progress: object = None
    fixed_result: object = None
    extrema_rows: dict = field(default_factory=dict)
    lower_units: dict = field(default_factory=dict)
    uncertainty_spec: tuple = ()
