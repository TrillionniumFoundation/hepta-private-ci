"""SOURCE ONLY. Typed host/native seams, explicit limits, no runnable entry.

Dataclasses and receipt hashes do not authenticate themselves. The three ports
below must be implemented by separately reviewed consumers of actual artifacts.
There is deliberately no permissive default, live provider or production writer.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from typing import Mapping, Protocol
import hashlib


class ContractError(ValueError):
    pass


class BudgetStop(RuntimeError):
    pass


class MissingAdapter(RuntimeError):
    pass


def need(ok, message):
    if not ok:
        raise ContractError(message)


def digest(value):
    need(type(value) is str and len(value) == 64 and
         all(c in "0123456789abcdef" for c in value), "full SHA256 identity")
    return value


@dataclass(frozen=True)
class Pin:
    role: str
    size: int
    sha256: str

    def check(self, raw):
        need(type(raw) is bytes and type(self.size) is int and self.size > 0,
             "nonempty frozen bytes")
        digest(self.sha256)
        need(len(raw) == self.size and hashlib.sha256(raw).hexdigest() == self.sha256,
             "whole bytes differ: " + self.role)
        return raw


@dataclass(frozen=True)
class Limits:
    # Every operation name used by these modules must have an explicit cap.
    # CPU, wall, AS, file-size and filesystem/SDK guards belong to the missing
    # process wrapper; these arithmetic counters cannot replace those guards.
    operation_caps: Mapping[str, int]
    fraction_bits: int
    row_intermediate_bits: int
    max_worlds: int
    max_states_total: int
    max_artifact_bytes: int
    max_plain_bytes: int


class Meter:
    def __init__(self, limits):
        self.limits = limits
        self.counts = {}
        need(type(limits.fraction_bits) is int and limits.fraction_bits >= 150,
             "explicit rational size bound includes every finite F32 value")
        need(type(limits.row_intermediate_bits) is int and
             limits.row_intermediate_bits >= 4*limits.fraction_bits+8,
             "intermediate bound includes ordinary exact products/differences/squares")
        for key, cap in limits.operation_caps.items():
            need(type(key) is str and type(cap) is int and cap >= 0,
                 "literal nonnegative operation cap")

    def take(self, name, amount=1):
        need(type(amount) is int and amount >= 0, "nonnegative exact count")
        if name not in self.limits.operation_caps:
            raise BudgetStop("operation cap not frozen: " + name)
        old = self.counts.get(name, 0)
        if old + amount > self.limits.operation_caps[name]:
            raise BudgetStop("operation cap reached: " + name)
        self.counts[name] = old + amount

    def fraction(self, value):
        need(type(value) is F, "exact Fraction, no float coercion")
        b = self.limits.fraction_bits
        if abs(value.numerator).bit_length() > b or value.denominator.bit_length() > b:
            raise BudgetStop("stored rational bit bound reached")
        return value


class Journal(Protocol):
    """Each event durable; save returns pin only after complete byte readback.

    A future adapter may use pinned value_io.Evidence.event/json. Neither a
    Python Protocol object nor an arbitrary callback proves durability.
    """
    def event(self, record: dict) -> None: ...
    def save(self, name: str, record: object) -> Pin: ...


class EvidenceJournal:
    """Thin source-only adapter for unchanged value_io.Evidence. Its instance
    must be constructed by the future pinned process wrapper at a new root.
    The underlying implementation fsyncs events and reads complete saved JSON.
    This adapter does not create a fallback sink if the original one fails.
    """
    def __init__(self, evidence):
        self.evidence = evidence

    def event(self, record):
        self.evidence.event(record)

    def save(self, name, record):
        info = self.evidence.json(name,record)
        return Pin(name,info["bytes"],info["sha256"])


@dataclass(frozen=True)
class ModelView:
    checkpoint: Pin
    projection: bytes                 # 4324 little-endian original F64 words
    values: tuple                     # 4324 exact dyadic Fractions
    canonical_model: bytes


@dataclass(frozen=True)
class Family:
    coordinate: int                   # Q147 row-major, each row 48+bias
    lower_rank: int
    upper_rank: int
    original_word: int                # exact parent F32 word, including zero
    metadata: Pin
    cover_receipt: Pin                # verified original all-rank contract

    @property
    def parameter_index(self):
        return 4128 + self.coordinate


@dataclass(frozen=True)
class PreparedLaw:
    world_id: str
    law_id: str                       # exactly independent or learned
    core: Mapping                    # immutable tuple contents, original b98f
    raw_world: Pin
    preparation_record: Pin


@dataclass(frozen=True)
class World:
    world_id: str
    root: int
    masks: tuple
    laws: tuple                       # order (independent, learned)
    observation_identity: Pin         # actual same-call H48 provenance
    raw_world: Pin
    head_inputs: tuple               # complete H48/forward50/masks/row identities


@dataclass(frozen=True)
class Floor:
    world_id: str
    law_id: str
    state: int
    value: F
    source: Pin


@dataclass(frozen=True)
class Context:
    plan: Pin
    context_digest: str
    parent: ModelView                 # original563a for every old family
    reference: ModelView              # frozen full theta_ref, not guessed R3
    families: tuple                   # explicitly frozen order, no screening
    worlds: tuple
    floors: tuple
    provenance_receipt: Pin
    numeric_domain_receipt: Pin       # ALL ranks/intermediates, not endpoints only
    native_implementation: Pin
    ndu_hard_gate_contract: Pin        # full actual profile/policy/organ map
    hard_gate_names: tuple
    artifact_catalog: tuple
    policy_semantics: str = "hia_saved_head_f64_seq48_v1_first_legal"


@dataclass(frozen=True)
class Endpoint:
    context_digest: str
    family: int
    rank: int
    word: int
    checkpoint: Pin                  # actual complete gzip, not head capsule
    checkpoint_readback: Pin
    native_receipts: tuple
    policy_receipt: Pin
    actions: tuple                   # ((world_id, tuple(actions)), ...) complete
    native_calls: int
    native_rows: int


@dataclass(frozen=True)
class PointAcceptance:
    context_digest: str
    family: int
    rank: int
    word: int
    checkpoint: Pin
    receipt: Pin
    verdict: str                     # accepted / rejected / unknown
    passed_gate_names: tuple
    failed_gate_names: tuple
    # These gates may include a final real Actor check. An accepted point is
    # not a theorem that the original BLAS Actor agrees on its whole cell.


class ProvenancePort(Protocol):
    def verify_raw_inputs(self, plan: Pin, specification: dict,
                          catalog: tuple, raw_by_role: Mapping) -> Pin: ...
    def admit_context(self, context: Context) -> Pin: ...
    def verify_endpoint(self, context: Context, family: Family,
                        endpoint: Endpoint) -> None: ...
    def verify_point(self, context: Context, family: Family,
                     endpoint: Endpoint, acceptance: PointAcceptance) -> None: ...


class NativeEndpointPort(Protocol):
    """Future bounded adapter: materialize/readback full gzip, bind all five
    ABI commitments, execute saved-head chunks, first-legal over all rows.
    No implicit retry. Must preserve failed/unknown calls and artifacts.
    It must not reuse the iid17 two-label/425-state wrapper as a general one.
    """
    def evaluate_once(self, context: Context, family: Family, rank: int,
                      word: int, journal: Journal, meter: Meter) -> Endpoint: ...


class PointGatePort(Protocol):
    """Original46686/R4/box/full checkpoint plus all declared NDU hard gates.
    This port receives a single fixed point, never selects another candidate.
    An unknown/failed representative does not exclude its whole policy cell.
    """
    def check_once(self, context: Context, family: Family, endpoint: Endpoint,
                   exact_values: Mapping, journal: Journal,
                   meter: Meter) -> PointAcceptance: ...


class RegisteredNduPort(Protocol):
    """NOT IMPLEMENTED. Requires actual UtilityContribution/ContributionSet,
    UtilityProfile, EvaluationPolicyV1 and optional ScalarizationProfile.
    Must preserve hard gates -> Pareto -> optional score -> advisory/abstain.
    Research rational scalar scores are not registered Q32 receipts.
    """
    def evaluate_registered_once(self, contribution_set, utility_profile,
                                 policy, scalarization, journal): ...


def missing_registered_ndu(*args, **kwargs):
    raise MissingAdapter("registered Q32/NDU score-bound and complete-organ bridge absent")
