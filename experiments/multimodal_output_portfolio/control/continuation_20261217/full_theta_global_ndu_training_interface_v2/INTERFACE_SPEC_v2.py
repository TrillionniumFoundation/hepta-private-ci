"""Static interfaces for a future same-seed global NDU comparison.

Not a producer or execution request. No model/solver/codec backend is implemented
here. ROOT alone may bind, review, implement and execute a later concrete task.
The current accepted partial anchor is not a QualifiedSeed.
"""
from dataclasses import dataclass
from typing import Literal, Protocol

Law = Literal["continuous_q", "fine64_q", "legacy_hamilton16"]
Arm = Literal["mean", "ndu", "resource"]
Purpose = Literal["quality", "objective"]
Rational = tuple[int, int]
Interval = tuple[Rational, Rational]
Tensor = object

ORIGINAL_PARAMETER_WORDS = 827123
FREE_PARAMETER_WORDS = 535203
PROTECTED_BLOCKS = ("adapter_w", "adapter_b", "head0_w", "head0_b")
BLOCK_ORDER = (
    "adapter_w", "adapter_b", "flow1_w", "flow1_b", "flow2_w", "flow2_b",
    "policy_w", "policy_b", "head0_w", "head0_b", "head1_w", "head1_b",
    "head2_w", "head2_b", "head3_w", "head3_b",
)
LAMBDAS: tuple[Rational, ...] = ((1, 1), (1, 2), (1, 4))
ARMS: tuple[Arm, ...] = ("mean", "ndu", "resource")
LAWS: tuple[Law, ...] = ("continuous_q", "fine64_q", "legacy_hamilton16")
PRIMARY_LAW: Law = "legacy_hamilton16"
READY_FOR_DISPATCH = False


@dataclass(frozen=True)
class Pin:
    role: str
    bytes: int
    sha256: str
    git_blob: str


@dataclass(frozen=True)
class ObjectiveSpec:
    arm: Arm
    primary_law: Law
    alpha: Rational
    inverse_linear: Rational
    inverse_cubic: Rational
    terminal: Literal["actual_q32_joint_net", "nineteen_over_64_minus_fee"]
    actual_selection: Literal["max_mean", "max_implicit", "min_expected_fee"]


OBJECTIVES = (
    ObjectiveSpec("mean", PRIMARY_LAW, (0, 1), (1, 1), (0, 1),
                  "actual_q32_joint_net", "max_mean"),
    ObjectiveSpec("ndu", PRIMARY_LAW, (1, 4), (9, 8), (1, 64),
                  "actual_q32_joint_net", "max_implicit"),
    ObjectiveSpec("resource", PRIMARY_LAW, (0, 1), (1, 1), (0, 1),
                  "nineteen_over_64_minus_fee", "min_expected_fee"),
)


@dataclass(frozen=True)
class QualifiedSeed:
    """Only an independently received all-96-feasible checkpoint may bind this.

    A caller-supplied True or a restored H/S improvement is not admission.
    The receiving implementation must reconstruct and bind the complete rows.
    """
    checkpoint: Pin
    original_theta0: Pin
    complete_layout: Pin
    independent_result: Pin
    independent_quality_96: Pin
    independent_parameters: Pin
    actual_public_cohort: Pin
    original_kappa: Pin
    training_packet_manifest: Pin
    original_radius_squared: Rational
    admitted_seed_radius_squared: Rational
    frozen_radius_plan: Pin


@dataclass(frozen=True)
class ArchiveAnchors:
    """Data-only admission. This method performs zero model forward calls."""
    seed_checkpoint_sha256: str
    complete_reference_manifest: Pin
    original_cohort_partition: Pin
    physical_to_public_members: Pin
    q32_terminal_anchor: Pin
    legacy_node_probability_anchor: Pin
    leaf_quality_anchor: Pin


@dataclass(frozen=True)
class CapturedReferences:
    """All constants are captured once at the exact QualifiedSeed.

    Same root/child aliases have canonical shared feedback tangents. Reference
    recapture after parameter movement is forbidden. Targets are train-only.
    """
    seed_checkpoint_sha256: str
    complete_reference_manifest: Pin
    original_cohort_partition: Pin
    physical_to_public_members: Pin
    canonical_feedback_rho: Pin
    q32_terminal_anchor: Pin
    legacy_node_probability_anchor: Pin
    continuous_node_probability_reference: Pin
    leaf_quality_anchor: Pin


@dataclass(frozen=True)
class JointBundle:
    """Opaque tensors from one shared theta, one context and fixed references.

    The backend must validate all domains/dtypes/commitments before returning.
    graph_spec is a versioned fixed GraphSpec, never per-node free parameters.
    quality_outputs contains the six local m=1,2,3 x C/H smooth-proxy scalars.
    """
    context: int
    purpose: Purpose
    seed_checkpoint_sha256: str
    references_sha256: str
    parameter_block_order: tuple[str, ...]
    graph_spec: object
    value_semantics: Literal["unaveraged_context_root"]
    net_terminals: Tensor
    resource_terminals: Tensor
    raw_edge_weights: Tensor
    quality_outputs: tuple[Tensor, ...]
    full_leaf_qualities: Tensor
    public_alias_receipt: Pin
    forward_commitment_receipt: Pin


@dataclass(frozen=True)
class OutputAdjoints:
    objective: ObjectiveSpec
    global_averaging_applied: Literal[False]
    terminal_cotangent: Tensor
    raw_edge_cotangent: Tensor
    forward_value_residual: Pin


@dataclass(frozen=True)
class NativeGradient:
    global_averaging_applied: Literal[False]
    context: int
    role: str
    words_f32le: Pin
    ordered_block_status: Pin
    protected_projection_receipt: Pin


@dataclass(frozen=True)
class SharedLinearModel:
    """A, d, v are represented data, not a proof of the hard objective derivative."""
    seed_checkpoint_sha256: str
    basis_48: Pin
    full_native_quality_48: Pin
    full_native_objective_24: Pin
    quality_contractions_2304: Pin
    objective_contractions_144: Pin
    all_96_signed_deficits: Pin
    objective_coefficients_3_by_48: Pin
    exact_radius_and_box: Pin


@dataclass(frozen=True)
class LinearProposal:
    arm: Arm
    seed_checkpoint_sha256: str
    model_sha256: str
    coefficient_words_f64le: Pin
    solver_original_terminal: Pin
    exact_primal_receipt: Pin
    represented_problem_dual_receipt: Pin
    direction_words_f64le: Pin
    used_zero_fallback: bool


@dataclass(frozen=True)
class FrozenCandidate:
    arm: Arm
    step: Rational
    checkpoint: Pin
    seed_checkpoint_sha256: str
    original_theta0_sha256: str
    coefficients_sha256: str
    parameter_update_receipt: Pin


@dataclass(frozen=True)
class ActualCandidate:
    candidate: FrozenCandidate
    independent_receipt: Pin
    complete_cold_family_receipt: Pin
    all_quality_rows: Pin
    scientific_eligibility: Pin
    public_cohort_partition: Pin
    all_laws_all_profiles: Pin
    expected_fee: Rational
    mean_interval: Interval
    implicit_interval: Interval


@dataclass(frozen=True)
class FrozenSelection:
    """Roles may duplicate a checkpoint and must still be retained.

    Strong-mean evidence is the upper envelope of every eligible mean-family
    primary interval, including the seed, not only the mean recommendation.
    """
    common_seed_sha256: str
    complete_cold_family_receipt: Pin
    all_nine_candidates: tuple[ActualCandidate, ...]
    mean_recommendation: Pin
    ndu_recommendation: Pin
    resource_recommendation: Pin
    complete_mean_primary_competitors: Pin
    strict_ndu_vs_mean_family_comparison: Pin
    deterministic_tie_or_unresolved_record: Pin


class JointGraphBackend(Protocol):
    """Missing adapter: requires independent finite functional verification."""
    def admit_archive_anchors(self, seed: QualifiedSeed) -> ArchiveAnchors:
        ...

    def build_quality_and_capture(
        self, seed: QualifiedSeed, anchors: ArchiveAnchors, context: int,
    ) -> tuple[JointBundle, CapturedReferences]:
        """One of the eight charged quality forwards captures its soft refs."""
        ...

    def build_objective(
        self, seed: QualifiedSeed, anchors: ArchiveAnchors,
        refs: CapturedReferences, context: int,
    ) -> JointBundle:
        """One of eight charged objective forwards reuses exactly those refs."""
        ...

    def objective_adjoint(self, bundle: JointBundle,
                          objective: ObjectiveSpec) -> OutputAdjoints:
        ...

    def quality_vjp(self, bundle: JointBundle,
                    local_quality_index: int) -> NativeGradient:
        ...

    def objective_vjp(self, bundle: JointBundle,
                      adjoints: OutputAdjoints) -> NativeGradient:
        ...


class SharedProposalBackend(Protocol):
    """Missing target-LP adapter; not restoration H/S or elastic t.

    Quality VJPs are per-context constraints and are not averaged. The 24
    objective VJPs are unaveraged context-root derivatives: group by arm and
    divide the fixed F64 sum by eight exactly once. A whole-cohort GraphSpec
    with a virtual mean root is a different API and must not be averaged again.
    """
    def build_common_model(
        self, seed: QualifiedSeed,
        quality: tuple[NativeGradient, ...],
        objective: tuple[NativeGradient, ...],
    ) -> SharedLinearModel:
        ...

    def one_fixed_lp(self, model: SharedLinearModel,
                     objective: ObjectiveSpec) -> LinearProposal:
        ...

    def freeze_all_endpoints(
        self, seed: QualifiedSeed, proposals: tuple[LinearProposal, ...],
    ) -> tuple[FrozenCandidate, ...]:
        ...


class IndependentActualBackend(Protocol):
    """Only the reviewed ROOT-owned implementation may perform these effects.

    All nine candidates receive the same complete cold-forward verification
    before eligibility/selection. Warm scores do not trim the cold menu.
    """
    def receive_all(self, seed: QualifiedSeed,
                    candidates: tuple[FrozenCandidate, ...],
                    warm_family_receipt: Pin, cold_family_receipt: Pin,
                    ) -> tuple[ActualCandidate, ...]:
        ...

    def select_from_complete_families(self, seed: QualifiedSeed,
                                     candidates: tuple[ActualCandidate, ...],
                                     cold_family_receipt: Pin,
                                     ) -> FrozenSelection:
        ...

    def cold_verify_complete_families(
        self, seed: QualifiedSeed, candidates: tuple[FrozenCandidate, ...],
        warm_family_receipt: Pin,
    ) -> Pin:
        ...


class DeploymentPolicyBackend(Protocol):
    """Current feasible target: no training target/evaluator argument is allowed.

    The opaque request is the declared input/embedding contract. A later raw
    modality encoder must be separately implemented and pinned. The returned
    payload tuple has all four modalities, not one selected modality.
    """
    def joint_policy_rollout(self, checkpoint: Pin, request: object,
                             random_source_receipt: Pin
                             ) -> tuple[bytes, bytes, bytes, bytes]:
        ...


@dataclass(frozen=True)
class RuntimeActionValueContract:
    """Not implemented: optional explicit online NDU planning needs a public critic.

    MP1 consumes values; it does not supply a target-quality oracle. No claim
    that independent greedy nodes are realizable by the frozen shared policy.
    """
    public_observation_schema: Pin
    critic_checkpoint_and_calibration: Pin
    joint_rollout_law_and_profile: Pin
    action_value_producer: Pin
    runtime_model_loader: Pin
    independent_numeric_interoperability: Pin
