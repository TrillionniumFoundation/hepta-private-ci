"""Source-only bounded work compiler. It executes no model or physical block.

Callers must retain the complete raw request before entry. The retain callback
receives each complete compiler return before the next derived check. Its
successful return means only the caller's stated retention acknowledgement,
not an implicit durability guarantee. Physical execution has a separate ABI.
"""
from dataclasses import dataclass
from fractions import Fraction
import re

MAX_MODALITIES = 4
MAX_TOTAL_BLOCKS = 16
MAX_INPUT_BITS = 128
MAX_RESULT_BITS = 2048
MAX_UNIT_WORD = 65535


class RetentionFailed(RuntimeError):
    def __init__(self, cause, returned_prefix):
        super().__init__("retainer failure; see original cause")
        self.returned_prefix = tuple(returned_prefix)
        self.original_cause = cause


class Rejected(ValueError):
    def __init__(self, reason, returned_prefix=()):
        super().__init__(reason)
        self.returned_prefix = tuple(returned_prefix)


@dataclass(frozen=True)
class Module:
    source_sha256: str
    abi: str
    quantum: Fraction
    max_blocks: int
    block_units: int
    startup_units: int


def _integer(x, lo=0, hi=MAX_UNIT_WORD):
    if type(x) is not int or not lo <= x <= hi:
        raise Rejected("integer domain")
    return x


def _fraction(x, nonnegative=True):
    if type(x) is not Fraction:
        raise Rejected("exact Fraction required; no float coercion")
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_INPUT_BITS:
        raise Rejected("input bit limit")
    if nonnegative and x < 0:
        raise Rejected("negative input")
    return x


def _result_fraction(x):
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_RESULT_BITS:
        raise Rejected("result bit limit")
    return x


def _module(m):
    if type(m) is not Module:
        raise Rejected("unregistered module object")
    if type(m.source_sha256) is not str or re.fullmatch("[0-9a-f]{64}", m.source_sha256) is None:
        raise Rejected("module source identity")
    if type(m.abi) is not str or not 1 <= len(m.abi) <= 96 or not m.abi.isascii():
        raise Rejected("module ABI identity")
    _fraction(m.quantum)
    if m.quantum <= 0:
        raise Rejected("positive quantum required")
    _integer(m.max_blocks, 1, MAX_TOTAL_BLOCKS)
    _integer(m.block_units, 1)
    _integer(m.startup_units)


def compile_workloads(alpha, modules, *, controller_units, physical_units,
                      remaining_units, emit_reserve_units, price, retain):
    """Compile four real workloads into a bounded executable block plan.

    Registry authentication is an external admission: a well-formed source SHA
    here does not itself prove that the declared module/operator is authorized.

    The paid controller is explicit even for all-zero alpha. physical_units
    declares a separately registered Hepta step, if any; this function does not
    prove that such a step was executed. Remaining budget is after already-paid
    setup/copy/init work. Emit is reserved, not charged a second time here.
    """
    prefix = []

    def returned(name, value):
        record = {"name": name, "value": value}
        prefix.append(record)
        try:
            retain(record)
        except Exception as exc:
            raise RetentionFailed(exc, prefix) from exc

    try:
        if type(alpha) is not tuple or len(alpha) != MAX_MODALITIES:
            raise Rejected("four exact workloads required")
        if type(modules) is not tuple or len(modules) != MAX_MODALITIES:
            raise Rejected("four module registrations required")
        if not callable(retain):
            raise Rejected("retainer required")
        _integer(controller_units, 1)
        _integer(physical_units)
        _integer(remaining_units)
        _integer(emit_reserve_units, 1)
        _fraction(price)
        if price <= 0:
            raise Rejected("positive fixed price required")
        rows = []
        schedule = []
        action_units = controller_units + physical_units
        fluid_units = Fraction(action_units)
        for index in range(MAX_MODALITIES):
            a = _fraction(alpha[index])
            m = modules[index]
            if m is None:
                if a != 0:
                    raise Rejected("positive workload for absent module")
                row = {"modality": index, "blocks": 0, "rounded_work": Fraction(0),
                       "work_error": Fraction(0), "registered": False}
            else:
                _module(m)
                upper = _result_fraction(m.quantum * m.max_blocks)
                if a > upper or (a != 0 and a < m.quantum):
                    raise Rejected("fixed active-mode workload domain")
                quotient = _result_fraction(a / m.quantum)
                count = quotient.numerator // quotient.denominator
                rounded = _result_fraction(count * m.quantum)
                error = _result_fraction(a - rounded)
                startup = m.startup_units if count else 0
                units = startup + count * m.block_units
                fluid_units = _result_fraction(
                    fluid_units + startup + quotient * m.block_units)
                action_units += units
                row = {"modality": index, "blocks": count,
                       "rounded_work": rounded, "work_error": error,
                       "registered": True, "source_sha256": m.source_sha256,
                       "abi": m.abi, "startup_units": startup,
                       "block_units": m.block_units, "action_units": units}
                for block_index in range(count):
                    schedule.append((index, block_index, m.source_sha256, m.abi))
            returned("modality_compile_" + str(index), row)
            rows.append(row)
        output = {"status": "proposal_only_not_executed",
                  "mode": "paid_allocation",
                  "rows": tuple(rows), "ordered_blocks": tuple(schedule),
                  "total_blocks": len(schedule),
                  "action_units": action_units,
                  "fluid_action_units": fluid_units,
                  "emit_reserve_units": emit_reserve_units,
                  "action_plus_emit_units": action_units + emit_reserve_units,
                  "remaining_units_before_action": remaining_units,
                  "remaining_units_after_action": remaining_units - action_units,
                  "declared_action_fee": _result_fraction(price * action_units),
                  "reserved_emit_fee": _result_fraction(price * emit_reserve_units),
                  "price": price,
                  "controller_units": controller_units,
                  "separate_physical_units": physical_units}
        returned("compiled_plan", output)
        if len(schedule) > MAX_TOTAL_BLOCKS:
            raise Rejected("total block cap")
        if action_units + emit_reserve_units > remaining_units:
            raise Rejected("path budget cannot reserve complete Emit")
        if action_units > fluid_units:
            raise Rejected("round-down work invariant")
        return output
    except Exception as exc:
        if isinstance(exc, Rejected):
            raise Rejected(str(exc), prefix) from exc
        raise
