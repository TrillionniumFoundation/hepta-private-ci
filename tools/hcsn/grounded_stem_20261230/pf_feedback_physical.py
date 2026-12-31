"""CPU/HIA replay for a frozen one-scalar feedback experiment."""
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
HELPER = "f31fff031934a25b5ece6665c929d73e5bdad26c17beafe00a92d5c06fd01c64"
DRAFT = "630da7566b5152bb6a2060014c3080529556114f4147d33c49974344fd80e3bf"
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


def build(parent):
    from tools.hcsn.direct_stem_20261227.upstream.config import parameter_manifest
    cfg = replace(parent.config, width=16, layers=1, residual_scale=1.)
    core = {s["name"]: np.zeros(s["shape"], dtype="<f4") for s in parameter_manifest(cfg)
            if not s["name"].startswith("heads.")}
    for key in ("input_projection.weight", "input_projection.bias"):
        core[key][:] = np.concatenate([parent.core[key]]*4, axis=0)
    core["input_projection.weight"][[6, 7, 10, 11], [28, 29, 30, 31]] = 1.
    for name in core:
        if name.startswith("blocks.0."):
            a = parent.core[name]
            if a.ndim == 2:
                core[name][:4, :4] = a
            else:
                core[name][:4] = a
    core["blocks.0.drive.bias"][4:] = 2.
    j = 4
    for p in (-1, 1):
        for t in (0, 2):
            for s in (-1, 1):
                core["blocks.0.gate.weight"][j, [6, 7, 10, 11, 1]] = (
                    12*s, 12*s*p, 12*s, 24*p, -12*(2+t))
                core["blocks.0.out.weight"][14+t//2, j] = s
                j += 1
    readout = np.zeros((28, 23), dtype="<f4")
    check(not np.any(parent.readout[:, 4:]) and not np.any(parent.readout[[0, 1, 4, 5]]), "legacy heads")
    readout[:, :4] = parent.readout[:, :4]
    base = type(parent)(cfg, core, readout, parent.rates, parent.memory_weights,
                        backend="numpy", parent=parent.identity, encoder="signed-composition-v1",
                        contract="pf-feedback-v1")
    pair = np.array([[.25, 0.], [-.25, .5]], dtype="<f4")
    children = []
    for role in (0, 1):
        w = readout.copy()
        w[[1, 5], 14:16] = pair[::1-2*role]
        w[[0, 4], 14:16] = -w[[1, 5], 14:16]
        child = base.replace_readout(w)
        check(child.parent == base.identity and child.core_id == base.core_id, "split")
        check(float(np.sum((w-readout)**2)) == .75, "birth")
        children.append(child)
    check(float(np.sum((children[0].readout-children[1].readout)**2)) == 2., "role change")
    return base, children


def episode(seed, n, role):
    mask = (1 << 32)-1
    z = (int(seed[:8], 16)^n^((role+1)*0x9e3779b9)) & mask or 1

    def bit():
        nonlocal z
        z ^= (z << 13) & mask
        z ^= z >> 17
        z ^= (z << 5) & mask
        return 1 if z >> 31 else -1

    for j in range(n):
        a, b, m = bit(), bit(), bit()
        if role < 2:
            m = -1 if role else 1
        if role == 0 and j < n//2:
            a, b = 1, -1 if j else 1
        if role == 1 and j < n//2:
            a, b = -1, -1 if j else 1
        r = int(role == 3 or role == 4 and n//3 <= j < 2*n//3)
        yield a, b, m, r


def check_state(ref, st, before, after, old=False):
    check(ref.boundary[0].tobytes() == st.boundary[0, :4].tobytes(), "boundary")
    check(ref.ready[0].tobytes() == st.ready[0, :4].tobytes(), "ready")
    check(ref.memory.tobytes() == st.memory.tobytes(), "theta")
    check((ref.cursor, ref.physical_time) == (st.cursor, st.physical_time), "times")
    if old:
        check(before.tobytes() == after.tobytes(), "28 outputs")
    else:
        keep = [i for i in range(28) if i not in (0, 1, 4, 5)]
        check(before[keep].tobytes() == after[keep].tobytes(), "24 outputs")


def compile_vm(root):
    sys.path.insert(0, str(root.resolve()))
    from hepta.hia_program import SCHEMA_V9, verify_program
    d = module("hia_draft.py", DRAFT)
    b = d._Builder("u")
    k = b.k
    valid = b.all(*(b.range_ok(x, 1) for x in ("a", "b", "m", "role")),
                  b.range_ok("q", 131072),
                  b.either(b.emit("compare.ge", k(45056), "q"),
                           b.emit("compare.ge", "q", k(86016))))
    names = ["a", "b", "m", "role", "q"]
    params = list(map(d._typed, names))
    branch = dict(op="branch", cond=valid, then=dict(target="go", args=names))
    branch["else"] = dict(target="bad", args=[])
    blocks = [dict(id="entry", params=params, ops=b.ops, term=branch)]
    b = d._Builder("v")
    k, add, mux = b.k, b.add, b.mux
    sub = lambda x, y: b.emit("int.sub.checked", x, y)
    choose = lambda v: mux(b.eq(v, k(1)), k(65536), k(-65536))
    signed = [choose("xa"), choose("xb"), sub("xq", k(65536)), choose("xm"), k(65536)]
    out = [k(0), k(0)]
    for p in (-1, 1):
        for j in range(2):
            for s in (-1, 1):
                z = k(0)
                for value, factor in zip(signed, (s, s*p, s, 2*p, -2-2*j)):
                    z = add(z, b.emit("int.mul.checked", value, k(factor)))
                positive = b.emit("compare.gt", z, k(0))
                out[j] = add(out[j], mux(positive, k(s), k(0)))
    high, extreme = out
    low = sub(add(extreme, extreme), high)
    swap = b.eq("xr", k(1))
    values = [mux(swap, low, high), mux(swap, high, low)]
    blocks.append(dict(id="go", params=list(map(d._typed, ["xa", "xb", "xm", "xr", "xq"])),
                       ops=b.ops, term=dict(op="ret", values=values)))
    blocks.append(dict(id="bad", params=[], ops=[], term=dict(op="trap", code="bounds")))
    fn = dict(name="judge", params=params, returns=["i64", "i64"], effects=["trap"],
              entry="entry", blocks=blocks)
    program = verify_program(dict(schema=SCHEMA_V9, module="pf_feedback",
                                  exports=["judge"], functions=[fn]))

    def invoke(a, b, m, r, c):
        args = [int(v == 1) for v in (a, b, m)]+[r, round(65536*c)+65536]
        receipt = d._execute(program, "judge", args)
        return tuple(receipt["values"]), receipt["steps"]
    return invoke


def truth(a, b, m, r, v):
    k = int(a > 0)+int(b == m)+int(v > 0)
    digits = (2*(k//2)-1, 2*(k % 2)-1)
    return digits[::-1] if r else digits


def selftest_vm(vm):
    from itertools import product
    calls = steps = 0
    for a, b, m, r, c in product((-1, 1), (-1, 1), (-1, 1), (0, 1), (-1., -5/16, 5/16, 1.)):
        got, t = vm(a, b, m, r, c)
        check(got == truth(a, b, m, r, c), "VM boundary")
        calls += 1
        steps += t
    return dict(calls=calls, steps=steps)


def score(parent, arms, seed, n, role, vm):
    history = list(episode(seed, n, role))
    carry, state, ref = (1 if role == 1 else -1), None, None
    x, neutral = np.zeros(32), np.zeros(32)
    observations = []
    start = time.perf_counter()
    legacy = 0
    for j, (a, b, m, r) in enumerate(history):
        elapsed = (1., 0., .125, 7.)[j % 4]
        before, ref, _ = parent.step(neutral, ref, elapsed=elapsed)
        x[28:] = a, b, carry, m
        after, state, _ = arms[r].step(x, state, elapsed=elapsed)
        check_state(ref, state, before, after)
        value, other = float(after[1]-after[0]), float(after[5]-after[4])
        observations.append((carry, value, other))
        carry = value
        if (j+1) % 31 == 0 or j == n-1:
            old = neutral.copy()
            old[0] = (-1, 0, 1)[legacy % 3]
            before, ref, _ = parent.step(old, ref, elapsed=.5)
            after, state, _ = arms[1-r].step(old, state, elapsed=.5)
            check_state(ref, state, before, after, True)
            legacy += 1
    seconds = time.perf_counter()-start
    calls = steps = bad = unsafe = 0
    min_score, min_feed, max_feed = 1., 1., 0.
    expected = 1 if role == 1 else -1
    for (a, b, m, r), (prev, out, low) in zip(history, observations):
        want = truth(a, b, m, r, expected)
        expected = want[0]
        got = (int(np.sign(out)), int(np.sign(low)))
        bad += int(got != want)
        unsafe += int(not (5/16 <= abs(out) <= 1 and .25 <= abs(low) <= 1))
        min_score = min(min_score, abs(low), abs(out))
        min_feed = min(min_feed, abs(out))
        max_feed = max(max_feed, abs(out))
        if vm:
            prediction, cost = vm(a, b, m, r, prev)
            check(prediction == got, "physical-vm")
            steps += cost
            calls += 1
    return dict(n=n, role=role, bad=bad, unsafe=unsafe, minScore=min_score, minFeed=min_feed,
                maxFeed=max_feed, thetaComparisons=n+legacy, legacy=legacy, calls=calls,
                vmSteps=steps, seconds=seconds)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("seed", help="full first freeze SHA or dev")
    cli.add_argument("--hia", type=Path)
    args = cli.parse_args()
    dev = args.seed == "dev"
    seed = "12345678" if dev else args.seed
    check(dev or (len(seed) == 40 and all(c in "0123456789abcdef" for c in seed)), "seed")
    old = module("pf_complete_physical.py", HELPER)
    cells, _ = old.pull(args.root, False)
    vm = compile_vm(args.hia) if args.hia else None
    control = selftest_vm(vm) if vm else None
    records, identities = [], {}
    for name in ("fast", "slow"):
        base, arms = build(cells[name])
        identities[name] = dict(template=base.identity, parent=cells[name].identity,
                                core=base.core_id, children=[c.identity for c in arms],
                                coreNorm=float(np.sqrt(sum(np.sum(v.astype(float)**2)
                                                           for v in base.core.values()))))
        tasks = [(15 if dev else 257, j) for j in range(5)]
        if not dev:
            tasks.extend([(4097, 2), (4097, 4)])
            if name == "fast":
                tasks.append((65537, 4))
        for n, role in tasks:
            v = vm if name == "fast" and role == 4 and n <= 257 else None
            records.append(dict(name=name, **score(cells[name], arms, seed, n, role, v)))
    summary = {k: sum(a[k] for a in records) for k in
               ("n", "thetaComparisons", "legacy", "calls", "vmSteps", "bad", "unsafe")}
    print(json.dumps(dict(seed=args.seed, development=dev, summary=summary, hia=control,
                          identities=identities, python=sys.version, numpy=np.__version__,
                          records=records), indent=2, allow_nan=False))
    check(summary["bad"] == 0 and summary["unsafe"] == 0, "physical decisions")


if __name__ == "__main__":
    main()
