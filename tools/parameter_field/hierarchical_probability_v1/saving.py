"""Dyadic row projection and strict binary64 round trips for research artifacts."""
from fractions import Fraction
import hashlib
import json
import math
import re
import struct
from .arithmetic import ONE, MAX_BYTES, Refusal, require
from .model import Model, Tree


def quantize(model, candidate, c, precision, budget):
    """Round on a 2**-p grid, preserving row sums and frozen lower bounds."""
    require(type(precision) is int and 1 <= precision <= 53, "dyadic precision")
    require(candidate.tree.identity == model.tree.identity and len(candidate.rows) == len(model.rows),
            "quantization structure")
    c = budget.value(c, input_value=True)
    require(0 < c < ONE, "quantization retention")
    scale, result = 1 << precision, []
    for j, component in enumerate(model.rows):
        block = []
        for slot, old in enumerate(component):
            target = candidate.rows[j][slot]
            node = model.tree.internal[slot]
            old_scaled = tuple(budget.mul(v, scale) for v in old)
            require(all(v.denominator == 1 for v in old_scaled), "anchor is not on dyadic grid")
            lower = tuple(max(model.tree.deltas[node], budget.mul(c, v)) for v in old)
            require(all(budget.compare(v, ell) >= 0 for v, ell in zip(target, lower)), "target retention")
            minimum, ideal = [], []
            for value, ell in zip(target, lower):
                scaled_lower = budget.mul(ell, scale)
                minimum.append(-(-scaled_lower.numerator // scaled_lower.denominator))
                ideal.append(budget.mul(value, scale))
            saved = [max(n, v.numerator // v.denominator) for n, v in zip(minimum, ideal)]
            require(sum(minimum) <= scale, "dyadic domain empty")
            residual = scale - sum(saved)
            require(abs(residual) <= len(saved), "rounding residual bound")
            for _ in range(abs(residual)):
                eligible = [i for i in range(len(saved)) if residual > 0 or saved[i] > minimum[i]]
                require(eligible, "rounding feasibility")
                best = eligible[0]
                for i in eligible[1:]:
                    a, b = budget.sub(ideal[i], saved[i]), budget.sub(ideal[best], saved[best])
                    order = budget.compare(a, b)
                    if (residual > 0 and order > 0) or (residual < 0 and order < 0):
                        best = i
                saved[best] += 1 if residual > 0 else -1
            row = tuple(budget.div(value, scale) for value in saved)
            require(budget.total(row) == ONE and all(budget.compare(q, ell) >= 0 for q, ell in zip(row, lower)),
                    "saved row feasibility")
            block.append(row)
        result.append(block)
    return Model.build(model.tree, result, budget)


def encode(model, precision, budget):
    """Return a bounded manifest and exact binary64 parameter bytes."""
    require(type(precision) is int and 1 <= precision <= 53, "binary64 precision")
    payload = bytearray()
    for component in model.rows:
        for row in component:
            for q in row:
                require(budget.mul(q, 1 << precision).denominator == 1, "non-dyadic parameter")
                value = float(q)
                require(math.isfinite(value) and Fraction.from_float(value) == q, "inexact binary64 node")
                payload.extend(struct.pack("<d", value))
                require(len(payload) <= MAX_BYTES, "parameter bytes")
    manifest = {"schema": "hepta.hierarchical-probability.binary64.v1", "precision": precision,
                "children": model.tree.children, "tokens": model.tree.tokens,
                "deltas": [None if v is None else str(v) for v in model.tree.deltas],
                "components": len(model.rows), "model_identity": model.identity,
                "payload_sha256": hashlib.sha256(payload).hexdigest(), "payload_bytes": len(payload)}
    raw = json.dumps(manifest, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    require(len(raw) <= MAX_BYTES, "manifest bytes")
    return raw, bytes(payload)


def decode(manifest_bytes, parameter_bytes, budget):
    """Validate saved bytes and reconstruct their exact rational node semantics."""
    require(type(manifest_bytes) is bytes and type(parameter_bytes) is bytes, "saved byte inputs")
    require(len(manifest_bytes) <= MAX_BYTES and len(parameter_bytes) <= MAX_BYTES, "saved byte limits")

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate manifest key")
            result[key] = value
        return result

    def bounded_integer(value):
        require(len(value.lstrip("-")) <= 10, "manifest integer size")
        return int(value)

    def reject_number(value):
        raise Refusal("manifest noninteger number")

    depth, quoted, escaped = 0, False, False
    for character in manifest_bytes:
        if quoted:
            if escaped:
                escaped = False
            elif character == 92:
                escaped = True
            elif character == 34:
                quoted = False
        elif character == 34:
            quoted = True
        elif character in (91, 123):
            depth += 1
            require(depth <= 8, "manifest nesting limit")
        elif character in (93, 125):
            depth -= 1
    try:
        record = json.loads(manifest_bytes.decode("ascii"), object_pairs_hook=unique_object,
                            parse_int=bounded_integer, parse_float=reject_number,
                            parse_constant=reject_number)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        raise Refusal("invalid manifest JSON") from error
    expected = {"schema", "precision", "children", "tokens", "deltas", "components",
                "model_identity", "payload_sha256", "payload_bytes"}
    require(type(record) is dict and set(record) == expected, "manifest fields")
    require(record["schema"] == "hepta.hierarchical-probability.binary64.v1", "saved schema")
    p, components = record["precision"], record["components"]
    require(type(p) is int and 1 <= p <= 53 and type(components) is int and 1 <= components <= 8,
            "saved profile")
    require(type(record["payload_bytes"]) is int and record["payload_bytes"] == len(parameter_bytes),
            "saved byte count")
    require(hashlib.sha256(parameter_bytes).hexdigest() == record["payload_sha256"], "saved payload digest")
    require(type(record["deltas"]) is list and len(record["deltas"]) <= 131071, "saved floors")
    floors = []
    for value in record["deltas"]:
        if value is None:
            floors.append(None)
        else:
            require(type(value) is str and len(value) <= 620, "saved rational size")
            require(re.fullmatch(r"(?:0|[1-9][0-9]{0,308})(?:/[1-9][0-9]{0,308})?", value)
                    is not None, "saved rational grammar")
            rational = budget.value(Fraction(value), input_value=True)
            require(str(rational) == value, "saved rational canonical form")
            floors.append(rational)
    tree = Tree.build(record["children"], floors, record["tokens"], budget)
    count = components * sum(len(tree.children[node]) for node in tree.internal)
    require(len(parameter_bytes) == count * 8, "saved parameter shape")
    values = iter(struct.iter_unpack("<d", parameter_bytes))
    rows = []
    for _ in range(components):
        block = []
        for node in tree.internal:
            row = []
            for _ in tree.children[node]:
                value = next(values)[0]
                require(math.isfinite(value), "nonfinite saved parameter")
                rational = budget.value(Fraction.from_float(value), input_value=True)
                require(budget.mul(rational, 1 << p).denominator == 1, "saved parameter grid")
                row.append(rational)
            block.append(row)
        rows.append(block)
    model = Model.build(tree, rows, budget)
    require(model.identity == record["model_identity"], "saved model identity")
    return model
