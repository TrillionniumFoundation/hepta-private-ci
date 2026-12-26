"""Exact exp producer -> existing five-u32 gate ABI. SOURCE ONLY.

This is Python integer arithmetic. It neither loads HIA nor authenticates a
visible event law, a child moment, a parent promise or an actual native return.
"""
from fractions import Fraction as Q
import sys
from bridge_exact_records import clone
from image_coordinate_exact_gate import exp_enclosure

PROFILE = "hia.exact-exp-to-risk-budget.eta4.v1"
ETA = 4
EXP_SCALE = 1 << 128
FEE_DENOMINATOR = 1024
BUDGET_SCALE = 1 << 20
INPUT_BITS = 128
U32_MAX = (1 << 32) - 1
FIELDS = {"cost", "n", "d", "child0", "child1", "parent"}

class BridgeInputError(ValueError):
    """Explicit original-input refusal, distinct from callback failures."""


def _rational(value, maximum, label):
    if (type(value) is not Q
            or max(abs(value.numerator).bit_length(),
                   value.denominator.bit_length()) > INPUT_BITS
            or value < 0 or value > maximum):
        raise BridgeInputError(label + ": exact bounded nonnegative Fraction required")
    return value

def admit(request):
    if type(request) is not dict or set(request) != FIELDS:
        raise BridgeInputError("Exact six-field bridge request")
    n, d = request["n"], request["d"]
    if type(n) is not int or type(d) is not int or not 0 <= n <= d <= 256 or d == 0:
        raise BridgeInputError("Visible two-event probability 0<=n<=d<=256, d>0")
    return {"cost": _rational(request["cost"], 1, "cost"), "n": n, "d": d,
            "child0": _rational(request["child0"], 256, "child0"),
            "child1": _rational(request["child1"], 256, "child1"),
            "parent": _rational(request["parent"], 256, "parent")}

def directed_division(numerator, denominator, *, upward, label):
    if (type(numerator) is not int or numerator < 0
            or type(denominator) is not int or denominator <= 0
            or type(upward) is not bool
            or max(numerator.bit_length(), denominator.bit_length()) > 512):
        raise ValueError("Bounded nonnegative integer division")
    quotient, remainder = divmod(numerator, denominator)
    value = quotient + int(upward and remainder != 0)
    return {"label": label, "numerator": numerator, "denominator": denominator,
            "upward": upward, "quotient": quotient, "remainder": remainder,
            "value": value}

def quantize_fee(upper):
    """Never truncate or cast U to u64. This helper alone does not prove exp."""
    if type(upper) is not int or not EXP_SCALE <= upper < 55 * EXP_SCALE:
        raise ValueError("Full dyadic upper numerator is outside the proved range")
    row = directed_division(upper * FEE_DENOMINATOR, EXP_SCALE,
                            upward=True, label="fee_up")
    if not FEE_DENOMINATOR <= row["value"] <= 56320:
        raise ValueError("Fee numerator is not representable in this profile")
    return row

def _budget(value, *, upper, label):
    row = directed_division(value.numerator * BUDGET_SCALE, value.denominator,
                            upward=upper, label=label)
    if not 0 <= row["value"] <= (1 << 28):
        raise ValueError("Budget is outside the proved u32 range")
    return row

def prepare(request, *, check, retain):
    """Return only after full exp and bridge prefixes are retained successfully.

    check/retain are explicit caller-owned deadline/durable-I/O callbacks.
    A callback failure propagates; it never authorizes a request/native call.
    Attempted/returned refer to wrapper boundaries; an exp may have completed
    arithmetic before its own retainer fails. Its saved prefix describes that.
    """
    if not callable(check) or not callable(retain):
        raise ValueError("Explicit deadline and prefix-retention callbacks")
    primary = traceback = answer = bound = admitted = None
    divisions = []
    exp_attempted = exp_returned = 0
    phase = "admission"
    def record(value):
        retain(clone(value))
    try:
        check()
        admitted = admit(request)
        record({"stage": "bridge_intent", "profile": PROFILE, "request": admitted})
        phase = "exp"
        exact_x = ETA * admitted["cost"]
        exp_attempted += 1
        bound = exp_enclosure(exact_x, check=check,
            retain=lambda prefix: record({"stage": "exp_prefix", "prefix": prefix}))
        exp_returned += 1
        if (bound["x"] != exact_x or bound["precision"] != 128
                or bound["terms"] != 32 or bound["denominator"] != EXP_SCALE
                or bound["upper"] != Q(bound["upper_numerator"], EXP_SCALE)
                or bound["series_steps"] != 32
                or bound["directed_divisions_attempted"] != 68
                or bound["directed_divisions_returned"] != 68
                or bound["math_exp_calls"] != 0 or bound["floating_operations"] != 0):
            raise ValueError("Unchanged positive exp producer return contract")
        phase = "quantization"
        check()
        fee = quantize_fee(bound["upper_numerator"])
        divisions.append(fee)
        for key, upper in (("child0", True), ("child1", True), ("parent", False)):
            check()
            divisions.append(_budget(admitted[key], upper=upper, label=key))
        fn = fee["value"]
        n, d = admitted["n"], admitted["d"]
        words = [n + 512*d, fn + 65536*FEE_DENOMINATOR,
                 divisions[1]["value"], divisions[2]["value"], divisions[3]["value"]]
        if any(type(v) is not int or not 0 <= v <= U32_MAX for v in words):
            raise ValueError("Original five u32 words; no wrapping or saturation")
        answer = {"schema": "hia.exp-fee-bridge.request.v1", "profile": PROFILE,
            "request": admitted, "exact_x": exact_x, "eta": ETA,
            "exp": bound, "fee_numerator": fn, "fee_denominator": FEE_DENOMINATOR,
            "fee_upper": Q(fn, FEE_DENOMINATOR), "budget_scale": BUDGET_SCALE,
            "arguments": words, "quantization": tuple(divisions),
            "exp_attempted": exp_attempted, "exp_returned": exp_returned,
            "quantization_divisions_returned": len(divisions),
            "native_calls": 0, "smt_calls": 0, "producer_is_python_integer": True,
            "visible_law_and_moment_authentication_outside_this_function": True}
        phase = "bridge_return"
        record({"stage": "bridge_return", "answer": answer})
        phase = "returned"
    except BaseException as error:
        primary, traceback = error, sys.exc_info()[2]
    finally:
        try:
            record({"stage": "bridge_final", "phase": phase, "request": admitted,
                "answer": answer, "exp_attempted": exp_attempted,
                "exp_returned": exp_returned, "quantization": tuple(divisions),
                "primary_error": None if primary is None else
                    {"type": type(primary).__name__, "message": str(primary)}})
        except BaseException as error:
            if primary is None:
                primary, traceback = error, sys.exc_info()[2]
            else:
                try:
                    print("Bridge final prefix retention also failed: " + repr(error),
                          file=sys.stderr, flush=True)
                except BaseException:
                    pass
    if primary is not None:
        raise primary.with_traceback(traceback)
    return answer
