"""Exact reconstruction targets for declared offline H36 replay only."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import re

from four_modal_joint_v1 import four_contract as original

PURPOSE = "OFFLINE_REPLAY_SUPERVISION_ONLY"
SCHEMA = "hepta.h36-is-recorded-quality.v1"
MAX_RECORD_BYTES = 131072
MAX_SCOPE_BYTES = 16384
KINDS = ("image", "speech")
COUNTS = {"image": 784, "speech": 4096}
SQUARE_SCALE = 1 << 298
_BINDING = {"model_generation", "objective_digest", "legal_actions_digest",
            "support_digest", "resource_profile_digest"}
_TOKEN = object()


def need(ok, code):
    if not ok:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sha(value):
    need(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None, "SHA256")
    return value


def identifier(value):
    need(type(value) is str and re.fullmatch("[A-Za-z0-9_.:-]{1,96}", value) is not None,
         "IDENTIFIER")
    return value


def integer(value, low, high, code):
    need(type(value) is int and low <= value <= high, code)
    return value


def take(work, trace, stage):
    trace["stage"] = stage
    work.take("h36_quality." + stage)
    trace["completed_work_units"] += 1
    work.check()


def begin(work, trace, inputs):
    need(type(trace) is dict and not trace, "FRESH_CALLER_TRACE")
    trace.update(work=work, stage="entry", completed_work_units=0, inputs=inputs, partial=None,
                 returned=False, primary=None, primary_traceback=None)
    try:
        need(callable(getattr(work, "take", None)) and callable(getattr(work, "check", None)),
             "CALLER_SHARED_WORK")
        work.check()
    except BaseException as error:
        failed(trace, error)
        raise


def failed(trace, error):
    trace["primary"], trace["primary_traceback"] = error, error.__traceback__


def f32_scaled(word, kind, target):
    """Return the exact finite F32 value times 2**149, using integers only."""
    bits = int.from_bytes(word, "little")
    exponent, fraction = (bits >> 23) & 255, bits & ((1 << 23) - 1)
    need(exponent < 255, "NONFINITE_F32")
    value = fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent - 1)
    if bits >> 31:
        value = -value
    limit = 1 << 149
    need(-limit <= value <= limit, "F32_OUTPUT_DOMAIN")
    if kind == "image":
        need(value >= 0, "IMAGE_DOMAIN")
    elif target:
        need(value < limit, "PCM_TARGET_DOMAIN")
    return value


def score_pair(kind, target, output, valid_count, *, work, trace):
    """Score actual rounded F32 elements; this is not a differentiable bit layer."""
    begin(work, trace, (kind, target, output, valid_count))
    try:
        need(type(kind) is str and kind in KINDS, "KIND")
        size = 4 * COUNTS[kind]
        need(type(target) is bytes and type(output) is bytes
             and len(target) == len(output) == size, "EXACT_F32_BYTES")
        count = integer(valid_count, 1, COUNTS[kind], "VALID_COUNT")
        need(kind == "speech" or count == 784, "FULL_IMAGE")
        total = 0
        trace["partial"] = dict(validated_elements=0, sum_squares_scaled=0)
        for index in range(COUNTS[kind]):
            take(work, trace, "pair_element")
            offset = 4 * index
            left = f32_scaled(target[offset:offset+4], kind, True)
            right = f32_scaled(output[offset:offset+4], kind, False)
            if index < count:
                total += (right-left) ** 2
            trace["partial"] = dict(validated_elements=index+1, sum_squares_scaled=total)
        divisor = SQUARE_SCALE * count * (4 if kind == "speech" else 1)
        need(total.bit_length() <= 313 and divisor.bit_length() <= 313, "SCORE_INTEGER_BOUND")
        loss = Fraction(total, divisor)
        need(0 <= loss <= 1, "NORMALIZED_LOSS")
        trace["provisional"] = loss
        take(work, trace, "score_return")
        trace["returned"] = True
        return loss
    except BaseException as error:
        failed(trace, error)
        raise


@dataclass(frozen=True, init=False)
class QualityEvidence:
    _raw: bytes
    _losses: tuple
    _digest: str

    def __init__(self, raw, losses, *, token):
        need(token is _TOKEN, "CHECKED_EVIDENCE_REQUIRED")
        object.__setattr__(self, "_raw", raw)
        object.__setattr__(self, "_losses", losses)
        object.__setattr__(self, "_digest", digest(raw))

    @property
    def raw(self):
        return self._raw

    @property
    def digest(self):
        return self._digest

    def document(self):
        return json.loads(self._raw.decode("ascii"))

    def loss(self, kind):
        need(type(kind) is str and kind in KINDS, "KIND")
        return self._losses[KINDS.index(kind)]


def check_scope(scope):
    keys = {"purpose", "source_run_id", "registry_generation", "source_objective",
            "resource_digest", "request_support_digest", "parameter_digests",
            "native_identity", "source_generation", "basis_generation",
            "target_visibility", "historical_not_live_snapshot", "upstream_cost_rebased"}
    need(type(scope) is dict and set(scope) == keys, "SCOPE_FIELDS")
    need(scope["purpose"] == PURPOSE and scope["target_visibility"] ==
         "ORIGINAL_OBSERVED_RECONSTRUCTION_INPUTS"
         and scope["historical_not_live_snapshot"] is True
         and scope["upstream_cost_rebased"] is False, "OFFLINE_ONLY")
    identifier(scope["source_run_id"])
    for key in ("registry_generation", "source_objective", "resource_digest",
                "request_support_digest", "source_generation", "basis_generation"):
        sha(scope[key])
    params = scope["parameter_digests"]
    need(type(params) is dict and set(params) == set(original.KINDS), "FOUR_MODEL_PARAMETERS")
    for value in params.values():
        sha(value)
    native = scope["native_identity"]
    need(type(native) is dict and set(native) == {"binary_sha256", "binary_bytes",
         "source_freeze_sha256", "qualification_sha256", "native_seal_sha256"}, "NATIVE_IDENTITY")
    integer(native["binary_bytes"], 1, 32*1024*1024, "BINARY_BYTES")
    for key in set(native) - {"binary_bytes"}:
        sha(native[key])
    need(len(canonical(scope)) <= MAX_SCOPE_BYTES, "SCOPE_CAP")


def check_row(kind, row, scope):
    fields = {"operation_id", "batch_id", "source_binding", "ticket", "state_digest",
              "encoded_emission_digest", "emission_tree_digest", "target_tree_digest",
              "target_f32_le", "output_f32_le", "valid_count", "loss"}
    need(type(row) is dict and set(row) == fields, "ROW_FIELDS")
    operation, batch = identifier(row["operation_id"]), identifier(row["batch_id"])
    need(re.fullmatch("four-ndu-slot-[0-9]{2}", batch) is not None
         and 0 <= int(batch[-2:]) < 36 and operation == batch + ":" + kind, "SOURCE_READOUT_ID")
    binding = row["source_binding"]
    need(type(binding) is dict and set(binding) == _BINDING, "BINDING_FIELDS")
    for value in binding.values():
        sha(value)
    need(binding["model_generation"] == scope["registry_generation"]
         and binding["objective_digest"] == scope["source_objective"]
         and binding["resource_profile_digest"] == scope["resource_digest"], "SOURCE_BINDING")
    ticket = row["ticket"]
    need(type(ticket) is dict and set(ticket) == {"frontier", "operation_id", "action", "cost"},
         "SOURCE_TICKET")
    frontier = ticket["frontier"]
    need(type(frontier) is dict and set(frontier) ==
         {"run_id", "process_id", "epoch", "revision", "state_digest"}, "SOURCE_FRONTIER")
    need(frontier["run_id"] == scope["source_run_id"] and frontier["process_id"] == kind
         and ticket["operation_id"] == operation and ticket["action"] == "readout", "SOURCE_MEMBER")
    for key in ("epoch", "revision"):
        integer(frontier[key], 0, (1 << 63)-1, "SOURCE_COUNTER")
    sha(frontier["state_digest"])
    need(type(ticket["cost"]) is dict and set(ticket["cost"]) == set(original.AXES)
         and all(type(value) is int for value in ticket["cost"].values())
         and ticket["cost"] == dict(zip(original.AXES, original.NEXT_COST[kind+".readout"])),
         "ORIGINAL_READOUT_COST")
    for key in ("state_digest", "encoded_emission_digest", "emission_tree_digest", "target_tree_digest"):
        sha(row[key])
    for key in ("target_f32_le", "output_f32_le"):
        raw = row[key]
        need(type(raw) is str and len(raw) == 8*COUNTS[kind]
             and re.fullmatch("[0-9a-f]+", raw) is not None, "F32_HEX_CAP")
    loss = row["loss"]
    need(type(loss) is dict and set(loss) == {"numerator", "denominator"}, "LOSS_FIELDS")
    integer(loss["numerator"], 0, (1 << 313)-1, "LOSS_NUMERATOR")
    integer(loss["denominator"], 1, (1 << 313)-1, "LOSS_DENOMINATOR")


def read_evidence(raw, *, work, trace):
    begin(work, trace, raw)
    try:
        need(type(raw) is bytes and 0 < len(raw) <= MAX_RECORD_BYTES, "QUALITY_RECORD_CAP")
        value = json.loads(raw.decode("ascii"))
        need(type(value) is dict and set(value) == {"schema", "scope", "records"}
             and value["schema"] == SCHEMA and canonical(value) == raw, "QUALITY_RECORD")
        check_scope(value["scope"])
        records = value["records"]
        need(type(records) is dict and set(records) == set(KINDS), "BOTH_ACTUAL_OUTPUTS")
        losses, trace["scores"] = [], {}
        for kind in KINDS:
            row = records[kind]
            take(work, trace, "row")
            check_row(kind, row, value["scope"])
            score_trace = {}; trace["scores"][kind] = score_trace
            loss = score_pair(kind, bytes.fromhex(row["target_f32_le"]),
                bytes.fromhex(row["output_f32_le"]), row["valid_count"], work=work, trace=score_trace)
            need(row["loss"] == dict(numerator=loss.numerator, denominator=loss.denominator),
                 "RECOMPUTED_LOSS")
            losses.append(loss)
        result = QualityEvidence(raw, tuple(losses), token=_TOKEN)
        trace["provisional"] = result
        take(work, trace, "evidence_return")
        trace["returned"] = True
        return result
    except BaseException as error:
        failed(trace, error)
        raise


def terminal_debit_ticks(progress, quality):
    need(type(quality) is QualityEvidence, "QUALITY_TYPE")
    p = original.progress(progress)
    extra = Fraction(0)
    for kind, position in (("image", 1), ("speech", 2)):
        if p[position] == original.MAX_PROGRESS[position]:
            extra += original.COMPLETION_LOSS_TICKS[position] * quality.loss(kind)
    return original.terminal_loss(p) - (-extra.numerator // extra.denominator)
