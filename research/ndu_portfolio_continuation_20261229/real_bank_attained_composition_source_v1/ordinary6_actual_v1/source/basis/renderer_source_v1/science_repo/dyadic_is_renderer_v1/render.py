"""Bounded exact-word rendering of two saved I/S outputs; no owner authority."""
from dataclasses import dataclass
import hashlib
import json
from time import monotonic_ns, process_time_ns

from h36_p256_fixed_family_v1.common import begin, entry, fail
from h36_p256_fixed_family_v1.inherited_work import Work
from .words import Q, MIX_DENOMINATOR_BITS, ABSOLUTE_ERROR_NUMERATOR, mixed_word, need

COUNTS = {"image": 784, "speech": 4096}
STAGES = frozenset(("entry", "binding", "mixture", "return"))
METADATA_CAP = 8192


@dataclass(frozen=True)
class RenderedWords:
    """Byte container only; construction grants no producer or owner capability."""
    kind: str
    numerator0: int
    raw: bytes
    metadata_raw: bytes
    metadata_sha256: str


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _step(work, trace, stage, units, function):
    need(stage in STAGES and type(units) is int and 0 < units <= 8 << 20,
         "CLOSED_RENDER_RESERVATION")
    need(len(trace["attempted"]) < 4, "FOUR_RENDER_STAGES")
    name = "h36_dyadic_renderer." + stage
    need(name in work.by_kind or len(work.by_kind) < 256, "WORK_KIND_CAP")
    row = dict(stage=stage, units=units, value=None, returned=False,
               wall_ns=None, cpu_ns=None)
    trace["attempted"].append(row)
    work.check()
    work.take(name, units)
    wall, cpu = monotonic_ns(), process_time_ns()
    primary = None
    try:
        value = function()
        row["value"], row["returned"] = value, True
        trace["last_value"] = value
        trace["completed"] += 1
        work.check()
        return value
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            row["wall_ns"] = monotonic_ns() - wall
            row["cpu_ns"] = process_time_ns() - cpu
        except BaseException as error:
            if primary is None:
                raise
            try:
                trace["secondary"].append((error, error.__traceback__))
            except BaseException:
                try:
                    trace["secondary_diagnostic_lost"] = True
                except BaseException:
                    pass


def render_pair(kind, left_raw, right_raw, numerator0, *, work, trace):
    """Use the original caller Work to return one correctly rounded F32 vector."""
    begin(work, trace, (kind, left_raw, right_raw, numerator0))
    trace.update(output_raw=None, pending_buffer=None, valid_bytes=0,
                 completed_words=0, maximum_error_numerator=0,
                 secondary_diagnostic_lost=False)
    try:
        need(type(work) is Work, "EXACT_ORIGINAL_WORK")
        trace["entry_units_before"] = work.units
        def enter():
            entry(work, trace)
            need(work.deadline_ns - work.started_ns <= 300000000000,
                 "ORIGINAL_DEADLINE_HORIZON")
            trace["work_binding"] = (work.limit, work.deadline_ns, work.started_ns)
            trace["library_before"] = work._before()
        _step(work, trace, "entry", 98304, enter)
        need(type(kind) is str and kind in COUNTS, "IS_RENDER_KIND")
        count = COUNTS[kind]
        def bind():
            need(type(left_raw) is bytes and type(right_raw) is bytes
                 and len(left_raw) == len(right_raw) == 4 * count,
                 "EXACT_MODALITY_WORD_BYTES")
            need(type(numerator0) is int and 0 <= numerator0 <= Q, "DYADIC_WEIGHT")
            identity = dict(kind=kind, count=count, numerator0=numerator0,
                            denominator=Q, left_sha256=_digest(left_raw),
                            right_sha256=_digest(right_raw))
            trace["input_identity"] = identity
            return identity
        identity = _step(work, trace, "binding", 32768 + 8 * count, bind)
        def mixture():
            pending = bytearray()
            trace["pending_buffer"] = pending
            for index in range(count):
                if index % 64 == 0:
                    work.check()
                offset = 4 * index
                left = int.from_bytes(left_raw[offset:offset + 4], "little")
                right = int.from_bytes(right_raw[offset:offset + 4], "little")
                word, error = mixed_word(left, right, numerator0, kind)
                encoded = word.to_bytes(4, "little")
                need(int.from_bytes(encoded, "little") == word, "ENCODED_WORD_READBACK")
                pending.extend(encoded)
                trace["valid_bytes"] = len(pending)
                trace["completed_words"] = index + 1
                trace["maximum_error_numerator"] = max(
                    trace["maximum_error_numerator"], error)
                if index % 64 == 63:
                    work.check()
            raw = bytes(pending)
            trace["output_raw"] = raw
            need(len(raw) == 4 * count, "COMPLETE_RENDERED_WORDS")
            return raw
        raw = _step(work, trace, "mixture", 65536 + 1024 * count, mixture)
        def finish():
            need((work.limit, work.deadline_ns, work.started_ns)
                 == trace["work_binding"], "UNCHANGED_WORK_AND_DEADLINE")
            need(work._before() == trace["library_before"], "NO_NDU_LIBRARY_CALLS")
            metadata = dict(schema="hepta.dyadic-is-rendered-words.v1",
                input_identity=identity, word_encoding="IEEE754_BINARY32_LITTLE_ENDIAN",
                rounding="ONE_EXACT_REAL_MIXTURE_THEN_NEAREST_TIES_TO_EVEN",
                zero_encoding="POSITIVE_ZERO",
                output_bytes=len(raw), output_sha256=_digest(raw),
                maximum_absolute_error_numerator=trace["maximum_error_numerator"],
                absolute_error_denominator_power=MIX_DENOMINATOR_BITS,
                uniform_absolute_error_numerator=ABSOLUTE_ERROR_NUMERATOR,
                scope="SAVED_WORD_RENDERING_ONLY",
                objective="NO_TARGET_OR_TICK_SCORE_COMPUTED",
                execution_permission="DENY_ALL",
                physical_monetary_fee=None,
                timing_scope="Operation prefixes; enclosing return is not yet observed")
            metadata_raw = _canonical(metadata)
            trace["metadata_provisional"] = metadata_raw
            need(0 < len(metadata_raw) <= METADATA_CAP, "RENDER_METADATA_CAP")
            result = RenderedWords(kind, numerator0, raw, metadata_raw,
                                   _digest(metadata_raw))
            trace["provisional"] = result
            trace["work_after"] = work.snapshot()
            return result
        result = _step(work, trace, "return", 98304 + 4 * count, finish)
        trace["returned"] = True
        return result
    except BaseException as error:
        fail(trace, error)
        raise
