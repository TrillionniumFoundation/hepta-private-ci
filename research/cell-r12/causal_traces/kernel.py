"""Bounded HIA v8 kernels for finite eligibility settled at actual arrival.

Python authors and checks machine code; it is not a runtime fallback.
Event identity, trace ownership and proposal adoption belong to the caller.
"""

import hashlib
import importlib.util
from pathlib import Path

HORIZON = 8
SCALE = 1 << HORIZON
MAX_INPUT = 15
MAX_TRACE = (2 * SCALE - 1) * MAX_INPUT
HERE = Path(__file__).resolve().parent


def trace(cmp, select, arithmetic, both, previous, expired, value):
    numerator = arithmetic("sub", previous, expired)
    half = arithmetic("div", numerator, 2)
    valid = both(cmp("ge", numerator, 0),
                 cmp("eq", arithmetic("mul", half, 2), numerator))
    updated = arithmetic("add", half, arithmetic("mul", SCALE, value))
    valid = both(valid, cmp("le", updated, MAX_TRACE))
    return select(valid, updated, -1)


def trace_reference(previous, expired, value):
    difference = previous - expired
    if difference < 0 or difference % 2:
        return -1
    updated = difference // 2 + SCALE * value
    return updated if updated <= MAX_TRACE else -1


def credit(cmp, select, arithmetic, both, input_trace, teaching_previous,
           teaching_expired, value, teaching):
    numerator = arithmetic("sub", teaching_previous, teaching_expired)
    half = arithmetic("div", numerator, 2)
    valid = both(cmp("ge", numerator, 0),
                 cmp("eq", arithmetic("mul", half, 2), numerator))
    pre = arithmetic("mul", teaching, input_trace)
    post = arithmetic("mul", value, half)
    return select(valid, arithmetic("add", pre, post), -1)


def credit_reference(input_trace, teaching_previous, teaching_expired, value, teaching):
    difference = teaching_previous - teaching_expired
    if difference < 0 or difference % 2:
        return -1
    return teaching * input_trace + value * (difference // 2)


def bounded_step(cmp, select, arithmetic, both, encoded_weight, encoded_target, rate):
    retained = arithmetic("mul", arithmetic("sub", 16, rate), encoded_weight)
    proposed = arithmetic("mul", rate, encoded_target)
    return arithmetic("div", arithmetic("add", retained, proposed), 16)


def build(temporary, output):
    path = HERE.parents[1] / "cell-r10/hia/kernel.py"
    if hashlib.sha256(path.read_bytes()).hexdigest() != "17429e36a2ee4b43a617f55054ea5e1664e72113bda6f1e656f1c6f33662d426":
        raise ValueError("HIA generator identity changed")
    spec = importlib.util.spec_from_file_location("r12_hia_generator", path)
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    generator.kernels.clear()
    generator.port("trace8", dict(previous=(0, MAX_TRACE), expired=(0, MAX_INPUT), value=(0, MAX_INPUT)),
                   True, trace, trace_reference)
    generator.port("pair_credit8", dict(input_trace=(0, MAX_TRACE), teaching_previous=(0, 2 * SCALE - 1),
                                       teaching_expired=(0, 1), value=(0, MAX_INPUT), teaching=(0, 1)),
                   True, credit, credit_reference)
    generator.port("bounded_step16", dict(encoded_weight=(0, 2048), encoded_target=(0, 2048), rate=(0, 16)),
                   True, bounded_step,
                   lambda weight, target, rate: ((16 - rate) * weight + rate * target) // 16)
    return generator.build(temporary, output)
