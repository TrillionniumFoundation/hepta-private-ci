"""Nominal inputs and retained state for one fixed-law bounded-score DAG."""
from dataclasses import dataclass, field
from fractions import Fraction
from joint_bounded_score_v1 import leaf

VERSION = "JOINT_BOUNDED_DAG_V1"
COMMON_FIELDS = ("task_id", "law_id", "objective_id", "fee_catalog_id",
                 "point_id", "report_version", "epoch", "model_ids",
                 "modality_ids", "label_axes")


@dataclass(frozen=True)
class Scope:
    version: str
    score_version: str
    task_id: str
    law_id: str
    objective_id: str
    fee_catalog_id: str
    point_id: str
    report_version: str
    epoch: int
    model_ids: tuple
    modality_ids: tuple
    label_axes: tuple
    coordinates: str = "AMBIENT_BUNDLE_WEIGHTS"


@dataclass(frozen=True)
class ScoreLeaf:
    source: leaf.Input


@dataclass(frozen=True)
class Chance:
    children: tuple
    probabilities: tuple


@dataclass(frozen=True)
class Problem:
    scope: Scope
    weights: tuple
    gamma: Fraction
    eta: tuple
    paid_mask: int
    nodes: tuple
    fees: tuple


@dataclass(frozen=True)
class Evaluation:
    source: Problem
    leaves: tuple
    nodes: tuple
    value: object
    gradient: tuple
    planned: tuple
    completed: tuple
    work_before: dict
    work_snapshot: dict
    numerical_enclosure_only: bool = True
    representation_error: object = None
    calibration_coverage: object = None
    physical_cost: object = None
    robust_lower_bound: object = None
    execution_permission: str = "DENY_ALL"


@dataclass
class Progress:
    entered: bool = False
    returned: bool = False
    source: object = None
    expected_scope: object = None
    work: object = None
    work_before: object = None
    phase: str = ""
    location: str = ""
    steps_attempted: int = 0
    steps_completed: int = 0
    last_arguments: tuple = ()
    last_value: object = None
    last_atomic: object = None
    admissions: list = field(default_factory=list)
    leaf_progress: dict = field(default_factory=dict)
    leaves: dict = field(default_factory=dict)
    laws: dict = field(default_factory=dict)
    fees: list = field(default_factory=list)
    node_records: dict = field(default_factory=dict)
    nodes: dict = field(default_factory=dict)
    planned: dict = field(default_factory=dict)
    completed: dict = field(default_factory=dict)
    provisional: object = None
    primary: object = None
    primary_traceback: object = None


def need(condition, code):
    if not condition:
        raise ValueError(code)
