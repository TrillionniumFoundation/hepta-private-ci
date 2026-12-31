"""Two-layer shared Stem and its binary transition children. CPU, no training."""
import argparse
from dataclasses import replace
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

import numpy as np


HERE = Path(__file__).resolve().parent
PANEL = "f41869f7cde13320b148bc2352322cc6d2b0490df18382904f02a0f7629d2825"
HELPER = "f31fff031934a25b5ece6665c929d73e5bdad26c17beafe00a92d5c06fd01c64"
DRAFT = "a630da7566b5152bb6a2060014c3080529556114f4147d33c49974344fd80e3bf"
D, N, G = 96, 43, 3/16
HEADS = (0, 4, 24)
SLOTS = [j for j in range(8, D) if j % 4 >= 2]


def check(ok, what):
    if not ok:
        raise ValueError(what)


def pinned(path, digest):
    raw = path.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == digest, str(path))
    return raw


def module(name, digest):
    path = HERE/name
    pinned(path, digest)
    info = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(info)
    info.loader.exec_module(mod)
    return mod


def build(base, tau, gain=4096):
    """Create an empty role. This up-front provisioning is outside the per-edit budget."""
    from tools.hcsn.direct_stem_20261227.upstream.config import parameter_manifest
    cfg = replace(base.config, width=D, layers=2, residual_scale=1.)
    core = {s["name"]: np.zeros(s["shape"], dtype="<f4") for s in parameter_manifest(cfg)
            if not s["name"].startswith("heads.")}
    for key in ("input_projection.weight", "input_projection.bias"):
        core[key][:] = np.concatenate([base.core[key]]*(D//4), axis=0)
    core["input_projection.weight"][7, 31] = 1.
    for layer in (0, 1):
        core[f"blocks.{layer}.drive.bias"].fill(2.)
        core[f"blocks.{layer}.time.bias"].fill(-3.75)
    for key in ("drive.weight", "drive.bias", "time.bias", "out.weight"):
        name = "blocks.0."+key
        if key.endswith(".weight"):
            core[name][:4, :4] = base.core[name]
        else:
            core[name][:4] = base.core[name]
    core["blocks.0.out.weight"][6, 4] = 1.
    check(len(tau) == len(SLOTS) == N+1, "gate bank")
    for j, (q, pos) in enumerate(zip(tau, SLOTS)):
        for k, sign in ((2*j, 1), (2*j+1, -1)):
            core["blocks.1.gate.weight"][k, [1, 6, 7]] = (-gain*q, gain, gain*sign)
            core["blocks.1.out.weight"][pos, k] = sign
    readout = np.zeros((28, D+7), dtype="<f4")
    check(not np.any(base.readout[:, 4:]), "unexpected old memory or intercept head")
    check(not any(np.any(base.readout[k:k+2]) for k in HEADS), "role collision")
    readout[:, :4] = base.readout[:, :4]
    return type(base)(cfg, core, readout, base.rates, base.memory_weights,
                      backend="numpy", parent=base.identity, encoder="binary-role31-v1",
                      contract="pf-divide-v1")


def divide(mother, y):
    """Independent, immutable same-core edit. y is consumed only here."""
    check(1 <= len(y) <= N and all(type(v) is int and v in (-1, 1) for v in y), "target")
    last, prev = 1, 0
    increments = []
    for bit in y:
        step = bit*last
        increments.append(step-prev)
        last, prev = bit, step
    increments += [-prev]+[0]*(N-len(y))
    change = np.asarray(increments)*G
    table = mother.readout.copy()
    for j in HEADS:
        table[j, SLOTS] = -change
        table[j+1, SLOTS] = change
    child = mother.replace_readout(table)
    check(child.parent == mother.identity and child.core_id == mother.core_id, "lineage")
    check(float(np.linalg.norm(table.astype(float)-mother.readout)) <= 12, "budget")
    return child


def signal(s):
    check(type(s) is int and s in (-1, 1), "private role input")
    x = np.zeros(32)
    x[31] = s
    return x


def classify(y):
    delta = [float(y[k+1]-y[k]) for k in HEADS]
    check(len(set(delta)) == 1, "copies")
    s = delta[0]
    if abs(s) <= .0625:
        return 0, s
    check(abs(s) >= .25, "ambiguous duration")
    return 1 if s > 0 else -1, s


def generate(child, seed=1, invert=()):
    """No target or target length input. The fixed watchdog covers the longest stream."""
    s, state = seed, child.initial()
    out, gaps = [], []
    for j in range(N+1):
        if j in invert:
            s = -s
        y, state, _ = child.step(signal(s), state)
        s, gap = classify(y)
        if not s:
            return out, min(gaps, default=0.), abs(gap)
        out.append(s)
        gaps.append(abs(gap))
    raise ValueError("no autonomous stop")


def decode(model):
    a = model.readout[1, SLOTS].astype(float)/G
    check(np.array_equal(a, a.astype(int)), "dyadic increments")
    return a.astype(int).tolist()


def hia_control(root, tau):
    """Independent hard comparison from Q16 clock, signed input and *stored* increments."""
    sys.path.insert(0, str(root.resolve()))
    from hepta.hia_program import SCHEMA_V9, verify_program
    d = module("hia_draft.py", DRAFT)
    names = ["clock", "role"]+["d"+str(j) for j in range(N+1)]
    typed = [d._typed(n) for n in names]
    b = d._Builder("u")
    k, eq, mux = b.k, b.eq, b.mux
    good = b.all(b.range_ok("clock", 65536), b.either(eq("role", k(0)), eq("role", k(2))),
                 *(b.range_ok(v, 4) for v in names[2:]))
    branch = dict(op="branch", cond=good, then=dict(target="compute", args=names))
    branch["else"] = dict(target="bad", args=[])
    blocks = [dict(id="entry", params=typed, ops=b.ops, term=branch)]
    fields = ["x"+str(i) for i in range(len(names))]
    b = d._Builder("v")
    k, eq, mux = b.k, b.eq, b.mux
    value = total = k(0)
    good = eq(total, k(0))
    for j, x in enumerate(fields[2:]):
        a = b.emit("int.sub.checked", x, k(2))
        last, total = total, b.add(total, a)
        bounded = b.range_ok(b.add(total, k(1)), 2)
        nz = b.either(eq(total, k(-1)), eq(total, k(1)))
        valid = b.either(b.either(eq(last, k(-1)), eq(last, k(1))), eq(total, k(0))) if j else nz
        good = b.all(good, bounded, valid)
        passed = b.emit("compare.ge", fields[0], k(round(65536*(tau[j]-1))))
        value = b.add(value, mux(passed, a, k(0)))
    good = b.all(good, eq(total, k(0)))
    sign = mux(eq(fields[1], k(2)), value, b.emit("int.sub.checked", k(0), value))
    blocks.append(dict(id="compute", params=list(map(d._typed, fields)), ops=b.ops,
                       term=dict(op="ret", values=[mux(good, sign, k(9))])))
    blocks.append(dict(id="bad", params=[], ops=[], term=dict(op="trap", code="bounds")))
    fun = dict(name="transition", params=typed, returns=["i64"], effects=["trap"],
               entry="entry", blocks=blocks)
    program = verify_program(dict(schema=SCHEMA_V9, module="pf_divide",
                                  exports=["transition"], functions=[fun]))

    def invoke(c, s, increments):
        r = d._execute(program, "transition", [round(float(c)*65536), s+1]+[x+2 for x in increments])
        return r["values"][0], r["steps"]
    return invoke


def run(name, base, prior, data, ops, vm):
    check(base.identity == prior["identity"], "identity")
    mother = build(base, data["tau"])
    old = [1]+prior["targets"]+[0]
    legacy = ops.original_track(base, lambda y: float(y[9]-y[8]), old)
    first, initial = mother.initial(), base.initial()
    memory_shift = 0.
    for x in old:
        u, initial, _ = base.step(ops.signal(x), initial)
        v, first, _ = mother.step(ops.signal(x), first)
        check(u.tobytes() == v.tobytes(), "old output")
        for k in ("boundary", "ready"):
            check(getattr(initial, k)[0].tobytes() == getattr(first, k)[0, :4].tobytes(), "old slots")
        memory_shift = max(memory_shift, float(np.max(np.abs(initial.memory-first.memory))))
    bad = False
    try:
        mother.step(signal(1), base.initial())
    except ValueError:
        bad = True
    check(bad, "foreign state accepted")
    results, runs, calls, steps = [], {}, 0, 0
    time0 = time.perf_counter()
    for a in data["arms"]:
        child = divide(mother, a["y"])
        runs[a["id"]] = child
        check(decode(child) == a["d"], "F32 program")
        norm = float(np.linalg.norm(child.readout.astype(float)-mother.readout))
        check(abs(norm-a["norm"]) < 1e-10, "F32 cost")
        emitted, gap, eos = generate(child)
        check(emitted == a["y"] and gap >= .25 and eos <= .0625, "autonomous replay")
        legacy_h, legacy_y, _ = ops.original_track(child, lambda y: float(y[9]-y[8]), old)
        check(legacy_y.tobytes() == legacy[1].tobytes(), "legacy 28 heads")
        check(legacy_h[:, :4].tobytes() == legacy[0][:, :4].tobytes(), "legacy residual")
        state, m = child.initial(), np.cumsum(a["d"])
        err = 0.
        increments = decode(child)
        for j in range(N+1):
            for bit in (-1, 1):
                scores, nxt, h = child.step(signal(bit), state)
                s, _ = classify(scores)
                check(s == bit*m[j], "intervention")
                err = max(err, abs(float(h[6])-data["time"][j+1]))
                if vm is not None and a["id"] == "alternating" and name == "fast":
                    value, cost = vm(h[6], bit, increments)
                    check(value == s, "VM hard threshold")
                    calls += 1
                    steps += cost
            state = nxt
        check(err < 2**-40, "clock")
        results.append(dict(arm=a["id"], identity=child.identity, norm=norm, gap=gap,
                            leak=eos, clockPeak=err))
    first, second = runs["alternating"], runs["opposite"]
    sibling = divide(first, next(a["y"] for a in data["arms"] if a["id"] == "opposite"))
    check(sibling.identity == second.identity, "path independence")
    jump = float(np.linalg.norm(first.readout.astype(float)-second.readout))
    check(abs(jump-data["results"]["jump"]) < 1e-10, "counterphase")
    saved = first.readout.tobytes()
    rolled = sibling.replace_readout(np.frombuffer(saved, dtype="<f4").reshape(28, D+7))
    check(rolled.identity == first.identity and rolled.parent == sibling.identity, "rollback")
    check(rolled.readout.tobytes() == saved == first.readout.tobytes(), "bytes")
    branch = first.initial()
    for _ in range(20):
        _, branch, _ = first.step(signal(1), branch)
    origin = branch.boundary.tobytes()
    l, sl, _ = first.step(signal(1), branch)
    r, sr, _ = sibling.step(signal(1), branch)
    check(classify(l)[0] == -classify(r)[0] != 0, "fork")
    check(sl.boundary.tobytes() == sr.boundary.tobytes() and origin == branch.boundary.tobytes(), "frozen state")
    newer = divide(runs["constant"], next(a["y"] for a in data["arms"] if a["id"] == "pulse"))
    check(newer.identity == runs["pulse"].identity, "local change")
    changes = int(np.count_nonzero(newer.readout != runs["constant"].readout))
    check(changes == 6*data["results"]["local"], "locality")
    # Stale clock: same-core state describes another episode, so it is not a valid cold restart.
    stale = runs["constant"].initial()
    for _ in range(N+1):
        _, stale, _ = runs["constant"].step(signal(1), stale)
    cold, _, _ = first.step(signal(1))
    wrong, _, _ = first.step(signal(1), stale)
    check(classify(cold)[0] == 1 and classify(wrong)[0] == 0, "stale control")
    for _ in range(20):
        wrong, stale, _ = first.step(signal(1), stale)
        check(classify(wrong)[0] == 0, "absorbing EOS")
    if vm is not None and name == "fast":
        check(vm(.5, 1, [0]*(N+1))[0] == 9, "empty program")
        check(vm(.5, -1, [1, -1, -1, 1]+[0]*(N-3))[0] == 9, "revived program")
    provision = float(np.sqrt(sum(float(np.sum(v.astype(float)**2)) for v in mother.core.values())))
    return dict(name=name, parent=base.identity, template=mother.identity, core=mother.core_id,
                normCore=provision, elapsedS=time.perf_counter()-time0, oldReplays=len(results),
                peakThetaDifference=memory_shift, sameCoreFork=True, oldStateRejected=True,
                staleStops=True, siblingJump=jump, localEdits=changes, rollback=True,
                vmValidCalls=calls, vmValidSteps=steps, records=results)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("--hia", type=Path)
    args = cli.parse_args()
    data = json.loads(pinned(HERE/"pf_divide.json", PANEL))
    prior = json.loads(pinned(HERE/"pf_complete.json", data["archive"]))
    ops = module("pf_complete_physical.py", HELPER)
    parents, _ = ops.pull(args.root, False)
    vm = hia_control(args.hia, data["tau"]) if args.hia else None
    detail = [run(n, parents[n], prior["profiles"][n], data, ops, vm) for n in ("fast","slow")]
    records = [r for g in detail for r in g["records"]]
    print(json.dumps(dict(panel=PANEL, python=sys.version, numpy=np.__version__, hia=vm is not None,
                          cases=len(records), operatorQueries=2*len(records)*(N+1),
                          legacyVectors=13*len(records), minimumGap=min(r["gap"] for r in records),
                          stopPeak=max(r["leak"] for r in records),
                          clockPeak=max(r["clockPeak"] for r in records), details=detail),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
