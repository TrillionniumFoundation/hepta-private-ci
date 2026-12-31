"""SOURCE_ONLY: conditional proposal for nested MIB1 parameter-box rebinding.

This module has not been imported or qualified. It does not authenticate labels,
validate an external proof, commit a consumer state, replay history, or call an
Owner. The original MIB1 module remains byte-for-byte unchanged.
"""
from dataclasses import dataclass

from .fixed_mib1 import MarkovParameterBoxState, Q

MAX_HISTORY_BYTES = 65536
MAX_REFERENCE_BYTES = 512
MAX_GENERATION = (1 << 64) - 1
MODEL_CONTRACT = "binary-symmetric-fixed-p-h;transition-then-emission:v1"
INITIAL_LAW = "uniform-hidden-sign-at-X0:v1"
CONDITIONING_BASIS = "ordered-Y-prefix-only;fixed-theta:v1"
INCLUSION_SCOPE = "every-fixed-model-in-the-entire-old-box"
CALIBRATION_ROLE = "authentic-external-X;predictable-sampling"
INDEPENDENCE_SCOPE = "D-independent-of-entire-prediction-X-Y-given-fixed-theta"
BASELINE_SOURCE_SHA256 = "20418e7606520fb0dfba994288b8578051c4669c6e20a67baaf26609df7551a5"


class RebindRejected(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def need(condition, code, message):
    if not condition:
        raise RebindRejected(code, message)


def reference_name(value):
    need(type(value) is str and 1 <= len(value) <= MAX_REFERENCE_BYTES,
         "REFERENCE_FORMAT", "bounded nonempty exact str reference names required")
    try:
        raw = value.encode("ascii")
    except UnicodeEncodeError as error:
        raise RebindRejected("REFERENCE_FORMAT", "ASCII reference names required") from error
    need(1 <= len(raw) <= MAX_REFERENCE_BYTES and raw.strip() != b""
         and all(32 <= x <= 126 for x in raw),
         "REFERENCE_FORMAT", "nonempty bounded printable reference names required")


@dataclass(frozen=True, slots=True)
class ConsumedHistoryDeclarationV1:
    """Exact supplied prefix binding; not proof that this history was consumed."""
    stream_ref: str
    initial_instance_ref: str
    observations: bytes
    model_contract: str = MODEL_CONTRACT
    initial_law: str = INITIAL_LAW
    conditioning_basis: str = CONDITIONING_BASIS

    def __post_init__(self):
        validate_history(self)


def validate_history(history):
    need(type(history) is ConsumedHistoryDeclarationV1,
         "HISTORY_TYPE", "exact consumed-history declaration required")
    reference_name(history.stream_ref)
    reference_name(history.initial_instance_ref)
    need(type(history.observations) is bytes
         and len(history.observations) <= MAX_HISTORY_BYTES,
         "HISTORY_BOUND", "exact bytes prefix within the declared 65536-byte cap required")
    need(all(x in (43, 45) for x in history.observations),
         "HISTORY_ENCODING", "one ASCII plus or minus byte per observation required")
    need(history.model_contract == MODEL_CONTRACT
         and type(history.model_contract) is str,
         "MODEL_CONTRACT", "the fixed transition-then-emission model must be unchanged")
    need(history.initial_law == INITIAL_LAW and type(history.initial_law) is str,
         "INITIAL_LAW", "the original uniform X0 law must be unchanged")
    need(history.conditioning_basis == CONDITIONING_BASIS
         and type(history.conditioning_basis) is str,
         "CONDITIONING_BASIS", "same Y-only fixed-theta posterior required")


@dataclass(frozen=True, slots=True)
class DeclaredMIB1SnapshotV1:
    """Value snapshot with a sidecar generation; never a provenance credential."""
    state_bytes: bytes
    history: ConsumedHistoryDeclarationV1
    generation: int

    def __post_init__(self):
        validate_snapshot(self)


def validate_snapshot(snapshot):
    need(type(snapshot) is DeclaredMIB1SnapshotV1,
         "SNAPSHOT_TYPE", "exact declared snapshot required")
    validate_history(snapshot.history)
    need(type(snapshot.generation) is int and 0 <= snapshot.generation <= MAX_GENERATION,
         "GENERATION_RANGE", "u64 sidecar generation required")
    try:
        state = MarkovParameterBoxState.loads(snapshot.state_bytes)
    except (TypeError, ValueError) as error:
        raise RebindRejected("MIB1_FORMAT", "original MIB1 format validation failed") from error
    need(state.cursor == len(snapshot.history.observations),
         "CURSOR_HISTORY_MISMATCH", "cursor must equal the full supplied prefix length")
    return state


@dataclass(frozen=True, slots=True)
class UnverifiedExternalPremisesV1:
    """References are declarations only. Nonempty strings do not verify a proof."""
    old_all_models_inclusion_ref: str
    authentic_labels_and_sampling_ref: str
    independent_calibration_data_ref: str
    simultaneous_new_box_coverage_ref: str
    inclusion_scope: str = INCLUSION_SCOPE
    calibration_role: str = CALIBRATION_ROLE
    independence_scope: str = INDEPENDENCE_SCOPE

    def __post_init__(self):
        validate_premises(self)


def validate_premises(premises):
    need(type(premises) is UnverifiedExternalPremisesV1,
         "PREMISES_TYPE", "explicit unverified external premises required; counts are insufficient")
    for value in (premises.old_all_models_inclusion_ref,
                  premises.authentic_labels_and_sampling_ref,
                  premises.independent_calibration_data_ref,
                  premises.simultaneous_new_box_coverage_ref):
        reference_name(value)
    need(type(premises.inclusion_scope) is str and premises.inclusion_scope == INCLUSION_SCOPE,
         "INCLUSION_SCOPE", "old inclusion must quantify over every fixed model in the old box")
    need(type(premises.calibration_role) is str and premises.calibration_role == CALIBRATION_ROLE,
         "CALIBRATION_ROLE", "unlabeled Y or labels of the prediction path are not an external anchor")
    need(type(premises.independence_scope) is str
         and premises.independence_scope == INDEPENDENCE_SCOPE,
         "INDEPENDENCE_SCOPE", "the unchanged Y-only posterior requires the explicit independence premise")


@dataclass(frozen=True, slots=True)
class SourceOnlyConditionalRebindProposalV1:
    expected_current: DeclaredMIB1SnapshotV1
    replacement: DeclaredMIB1SnapshotV1
    declared_premises: UnverifiedExternalPremisesV1
    checked_invariants: tuple
    unchecked_obligations: tuple
    status: str = "SOURCE_ONLY_CONDITIONAL_REBIND_PROPOSAL_NOT_CONSUMER_ADMISSION"
    external_premises_authenticated: bool = False
    parameter_coverage_verified: bool = False
    consumer_commit_performed: bool = False
    numerical_qualification_inherited: bool = False
    observation_or_label_consumed: bool = False


def propose_nested_rebind_source_only_v1(current, expected_current, new_box, premises):
    """Pure value proposal; a real consumer must compare-and-commit atomically.

    Given a genuine all-model inclusion proof for current and the stated
    independent-data premises, replacing only a nested parameter box preserves
    that inclusion. This function checks representation and declared bindings,
    not truth of those premises. It never tightens the old posterior endpoints.
    """
    old = validate_snapshot(current)
    validate_snapshot(expected_current)
    need(current == expected_current,
         "STALE_OR_DIFFERENT_SNAPSHOT",
         "state bytes, generation, stream, initial instance and full history must match")
    validate_premises(premises)
    need(type(new_box) is tuple and len(new_box) == 4
         and all(type(x) is int for x in new_box),
         "BOX_FORMAT", "four exact integer endpoints in a tuple required")
    pl, pu, hl, hu = new_box
    need(1 <= pl <= pu < Q and 0 <= hl <= hu <= Q,
         "BOX_DOMAIN", "nonempty MIB1 box required; p endpoints are not clipped")
    need(old.p_lower_q16 <= pl <= pu <= old.p_upper_q16
         and old.h_lower_q16 <= hl <= hu <= old.h_upper_q16,
         "BOX_NOT_NESTED", "new box must be a closed subset of the current box")
    need(current.generation < MAX_GENERATION,
         "GENERATION_EXHAUSTED", "sidecar generation exhausted")
    rebound = MarkovParameterBoxState(
        pl, pu, hl, hu, old.cursor, old.lower_q30, old.upper_q30)
    raw = rebound.dumps()
    need(raw[:4] == current.state_bytes[:4] and raw[20:] == current.state_bytes[20:],
         "INTERNAL_PRESERVATION", "magic, cursor and posterior endpoints must remain byte-identical")
    replacement = DeclaredMIB1SnapshotV1(
        raw, current.history, current.generation + 1)
    return SourceOnlyConditionalRebindProposalV1(
        current, replacement, premises,
        ("exact old snapshot and sidecar generation",
         "same supplied full ordered Y prefix, stream and initial instance",
         "same fixed model, uniform X0 law and Y-only conditioning declaration",
         "closed nonempty nested parameter box in the original MIB1 domain",
         "unchanged cursor and Q30 posterior endpoints",
         "generation increment without observation consumption"),
        ("the supplied history is the consumer's genuine consumed prefix",
         "the old interval covers every fixed model in the entire old box",
         "labels are authentic external X and sampling obeys its predictable contract",
         "D is conditionally independent of the entire prediction X,Y path given fixed theta",
         "the real parameter lies in the new box on a justified simultaneous coverage event",
         "box selection and visible metadata use only D, the same Y prefix and allowed independent randomization",
         "the real consumer serializes compare-and-commit and preserves the sidecar with MIB1"))
