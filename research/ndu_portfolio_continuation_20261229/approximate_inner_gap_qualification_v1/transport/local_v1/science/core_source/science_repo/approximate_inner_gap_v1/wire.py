"""Bounded diagnostic JSON; this observer does not authorize execution."""

from dataclasses import fields
from fractions import Fraction
import json

from .contract import CallerScope, GapInput, GapResult, VertexRecord
from .work import GapDeadline, GapError, GapWork, INTERMEDIATE_BITS

MAX_RECORD_BYTES = 4 * 1024 * 1024


def record_bytes(work):
    if type(work) is not GapWork or len(work.trace) > 128 or len(work.secondary) > 8:
        raise GapError("RECORD_SHAPE")
    nodes, rationals = 0, 0

    def encode(value, depth=0):
        nonlocal nodes, rationals
        nodes += 1
        if nodes > 4096 or depth > 12:
            raise GapError("RECORD_SHAPE")
        if type(value) is Fraction:
            rationals += 1
            if rationals > 512 or max(abs(value.numerator).bit_length(),
                                     value.denominator.bit_length()) > INTERMEDIATE_BITS:
                raise GapError("RECORD_BITS")
            return {"n_hex": format(value.numerator, "x"),
                    "d_hex": format(value.denominator, "x")}
        if value is None or type(value) is bool:
            return value
        if type(value) is int:
            if abs(value).bit_length() > 64:
                raise GapError("RECORD_BITS")
            return value
        if type(value) is str:
            if len(value) > 128 or not value.isascii():
                raise GapError("RECORD_STRING")
            return value
        if type(value) in (CallerScope, GapInput, GapResult, VertexRecord):
            return {field.name: encode(getattr(value, field.name), depth + 1)
                    for field in fields(value)}
        if type(value) in (tuple, list):
            if len(value) > 128:
                raise GapError("RECORD_SHAPE")
            return [encode(item, depth + 1) for item in value]
        if type(value) is dict:
            if len(value) > 64 or any(type(k) is not str or not k.isascii() or len(k) > 128 for k in value):
                raise GapError("RECORD_SHAPE")
            return {key: encode(item, depth + 1) for key, item in value.items()}
        raise GapError("RECORD_TYPE")

    def exception_view(error):
        if error is None:
            return None
        def name(text):
            return "".join(c if 32 <= ord(c) <= 126 else "?" for c in text[:96])
        code = error.code if type(error) is GapError else "DEADLINE" if type(error) is GapDeadline else None
        return {"module": name(type(error).__module__), "type": name(type(error).__name__),
                "code": name(code) if type(code) is str else None}

    payload = {
        "schema": "approximate_inner_gap.record.v1",
        "public_attempts": work.public_attempts, "public_returns": work.public_returns,
        "status": work.status, "attempts": work.attempts, "completed": work.completed,
        "operation_limit": work.operation_limit, "by_kind": work.by_kind,
        "started_ns": work.started_ns, "deadline_ns": work.deadline_ns,
        "last_clock_ns": work.last_clock_ns, "expired": work.expired,
        "checkpoint_attempts": work.checkpoint_attempts,
        "checkpoint_completed": work.checkpoint_completed,
        "pending": work.pending, "input": work.admitted_input,
        "provisional_result": work.provisional_result, "trace": work.trace,
        "primary": exception_view(work.primary),
        "secondary": [exception_view(error) for error in work.secondary],
        "execution_permission": "DENY_ALL", "calibration_coverage": None,
        "physical_cost": None, "physical_model_feasibility": None,
    }
    data = (json.dumps(encode(payload), sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    if len(data) > MAX_RECORD_BYTES:
        raise GapError("RECORD_BYTES")
    return data
