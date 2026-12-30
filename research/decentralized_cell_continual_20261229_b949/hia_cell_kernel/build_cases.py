"""Generate exact HIA Q24 row kernels and an independent integer workload.

No model training or product authority is performed here. The two programs use
the same row algorithm and differ only in byte-wise versus v9 word I/O.
"""

from __future__ import annotations

import hashlib
import json
import random
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent
Q = 1 << 24
LIMIT = 8 * Q
MAX_WIDTH = 64


def typed(name, kind):
    return {"name": name, "type": kind}


def ins(op, args, name=None, kind=None, **attrs):
    return {
        "op": op,
        "args": args,
        "out": [] if name is None else [typed(name, kind)],
        "attrs": attrs,
    }


def const(name, kind, value):
    return ins("const", [], name, kind, value=value)


def ret(*names):
    return {"op": "ret", "values": list(names)}


def jump(target, *args):
    return {"op": "jump", "target": target, "args": list(args)}


def branch(cond, yes, no):
    return {"op": "branch", "cond": cond, "then": yes, "else": no}


def arm(target, *args):
    return {"target": target, "args": list(args)}


def block(name, params, ops, term):
    return {"id": name, "params": [typed(*p) for p in params], "ops": ops, "term": term}


def function(name, params, returns, effects, blocks):
    # Core SSA names are unique across the entire function, including block
    # parameters. Rename each closed block without changing any value flow.
    blocks = json.loads(json.dumps(blocks))
    for item in blocks:
        prefix = item["id"] + "_"
        rename = lambda value: prefix + value
        for parameter in item["params"]:
            parameter["name"] = rename(parameter["name"])
        for operation in item["ops"]:
            operation["args"] = list(map(rename, operation["args"]))
            for output in operation["out"]:
                output["name"] = rename(output["name"])
        term = item["term"]
        if term["op"] == "ret":
            term["values"] = list(map(rename, term["values"]))
        elif term["op"] == "jump":
            term["args"] = list(map(rename, term["args"]))
        elif term["op"] == "branch":
            term["cond"] = rename(term["cond"])
            for side in ("then", "else"):
                term[side]["args"] = list(map(rename, term[side]["args"]))
    return {
        "name": name,
        "params": [typed("entry_" + p[0], p[1]) for p in params],
        "returns": returns,
        "effects": effects,
        "entry": "entry",
        "blocks": blocks,
    }


def io_functions(word):
    read_params = [("p", "readbuf"), ("offset", "usize")]
    write_params = [("p", "mutbuf"), ("offset", "usize"), ("value", "u64")]
    if word:
        reads = [ins("buffer.load.u64.le", ["p", "offset"], "answer", "u64")]
        writes = [ins("buffer.store.u64.le", ["p", "offset", "value"])]
        answer = "answer"
    else:
        reads = [const("r0", "u64", 0)]
        writes = []
        for i in range(8):
            common = [
                const(f"delta{i}", "usize", i),
                ins("int.add.checked", ["offset", f"delta{i}"], f"at{i}", "usize"),
                const(f"shift{i}", "u64", 8 * i),
            ]
            reads.extend(common)
            reads.extend([
                ins("buffer.load", ["p", f"at{i}"], f"byte{i}", "u8"),
                ins("int.cast", [f"byte{i}"], f"wide{i}", "u64", mode="checked"),
                ins("int.shl.checked", [f"wide{i}", f"shift{i}"], f"shifted{i}", "u64"),
                ins("bit.or", [f"r{i}", f"shifted{i}"], f"r{i+1}", "u64"),
            ])
            writes.extend(common)
            writes.extend([
                ins("int.shr.checked", ["value", f"shift{i}"], f"shifted{i}", "u64"),
                ins("int.cast", [f"shifted{i}"], f"byte{i}", "u8", mode="wrap"),
                ins("buffer.store", ["p", f"at{i}", f"byte{i}"]),
            ])
        answer = "r8"
    return [
        function("read_word", read_params, ["u64"], ["read", "trap"],
                 [block("entry", read_params, reads, ret(answer))]),
        function("write_word", write_params, [], ["write", "trap"],
                 [block("entry", write_params, writes, ret())]),
    ]


def row_function():
    both = [("p", "readbuf"), ("o", "mutbuf")]
    blocks = []
    # Header reads occur only after the complete header and output extents pass.
    blocks.append(block("entry", both, [
        ins("buffer.len", ["p"], "plen", "usize"),
        ins("buffer.len", ["o"], "olen", "usize"),
        const("header_bytes", "usize", 16), const("result_bytes", "usize", 8),
        ins("compare.ge", ["plen", "header_bytes"], "header_ok", "bool"),
        ins("compare.eq", ["olen", "result_bytes"], "result_ok", "bool"),
        ins("bool.and", ["header_ok", "result_ok"], "ok", "bool"),
    ], branch("ok", arm("header", "p", "o", "plen"), arm("invalid", "p", "o"))))
    blocks.append(block("header", both + [("plen", "usize")], [
        const("zero", "usize", 0),
        ins("call", ["p", "zero"], "n64", "u64", function="read_word"),
        const("one", "u64", 1), const("maximum", "u64", MAX_WIDTH),
        ins("compare.ge", ["n64", "one"], "lower", "bool"),
        ins("compare.le", ["n64", "maximum"], "upper", "bool"),
        ins("bool.and", ["lower", "upper"], "ok", "bool"),
    ], branch("ok", arm("shape", "p", "o", "plen", "n64"), arm("invalid", "p", "o"))))
    blocks.append(block("shape", both + [("plen", "usize"), ("n64", "u64")], [
        ins("int.cast", ["n64"], "n", "usize", mode="checked"),
        const("sixteen", "usize", 16),
        ins("int.mul.checked", ["n", "sixteen"], "body_bytes", "usize"),
        ins("int.add.checked", ["body_bytes", "sixteen"], "expected", "usize"),
        ins("compare.eq", ["plen", "expected"], "ok", "bool"),
    ], branch("ok", arm("bias", "p", "o", "n"), arm("invalid", "p", "o"))))
    blocks.append(block("bias", both + [("n", "usize")], [
        const("at", "usize", 8),
        ins("call", ["p", "at"], "raw", "u64", function="read_word"),
        ins("int.cast", ["raw"], "b", "i64", mode="wrap"),
        const("low", "i64", -LIMIT), const("high", "i64", LIMIT),
        ins("compare.ge", ["b", "low"], "lower", "bool"),
        ins("compare.le", ["b", "high"], "upper", "bool"),
        ins("bool.and", ["lower", "upper"], "ok", "bool"),
    ], branch("ok", arm("start", "p", "o", "n", "b"), arm("invalid", "p", "o"))))
    blocks.append(block("start", both + [("n", "usize"), ("b", "i64")], [
        const("scale", "i64", Q), const("index", "usize", 0),
        ins("int.mul.checked", ["b", "scale"], "sum", "i64"),
    ], jump("loop", "p", "o", "n", "index", "sum")))
    state = both + [("n", "usize"), ("index", "usize"), ("sum", "i64")]
    blocks.append(block("loop", state, [
        ins("compare.lt", ["index", "n"], "more", "bool"),
    ], branch("more", arm("item", "p", "o", "n", "index", "sum"), arm("finish", "p", "o", "sum"))))
    blocks.append(block("item", state, [
        const("eight", "usize", 8), const("sixteen", "usize", 16),
        ins("int.mul.checked", ["index", "eight"], "relative", "usize"),
        ins("int.add.checked", ["sixteen", "relative"], "weight_at", "usize"),
        ins("int.mul.checked", ["n", "eight"], "features_start", "usize"),
        ins("int.add.checked", ["weight_at", "features_start"], "feature_at", "usize"),
        ins("call", ["p", "weight_at"], "wu", "u64", function="read_word"),
        ins("call", ["p", "feature_at"], "xu", "u64", function="read_word"),
        ins("int.cast", ["wu"], "w", "i64", mode="wrap"),
        ins("int.cast", ["xu"], "x", "i64", mode="wrap"),
        const("low", "i64", -LIMIT), const("high", "i64", LIMIT),
        ins("compare.ge", ["w", "low"], "wl", "bool"),
        ins("compare.le", ["w", "high"], "wh", "bool"),
        ins("compare.ge", ["x", "low"], "xl", "bool"),
        ins("compare.le", ["x", "high"], "xh", "bool"),
        ins("bool.and", ["wl", "wh"], "w_ok", "bool"),
        ins("bool.and", ["xl", "xh"], "x_ok", "bool"),
        ins("bool.and", ["w_ok", "x_ok"], "ok", "bool"),
    ], branch("ok", arm("accumulate", "p", "o", "n", "index", "sum", "w", "x"), arm("invalid", "p", "o"))))
    blocks.append(block("accumulate", state + [("w", "i64"), ("x", "i64")], [
        ins("int.mul.checked", ["w", "x"], "product", "i64"),
        ins("int.add.checked", ["sum", "product"], "next_sum", "i64"),
        const("one", "usize", 1),
        ins("int.add.checked", ["index", "one"], "next_index", "usize"),
    ], jump("loop", "p", "o", "n", "next_index", "next_sum")))
    blocks.append(block("finish", both + [("sum", "i64")], [
        const("scale", "i64", Q),
        ins("int.div.checked", ["sum", "scale"], "score", "i64"),
        const("low", "i64", -LIMIT), const("high", "i64", LIMIT),
        ins("compare.ge", ["score", "low"], "lower", "bool"),
        ins("compare.le", ["score", "high"], "upper", "bool"),
        ins("bool.and", ["lower", "upper"], "ok", "bool"),
    ], branch("ok", arm("write", "p", "o", "score"), arm("range_error", "p", "o"))))
    blocks.append(block("write", both + [("score", "i64")], [
        const("zero", "usize", 0),
        ins("int.cast", ["score"], "bits", "u64", mode="wrap"),
        ins("call", ["o", "zero", "bits"], function="write_word"),
        const("status", "u32", 0),
    ], ret("status")))
    for name, status in [("invalid", 1), ("range_error", 2)]:
        blocks.append(block(name, both, [const("status", "u32", status)], ret("status")))
    return function("cell_head_row", both, ["u32"], ["read", "write", "trap"], blocks)


def packed(weights, features, bias=0, declared=None):
    return struct.pack("<Qq", len(weights) if declared is None else declared, bias) + b"".join(
        struct.pack("<q", value) for value in [*weights, *features]
    )


def oracle(raw, previous):
    if len(raw) < 16 or len(previous) != 8:
        return 1, previous
    n, b = struct.unpack_from("<Qq", raw)
    if not 1 <= n <= MAX_WIDTH or len(raw) != 16 + 16 * n or abs(b) > LIMIT:
        return 1, previous
    values = struct.unpack_from(f"<{2*n}q", raw, 16)
    if any(abs(value) > LIMIT for value in values):
        return 1, previous
    total = b * Q + sum(w * x for w, x in zip(values[:n], values[n:]))
    score = (abs(total) // Q) * (-1 if total < 0 else 1)
    if abs(score) > LIMIT:
        return 2, previous
    return 0, struct.pack("<q", score)


def write_json(name, value):
    text = json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n"
    (ROOT / name).write_text(text)
    return hashlib.sha256(text.encode()).hexdigest()


def main():
    inventory = []
    for name, word in [("baseline.core.json", False), ("candidate.core.json", True)]:
        program = {"schema": "hepta.hia.program.v9", "module": "hepta_q24_row",
                   "functions": [row_function(), *io_functions(word)]}
        inventory.append({"file": name, "sha256": write_json(name, program)})
    cases = []
    labels = []

    def add(label, raw, output=b"\xa5" * 8):
        status, result = oracle(raw, output)
        cases.append({"function": "cell_head_row", "arguments": [{"bytes_hex": raw.hex()}, {"bytes_hex": output.hex()}],
                      "expected": {"status": "returned", "values": [status], "buffers": [
                          {"argument": 0, "kind": "readbuf", "byte_length": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
                          {"argument": 1, "kind": "mutbuf", "byte_length": len(result), "sha256": hashlib.sha256(result).hexdigest()},
                      ]}})
        labels.append({"index": len(cases)-1, "case": label, "status": status, "output_hex": result.hex()})

    for n in [1, 2, 8, 32, 64]:
        add(f"width_{n}_zero", packed([0]*n, [LIMIT]*n))
        add(f"width_{n}_positive_overrange", packed([LIMIT]*n, [LIMIT]*n, LIMIT))
        add(f"width_{n}_negative_overrange", packed([-LIMIT]*n, [LIMIT]*n, -LIMIT))
        add(f"width_{n}_fraction", packed([1]*n, [-1]*n))
    for b in [-LIMIT, LIMIT, -LIMIT-1, LIMIT+1]:
        add(f"bias_{b}", packed([0], [0], b))
    for bad in [-LIMIT-1, LIMIT+1, -(1<<63), (1<<63)-1]:
        add(f"invalid_weight_{bad}", packed([bad], [0]))
        add(f"invalid_feature_{bad}", packed([0], [bad]))
    add("wide_cancellation", packed([LIMIT]*32+[-LIMIT]*32, [LIMIT]*64, 1))
    add("negative_truncate_towards_zero", packed([1], [-Q-1]))
    add("positive_truncate_towards_zero", packed([1], [Q+1]))
    for n in [0, 65, (1<<64)-1]:
        add(f"invalid_width_{n}", packed([], [], declared=n))
    valid = packed([Q], [Q], -Q)
    for length in [0, 1, 7, 8, 15, 16, 31]:
        add(f"truncated_input_{length}", valid[:length])
    add("trailing_input", valid+b"\x00")
    for length in [0, 1, 7, 9]:
        add(f"output_size_{length}", valid, b"\xa5"*length)
    rng = random.Random(20261230)
    for index in range(24):
        n = [1, 8, 32, 64][index % 4]
        weights = [rng.randrange(-Q//32, Q//32+1) for _ in range(n)]
        features = [rng.randrange(-Q, Q+1) for _ in range(n)]
        add(f"seeded_valid_{index}", packed(weights, features, rng.randrange(-Q, Q+1)))
    workload = {"schema": "hepta.hia.agent.workload.v2",
                "foreign_buffer_exports": [{"function": "cell_head_row", "max_buffer_bytes": 1040}],
                "cases": cases, "warmup_iterations": 1, "repetitions": 20}
    inventory.append({"file": "workload.json", "sha256": write_json("workload.json", workload)})
    objective = {"schema": "hepta.hia.agent.objective.v1", "metric": "latency_ns",
                 "required_claims": ["core_admission", "encoding_check"],
                 "allow_unchanged": False, "min_improvement_ratio": 0.02,
                 "require_net_benefit": False}
    cost = {"schema": "hepta.hia.agent.cost-policy.v1", "external_costs_complete": False,
            "external_costs": {"model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None},
            "expected_invocations": "0"}
    for name, value in [("objective.json", objective), ("cost_policy.json", cost), ("case_inventory.json", labels)]:
        inventory.append({"file": name, "sha256": write_json(name, value)})
    maximum_accumulator = LIMIT * Q + MAX_WIDTH * LIMIT * LIMIT
    assert maximum_accumulator < (1 << 63)
    receipt = {"schema": "hepta.hia.q24-row-input-freeze.v1", "source_head_sha": "e9920642b2f2acb6fed9d1dcb1d0e13771635294",
               "rust_row_source_git_blob": "43e2259fd71a000c953cad69b85f024e506de1e3",
               "maximum_width": MAX_WIDTH, "maximum_absolute_accumulator": maximum_accumulator,
               "case_count": len(cases), "status_counts": {str(k): sum(x["status"] == k for x in labels) for k in [0, 1, 2]},
               "model_training_performed": False, "product_integration_performed": False,
               "universal_native_refinement_proved": False, "artifacts": inventory}
    write_json("INPUT_FREEZE.json", receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
