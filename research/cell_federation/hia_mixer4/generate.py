"""Generate the frozen integer mixer Core and deterministic functional workload."""
from copy import deepcopy
import hashlib
import itertools
import json
from pathlib import Path
import random

Q = 1 << 24
U32 = (1 << 32) - 1
U64 = (1 << 64) - 1
ROOT = Path(__file__).resolve().parent

def pack(pair):
    if type(pair) is not tuple or len(pair) != 2 or any(type(x) is not int or not 0 <= x <= U32 for x in pair):
        raise ValueError("two exact unsigned 32-bit words required")
    return pair[0] | (pair[1] << 32)

def reference(arguments):
    if type(arguments) is not tuple or len(arguments) != 4 or any(type(x) is not int or not 0 <= x <= U64 for x in arguments):
        raise ValueError("four exact unsigned ABI words required")
    words = tuple(v for arg in arguments for v in (arg & U32, arg >> 32))
    weights, states = words[:4], words[4:]
    if any(x > Q for x in words) or sum(weights) != Q:
        return {"status": "trapped"}
    answer = (sum(w*x for w, x in zip(weights, states)) + Q//2)//Q
    assert 0 <= answer <= Q
    return {"status": "returned", "values": [answer]}

def core():
    names = ("weights01", "weights23", "states01", "states23")
    params = [{"name": name, "type": "u64"} for name in names]
    ops = []
    def op(kind, args, out, attrs=None):
        ops.append({"op": kind, "args": list(args), "out": [{"name": out, "type": "u64"}],
                    "attrs": {} if attrs is None else attrs})
    for name, value in (("Q", Q), ("half", Q//2), ("shift24", 24), ("shift32", 32), ("mask32", U32)):
        op("const", (), name, {"value": value})
    for name, pair in zip(names, (("w0", "w1"), ("w2", "w3"), ("x0", "x1"), ("x2", "x3"))):
        op("bit.and", (name, "mask32"), pair[0])
        op("int.shr.checked", (name, "shift32"), pair[1])
    for name in ("w0", "w1", "w2", "w3", "x0", "x1", "x2", "x3"):
        op("int.sub.checked", ("Q", name), "guard_"+name)
    op("int.add.checked", ("w0", "w1"), "w01")
    op("int.add.checked", ("w2", "w3"), "w23")
    op("int.add.checked", ("w01", "w23"), "mass")
    op("int.sub.checked", ("Q", "mass"), "guard_mass_upper")
    op("int.sub.checked", ("mass", "Q"), "guard_mass_lower")
    for j in range(4):
        op("int.mul.checked", ("w"+str(j), "x"+str(j)), "p"+str(j))
    op("int.add.checked", ("p0", "p1"), "p01")
    op("int.add.checked", ("p2", "p3"), "p23")
    op("int.add.checked", ("p01", "p23"), "numerator")
    op("int.add.checked", ("numerator", "half"), "rounded")
    op("int.shr.checked", ("rounded", "shift24"), "answer")
    assert len(ops) == 35
    return {"schema": "hepta.hia.program.v8", "module": "hepta_peer_mixer4_q24_v1",
            "functions": [{"name": "mix4_q24", "params": params, "returns": ["u64"],
                           "effects": ["trap"], "entry": "entry",
                           "blocks": [{"id": "entry", "params": deepcopy(params), "ops": ops,
                                       "term": {"op": "ret", "values": ["answer"]}}]}]}

def cases():
    result, index = [], []
    def add(label, weights, states):
        arguments = tuple(pack(tuple(v[i:i+2])) for v in (weights, states) for i in (0, 2))
        expected = reference(arguments)
        result.append({"function": "mix4_q24", "arguments": list(arguments), "expected": expected})
        index.append({"index": len(result)-1, "label": label, "expected": expected})
    rows = [tuple(Q if j == i else 0 for j in range(4)) for i in range(4)]
    rows.append((Q//4,)*4)
    for i, weights in enumerate(rows):
        for j, states in enumerate(itertools.product((0, Q), repeat=4)):
            add(f"row-{i}-vertex-{j}", weights, states)
    add("exact-half-one", (Q-4096, 4096, 0, 0), (0, 2048, 0, 0))
    add("exact-half-three", (Q-4096, 4096, 0, 0), (0, 6144, 0, 0))
    rng = random.Random(3971)
    for i in range(128):
        cuts = [0, *sorted(rng.randrange(Q+1) for _ in range(3)), Q]
        weights = tuple(cuts[j+1]-cuts[j] for j in range(4))
        states = tuple(rng.randrange(Q+1) for _ in range(4))
        add(f"seeded-valid-{i}", weights, states)
    add("row-mass-low", (Q-1, 0, 0, 0), (0,)*4)
    add("row-mass-high", (Q, 1, 0, 0), (0,)*4)
    for value in (Q+1, U32):
        for j in range(4):
            weights = [0]*4
            weights[j] = value
            add(f"invalid-weight-{value}-{j}", tuple(weights), (0,)*4)
            states = [0]*4
            states[j] = value
            add(f"invalid-state-{value}-{j}", (Q, 0, 0, 0), tuple(states))
    assert len(result) == 228
    assert sum(row["expected"]["status"] == "trapped" for row in result) == 18
    assert result[80]["expected"] == {"status": "returned", "values": [1]}
    assert result[81]["expected"] == {"status": "returned", "values": [2]}
    return result, index

def main():
    work, index = cases()
    documents = {
        "mixer4.core.json": core(),
        "WORKLOAD.json": {"schema": "hepta.hia.agent.workload.v1", "cases": work,
                          "warmup_iterations": 1, "repetitions": 3},
        "CASE_INDEX.json": index,
        "OBJECTIVE.json": {"schema": "hepta.hia.agent.objective.v1", "metric": "latency_ns",
                           "required_claims": ["core_admission", "encoding_check", "lowering_refinement"],
                           "allow_unchanged": True, "min_improvement_ratio": 0,
                           "require_net_benefit": False},
        "COST_POLICY.json": {"schema": "hepta.hia.agent.cost-policy.v1",
                             "external_costs": {"model_tokens": None, "model_wall_ns": None,
                                                "discovery_wall_ns": None},
                             "external_costs_complete": False, "expected_invocations": "912"},
    }
    files = {}
    for name, value in documents.items():
        raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
        with (ROOT/name).open("xb") as stream:
            stream.write(raw)
        files[name] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    print(json.dumps({"source_files": files, "operations": 35, "cases": 228,
                      "native_executed": False, "native_refinement_proved": False,
                      "performance_measured": False}, sort_keys=True))

if __name__ == "__main__":
    main()
