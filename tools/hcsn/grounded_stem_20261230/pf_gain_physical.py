"""Rebuild only the gain variants. No fitting or held-out data."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from itertools import product
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
SOURCE = "d64ecfd9f2d3ce6674941cd9f8c0a431d3213079167a3703e9209df6fe5ea4fb"
CERT = "6653efbf0fbe1be4e2068ef6bc734631d3c691c70bde25f8e8de0951d710e89d"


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


def family(template, arms, gain):
    name = "blocks.0.gate.weight"
    fields = dict(template.core)
    mat = fields[name].copy()
    check(np.all(mat[4:12] % 12 == 0), "base gate scale")
    mat[4:12] = (mat[4:12]/12)*gain
    fields[name] = mat
    child = type(template)(template.config, fields, template.readout,
                           template.rates, template.memory_weights, backend="numpy",
                           encoder=template.encoder, contract=template.contract,
                           parent=template.identity)
    check(child.core_id != template.core_id, "changed clock contract")
    pair = [child.replace_readout(a.readout) for a in arms]
    norm2 = int(np.sum(mat.astype(float)**2))
    check(norm2 == 136*gain*gain, "gate norm")
    return pair, dict(core=child.core_id, normSquared=norm2, identities=[a.identity for a in pair])


def query(arms, a, b, m, role, carry, state=None, elapsed=1.):
    x = np.zeros(32, dtype=float)
    x[28:] = a, b, carry, m
    y, new, _ = arms[role].step(x, state, elapsed=elapsed)
    return (float(y[1]-y[0]), float(y[5]-y[4])), new


def check_cells(parent, ops, data):
    template, arms = ops.build(parent)
    variants, info = {}, {}
    for gain in (1, 2, 3):
        variants[gain], info[gain] = family(template, arms, gain)

    # Reuse legal time-t states without reading future labels. The inserted
    # neutral pulses advance carrier A/B even when physical elapsed is zero.
    probes = []
    for rec in data["cold"]+[data["warm"]]:
        k, t, a0 = rec["k"], rec["t"], rec["minIn"]/10000.
        models = variants[k]
        state = models[0].initial()
        for _ in range(t-1):
            _, state, _ = models[0].step(np.zeros(32), state, elapsed=0.)
        low, high, count = 2., 0., 0
        for a, b, m, r, sign, frac in product((-1, 1), (-1, 1), (-1, 1),
                                               (0, 1), (-1, 1), range(9)):
            carry = sign*(a0+(1-a0)*frac/8)
            got, _ = query(models, a, b, m, r, carry, state)
            expected = ops.truth(a, b, m, r, carry)
            for v, want in zip(got, expected):
                low = min(low, v*want)
                high = max(high, v*want)
                p, q = float(v*want).as_integer_ratio()
                check(int(rec["units"][0])*q <= (p << 64) <= int(rec["units"][1])*q, "envelope")
            count += 1
        probes.append(dict(k=k, t=t, calls=count, minimum=low, maximum=high))

    x = -1.
    weak, state = [], None
    for i in range(4):
        (x, _), state = query(variants[1], 1, -1, 1, 0, x, state)
        weak.append(x)
        check(abs(x-data["weak"][i]["gap"][0]) <= 1e-11, "weak path")
    check(abs(weak[1]) < 5/16 and weak[-1] > 0, "counterexample")
    unpaired = []
    for k in (1, 2, 3):
        (out, _), _state = query(variants[k], -1, -1, 1, 1, 5/16)
        check((out >= 5/16) == (k == 3), "unpaired")
        unpaired.append(out)

    # DEV only. No reuse of the first-seed test episodes for a new acceptance claim.
    replay = []
    for gain in (2, 3):
        for r in range(5):
            result = ops.score(parent, variants[gain], "12345678", 15, r, None)
            check(not result["bad"] and not result["unsafe"], "short closed loop")
            replay.append(dict(gain=gain, **result))
    return dict(base=parent.identity, template=template.identity, variants=info,
                probes=probes, weak=weak, unpaired=unpaired, development=replay)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    args = cli.parse_args()
    data = json.loads(pinned(HERE/"pf_gain.json", CERT))
    ops = module("pf_feedback_physical.py", SOURCE)
    helper = ops.module("pf_complete_physical.py", ops.HELPER)
    parents, _ = helper.pull(args.root, False)
    views = {n: check_cells(parents[n], ops, data) for n in ("fast", "slow")}
    count = sum(item["calls"] for view in views.values() for item in view["probes"])
    print(json.dumps(dict(cert=CERT, python=sys.version, numpy=np.__version__, probes=count,
                          views=views), allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
