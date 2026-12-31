"""Physical replay for the 66 archived HCSN edits and the causal obstruction.

Only local pinned CPU weights. Read-only except for stdout. This program does
not call a fitter or the V8 optimizer. The original pf_complete helper is pinned.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
OLD = "0920be287597b8f0d522b28dac9e7580c620fee1d3ba9ffc812807fb62e7b692"
HELPER = "f31fff031934a25b5ece6665c929d73e5bdad26c17beafe00a92d5c06fd01c64"
VERIFY = "8130ce5686efa0442a7172d28512a5b9e6adf5ffd04d8636025738281228089e"
CANONICAL = "ea5bc8a7ed42f269f7c8b02f7bae8da04846c08cbe6c395099d1fffdfbcecbc4"


def check(flag, message):
    if not flag:
        raise RuntimeError(message)


def pinned(path, expected):
    raw = path.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == expected, str(path))
    return raw


def load(path, digest):
    pinned(path, digest)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def det(rows):
    a = [r[:] for r in rows]
    sign, divisor = 1, 1
    for k in range(len(a)-1):
        j = next((i for i in range(k, len(a)) if a[i][k]), None)
        if j is None:
            return 0
        if j != k:
            sign = -sign
            a[k], a[j] = a[j], a[k]
        d = a[k][k]
        for i in range(k+1, len(a)):
            for col in range(k+1, len(a)):
                t = d*a[i][col]-a[i][k]*a[k][col]
                check(t % divisor == 0, "nonintegral Bareiss pivot")
                a[i][col] = t//divisor
        divisor = d
    return sign*a[-1][-1]


def grid(a):
    def integer(v):
        p, q = float(v).as_integer_ratio()
        check((1 << 100) % q == 0, "feature resolution")
        return p*((1 << 100)//q)
    return [[integer(v) for v in r] for r in a]


def cofactors(a):
    return [(-1)**i*det(a[:i]+a[i+1:]) for i in range(8)]


def survey(base, old, margin):
    tally = []
    for n in range(1, 9):
        rank_n = mixed = constant = 0
        for code in range(1 << n):
            labels = [1 if code >> j & 1 else -1 for j in range(n)]
            h, _, _ = old.original_track(base, margin, [1]+labels[:-1])
            check(np.array_equal(h[:, 6], h[:, 7]), "alias")
            if all(s == 1 for s in labels[:-1]):
                check(np.all(h[:-1, 6] < h[-1, 6]) or np.all(h[:-1, 6] > h[-1, 6]), "tail")
                constant += 1
                continue
            a = grid(h[:, :7]*np.asarray(labels)[:, None])
            if n < 8:
                g = [[sum(x*y for x, y in zip(r, s)) for r in a] for s in a]
                check(det(g) > 0, "short prefixes need a new rank check")
                rank_n += 1
            else:
                q = cofactors(a)
                check(min(q) < 0 < max(q), "different shorter obstruction")
                mixed += 1
        tally.append(dict(n=n, rankN=rank_n, mixed=mixed, constant=constant))
    return tally


def witness(data, models, old, margin, verify):
    ids, y = data["ids"], data["y"]
    archived = np.asarray(data["fastHidden"], dtype=np.float64)
    h, _, _ = old.original_track(models["fast"], margin, [1]+y[:-1])
    peak = float(np.max(np.abs(h-archived)))
    check(peak <= old.EPS, "fresh hidden rows")
    proofs = {}
    for name, mat in (("archive", archived), ("physical", h)):
        a = (mat*np.asarray(y)[:, None])[ids]
        lam = cofactors(grid(a[:, :7]))
        if max(lam) < 0:
            lam = [-x for x in lam]
        check(min(lam) > 0, "cofactor signs")
        if name == "archive":
            check(lam == list(map(int, data["multipliers"])), "multipliers")
        b = np.full(8, .125, dtype=np.float64)
        proof = verify(a, b, lam)
        check(proof["verified"], "main verifier did not confirm")
        lam[0] += 1
        check(not verify(a, b, lam)["verified"], "incorrect multiplier accepted")
        proofs[name] = proof["argument_sha256"]
    shorter = survey(models["fast"], old, margin)
    check(shorter == data["fastShorter"], "shorter classification")
    slow = old.materialize(models["slow"], data["slow"]["row"])
    output, gaps, hidden = old.generate(slow, margin, 1, 9)
    check(float(np.max(np.abs(hidden-np.asarray(data["slow"]["rows"])))) <= old.EPS, "slow hidden")
    achieved = float(np.min(gaps*y))
    check(output == y and achieved >= .25, "slow comparison")
    return dict(fastPeak=peak, shorterChecked=sum(1 << r["n"] for r in shorter),
                proof=proofs, rejectedOffByOne=2,
                slowMargin=achieved, slowIdentity=slow.identity)


def replay(base, doc, recs, old, margin):
    check(base.identity == doc["identity"], "parent")
    saved = base.readout.tobytes()
    x, targets = doc["input"], doc["targets"]
    observed = [x]+targets+[0]
    H, Y, G = old.original_track(base, margin, observed)
    peak = float(np.max(np.abs(H-np.asarray(doc["archivedHidden"]))))
    check(peak <= old.EPS, "feature guard")
    rows = []
    for r in recs:
        n, key = r["n"], r["key"]
        target = targets[:n]
        case = doc["cases"][n-1]
        greedy = old.materialize(base, case["addRow"])
        g, _, _ = old.generate(greedy, margin, x, n)
        check(old.first_wrong(g, target) == r["independentSumFirstWrong"], "sum baseline")
        prev = old.materialize(base, case[key]["positiveRow"])
        ans, d, _ = old.generate(prev, margin, x, n)
        check(ans == target and float(np.min(d*target)) >= .25, "previous candidate")
        model = old.materialize(base, r["row"])
        got, gaps, hidden = old.generate(model, margin, x, n)
        signed = float(np.min(gaps*target))
        check(got == target and signed >= .25, "strict generation")
        check(np.array_equal(hidden, H[:n]), "causal trajectory")
        h, y, shifts = old.original_track(model, margin, observed)
        check(np.array_equal(h, H), "teacher backbone")
        norm = float(np.linalg.norm(model.readout.astype(float)-base.readout))
        shift = float(shifts[-1]-G[-1])
        drift = float(np.linalg.norm(y-Y))
        check(abs(norm-r["norm"]) <= 1e-8 and abs(drift-r["drift"]) <= 1e-8, "cost")
        check(abs(shift-r["signedQuery"]) <= 1e-8, "query")
        check((norm <= 12) == r["within12"], "budget")
        if key == "query":
            check(abs(shift) <= 2e-6, "terminal guard")
        root = float(np.hypot(norm, drift)) if key == "teacher" else norm
        check(root + 1e-11 >= r["physicsLower"], "conditional lower bound")
        # Subtractive rollback on previously rounded F32 differences is only a control.
        diff = model.readout - base.readout
        undone_row = model.readout[9] - diff[9]
        errors = int(np.count_nonzero(undone_row != base.readout[9]))
        check(errors == r["subtractedRowMismatches"], "subtractive control")
        restore = model.readout.copy()
        copy = np.frombuffer(saved, dtype="<f4").reshape(28, 11)
        for i in (8, 9, 12, 13, 20, 21):
            restore[i] = copy[i]
        rolled = model.replace_readout(restore)
        check(rolled.parent == model.identity and rolled.identity == base.identity, "lineage")
        check(rolled.readout.tobytes() == saved and base.readout.tobytes() == saved, "field bytes")
        values = old.original_track(rolled, margin, observed)
        check(all(a.tobytes() == b.tobytes() for a, b in zip(values, (H, Y, G))), "old trace bytes")
        rows.append(dict(n=n, arm=key, identity=model.identity, norm=norm, drift=drift,
                         margin=signed, queryShift=shift, subtractErrors=errors,
                         rollbackTraceBytes=True))
    return dict(peak=peak, parent=base.identity, records=rows)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("--verifier", type=Path)
    args = cli.parse_args()
    prior = json.loads(pinned(HERE/"pf_complete.json", OLD))
    data = json.loads(pinned(HERE/"pf_minimum.json", CANONICAL))
    old = load(HERE/"pf_complete_physical.py", HELPER)
    path = args.verifier or args.root/"tools/parameter_field/linear_feasibility.py"
    verify = load(path, VERIFY).verify_linear_infeasibility
    models, margin = old.pull(args.root, False)
    details = {name: replay(models[name], prior["profiles"][name],
                            [r for r in data["records"] if r["name"] == name], old, margin)
               for name in ("fast", "slow")}
    records = [r for d in details.values() for r in d["records"]]
    check(len(records) == 66, "missing case")
    print(json.dumps(dict(source=CANONICAL, numpy=np.__version__, python=sys.version,
                          records=len(records), steps=sum(r["n"] for r in records),
                          minMargin=min(r["margin"] for r in records),
                          rollback=sum(r["rollbackTraceBytes"] for r in records),
                          subtractionFailures=sum(r["subtractErrors"] > 0 for r in records),
                          queryPeak=max(abs(r["queryShift"]) for r in records if r["arm"] == "query"),
                          budget12=sum(r["norm"] <= 12 for r in records),
                          witness=witness(data["obstruction"], models, old, margin, verify),
                          details=details), allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
