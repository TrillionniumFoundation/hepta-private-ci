"""Original bounded word-patch component; not an author implementation.

No model, array library, randomness, or device backend. All tensors are immutable
little-endian binary32 word strings. Arithmetic is a deliberately narrow exact
power-of-two profile; nonrepresentable targets are rejected.
"""
from fractions import Fraction
import json
import struct

MAX_OPS = 4
MAX_WORDS = 64
MAX_DIMS = 4
MAX_FINITE = 0x7f7fffff

class Rejected(ValueError):
    def __init__(self, code, detail):
        self.code = code
        super().__init__(detail)

class InjectedFailure(RuntimeError):
    pass

def require(condition, code, detail):
    if not condition:
        raise Rejected(code, detail)

def integer(value):
    return type(value) is int

def word_fraction(word):
    require(integer(word) and 0 <= word <= 0xffffffff, "INVALID_WORD", "word")
    exponent = (word >> 23) & 255
    fraction = word & 0x7fffff
    require(exponent != 255, "NONFINITE_INPUT", "NaN or infinity")
    sign = -1 if word >> 31 else 1
    if exponent == 0:
        return sign * Fraction(fraction, 1 << 149)
    significand = (1 << 23) + fraction
    power = exponent - 150
    return sign * (Fraction(significand << power, 1) if power >= 0
                   else Fraction(significand, 1 << (-power)))

def round32_finite_interval(value, negative_zero=False):
    """Exact RN-even inside the closed finite F32 magnitude interval.

    Values outside the interval are rejected, not silently saturated and not
    claimed to implement IEEE overflow-to-infinity rounding.
    """
    require(isinstance(value, Fraction), "INVALID_RATIONAL", "Fraction required")
    sign = value < 0 or (value == 0 and negative_zero)
    magnitude = abs(value)
    require(magnitude <= word_fraction(MAX_FINITE), "OVERFLOW", "finite interval")
    if magnitude == 0:
        return 0x80000000 if sign else 0
    lo, hi = 0, MAX_FINITE
    while lo < hi:
        mid = (lo + hi) // 2
        if word_fraction(mid) < magnitude:
            lo = mid + 1
        else:
            hi = mid
    upper = lo
    upper_value = word_fraction(upper)
    if upper_value == magnitude:
        result = upper
    else:
        lower = upper - 1
        dl = magnitude - word_fraction(lower)
        du = upper_value - magnitude
        result = lower if dl < du else upper if du < dl else (
            lower if lower % 2 == 0 else upper)
    return result | (0x80000000 if sign else 0)

def parse_tensors(spec):
    require(type(spec) is dict and 1 <= len(spec) <= 4,
            "INVALID_TENSORS", "tensor map")
    result = {}
    total = 0
    for name, item in spec.items():
        require(type(name) is str and 1 <= len(name) <= 32
                and name[0].isalpha() and name.isascii()
                and all(c.isalnum() or c == "_" for c in name),
                "INVALID_TENSORS", "tensor name")
        require(type(item) is dict and set(item) == {"shape", "words"},
                "INVALID_TENSORS", "tensor fields")
        shape, words = item["shape"], item["words"]
        require(type(shape) is list and 1 <= len(shape) <= MAX_DIMS
                and all(integer(d) and 1 <= d <= MAX_WORDS for d in shape),
                "INVALID_TENSORS", "shape")
        size = 1
        for d in shape:
            size *= d
        require(type(words) is list and len(words) == size,
                "INVALID_TENSORS", "word count")
        total += size
        require(total <= MAX_WORDS, "INVALID_TENSORS", "total size")
        raw = bytearray()
        for text in words:
            require(type(text) is str and len(text) == 8
                    and all(c in "0123456789abcdef" for c in text),
                    "INVALID_WORD", "canonical hex word")
            word = int(text, 16)
            word_fraction(word)
            raw.extend(struct.pack("<I", word))
        result[name] = (tuple(shape), bytes(raw))
    return result

def words(raw):
    require(type(raw) is bytes and len(raw) % 4 == 0,
            "INVALID_WORD", "byte span")
    return tuple(item[0] for item in struct.iter_unpack("<I", raw))

def display(tensors):
    return {name: {"shape": list(shape),
                   "words": [format(w, "08x") for w in words(raw)]}
            for name, (shape, raw) in sorted(tensors.items())}

def canonical_bytes(tensors):
    return json.dumps(display(tensors), sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")

def build(parent_spec, program, allowed_write_set):
    # Copy caller-owned JSON before validating it. No function executes caller code.
    frozen = json.loads(json.dumps(
        [parent_spec, program, allowed_write_set], allow_nan=False))
    parent_spec, program, allowed_write_set = frozen
    parent = parse_tensors(parent_spec)
    require(type(allowed_write_set) is list
            and all(type(n) is str and n in parent for n in allowed_write_set)
            and len(set(allowed_write_set)) == len(allowed_write_set),
            "INVALID_WRITE_SET", "declared names")
    allowed = frozenset(allowed_write_set)
    require(type(program) is list and len(program) <= MAX_OPS,
            "OP_BUDGET", "at most four operations")
    checked = []
    for op in program:
        require(type(op) is dict and type(op.get("op")) is str,
                "INVALID_PROGRAM", "operation object")
        kind = op["op"]
        schemas = {
            "reverse_axis": {"op", "tensor", "axis"},
            "permute_axis": {"op", "tensor", "axis", "indices"},
            "swap": {"op", "left", "right"},
            "scale_pow2_exact": {"op", "tensor", "exponent"},
        }
        require(kind in schemas, "UNSUPPORTED_OPERATION", "operation name")
        require(set(op) == schemas[kind], "UNKNOWN_FIELDS", "exact schema")
        names = (op["left"], op["right"]) if kind == "swap" else (op["tensor"],)
        require(all(type(n) is str and n in parent for n in names),
                "INVALID_PROGRAM", "tensor binding")
        require(all(n in allowed for n in names), "OUTSIDE_WRITE_SET", "write set")
        if kind == "swap":
            require(names[0] != names[1] and parent[names[0]][0] == parent[names[1]][0],
                    "SHAPE_MISMATCH", "swap needs distinct equal shapes")
        elif kind in ("reverse_axis", "permute_axis"):
            shape = parent[names[0]][0]
            axis = op["axis"]
            require(integer(axis) and 0 <= axis < len(shape),
                    "INVALID_AXIS", "axis")
            if kind == "permute_axis":
                perm = op["indices"]
                require(type(perm) is list and all(integer(x) for x in perm)
                        and len(perm) == shape[axis]
                        and sorted(perm) == list(range(shape[axis])),
                        "INVALID_PERMUTATION", "complete unique permutation")
        else:
            require(integer(op["exponent"]) and -4 <= op["exponent"] <= 4,
                    "INVALID_EXPONENT", "fixed exponent range")
        checked.append(op)
    # All schema/write-set validation is complete before even the scratch edit.
    current = dict(parent)
    for op in checked:
        kind = op["op"]
        if kind == "swap":
            left, right = op["left"], op["right"]
            current[left], current[right] = current[right], current[left]
            continue
        name = op["tensor"]
        shape, raw = current[name]
        source = words(raw)
        if kind == "scale_pow2_exact":
            exponent = op["exponent"]
            factor = Fraction(1 << exponent, 1) if exponent >= 0 else Fraction(
                1, 1 << (-exponent))
            result = []
            for word in source:
                target = word_fraction(word) * factor
                encoded = round32_finite_interval(target, bool(word >> 31))
                require(word_fraction(encoded) == target,
                        "ARITHMETIC_NOT_EXACT", "nonrepresentable scale result")
                result.append(encoded)
        else:
            axis = op["axis"]
            stride = 1
            for d in shape[axis + 1:]:
                stride *= d
            width = shape[axis]
            perm = list(reversed(range(width))) if kind == "reverse_axis" else op["indices"]
            result = []
            for output_index in range(len(source)):
                coordinate = (output_index // stride) % width
                source_index = output_index + (perm[coordinate] - coordinate) * stride
                result.append(source[source_index])
        current[name] = (shape, b"".join(struct.pack("<I", w) for w in result))
    require(all(current[name] == parent[name] for name in parent if name not in allowed),
            "OUTSIDE_WRITE_SET", "post-build write set")
    return parent, current

def roundtrip(parent, candidate, allowed_write_set, inject_after_first_write=False):
    """An isolated in-memory transaction; no HIA/native/production target."""
    target = dict(parent)
    before = canonical_bytes(target)
    applied = None
    injected = False
    writes = []
    try:
        for name in allowed_write_set:
            target[name] = candidate[name]
            writes.append(name)
            if inject_after_first_write:
                raise InjectedFailure("predeclared failure after first target write")
        applied = canonical_bytes(target)
    except InjectedFailure:
        injected = True
        applied = canonical_bytes(target)
    finally:
        target.clear()
        target.update(parent)
    after = canonical_bytes(target)
    if after != before:
        raise RuntimeError("byte restoration failed")
    return {"injected_failure": injected, "written_names": writes,
            "applied_bytes": applied, "before_bytes": before,
            "after_bytes": after, "restored": after == before}

def analytic_channel_order(means, bias, stored_next_means, delivered):
    """Linear expectation contractions only; no inputs/model forward.

    The verifier's pristine kernels and planted-case identity are not arguments.
    A zero residual does not certify absence of other faults.
    """
    channels = len(means)
    residuals = []
    for reverse in (False, True):
        predicted = []
        for output, row in enumerate(delivered):
            value = bias[output]
            for c in range(channels):
                source_c = channels - 1 - c if reverse else c
                value += sum(row[source_c], Fraction(0)) * means[c]
            predicted.append(value)
        residual = sum((abs(a - b) for a, b in zip(predicted, stored_next_means)),
                       Fraction(0))
        residuals.append({"reverse": reverse, "predicted": predicted,
                          "residual": residual})
    exact = [r for r in residuals if r["residual"] == 0]
    if len(exact) != 1:
        verdict = "UNIDENTIFIED"
        selected = None
    else:
        selected = exact[0]["reverse"]
        verdict = ("CHANNEL_ORDER_CANDIDATE" if selected
                   else "STATISTICS_COMPATIBLE_NOT_CERTIFIED_FAULT_FREE")
    return {"verdict": verdict, "selected_reverse": selected,
            "residuals": residuals}
