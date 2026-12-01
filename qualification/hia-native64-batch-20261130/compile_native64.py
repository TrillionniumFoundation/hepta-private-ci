"""Native64 research extension of the pinned corrected Q24 scalar-row compiler.

This module emits data. It does not install a runtime, train a model, or grant
Cell/Circuit adoption authority. The reference arithmetic is a transcription
of the pinned Rust CellHeadV1 source, using arbitrary-precision Python integers.
"""
import hashlib
import json
import re
import struct

Q = 1 << 24
M = 8 * Q
MAX_WIDTH = 64
SCHEMA = "hepta.research.native64-cell-head-hia-binding.v1"


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(name)
    return value


def digest(value, name):
    if type(value) is not str or re.fullmatch("[0-9a-f]{64}", value) is None or value == "0" * 64:
        raise ValueError(name)
    return bytes.fromhex(value)


def head_digest(head):
    """Exact canonical_cell_head_digest_v1 byte order at the pinned source."""
    data = bytearray(b"hepta.neuron.cell-head.v1")
    name = head["cell_id"].encode("utf-8")
    data.extend(struct.pack(">Q", len(name)))
    data.extend(name)
    data.extend(struct.pack(">Q", head["generation"]))
    data.extend(bytes.fromhex(head["encoder_digest"]))
    data.extend(struct.pack(">QQq", head["input_width"], head["action_width"],
                            head["abstain_threshold_q24"]))
    for values in (head["weights_q24"], head["bias_q24"]):
        data.extend(struct.pack(">Q", len(values)))
        for value in values:
            data.extend(struct.pack(">q", value))
    return sha(data)


def validate_head(head):
    keys = {"cell_id", "generation", "encoder_digest", "head_digest", "input_width",
            "action_width", "weights_q24", "bias_q24", "abstain_threshold_q24"}
    if type(head) is not dict or set(head) != keys:
        raise ValueError("head fields")
    if type(head["cell_id"]) is not str or re.fullmatch("[A-Za-z0-9_-]{1,128}", head["cell_id"]) is None:
        raise ValueError("research fixture cell ID")
    integer(head["generation"], 1, (1 << 64) - 1, "generation")
    digest(head["encoder_digest"], "encoder")
    digest(head["head_digest"], "head")
    width = integer(head["input_width"], 64, MAX_WIDTH, "qualified width")
    actions = integer(head["action_width"], 1, 16, "actions")
    integer(head["abstain_threshold_q24"], 0, M, "threshold")
    for name, count in (("weights_q24", (actions + 2) * width), ("bias_q24", actions + 2)):
        values = head[name]
        if type(values) is not list or len(values) != count:
            raise ValueError(name + " shape")
        for value in values:
            integer(value, -M, M, name + " range")
    if head_digest(head) != head["head_digest"]:
        raise ValueError("head digest mismatch")
    # Every prefix has this absolute bound, including the initial scaled bias.
    if M * Q + width * M * M > (1 << 63) - 1:
        raise ValueError("signed i64 accumulation bound")


def layout(width):
    return {"schema": "hepta.research.q24-feature-layout.v1",
            "coordinates": ["feature_" + str(i) for i in range(width)],
            "scale": Q, "minimum": -M, "maximum": M,
            "order": "native CellHeadV1 row-major input order"}


def _out(name, typ="i64"):
    return {"name": name, "type": typ}


def _op(op, args, name, typ="i64", attrs=None):
    return {"op": op, "args": args, "out": [_out(name, typ)], "attrs": {} if attrs is None else attrs}


def _const(name, value):
    return _op("const", [], name, attrs={"value": value})


def _row(head, row):
    width = head["input_width"]
    params = [_out("x" + str(i)) for i in range(width)]
    entry = [_const("input_low", -M), _const("input_high", M)]
    checks = []
    for i in range(width):
        x = "x" + str(i)
        lo, hi, ok = "ge" + str(i), "le" + str(i), "in" + str(i)
        entry += [_op("compare.ge", [x, "input_low"], lo, "bool"),
                  _op("compare.le", [x, "input_high"], hi, "bool"),
                  _op("bool.and", [lo, hi], ok, "bool")]
        checks.append(ok)
    condition = checks[0]
    for i, check in enumerate(checks[1:], 1):
        joined = "all_in" + str(i)
        entry.append(_op("bool.and", [condition, check], joined, "bool"))
        condition = joined
    calc_params = [_out("v" + str(i)) for i in range(width)]
    calc = [_const("acc0", head["bias_q24"][row] * Q), _const("scale", Q)]
    previous = "acc0"
    for i in range(width):
        weight = head["weights_q24"][row * width + i]
        wn, pn, an = "w" + str(i), "product" + str(i), "acc" + str(i + 1)
        calc += [_const(wn, weight), _op("int.mul.checked", ["v" + str(i), wn], pn),
                 _op("int.add.checked", [previous, pn], an)]
        previous = an
    # Signed checked division truncates toward zero, exactly once after the sum.
    calc += [_op("int.div.checked", [previous, "scale"], "score"),
             _const("output_low", 0 if row == head["action_width"] + 1 else -M),
             _const("output_high", M),
             _op("compare.ge", ["score", "output_low"], "output_ge", "bool"),
             _op("compare.le", ["score", "output_high"], "output_le", "bool"),
             _op("bool.and", ["output_ge", "output_le"], "output_ok", "bool")]
    return {"name": "row_" + str(row), "params": params, "returns": ["i64"],
            "effects": ["trap"], "entry": "entry", "blocks": [
                {"id": "entry", "params": params, "ops": entry,
                 "term": {"op": "branch", "cond": condition,
                          "then": {"target": "calculate", "args": [p["name"] for p in params]},
                          "else": {"target": "refuse", "args": []}}},
                {"id": "calculate", "params": calc_params, "ops": calc,
                 "term": {"op": "branch", "cond": "output_ok",
                          "then": {"target": "returned", "args": ["score"]},
                          "else": {"target": "refuse", "args": []}}},
                {"id": "returned", "params": [_out("answer")], "ops": [],
                 "term": {"op": "ret", "values": ["answer"]}},
                {"id": "refuse", "params": [], "ops": [], "term": {"op": "trap", "code": "bounds"}},
            ]}


def compile_head(head, feature_layout):
    validate_head(head)
    if feature_layout != layout(head["input_width"]):
        raise ValueError("qualified feature layout")
    rows = head["action_width"] + 2
    program = {"schema": "hepta.hia.program.v8",
               "module": "cell_" + head["head_digest"][:24],
               "exports": ["row_" + str(i) for i in range(rows)],
               "functions": [_row(head, i) for i in range(rows)]}
    binding = {"schema": SCHEMA, "head_digest": head["head_digest"],
               "encoder_digest": head["encoder_digest"], "generation": head["generation"],
               "cell_id": head["cell_id"], "input_width": head["input_width"],
               "action_width": head["action_width"], "layout_sha256": sha(wire(feature_layout)),
               "canonical_core_sha256": sha(wire(program)),
               "exports": [{"function": "row_" + str(i), "native_row": i,
                            "role": "action" if i < head["action_width"] else
                                    "value" if i == head["action_width"] else "uncertainty"}
                           for i in range(rows)],
               "max_absolute_accumulator": M * Q + head["input_width"] * M * M,
               "runtime_installation_authority": False,
               "circuit_adoption_authority": False,
               "scope": "qualified 64-dimensional scalar row lowering; caller must require every row to succeed"}
    return program, binding


def feature_digest(features):
    raw = b"hepta.neuron.shared-encoder.feature.q24.v1" + struct.pack(">Q", len(features))
    raw += b"".join(struct.pack(">q", x) for x in features)
    return sha(raw)


def bound_arguments(head, feature_layout, program, binding, batch):
    expected_program, expected_binding = compile_head(head, feature_layout)
    if wire(program) != wire(expected_program) or binding != expected_binding:
        raise ValueError("program or binding substitution")
    if type(batch) is not dict or set(batch) != {"encoder_digest", "generation", "cell_ids",
                                               "layout_sha256", "feature_digest", "features_q24"}:
        raise ValueError("batch fields")
    if (batch["encoder_digest"] != head["encoder_digest"] or
            type(batch["generation"]) is not int or batch["generation"] != head["generation"] or
            type(batch["cell_ids"]) is not list or batch["cell_ids"] != [head["cell_id"]] or
            batch["layout_sha256"] != binding["layout_sha256"]):
        raise ValueError("batch binding")
    values = batch["features_q24"]
    if type(values) is not list or len(values) != head["input_width"]:
        raise ValueError("feature shape")
    for value in values:
        integer(value, -M, M, "feature range")
    if batch["feature_digest"] != feature_digest(values):
        raise ValueError("actual feature digest")
    return list(values)


def reference_row(head, row, features):
    validate_head(head)
    integer(row, 0, head["action_width"] + 1, "row")
    if type(features) is not list or len(features) != head["input_width"]:
        raise ValueError("feature shape")
    for x in features:
        integer(x, -M, M, "feature range")
    start = row * head["input_width"]
    acc = head["bias_q24"][row] * Q
    for weight, x in zip(head["weights_q24"][start:start + head["input_width"]], features):
        acc += weight * x
    result = abs(acc) // Q
    if acc < 0:
        result = -result
    integer(result, 0 if row == head["action_width"] + 1 else -M, M, "output range")
    return result
