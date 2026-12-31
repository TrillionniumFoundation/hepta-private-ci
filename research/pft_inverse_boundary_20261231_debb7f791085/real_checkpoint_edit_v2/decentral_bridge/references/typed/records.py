"""Distinct immutable record types. Constructors alone do not validate inputs."""
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class SharedBindings:
    parent: str
    graph: str
    features: str
    protection: str
    objective: str
    basis: str
    variable_layout: str
    variable_metric: str
    residual_layout: str
    residual_metric: str
    batch_measure: str
    units: str
    storage: str
    cost_contract: str
    implementation: str
    version: int


@dataclass(frozen=True)
class DataPartition:
    tag: str
    sample_ids: tuple
    raw_digest: str


@dataclass(frozen=True)
class ParameterPartition:
    tag: str
    parameter_ids: tuple
    raw_digest: str


@dataclass(frozen=True)
class DataContext:
    binding: SharedBindings
    primal_axis: tuple
    partitions: tuple
    regularizer: Fraction
    prior_metric: tuple
    prior_point: tuple


@dataclass(frozen=True)
class ParameterContext:
    binding: SharedBindings
    residual_axis: tuple
    parameter_axis: tuple
    partitions: tuple
    target: tuple


@dataclass(frozen=True)
class DataNormalStat:
    context_digest: str
    axis_digest: str
    tag: str
    raw_digest: str
    sample_count: int
    normal_matrix: tuple
    normal_vector: tuple
    constant: Fraction


@dataclass(frozen=True)
class ParameterGramianStat:
    context_digest: str
    axis_digest: str
    tag: str
    raw_digest: str
    parameter_count: int
    gramian: tuple


@dataclass(frozen=True)
class DataPrimalSolution:
    context_digest: str
    axis_digest: str
    contribution_digests: tuple
    point: tuple
    rank: int
    objective_value: Fraction


@dataclass(frozen=True)
class ParameterDualSolution:
    context_digest: str
    axis_digest: str
    contribution_digests: tuple
    dual: tuple
    rank: int
    energy: Fraction


@dataclass(frozen=True)
class ParameterBlockInput:
    tag: str
    observation_matrix: tuple
    metric: tuple


@dataclass(frozen=True)
class ParameterRecovery:
    context_digest: str
    axis_digest: str
    tag: str
    raw_digest: str
    solution_digest: str
    parameter_ids: tuple
    values: tuple
    endpoint: tuple
    energy: Fraction


@dataclass(frozen=True)
class ParameterAssembly:
    context_digest: str
    solution_digest: str
    parameter_axis: tuple
    values: tuple
    endpoint: tuple
    energy: Fraction
