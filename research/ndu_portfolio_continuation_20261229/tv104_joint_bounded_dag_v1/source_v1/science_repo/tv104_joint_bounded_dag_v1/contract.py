"""Versioned TV104 rows on the unchanged signed bounded-score DAG kernel."""
from dataclasses import dataclass
from fractions import Fraction
from joint_bounded_dag_v1.contract import (
    Scope as DagScope, ScoreLeaf, Chance, Progress,
)
from tv104_p256_adapter_v1 import CommonDenominatorLaw

VERSION = "TV104_JOINT_BOUNDED_DAG_V1"


@dataclass(frozen=True)
class RowBinding:
    node_index: int
    row_id: str


@dataclass(frozen=True)
class Scope:
    version: str
    dag_scope: DagScope
    joint_model_id: str
    joint_axis_id: str
    rows: tuple


@dataclass(frozen=True)
class TVChance:
    children: tuple
    law: CommonDenominatorLaw


@dataclass(frozen=True)
class Problem:
    binding: Scope
    weights: tuple
    gamma: Fraction
    eta: tuple
    paid_mask: int
    nodes: tuple
    fees: tuple

    @property
    def scope(self):
        """The original scope, not a replacement problem or fabricated law."""
        return self.binding.dag_scope


@dataclass(frozen=True)
class Evaluation:
    source: Problem
    tv_laws: tuple
    leaves: tuple
    nodes: tuple
    value: object
    gradient: tuple
    planned: tuple
    completed: tuple
    work_before: dict
    work_snapshot: dict
    method_version: str = VERSION
    numerical_enclosure_only: bool = True
    representation_error: object = None
    calibration_coverage: object = None
    physical_cost: object = None
    robust_lower_bound: object = None
    execution_permission: str = "DENY_ALL"
