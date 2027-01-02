"""Distinct arithmetic types; none grants a live owner capability."""
from dataclasses import dataclass

VERSION = "hepta.h36-bank-attained.v1"
BANK_FAMILY_VERSION = "hepta.real-is-bank-family.v1"
BANK_SESSION_VERSION = "hepta.real-is-bank-table.v1"
Q = 1 << 127
INTENT = "bank_attained.intent.json"
SELECTOR = "bank_attained.selector.json"
RESULT = "bank_attained.result.json"
TABLE_INTENT = "shared_table.intent.json"
SHARED_PACKET = "e5883374fb17e9ef47afd569a09973c156ef2673"
SHARED_GENERATION = "2537525c8bbf87da411e401caf7d6f0f3bf302643a6cf46331ed305402c89b6b"
BANK_PACKET = "1ee5e2046a9b93a58d1593be7041e8f03eace800"
THEORY = "fcfbb16b62a77406e8f34af3cac246a76e207a45"
_TOKEN = object()


class _Issued:
    def __init__(self, *args, **kwargs):
        raise TypeError("use the named producer; this type is not owner authority")


@dataclass(frozen=True)
class BankBinding:
    raw: bytes
    digest: str
    evidence_kind: str
    slot: int
    progress: tuple
    tail_mode: bool
    paid: tuple
    epsilon: object
    member_ids: tuple
    member_digests: tuple
    owner_run_id: str
    owner_snapshot_digest: str
    source_objective: str


@dataclass(frozen=True)
class BankWords:
    kind: str
    target: bytes
    outputs: tuple
    valid_count: int


@dataclass(frozen=True, init=False)
class BankFamily(_Issued):
    binding: BankBinding
    members: tuple
    grams: tuple
    denominators: tuple
    nodes: tuple
    ids: object
    digest: str
    work: object
    work_binding: tuple
    journal: object
    words: tuple
    bank_raw: bytes
    edit_raw: bytes
    receipt_raw: bytes
    source_record: bytes
    source_mode: str
    _token: object


@dataclass(frozen=True, init=False)
class BankTableSession(_Issued):
    family: BankFamily
    work: object
    work_binding: tuple
    grid: object
    raw: bytes
    digest: str
    intent_digest: str
    fee_raw: bytes
    fee_digest: str
    profile: tuple
    construction_delta: tuple
    _token: object


@dataclass(frozen=True)
class MaskChoice:
    mask: int
    k: int
    weights: tuple
    integers: tuple
    denominator: int
    all_masks: tuple


@dataclass(frozen=True, init=False)
class Selection(_Issued):
    session: object
    choices: tuple
    masks: tuple
    raw: bytes
    digest: str
    _token: object


@dataclass(frozen=True, init=False)
class EnvelopeEvidence(_Issued):
    session: object
    selection: Selection
    scope_digest: str
    nodes: tuple
    values: tuple
    tick_value: object
    cn_upper_units: int
    terminal_correction: int
    grid_correction: int
    raw_upper_units: int
    current_path: tuple
    final_progress: tuple
    terminal_mask: int
    selected_weights: tuple
    final_terminal_ticks: int
    complete_policy: tuple
    terminal_record: bytes
    numeric_record: bytes
    result_record: bytes
    originals: tuple
    work_snapshot: dict
    _token: object


@dataclass(frozen=True, init=False)
class AttainedPathEvidence(_Issued):
    session: object
    envelope: EnvelopeEvidence
    weights: tuple
    renderer_numerator0: int
    fixed_path: tuple
    path_interval: object
    lower_units: int
    upper_units: int
    gap_units: int
    record: bytes
    digest: str
    originals: tuple
    work_snapshot: dict
    _token: object



@dataclass(frozen=True, init=False)
class RendererArguments(_Issued):
    kind: str
    left_raw: bytes
    right_raw: bytes
    numerator0: int
    record: bytes
    digest: str
    _token: object


@dataclass(frozen=True, init=False)
class CompositionEvidence(_Issued):
    family: BankFamily
    session: BankTableSession
    attained: AttainedPathEvidence
    rendered: tuple
    record: bytes
    digest: str
    originals: tuple
    work_snapshot: dict
    live_admission: str
    _token: object


def _issue(kind, **fields):
    out = object.__new__(kind)
    for name, value in fields.items():
        object.__setattr__(out, name, value)
    object.__setattr__(out, "_token", _TOKEN)
    return out
