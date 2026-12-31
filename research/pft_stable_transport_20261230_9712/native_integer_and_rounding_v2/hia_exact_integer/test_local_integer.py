"""Independent bounded local oracle controls; this is not the HIA verifier."""
from itertools import product
from pathlib import Path
import hashlib
import json
import random
import resource
import time

ROOT = Path(__file__).resolve().parent


def load(name):
    return json.loads((ROOT / name).read_text())


def width(typ):
    return int(typ[1:])


def execute(program, name, args):
    f = next(x for x in program["functions"] if x["name"] == name)
    if len(args) != len(f["params"]):
        raise ValueError("argument count")
    env = {}
    for p, x in zip(f["params"], args):
        if type(x) is not int or not 0 <= x < (1 << width(p["type"])):
            raise ValueError("typed input")
        env[p["name"]] = x
    for op in f["blocks"][0]["ops"]:
        x = [env[n] for n in op["args"]]
        code, typ = op["op"], op["out"][0]["type"]
        mask = None if typ == "bool" else (1 << width(typ))-1
        if code == "const": y = op["attrs"]["value"]
        elif code == "int.cast":
            assert op["attrs"]["mode"] == "wrap"
            y = x[0] & mask
        elif code == "int.mul.wrap": y = (x[0]*x[1]) & mask
        elif code == "int.add.wrap": y = (x[0]+x[1]) & mask
        elif code == "int.shr.checked":
            assert 0 <= x[1] < width(typ)
            y = x[0] >> x[1]
        elif code == "bit.and": y = x[0] & x[1]
        elif code == "compare.eq": y = x[0] == x[1]
        elif code == "compare.lt": y = x[0] < x[1]
        elif code == "bool.and": y = x[0] and x[1]
        elif code == "bool.or": y = x[0] or x[1]
        elif code == "select": y = x[1] if x[0] else x[2]
        elif code == "call": y = execute(program, op["attrs"]["function"], x)
        else: raise AssertionError(code)
        env[op["out"][0]["name"]] = y
    return env[f["blocks"][0]["term"]["values"][0]]


def identity(name):
    data = (ROOT / name).read_bytes()
    return {"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def oracle(z):
    a, b, c, d = z
    return 0 if a*b < c*d else 1 if a*b == c*d else 2


def main():
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    names = ["build_sources.py", "test_local_integer.py", "COMPARE_U32_PRODUCTS.core.json",
             "COMPARE_U64_PRODUCTS_PROPOSAL.core.json", "WORKLOAD_U32_V1.json"]
    before = [identity(n) for n in names]
    p32, p64 = load(names[2]), load(names[3])
    rng = random.Random(20261231971240)
    counts = {}
    for bits, p in [(32, p32), (64, p64)]:
        m = (1 << bits)-1
        edges = [0, 1, 2, (1 << (bits//2))-1, 1 << (bits//2),
                 (1 << (bits-1))-1, 1 << (bits-1), m-1, m]
        cases = list(product(edges, repeat=4))
        cases += [tuple(rng.getrandbits(bits) for _ in range(4)) for _ in range(128)]
        for z in cases:
            assert execute(p, f"compare_u{bits}_products", z) == oracle(z), (bits, z)
        counts[f"u{bits}_comparison_cases"] = len(cases)
    for x, y in product([0, 1, (1 << 32)-1, 1 << 32, (1 << 63), (1 << 64)-1], repeat=2):
        assert execute(p64, "multiply_high_u64", [x, y]) == (x*y) >> 64
    counts["u64_high_only_cases"] = 36
    for z in load("WORKLOAD_U32_V1.json")["cases"]:
        assert execute(p32, z["function"], z["arguments"]) == z["expected"]["values"][0]
    counts["frozen_native_workload_local_cases"] = 96
    rejected = 0
    for z in [(-1, 0, 0, 0), (1 << 32, 0, 0, 0), (True, 0, 0, 0), (0, 0, 0)]:
        try: execute(p32, "compare_u32_products", z)
        except ValueError: rejected += 1
    assert rejected == 4
    assert ((1 << 16)*(1 << 16)) & ((1 << 32)-1) == 0
    assert oracle((1 << 16, 1 << 16, 0, 0)) == 2
    # Exact, independent hand-computable schoolbook carry boundary.
    B = 1 << 32
    assert (B-1)**2 < B*B and (B-1)**2+(B-2) < B*B
    assert (B-1)**2+(B-1) < B*B
    assert (B-1)**2+(B-2)+(B-1) == B*B-2
    assert execute(p64, "multiply_high_u64", [B*B-1, B*B-1]) == B*B-2
    after = [identity(n) for n in names]
    assert after == before
    result = {"status": "passed", "counts": counts, "invalid_inputs_rejected": rejected,
              "source_before": before, "source_after": after,
              "wall_ns": time.monotonic_ns()-start, "process_cpu_ns": time.process_time_ns()-cpu,
              "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "scope": "local Python opcode interpreter against unbounded-integer oracle; not HIA admission or native execution",
              "native_calls": 0, "models": 0, "npz_loads": 0}
    with (ROOT / "LOCAL_CONTROL_RESULTS_V1.json").open("x") as f:
        json.dump(result, f, indent=2); f.write("\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
