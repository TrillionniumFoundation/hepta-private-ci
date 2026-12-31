"""Strict bounded codecs for the exact single-readout problem and witness."""
import hashlib
import json
import re
from fractions import Fraction

from exact_arithmetic import Arithmetic, CapacityError, Field, MAX_WORK_BITS, require_psd

PROBLEM_SCHEMA = "pft.single-readout-rational-problem.v1"
WITNESS_SCHEMA = "pft.single-readout-primal-dual-witness.v1"
MAX_INPUT_BYTES = 128 * 1024
MAX_WITNESS_BYTES = 1024 * 1024
MAX_INPUT_BITS = 128
PROBLEM_KEYS = {"schema", "d", "m", "A", "b", "Q", "beta"}
WITNESS_KEYS = {"schema", "problem_sha256", "d", "m", "D", "branch",
                    "weight", "risk", "s", "h", "g", "lambda"}
BRANCHES = {"kernel_mean_cancel", "constant_mean", "clamped_zero_mean", "interior"}


class InfeasibleConstraints(ValueError):
    """Only exact inconsistency of A w = b; never a capacity failure."""


def _no_float(text):
    raise ValueError("JSON floating-point values are not part of this contract")


def _small_int(text):
    if len(text) > 3:
        raise ValueError("oversized JSON integer")
    return int(text)


def _unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON object key")
        out[key] = value
    return out


def bounded_json(raw, limit):
    if type(raw) is not bytes:
        raise TypeError("input must be original bytes")
    if not raw or len(raw) > limit:
        raise CapacityError("JSON byte capacity")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
                          parse_float=_no_float, parse_constant=_no_float, parse_int=_small_int)
    except RecursionError as exc:
        raise CapacityError("JSON nesting exceeds parser capacity") from exc


def parse_fraction(value, bits, arithmetic):
    if type(value) is not dict or set(value) != {"n", "d"}:
        raise ValueError("fraction must have exactly n and d")
    ns, ds = value["n"], value["d"]
    max_chars = (bits * 30103) // 100000 + 3
    if type(ns) is not str or type(ds) is not str or max(len(ns), len(ds)) > max_chars:
        raise CapacityError("fraction decimal encoding capacity")
    if re.fullmatch(r"0|-?[1-9][0-9]*", ns) is None or re.fullmatch(r"[1-9][0-9]*", ds) is None:
        raise ValueError("noncanonical fraction integer strings")
    n, d = int(ns), int(ds)
    if max(abs(n).bit_length(), d.bit_length()) > bits:
        raise CapacityError("fraction input bit capacity")
    out = Fraction(n, d)
    if out.numerator != n or out.denominator != d:
        raise ValueError("fraction must be reduced")
    return arithmetic.check(out)


def fraction_wire(value, arithmetic):
    arithmetic.check(value)
    return {"n": str(value.numerator), "d": str(value.denominator)}


def _vector(raw, n, arithmetic, bits=MAX_INPUT_BITS):
    if type(raw) is not list or len(raw) != n:
        raise ValueError("vector shape")
    return [parse_fraction(x, bits, arithmetic) for x in raw]


def _matrix(raw, m, n, arithmetic):
    if type(raw) is not list or len(raw) != m:
        raise ValueError("matrix shape")
    return [_vector(row, n, arithmetic) for row in raw]


def read_problem(raw, arithmetic):
    value = bounded_json(raw, MAX_INPUT_BYTES)
    if type(value) is not dict or set(value) != PROBLEM_KEYS or value["schema"] != PROBLEM_SCHEMA:
        raise ValueError("problem schema or keys")
    d, m = value["d"], value["m"]
    if type(d) is not int or type(m) is not int or not 1 <= d <= 16 or not 0 <= m <= 32:
        raise ValueError("problem dimensions outside d<=16, m<=32")
    result = {"d": d, "m": m,
              "A": _matrix(value["A"], m, d, arithmetic),
              "b": _vector(value["b"], m, arithmetic),
              "Q": _matrix(value["Q"], d, d, arithmetic),
              "beta": _vector(value["beta"], d, arithmetic)}
    require_psd(result["Q"], arithmetic)
    result["sha256"] = hashlib.sha256(raw).hexdigest()
    return result


def quad_wire(value):
    arithmetic = value.field.arithmetic
    return {"r": fraction_wire(value.a, arithmetic), "s": fraction_wire(value.b, arithmetic)}


def _read_quad(value, field):
    if type(value) is not dict or set(value) != {"r", "s"}:
        raise ValueError("quadratic scalar keys")
    return field.element(parse_fraction(value["r"], MAX_WORK_BITS, field.arithmetic),
                         parse_fraction(value["s"], MAX_WORK_BITS, field.arithmetic))


def _read_quad_vector(value, n, field):
    if type(value) is not list or len(value) != n:
        raise ValueError("quadratic vector shape")
    return [_read_quad(x, field) for x in value]


def read_witness(raw, problem, arithmetic):
    value = bounded_json(raw, MAX_WITNESS_BYTES)
    if type(value) is not dict or set(value) != WITNESS_KEYS or value["schema"] != WITNESS_SCHEMA:
        raise ValueError("witness schema or keys")
    if type(value["d"]) is not int or type(value["m"]) is not int:
        raise ValueError("witness dimensions must be integers")
    if (value["d"], value["m"]) != (problem["d"], problem["m"]):
        raise ValueError("witness dimensions differ from problem")
    if value["problem_sha256"] != problem["sha256"]:
        raise ValueError("witness is bound to different problem bytes")
    if type(value["branch"]) is not str or value["branch"] not in BRANCHES:
        raise ValueError("unknown solver branch label")
    field = Field(parse_fraction(value["D"], MAX_WORK_BITS, arithmetic), arithmetic, canonical=True)
    d, m = problem["d"], problem["m"]
    return {"field": field, "branch": value["branch"],
            "weight": _read_quad_vector(value["weight"], d, field),
            "risk": _read_quad(value["risk"], field),
            "s": _read_quad(value["s"], field),
            "h": _read_quad_vector(value["h"], d, field),
            "g": _read_quad_vector(value["g"], d, field),
            "lambda": _read_quad_vector(value["lambda"], m, field)}


def witness_bytes(problem, field, branch, weight, risk, s, h, g, multiplier):
    value = {"schema": WITNESS_SCHEMA, "problem_sha256": problem["sha256"],
             "d": problem["d"], "m": problem["m"],
             "D": fraction_wire(field.D, field.arithmetic), "branch": branch,
             "weight": [quad_wire(x) for x in weight], "risk": quad_wire(risk),
             "s": quad_wire(s), "h": [quad_wire(x) for x in h],
             "g": [quad_wire(x) for x in g], "lambda": [quad_wire(x) for x in multiplier]}
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    if len(raw) > MAX_WITNESS_BYTES:
        raise CapacityError("serialized witness exceeds byte capacity")
    return raw
