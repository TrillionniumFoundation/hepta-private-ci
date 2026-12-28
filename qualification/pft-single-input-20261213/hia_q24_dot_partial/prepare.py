"""Generate bounded borrowed-byte Q24 Core and frozen-input oracle cases."""
from pathlib import Path
import copy
import gzip
import hashlib
import json
import random
import shutil

ROOT = Path(__file__).resolve().parent
Q = 1 << 24
BOUND = 8 * Q
NAMES = ("gate", "start", "next0", "next1", "start_alt")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def param(name, typ):
    return {"name": name, "type": typ}


def op(code, args=(), out=(), **attrs):
    return {"op": code, "args": list(args), "out": [param(*p) for p in out], "attrs": attrs}


def const(name, typ, value):
    return op("const", out=((name, typ),), value=value)


def branch(condition, yes, no):
    return {"op": "branch", "cond": condition,
            "then": {"target": yes[0], "args": list(yes[1:])},
            "else": {"target": no[0], "args": list(no[1:])}}


def block(name, params, ops, term):
    return {"id": name, "params": [param(*p) for p in params], "ops": ops, "term": term}


def ret(value):
    return {"op": "ret", "values": [value]}


def function(name, params, returns, effects, blocks):
    return {"name": name, "params": [param(*p) for p in params], "returns": returns,
            "effects": effects, "entry": "entry", "blocks": blocks}


def load_word():
    params = [("input", "readbuf"), ("offset", "usize")]
    ops = [const("acc0", "u64", 0)]
    for j in range(8):
        ops += [const(f"j{j}", "usize", j),
                op("int.add.checked", ("offset", f"j{j}"), ((f"pos{j}", "usize"),)),
                op("buffer.load", ("input", f"pos{j}"), ((f"byte{j}", "u8"),)),
                op("int.cast", (f"byte{j}",), ((f"wide{j}", "u64"),), mode="checked"),
                const(f"shift{j}", "u64", 8 * j),
                op("int.shl.checked", (f"wide{j}", f"shift{j}"), ((f"part{j}", "u64"),)),
                op("bit.or", (f"acc{j}", f"part{j}"), ((f"acc{j+1}", "u64"),))]
    ops += [op("int.cast", ("acc8",), (("signed_word", "i64"),), mode="wrap")]
    return function("load_i64_le", params, ["i64"], ["read", "trap"],
                    [block("entry", params, ops, ret("signed_word"))])


def dot_function():
    params = [("x", "readbuf"), ("w", "readbuf"), ("output", "mutbuf"), ("n", "usize")]
    length_params = [("lx", "readbuf"), ("lw", "readbuf"), ("lo", "mutbuf"), ("ln", "usize")]
    loop_params = [("sx", "readbuf"), ("sw", "readbuf"), ("so", "mutbuf"),
                   ("sn", "usize"), ("at", "usize"), ("sum", "i64")]
    body_params = [("bx", "readbuf"), ("bw", "readbuf"), ("bo", "mutbuf"),
                   ("bn", "usize"), ("ba", "usize"), ("bsum", "i64")]
    accepted_params = [("ax", "readbuf"), ("aw", "readbuf"), ("ao", "mutbuf"),
                       ("an", "usize"), ("aa", "usize"), ("asum", "i64"),
                       ("xv", "i64"), ("wv", "i64")]
    entry = block("entry", params, [const("max_n", "usize", 256),
                  op("compare.le", ("n", "max_n"), (("n_ok", "bool"),))],
                  branch("n_ok", ("lengths", "x", "w", "output", "n"), ("bad_n",)))
    lengths = block("lengths", length_params, [
        const("word_bytes", "usize", 8),
        op("int.mul.checked", ("ln", "word_bytes"), (("needed", "usize"),)),
        op("buffer.len", ("lx",), (("xlen", "usize"),)),
        op("buffer.len", ("lw",), (("wlen", "usize"),)),
        op("buffer.len", ("lo",), (("olen", "usize"),)),
        op("compare.eq", ("xlen", "needed"), (("xlen_ok", "bool"),)),
        op("compare.eq", ("wlen", "needed"), (("wlen_ok", "bool"),)),
        op("compare.eq", ("olen", "word_bytes"), (("olen_ok", "bool"),)),
        op("bool.and", ("xlen_ok", "wlen_ok"), (("inputs_ok", "bool"),)),
        op("bool.and", ("inputs_ok", "olen_ok"), (("lengths_ok", "bool"),)),
        const("zero_index", "usize", 0), const("zero_sum", "i64", 0),
    ], branch("lengths_ok", ("loop", "lx", "lw", "lo", "ln", "zero_index", "zero_sum"), ("bad_length",)))
    loop = block("loop", loop_params, [op("compare.lt", ("at", "sn"), (("more", "bool"),))],
                 branch("more", ("body", "sx", "sw", "so", "sn", "at", "sum"), ("done", "so", "sum")))
    body = block("body", body_params, [
        const("eight", "usize", 8),
        op("int.mul.checked", ("ba", "eight"), (("offset", "usize"),)),
        op("call", ("bx", "offset"), (("loaded_x", "i64"),), function="load_i64_le"),
        op("call", ("bw", "offset"), (("loaded_w", "i64"),), function="load_i64_le"),
        const("low", "i64", -BOUND), const("high", "i64", BOUND),
        op("compare.ge", ("loaded_x", "low"), (("xlo", "bool"),)),
        op("compare.le", ("loaded_x", "high"), (("xhi", "bool"),)),
        op("compare.ge", ("loaded_w", "low"), (("wlo", "bool"),)),
        op("compare.le", ("loaded_w", "high"), (("whi", "bool"),)),
        op("bool.and", ("xlo", "xhi"), (("x_ok", "bool"),)),
        op("bool.and", ("wlo", "whi"), (("w_ok", "bool"),)),
        op("bool.and", ("x_ok", "w_ok"), (("values_ok", "bool"),)),
    ], branch("values_ok", ("accumulate", "bx", "bw", "bo", "bn", "ba", "bsum", "loaded_x", "loaded_w"), ("bad_value",)))
    accumulate = block("accumulate", accepted_params, [
        op("int.mul.checked", ("xv", "wv"), (("product", "i64"),)),
        op("int.add.checked", ("asum", "product"), (("next_sum", "i64"),)),
        const("one", "usize", 1),
        op("int.add.checked", ("aa", "one"), (("next_index", "usize"),)),
    ], {"op": "jump", "target": "loop", "args": ["ax", "aw", "ao", "an", "next_index", "next_sum"]})
    done_ops = [op("int.cast", ("total",), (("unsigned_total", "u64"),), mode="wrap")]
    for j in range(8):
        done_ops += [const(f"out_shift{j}", "u64", 8*j),
                     op("int.shr.checked", ("unsigned_total", f"out_shift{j}"), ((f"out_wide{j}", "u64"),)),
                     op("int.cast", (f"out_wide{j}",), ((f"out_byte{j}", "u8"),), mode="wrap"),
                     const(f"out_pos{j}", "usize", j),
                     op("buffer.store", ("destination", f"out_pos{j}", f"out_byte{j}"))]
    done_ops += [const("ok", "u32", 0)]
    done = block("done", [("destination", "mutbuf"), ("total", "i64")], done_ops, ret("ok"))
    errors = [block(name, [], [const(name+"_code", "u32", code)], ret(name+"_code"))
              for name, code in (("bad_n", 1), ("bad_length", 2), ("bad_value", 3))]
    return function("q24_dot_partial", params, ["u32"], ["read", "write", "trap"],
                    [entry, lengths, loop, body, accumulate, done] + errors)


def main():
    wide = ROOT.parent / "hia_q24_wide"
    frozen = json.loads((wide / "freeze.json").read_text())
    finalizer_bytes = (wide / "core.json").read_bytes()
    assert sha(finalizer_bytes) == frozen["files"]["core.json"]["sha256"]
    finalizer = json.loads(finalizer_bytes)
    assert len(finalizer["functions"]) == 1
    assert finalizer["functions"][0]["name"] == "finalize_bounded_wide"
    core = {"schema": "hepta.hia.program.v8", "module": "pft_borrowed_q24_dot",
            "functions": [load_word(), dot_function()] + copy.deepcopy(finalizer["functions"])}
    # The existing opt-in borrowed profile rejects an explicit scalar exports field.
    write(ROOT / "core.json", encoded(core))
    write(ROOT / "borrowed_exports.json", encoded({"exports": [["q24_dot_partial", 2048]],
          "profile": "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1",
          "imported_finalizer_raw_sha256": sha(finalizer_bytes),
          "scalar_export": "finalize_bounded_wide"}))
    source = ROOT.parent / "q24_two_host"
    previous_manifest = json.loads((source / "source_manifest.json").read_text())
    fixture_dir = ROOT / "fixtures"
    fixture_dir.mkdir(exist_ok=False)
    left = json.loads((source / "receipt_left.json").read_text())["body"]["cases"]
    right = json.loads((source / "receipt_right.json").read_text())["body"]["cases"]
    refs = []
    case_position = 0
    action_count = 0
    for name in NAMES:
        raw = (source / "fixtures" / (name + ".json")).read_bytes()
        assert sha(raw) == previous_manifest["fixtures"][name]
        write(fixture_dir / (name + ".json"), raw)
        data = json.loads(raw)
        width, rows = data["cols"], data["actions"] + 2
        assert width == 512
        bias = data["weights"][rows*width:]
        for ci, case in enumerate(data["cases"]):
            x = case["features"]
            for row in range(rows):
                weights = data["weights"][row*width:(row+1)*width]
                sums = [sum(int(a)*int(b) for a,b in zip(x[start:start+256], weights[start:start+256])) for start in (0,256)]
                assert sums == [int(left[case_position]["raw_sums"][row]), int(right[case_position]["raw_sums"][row])]
                numerator = sums[0]+sums[1]+bias[row]*Q
                score = (1 if numerator >= 0 else -1)*(abs(numerator)//Q)
                expected = case["expected"][row] if row < data["actions"] else 0
                assert score == expected
                refs.append({"fixture": name, "case_index": ci, "row": row,
                             "raw_partials": list(map(str, sums)), "bias": bias[row],
                             "score": str(expected), "action_row": row < data["actions"]})
            action_count += data["actions"]
            case_position += 1
    assert len(refs) == 300 and action_count == 260 and case_position == 20
    write(ROOT / "archived_cases.json", encoded(refs))
    synthetic = []
    for n in (0, 1, 2, 3, 255, 256):
        patterns = [([0]*n, [0]*n), ([BOUND]*n, [BOUND]*n),
                    ([-BOUND]*n, [-BOUND]*n), ([BOUND]*n, [-BOUND]*n),
                    ([BOUND if j%2 else -BOUND for j in range(n)], [BOUND]*n),
                    ([0]*(n-1)+[BOUND] if n else [], [-BOUND]*n),
                    ([-1]*n, [1]*n)]
        for index,(x,w) in enumerate(patterns):
            synthetic.append({"id": f"edge_{n}_{index}", "n": n, "x": x, "w": w,
                              "expected": str(sum(a*b for a,b in zip(x,w)))})
    rng = random.Random(20261214)
    for index in range(64):
        n = rng.randrange(257)
        x = [rng.randint(-BOUND,BOUND) for _ in range(n)]
        w = [rng.randint(-BOUND,BOUND) for _ in range(n)]
        synthetic.append({"id": f"random_{index}", "n": n, "x": x, "w": w,
                          "expected": str(sum(a*b for a,b in zip(x,w)))})
    assert len(synthetic) == 106
    write(ROOT / "synthetic_cases.json.gz", gzip.compress(encoded(synthetic), mtime=0))
    summary = {"status": "prepared_not_yet_executed", "core_raw_sha256": sha((ROOT/"core.json").read_bytes()),
               "archived_rows": len(refs), "archived_partial_calls": 2*len(refs),
               "archived_action_scores": action_count, "synthetic_partial_calls": len(synthetic),
               "fixture_source_commit": previous_manifest["source_commit"],
               "fixture_sha256": previous_manifest["fixtures"],
               "previous_python_raw_partials_match": True,
               "imported_finalizer_raw_sha256": sha(finalizer_bytes),
               "native_execution": False}
    write(ROOT / "preparation.json", encoded(summary))
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
