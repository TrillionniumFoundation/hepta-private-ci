"""Revoke an initial contribution. Separate input dependency from readout dependency."""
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
from . import audit, basis, ledger

HERE = Path(__file__).parent
FILES = ("PLAN.md", "basis.py", "ledger.py", "audit.py", "study.py", "../clinc.py",
         "../hidden_transfer/corpus.py", "../hidden_kernel/calibrate.py", "../hidden_kernel/kernel.py",
         "../hidden_kernel/audit.py", "../hidden_packed/codec.py", "../hidden_shares/shares.py",
         "../hidden_shares/audit.py", "../hidden_shares/results.json")
ARMS = ("adaptive", "stale", "public")


def denied(fn):
    try:
        fn()
    except PermissionError:
        return True
    return False


def relation(old, now):
    return dict(identical=old.identity == now.identity,
                vocabulary_removed=len(set(old.names)-set(now.names)),
                vocabulary_added=len(set(now.names)-set(old.names)),
                changed_selection=old.report["winner"] != now.report["winner"])


def train(data, plans):
    entries, cases, models, timing, features = {}, {}, {}, {}, {}
    first = next(iter(plans.values()))[0]
    for mode, public in (("public", True), ("initial", False)):
        features[mode] = basis.fit(data, basis.reference(first, public))
        timing[mode] = features[mode].report
    for seed, plan in plans.items():
        entries[seed], cases[seed], models[seed] = [], [], []
        previous, gates, serving = {}, {a: ledger.Gate() for a in ARMS}, {}
        stable = ledger.Ledger(features["public"], True)
        stale = ledger.Ledger(features["initial"], False)
        for j, manifest in enumerate(plan):
            versions = {a: gates[a].revoke() for a in ARMS}
            blocked = {a: (not j or denied(lambda: gates[a].require(serving[a], cases[seed][j-1][a])))
                       for a in ("adaptive", "public")}
            if j:
                key = f"refit-{seed}-{j}"
                features[key] = basis.fit(data, basis.reference(manifest, False))
                timing[key] = features[key].report
            else:
                key = "initial"
            basis_map = dict(adaptive=features[key], stale=features["initial"], public=features["public"])
            stage, snapshots = {}, {}
            for arm, geo in basis_map.items():
                if arm == "adaptive":
                    state, before = ledger.Ledger(geo, False), {}
                else:
                    state = stable if arm == "public" else stale
                    before = previous
                if arm == "stale" and j:
                    if not denied(lambda: state.update(data, before, manifest, versions[arm])):
                        raise AssertionError("tainted basis not rejected")
                snap, digest, record = state.update(data, before, manifest, versions[arm],
                                                   diagnostic=(arm == "stale"))
                record["basis"] = key if arm == "adaptive" else ("initial" if arm == "stale" else "public")
                if arm != "stale":
                    previous_snapshot = serving.get(arm)
                    if j and not denied(lambda: gates[arm].publish(versions[arm], geo, previous_snapshot)):
                        raise AssertionError("old release could be republished")
                    gates[arm].publish(versions[arm], geo, snap)
                    gates[arm].require(snap, geo)
                    other = features["public"] if arm == "adaptive" else features["initial"]
                    mismatch = denied(lambda: gates[arm].require(snap, other))
                    expired = not j or denied(lambda: gates[arm].require(previous_snapshot, geo))
                    record["gate"] = dict(blocked=blocked[arm], wrong_basis=mismatch, expired=expired)
                    if not all(record["gate"].values()):
                        raise AssertionError("publication boundary")
                    serving[arm] = snap
                snapshots[arm] = snap, digest
                stage[arm] = record
            stage["vs_initial"] = relation(features["initial"], features[key])
            entries[seed].append(stage)
            models[seed].append(snapshots)
            cases[seed].append(basis_map)
            previous = manifest
        # Direct transition from initial publication to the same two-user exit.
        direct = ledger.Ledger(features["public"], True)
        direct.update(data, {}, plan[0], 1)
        model, check, record = direct.update(data, plan[0], plan[-1], 2)
        sequential, digest = models[seed][-1]["public"]
        entries[seed][-1]["joint"] = dict(read=record["read_rows"], ms=record["readout_ms"],
            equal=bool(check == digest and model.raw == sequential.raw))
    return entries, cases, models, timing, features


def summarize(trials):
    summary = []
    for j in range(4):
        stage = {}
        for arm in ARMS:
            rows = [v[j][arm] for v in trials.values()]
            summary0 = {}
            for tag in ("known", "novel"):
                values = [row["panels"][tag] for row in rows]
                summary0[tag] = dict(macro=float(np.mean([v["macro"] for v in values])),
                    changes_vs_refit=sum(v["changes_vs_refit"] for v in values),
                    changes_vs_previous=None if j == 0 else sum(v["changes_vs_previous"] for v in values))
            stage[arm] = dict(panels=summary0, readout_ms=float(np.median([v["readout_ms"] for v in rows])),
                              median_bytes=int(np.median([v["bytes"] for v in rows])))
        summary.append(stage)
    return summary


def execute(repo):
    start = perf_counter_ns()
    data = basis.Data(repo)
    order = c.digest(c.canonical(data.order))
    if order != json.loads((HERE/"../hidden_shares/results.json").read_bytes())["input"]["split"]:
        raise ValueError("task order drift")
    sizes = {t: len(a) for t, a in data.x.items()}
    plans = {str(seed): list(basis.phases(sizes, seed)) for seed in h.SEEDS}
    traces, cases, models, timing, features = train(data, plans)
    mark = perf_counter_ns()
    tests = audit.panels(data, repo)
    designs = {f.identity: {tag: f.mapping.transform(f.project(rows))
                            for tag, (rows, _, _) in tests.items()} for f in features.values()}
    audit.score(traces, cases, tests, designs, models)
    for seed, plan in plans.items():
        for j, manifest in enumerate(plan):
            for arm in ("adaptive", "public"):
                geo = cases[seed][j][arm]
                snapshot, digest = models[seed][j][arm]
                traces[seed][j][arm]["refit"] = audit.reencode(
                    data, manifest, geo, snapshot, digest, designs[geo.identity])
    initial = features["initial"]
    external = models[str(h.SEEDS[0])][0]["adaptive"][0]
    offline = (designs[initial.identity]["known"] @ external.model(initial)).argmax(axis=1)
    return dict(trials=traces, calibration=timing, summary=summarize(traces),
                offline_copied_model_answers=len(offline),
                audit_ms=cal.duration(mark), total_ms=cal.duration(start),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                sources={f: c.digest((HERE/f).read_bytes()) for f in FILES})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(execute(parser.parse_args().repo)).decode())
