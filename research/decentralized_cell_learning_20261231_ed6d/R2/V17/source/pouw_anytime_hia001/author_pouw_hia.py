"""Author bounded exact PoUW mixture HIA; no model, compiler, VM or native calls."""
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hia_source_builder import Function, render
FIELDS = ["version", "trial", "count"] + [f"bit_{i}" for i in range(16)]
OUTPUTS = ("status", "trial", "count", "first_hit", "numerator",
           "denominator", "threshold_scaled", "ever_accepted", "accepted_now")

def merge_function():
    f = Function("pouw_anytime16", [(n, "i64") for n in FIELDS], ("i64",)*9, ("trap",))
    g = f.get
    f.guard(f.cmp("eq", g("version"), f.const(1)), 10, count=9)
    f.guard(f.in_range(g("trial"), 1, 64), 11, count=9)
    f.guard(f.in_range(g("count"), 0, 16), 12, count=9)
    f.guard(f.all(f.in_range(g(f"bit_{i}"), 0, 1) for i in range(16)), 13, count=9)
    padding = []
    for i in range(16):
        active = f.cmp("lt", f.const(i), g("count"))
        zero = f.cmp("eq", g(f"bit_{i}"), f.const(0))
        padding.append(f.op("bool.or", (active, zero), "bool"))
    f.guard(f.all(padding), 14, count=9)
    for b in range(5):
        f.put(f"P_{b}", f.const(1))
    f.put("den", f.const(1))
    f.put("first", f.const(17))
    f.put("sum", f.const(5))
    base = f.calc("mul", f.const(100), f.calc("mul", g("trial"), f.calc("add", g("trial"), f.const(1))))
    f.put("threshold", base)
    for i in range(16):
        active = f.cmp("lt", f.const(i), g("count"))
        positive = f.cmp("eq", g(f"bit_{i}"), f.const(1))
        for b in range(5):
            factor = f.op("select", (positive, f.const(4+b), f.const(4-b)))
            product = f.calc("mul", g(f"P_{b}"), factor)
            f.put(f"P_{b}", f.op("select", (active, product, g(f"P_{b}"))))
        newden = f.calc("mul", g("den"), f.const(4))
        f.put("den", f.op("select", (active, newden, g("den"))))
        total = g("P_0")
        for b in range(1,5):
            total = f.calc("add", total, g(f"P_{b}"))
        f.put("sum", total)
        f.put("threshold", f.calc("mul", base, g("den")))
        hit = f.all((active, f.cmp("eq", g("first"), f.const(17)), f.cmp("ge", total, g("threshold"))))
        f.put("first", f.op("select", (hit, f.const(i+1), g("first"))))
    ever = f.op("select", (f.cmp("lt", g("first"), f.const(17)), f.const(1), f.const(0)))
    now = f.op("select", (f.cmp("ge", g("sum"), g("threshold")), f.const(1), f.const(0)))
    f.finish((f.const(0), g("trial"), g("count"), g("first"), g("sum"),
              f.calc("mul", f.const(5), g("den")), g("threshold"), ever, now))
    return f.document

def wrapper_function():
    f = Function("hepta_pouw_anytime16",
                 (("input", "readbuf"), ("output", "mutbuf")),
                 ("u32",), ("read", "write", "trap"))
    size = f.op("buffer.len", (f.get("input"),), "usize")
    f.guard(f.cmp("eq", size, f.const(152, "usize")), 40, count=1, typ="u32")
    size = f.op("buffer.len", (f.get("output"),), "usize")
    f.guard(f.cmp("eq", size, f.const(72, "usize")), 41, count=1, typ="u32")
    arguments = []
    for index, _ in enumerate(FIELDS):
        word = f.op("buffer.load.u64.le",
                    (f.get("input"), f.const(8 * index, "usize")), "u64")
        arguments.append(f.op("int.cast", (word,), "i64", {"mode": "wrap"}))
    results = f.op("call", arguments, ("i64",) * len(OUTPUTS),
                   {"function": "pouw_anytime16"})
    status = f.op("int.cast", (results[0],), "u32", {"mode": "checked"})
    f.current["term"] = {
        "op": "branch", "cond": f.cmp("eq", results[0], f.const(0)),
        "then": {"target": "write_candidate", "args": [f.get("output"), *results]},
        "else": {"target": "return_status", "args": [status]}}
    parameters = [{"name": "out_bytes", "type": "mutbuf"}]
    parameters += [{"name": "r" + str(i), "type": "i64"} for i in range(len(OUTPUTS))]
    f.current = {"id": "write_candidate", "params": parameters, "ops": []}
    f.document["blocks"].append(f.current)
    for index in range(len(OUTPUTS)):
        word = f.op("int.cast", ("r" + str(index),), "u64", {"mode": "wrap"})
        f.op("buffer.store.u64.le",
             ("out_bytes", f.const(8 * index, "usize"), word), None)
    f.finish((f.op("int.cast", ("r0",), "u32", {"mode": "checked"}),))
    f.document["blocks"].append({
        "id": "return_status",
        "params": [{"name": "core_status", "type": "u32"}],
        "ops": [], "term": {"op": "ret", "values": ["core_status"]}})
    return f.document


def main():
    root = Path(__file__).resolve().parent
    document = {"schema": "hepta.hia.program.v9",
                "module": "hepta_pouw_anytime16_exact_v1",
                "functions": [merge_function(), wrapper_function()]}
    outputs = {"pouw_anytime16.core.json": json.dumps(document, indent=2) + "\n",
               "pouw_anytime16.hepta": render(document)}
    files = []
    for name, content in outputs.items():
        raw = content.encode("utf-8")
        with (root / name).open("xb") as handle:
            handle.write(raw)
        files.append({"path": name, "bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest(),
                      "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode()
                                               + b"\0" + raw).hexdigest()})
    receipt = {"schema": "hepta.hia.pouw-anytime16.source-authoring.v1",
               "functions": len(document["functions"]),
               "blocks": sum(len(fn["blocks"]) for fn in document["functions"]),
               "operations": sum(len(b["ops"]) for fn in document["functions"]
                                 for b in fn["blocks"]),
               "horizon": 16, "input_i64_words": 19, "output_i64_words": 9,
               "files": files, "compiler_invocations": 0, "vm_calls": 0,
               "native_calls": 0, "reference_invocations": 0,
               "posterior_inferences": 0, "model_fits": 0, "adoptions": 0}
    with (root / "SOURCE_AUTHORING_RECEIPT.json").open("x") as handle:
        json.dump(receipt, handle, sort_keys=True, indent=2)
        handle.write("\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
