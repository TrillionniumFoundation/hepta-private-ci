"""Read-only research binding; no Cell policy override or execution authority.

The host must obtain the actual CellOwnerJournalV1.witnessed_checkpoint and
recompute canonical_cell_step_request_digest_v1 from the original definition
and input. This Python projection is not the Rust wire format or an owner
authentication mechanism. It binds complete diagnostic scores only.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
import math
import struct

FAMILIES = ("unscaled_phi_step_v1", "scaled_moment_v1")

def digest(value):
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False,
        ensure_ascii=True).encode("ascii")).hexdigest()

def sha(value):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)
            or value == "0" * 64):
        raise ValueError("nonzero canonical SHA-256 identity")
    return value

def uint(value, positive=False):
    if type(value) is not int or not int(positive) <= value < (1 << 64):
        raise ValueError("exact bounded unsigned integer")
    return value

def name(value):
    if (type(value) is not str or not 1 <= len(value.encode("utf-8")) <= 128
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError("bounded nonempty identifier")
    return value

def decode_f64(word):
    if (type(word) is not str or len(word) != 16
            or any(c not in "0123456789abcdef" for c in word)):
        raise ValueError("canonical binary64 word")
    value = struct.unpack(">d", bytes.fromhex(word))[0]
    if not math.isfinite(value):
        raise ValueError("finite binary64 value")
    return value

def f64_word(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("exact finite float")
    return struct.pack(">d", value).hex()

@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    allowed: bool
    kind: str
    activation_index: int
    expected_action_digest: str
    expected_resource_quote_digest: str

    def validate(self):
        name(self.candidate_id)
        if (type(self.allowed) is not bool or type(self.kind) is not str
                or self.kind not in ("Action", "Abstain", "SlowPath")):
            raise ValueError("exact candidate kind and mask")
        uint(self.activation_index)
        sha(self.expected_action_digest)
        sha(self.expected_resource_quote_digest)
        if self.kind == "Abstain" and not self.allowed:
            raise ValueError("explicit allowed abstain")

def validate_menu(menu):
    if type(menu) is not tuple or not 1 <= len(menu) <= 128:
        raise ValueError("bounded immutable complete menu")
    for row in menu:
        if type(row) is not Candidate:
            raise ValueError("exact Candidate")
        row.validate()
    if (len({row.candidate_id for row in menu}) != len(menu)
            or sum(row.kind == "Abstain" for row in menu) != 1):
        raise ValueError("unique candidates and one explicit abstain")

def menu_digest(menu):
    validate_menu(menu)
    return digest({"domain": "hepta.cell-global-menu.v2",
                   "rows": [asdict(row) for row in menu]})

@dataclass(frozen=True)
class CellWitnessProjection:
    scope_digest: str
    definition_digest: str
    bundle_digest: str
    source_frontier: str
    writer_epoch: int
    revision: int
    checkpoint_digest: str
    checkpoint_sequence: int
    journal_header_digest: str
    shared_frame_sequence: int
    shared_frame_digest: str
    operation_id: str
    operation_digest: str
    semantic_request_digest: str
    objective_digest: str
    ndu_snapshot_digest: str
    model_output_digest: str
    clock_epoch_digest: str
    candidates: tuple

    def validate(self):
        for key in ("scope_digest", "definition_digest", "bundle_digest",
                    "source_frontier", "checkpoint_digest", "journal_header_digest",
                    "shared_frame_digest", "operation_digest", "semantic_request_digest",
                    "objective_digest", "ndu_snapshot_digest", "model_output_digest",
                    "clock_epoch_digest"):
            sha(getattr(self, key))
        # Committed-decision exports only. Seed-only genesis has no receipt
        # and the original witnessed_checkpoint API refuses it. First frames
        # and committed ticks start at one; commit advances revision from zero.
        for key in ("writer_epoch", "revision", "checkpoint_sequence",
                    "shared_frame_sequence"):
            uint(getattr(self, key), positive=True)
        name(self.operation_id)
        validate_menu(self.candidates)

    def identity(self):
        self.validate()
        return digest({"domain": "hepta.cell-witness-projection.v2", **asdict(self)})

@dataclass(frozen=True)
class GlobalTarget:
    family: str
    source_cell_witness_digest: str
    cell_semantic_request_digest: str
    objective_digest: str
    ndu_snapshot_digest: str
    model_generation_digest: str
    conditional_prefix_digest: str
    terminal_definition_digest: str
    law_digest: str
    law_evidence_digest: str
    cost_contract_digest: str
    physical_clock_digest: str
    physical_step_word: str
    profile_words: tuple
    steps: int
    legal_menu_digest: str

    def validate(self):
        if type(self.family) is not str or self.family not in FAMILIES:
            raise ValueError("explicit target objective family")
        for key in ("source_cell_witness_digest", "cell_semantic_request_digest",
                    "objective_digest", "ndu_snapshot_digest", "model_generation_digest",
                    "conditional_prefix_digest", "terminal_definition_digest", "law_digest",
                    "law_evidence_digest", "cost_contract_digest", "physical_clock_digest",
                    "legal_menu_digest"):
            sha(getattr(self, key))
        if decode_f64(self.physical_step_word) <= 0:
            raise ValueError("positive physical step")
        if type(self.profile_words) is not tuple or not 1 <= len(self.profile_words) <= 16:
            raise ValueError("bounded exact profile words")
        for word in self.profile_words:
            decode_f64(word)
        if type(self.steps) is not int or not 1 <= self.steps <= 100000:
            raise ValueError("bounded original horizon")

    def identity(self):
        self.validate()
        return digest({"domain": "hepta.global-target-binding.v2", **asdict(self)})

@dataclass(frozen=True)
class ActionEvidence:
    candidate_id: str
    action_digest: str
    value_word: str
    declared_resource_quote_digest: str

    def validate(self):
        name(self.candidate_id)
        sha(self.action_digest)
        decode_f64(self.value_word)
        sha(self.declared_resource_quote_digest)

@dataclass(frozen=True)
class GlobalEvidence:
    witness_digest: str
    target_digest: str
    family: str
    solver_source_digest: str
    solver_execution_receipt_digest: str
    priced_work_receipt_digest: str
    rows: tuple

    def validate(self):
        for key in ("witness_digest", "target_digest", "solver_source_digest",
                    "solver_execution_receipt_digest", "priced_work_receipt_digest"):
            sha(getattr(self, key))
        if type(self.family) is not str or self.family not in FAMILIES:
            raise ValueError("explicit result objective family")
        if type(self.rows) is not tuple or not 1 <= len(self.rows) <= 128:
            raise ValueError("bounded immutable result rows")
        for row in self.rows:
            if type(row) is not ActionEvidence:
                raise ValueError("exact ActionEvidence")
            row.validate()
        if len({row.candidate_id for row in self.rows}) != len(self.rows):
            raise ValueError("unique result rows")

    def identity(self):
        self.validate()
        return digest({"domain": "hepta.global-evidence-binding.v2", **asdict(self)})

class BindingRejected(ValueError):
    def __init__(self, reason, observations):
        super().__init__(reason)
        self.receipt = {
            "schema": "hepta.cell-global-binding-rejection.v2",
            "reason": reason, "observations": dict(observations),
            "automatic_retry": False, "authority": "DENY_ALL",
            "adapter_dispatches_external_work": False,
            "upstream_work_assumed_zero": False,
        }

def bind_advisory(witness, target, evidence, *, read_current, clock_micros,
                  deadline_micros):
    """Bind point values to two observations of a committed Cell state.

    The host ports must be authenticated and read-only. This is advisory, not a
    Cell proposal. All comparison data are primitive immutable snapshots made
    before either callback; restoring a mutated input cannot change the selected
    value. Final identity checks still detect changes that remain observable.
    """
    observations = {}

    def reject(reason):
        raise BindingRejected(reason, observations)

    try:
        if (type(witness) is not CellWitnessProjection or type(target) is not GlobalTarget
                or type(evidence) is not GlobalEvidence):
            reject("exact binding types required")
        witness.validate()
        target.validate()
        evidence.validate()
        witness_id = witness.identity()
        target_id = target.identity()
        evidence_id = evidence.identity()
        family = target.family
        menu = tuple((row.candidate_id, row.allowed, row.kind, row.activation_index,
                      row.expected_action_digest, row.expected_resource_quote_digest)
                     for row in witness.candidates)
        rows = tuple((row.candidate_id, row.action_digest, row.value_word,
                      row.declared_resource_quote_digest) for row in evidence.rows)
        if not callable(read_current) or not callable(clock_micros):
            reject("explicit current-owner and monotonic-clock ports required")
        uint(deadline_micros, positive=True)
        if (target.source_cell_witness_digest != witness_id
                or target.cell_semantic_request_digest != witness.semantic_request_digest
                or target.objective_digest != witness.objective_digest
                or target.ndu_snapshot_digest != witness.ndu_snapshot_digest):
            reject("target and original Cell request identity differ")
        if target.legal_menu_digest != menu_digest(witness.candidates):
            reject("target does not bind the ordered legal menu")
        if evidence.witness_digest != witness_id or evidence.target_digest != target_id:
            reject("solver evidence identity differs")
        if evidence.family != family:
            reject("objective-family conversion requires a separate verified adapter")
        if tuple(row[0] for row in rows) != tuple(row[0] for row in menu):
            reject("complete ordered results required, including abstain and masked entries")
        for candidate, row in zip(menu, rows):
            if row[1] != candidate[4] or row[3] != candidate[5]:
                reject("action or resource quote differs from the predeclared menu")
        # This is deliberately before every external callback. Only immutable
        # strings, exact integers and bools enter the snapshots.
        allowed = tuple(i for i, row in enumerate(menu) if row[1])
        winner = max(allowed, key=lambda i: decode_f64(rows[i][2]))
        selected = rows[winner]
        if (witness.identity() != witness_id or target.identity() != target_id
                or evidence.identity() != evidence_id):
            reject("inputs changed while making comparison snapshots")

        started = uint(clock_micros())
        observations["started_micros"] = started
        if started >= deadline_micros:
            reject("deadline elapsed before observation")
        before = read_current()
        if type(before) is not CellWitnessProjection:
            reject("current-owner read unavailable or wrong type")
        before.validate()
        observations["before_witness_digest"] = before.identity()
        if before.identity() != witness_id:
            reject("source committed state is not current")
        after = read_current()
        if type(after) is not CellWitnessProjection:
            reject("final current-owner read unavailable or wrong type")
        after.validate()
        observations["after_witness_digest"] = after.identity()
        finished = uint(clock_micros())
        observations["finished_micros"] = finished
        if after.identity() != witness_id:
            reject("committed state changed while binding")
        if (witness.identity() != witness_id or target.identity() != target_id
                or evidence.identity() != evidence_id):
            reject("binding inputs changed during read-only observation")
        if finished < started:
            reject("monotonic clock moved backwards")
        if finished >= deadline_micros:
            reject("deadline elapsed before result publication")
    except BindingRejected:
        raise
    except Exception as error:
        reject("binding input or port rejected: " + type(error).__name__)

    result = {
        "schema": "hepta.cell-global-advisory-binding.v2",
        "witness_digest": witness_id, "target_digest": target_id,
        "global_evidence_digest": evidence_id, "objective_family": family,
        "candidate_id": selected[0], "candidate_index": winner,
        "action_digest": selected[1], "value_word": selected[2],
        "declared_resource_quote_digest": selected[3],
        "tie_rule": "first allowed candidate in frozen input order",
        "comparison_uses_pre_callback_primitive_snapshots": True,
        "raw_global_values_preserved": True,
        "local_cell_policy_overridden": False, "authority": "DENY_ALL",
        "policy_activation_authorized": False,
        "current_owner_authenticated_by_adapter": False,
        "numerical_interval": None, "true_law_coverage_evidence": None,
        "complete_cost_ledger_verified": False,
        "adapter_dispatches_external_work": False, "upstream_work_assumed_zero": False,
        "observations": observations,
    }
    result["binding_digest"] = digest(result)
    return result

