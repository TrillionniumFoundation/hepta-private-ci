"""Exact rational-to-u64 adapter for the existing HIA ndu_gate.

This module constructs inputs and checks returned values. It does not launch
native code, establish model/law/cost premises, or authorize deployment.
"""
from dataclasses import dataclass
from fractions import Fraction
import json

UINT64_MAX = (1 << 64) - 1
INPUT_BITS = 512
PHASES = ("OUTPUT_UTILITY_SURPLUS", "BEFORE_COMMON_LOGCOSH_SETUP_H")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value, name):
    require(type(value) is Fraction, name + ": exact Fraction required")
    require(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            <= INPUT_BITS, name + ": input bit limit")
    return value


def wire(value):
    return {"numerator_hex": hex(value.numerator),
            "denominator_hex": hex(value.denominator)}


@dataclass(frozen=True)
class GateInputs:
    candidate_lower: Fraction
    baseline_upper: Fraction
    extra_fee_upper: Fraction
    scale: Fraction
    common_shift: Fraction
    unit_id: str
    payment_phase: str


@dataclass(frozen=True)
class GateWords:
    inputs: GateInputs
    arguments: tuple
    outward_errors: tuple
    scaled_margin: Fraction
    rounding_loss: Fraction

    def expected(self):
        lower, upper, fee = self.arguments
        return lower > upper + fee

    def workload_case(self):
        return {"function": "ndu_gate", "arguments": list(self.arguments),
                "expected": {"status": "returned", "values": [self.expected()]}}

    def record(self):
        validate_packet(self)
        return {
            "schema": "hepta.ndu.exact-fee-gate-input.v1",
            "input": {name: wire(getattr(self.inputs, name)) for name in
                      ("candidate_lower", "baseline_upper", "extra_fee_upper",
                       "scale", "common_shift")},
            "unit_id": self.inputs.unit_id,
            "payment_phase": self.inputs.payment_phase,
            "arguments_decimal_strings": [str(x) for x in self.arguments],
            "outward_errors": [wire(x) for x in self.outward_errors],
            "scaled_margin": wire(self.scaled_margin),
            "rounding_loss": wire(self.rounding_loss),
            "expected_integer_decision": self.expected(),
            "native_execution_performed": False,
            "actual_model_law_or_tariff_admitted": False,
        }


def pack(values):
    require(type(values) is GateInputs, "exact GateInputs required")
    for name in ("candidate_lower", "baseline_upper", "extra_fee_upper",
                 "scale", "common_shift"):
        rational(getattr(values, name), name)
    require(values.extra_fee_upper >= 0, "fee must be nonnegative")
    require(values.scale > 0, "scale must be positive")
    require(type(values.unit_id) is str and 0 < len(values.unit_id) <= 160,
            "bounded explicit unit identity required")
    require(type(values.payment_phase) is str and values.payment_phase in PHASES,
            "explicit supported payment phase required")
    lower = (values.candidate_lower + values.common_shift) * values.scale
    upper = (values.baseline_upper + values.common_shift) * values.scale
    fee = values.extra_fee_upper * values.scale
    require(all(Fraction(0) <= x <= UINT64_MAX for x in (lower, upper, fee)),
            "scaled exact value outside u64 range")
    words = (lower.numerator // lower.denominator,
             -((-upper.numerator) // upper.denominator),
             -((-fee.numerator) // fee.denominator))
    require(all(type(x) is int and 0 <= x <= UINT64_MAX for x in words),
            "rounded word outside u64 range")
    errors = (lower - words[0], words[1] - upper, words[2] - fee)
    require(all(Fraction(0) <= x < 1 for x in errors),
            "directed rounding invariant")
    scaled_margin = values.scale * (
        values.candidate_lower - values.baseline_upper - values.extra_fee_upper)
    loss = sum(errors, Fraction(0))
    require(words[0] - words[1] - words[2] == scaled_margin - loss,
            "exact surplus identity")
    result = GateWords(values, words, errors, scaled_margin, loss)
    require(not result.expected() or scaled_margin > 0,
            "positive integer gate must imply positive exact surplus")
    require(scaled_margin < 3 or result.expected(),
            "three-unit sufficient margin")
    return result


def validate_packet(packet):
    require(type(packet) is GateWords, "GateWords required")
    require(type(packet.arguments) is tuple and len(packet.arguments) == 3
            and all(type(x) is int and 0 <= x <= UINT64_MAX for x in packet.arguments),
            "three exact u64 words required")
    require(type(packet.outward_errors) is tuple and len(packet.outward_errors) == 3
            and all(type(x) is Fraction for x in packet.outward_errors),
            "three exact rounding errors required")
    require(type(packet.scaled_margin) is Fraction and type(packet.rounding_loss) is Fraction,
            "exact margin and loss required")
    require(packet == pack(packet.inputs), "gate packet does not match its exact inputs")


def workload_json(packets):
    require(type(packets) is tuple and 0 < len(packets) <= 512,
            "bounded tuple of gate packets required")
    for packet in packets:
        validate_packet(packet)
    # Python integers preserve all 64 bits. A float-based JSON round trip is invalid.
    text = json.dumps({"schema": "hepta.hia.agent.workload.v1",
                       "cases": [p.workload_case() for p in packets]},
                      ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n"
    require(len(text.encode("utf-8")) <= 65536, "HIA workload byte limit")
    return text


def check_return_value(packet, result):
    validate_packet(packet)
    require(type(result) is dict and result.get("status") == "returned",
            "returned result required")
    values = result.get("values")
    require(type(values) is list and len(values) == 1 and type(values[0]) is bool,
            "one actual Boolean result required")
    require(values[0] == packet.expected(), "native return disagrees with exact gate")
    return {"matches_exact_integer_reference": True,
            "conditional_positive_surplus": values[0],
            "native_artifact_or_execution_identity_checked": False,
            "actual_model_law_or_tariff_admitted": False}
