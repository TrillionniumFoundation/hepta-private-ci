"""Row-local withdrawal using an immutable reference and revocable local projections."""
import argparse
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

import hybrid as h
from .. import clinc as c
from ..hidden_kernel import calibrate as cal
from ..hidden_packed import codec as q
from ..hidden_reference import basis, audit as panels
from ..hidden_shares import shares as s
from . import audit, owner

HERE = Path(__file__).parent
FILES = ("PLAN.md", "owner.py", "audit.py", "study.py", "../hidden_reference/basis.py",
         "../hidden_reference/ledger.py", "../hidden_reference/audit.py", "../hidden_reference/results.json",
         "../hidden_shares/shares.py", "../hidden_shares/audit.py", "../hidden_packed/codec.py",
         "../hidden_kernel/kernel.py", "../hidden_kernel/audit.py")
ARMS = ("fp64", "int8", "int12", "int16", "drop")
PRECISION = dict(zip(ARMS, (*owner.MODES, 64), strict=True))


def fixture(repo):
    history = json.loads((HERE/"../hidden_reference/results.json").read_bytes())
    for f, digest in history["sources"].items():
        if c.digest((HERE/"../hidden_reference"/f).read_bytes()) != digest:
            raise ValueError("reference source drift")
    data = basis.Data(repo)
    sizes = {t: len(a) for t, a in data.x.items()}
    initial = basis.split(sizes, h.SEEDS[0])
    geo = basis.fit(data, basis.reference(initial, True))
    previous = history["calibration"]["public"]
    for k, value in geo.report.items():
        if not k.endswith("_ms") and previous[k] != value:
            raise ValueError("public calibration mismatch")
    mark = perf_counter_ns()
    projected = {t: geo.project(text) for t, text in data.x.items()}
    elapsed = cal.duration(mark)
    original = sum(len(text.encode()) for (t, m), ids in initial.items() if m != basis.PUBLIC
                   for text in data.texts(t, ids))
    return data, geo, projected, sizes, dict(project_ms=elapsed, private_utf8=original,
                                             basis_ms=geo.report["total_ms"])


def ambiguity(geo):
    x = np.zeros((10, 96))
    x[:, 0] = [1., -1.]*5
    x[:, 1] = 1.
    a = h.augment(x)
    b = a.copy()
    b[[8, 9]] = b[[9, 8]]
    if owner.packet(geo, a, 0) != owner.packet(geo, b, 0):
        raise ArithmeticError("counterexample lost")
    choices = []
    for sample in (a, b):
        state = owner.ledger.Ledger(geo, True)
        for t, retained in enumerate((np.delete(sample, 8, axis=0), a)):
            body = owner.packet(geo, retained, t)
            state.apply((t, 0), 1, body, len(retained))
        z = geo.mapping.transform(a[:1])
        choices.append(int((z @ state.solve()).argmax(axis=1)[0]))
    if choices[0] == choices[1]:
        raise ArithmeticError("example must change action")
    return dict(same_packet=True, distinct_choices=True)


def simulate(geo, data, sizes, seed, projected, arm):
    view = basis.split(sizes, seed)
    rate = PRECISION[arm]
    client = owner.Session(geo, rate, data.domains, discard_group=arm == "drop")
    outcomes = [client.bootstrap(view, projected)]
    for key, target in owner.events(sizes, view):
        request = owner.Request(client.version, geo.identity, rate, key, target)
        outcomes.append(client.remove(key[1], request))
    return outcomes


def masks(initial, sizes):
    current = initial.copy()
    yield current.copy(), None
    for key, target in owner.events(sizes, initial):
        current[key] = tuple(i for i in current[key] if i != target)
        yield current.copy(), key


def evaluate(data, geo, sizes, projected, tests, raw):
    score_x = {tag: geo.mapping.transform(rows) for tag, rows in tests[0].items()}
    labels = tests[1]
    verified_batches, worst_project = 0, {a: 0. for a in ARMS}
    for seed in h.SEEDS:
        initial = basis.split(sizes, seed)
        prior = {}
        for stage, (manifest, changed) in enumerate(masks(initial, sizes)):
            if changed is not None:
                ids = manifest[changed]
                reprojected = geo.project(data.texts(changed[0], ids))
                if not np.array_equal(reprojected, projected[changed[0]][list(ids)]):
                    raise ArithmeticError("projected coordinates depend on batch")
                verified_batches += 1
            ref, _, _ = raw[str(seed)]["fp64"][stage]
            ref_predictions = {k: (x @ ref).argmax(axis=1) for k, x in score_x.items()}
            for arm in ARMS:
                b, digest, stats = raw[str(seed)][arm][stage]
                if arm != "drop":
                    stats["audit"] = audit.inspect(data, geo, manifest, projected,
                                                   PRECISION[arm], b, digest, score_x)
                stats["vs_fp64"] = float(np.linalg.norm(b-ref))
                stats["panels"] = {}
                for tag, x in score_x.items():
                    pred = (x @ b).argmax(axis=1)
                    y, groups = labels[tag]
                    stats["panels"][tag] = dict(
                        macro=float(np.mean([(pred[g] == y[g]).mean() for g in groups])),
                        changes=int(np.sum(pred != ref_predictions[tag])),
                        step_changes=None if not stage else int(np.sum(pred != prior[arm, tag])))
                    prior[arm, tag] = pred
        for arm in ("int8", "int12", "int16"):
            err = 0.
            for (t, m), ids in initial.items():
                if m != basis.PUBLIC:
                    x = projected[t][list(ids)]
                    z = audit.requantize(x, PRECISION[arm])
                    err = max(err, float(np.abs(z-x).max()))
            worst_project[arm] = max(worst_project[arm], err)
    return verified_batches, {k: worst_project[k] for k in ARMS if k != "drop"}


def execute(repo):
    start = perf_counter_ns()
    data, geo, projected, sizes, init = fixture(repo)
    example = ambiguity(geo)
    raw = {}
    for i, seed in enumerate(h.SEEDS):
        raw[str(seed)] = {arm: simulate(geo, data, sizes, seed, projected, arm)
                          for arm in ARMS[i:]+ARMS[:i]}
    begin = perf_counter_ns()
    panel = panels.panels(data, repo)
    designs = {tag: geo.project(v[0]) for tag, v in panel.items()}
    groups = {tag: v[1:] for tag, v in panel.items()}
    batches, errors = evaluate(data, geo, sizes, projected, (designs, groups), raw)
    logs = {seed: {arm: [v[2] for v in items] for arm, items in trial.items()}
            for seed, trial in raw.items()}
    return dict(trials=logs, prepare=init, matches=batches, max_coordinate_error=errors,
                ambiguity=example, audit_ms=cal.duration(begin), total_ms=cal.duration(start),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                sources={f: c.digest((HERE/f).read_bytes()) for f in FILES})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(execute(parser.parse_args().repo)).decode())
