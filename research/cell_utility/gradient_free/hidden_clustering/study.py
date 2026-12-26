"""Check serial retraining, cold restart after exclusion, and fixed-panel domain decisions."""
import argparse
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_info, threadpool_limits

import hybrid as h
from .. import clinc as c
from ..hidden_fit import projection as p
from ..hidden_transfer import corpus
from ..hidden_federated import study as previous
from . import protocol as a, reference, run_workers as run

HERE = Path(__file__).parent
FILES = ("PLAN.md", "protocol.py", "owner.py", "coordinator.py", "run_workers.py", "reference.py",
         "study.py", "../hidden_federated/wire.py", "../hidden_federated/server.py",
         "../hidden_federated/study.py", "../hidden_federated/worker.py",
         "../hidden_federated/verify.py", "../hidden_fit/projection.py", "../hidden_transfer/study.py",
         "../hidden_transfer/corpus.py", "../hidden_transfer/results.json",
         "../hidden_transfer/freeze.json", "../clinc.py", "../g1.py", "../../hybrid.py")


def panels(history, repo, labels, held, texts, state):
    raw = corpus.read(repo, "test")
    if c.digest(raw) != history["test_sha256"]:
        raise ValueError("test data drift")
    rows, _ = corpus.parse(raw)
    templates = c.Templates(texts)
    vectorizer, _, svd, mu, sd = state
    output = {}
    for name, novel in (("novel", True), ("known", False)):
        old = history["results"][name]
        selected = corpus.select(rows, labels, held, novel)
        sentence = [text for text, _ in selected]
        intents = np.asarray([key for _, key in selected])
        keep, removed = templates.indices(sentence)
        groups = [np.flatnonzero(intents[keep] == v) for v in old["intents"]]
        if list(map(len, groups)) != old["filtered"]["counts"] or removed != old["removed"]:
            raise ValueError("panel drift")
        sparse = normalize(vectorizer.transform(sentence))
        x = h.augment((svd.transform(sparse)-mu)/sd)[keep]
        y = np.array([labels[key] for key in intents[keep]])
        output[name] = x, y, groups
    return output


def predict(matrix, model):
    return (h.hidden(matrix, model[0]) @ model[1]).argmax(axis=1)


def evaluate(panel, models, serial, before):
    x, y, groups = panel
    answers = {name: np.stack([predict(x, models[seed][name]) for seed in h.SEEDS])
               for name in a.METHODS}
    prior = {}
    for name, predictions in answers.items():
        acc = np.column_stack([(predictions[:, ids] == y[ids]).mean(axis=1) for ids in groups])
        entry = dict(macro=float(acc.mean(axis=0).mean()), by_seed=acc.mean(axis=1).tolist(),
                     bp_changes=int((answers["sync_bp"] != predictions).sum()))
        if name in serial[h.SEEDS[0]]:
            reference_output = np.stack([predict(x, serial[seed][name]) for seed in h.SEEDS])
            entry["serial_changes"] = int((predictions != reference_output).sum())
        if before is not None:
            entry["withdraw_changes"] = int((before[name] != predictions).sum())
        prior[name] = entry
    for entry in prior.values():
        entry["delta_bp"] = entry["macro"]-prior["sync_bp"]["macro"]
    return dict(rows=len(y), scores=prior), answers


def summarize(records, observed):
    comparison = {}
    for name in a.METHODS:
        rows = [records[str(seed)][name] for seed in h.SEEDS]
        def median(key):
            return float(np.median([v[key] for v in rows]))
        methods = dict(total_ms=median("total_ms"), cluster_ms=median("cluster_ms"),
                       model_ms=median("model_ms"), bootstrap_ms=median("bootstrap_ms"),
                       range_ms=[min(v["total_ms"] for v in rows), max(v["total_ms"] for v in rows)],
                       loss=float(np.mean([v["loss"] for v in rows])))
        for item in ("up", "down", "exchanges"):
            methods[item] = max(v["traffic"][item] for v in rows)
        methods["bytes"] = methods["up"]+methods["down"]
        methods["both"] = all(panel["scores"][name]["delta_bp"] >= -.03 for panel in observed.values())
        if "verification" in rows[0]:
            methods["verified"] = (all(r["verification"]["passed"] for r in rows) and
                                   all(v["scores"][name]["serial_changes"] == 0 for v in observed.values()))
        comparison[name] = methods
    return comparison


def run_all(repo):
    start = perf_counter_ns()
    frozen = json.loads((previous.HISTORY/"freeze.json").read_bytes())["identity"]
    old = json.loads((previous.HISTORY/"results.json").read_bytes())
    x, y, state, texts, labels, held = previous.prepare(repo, frozen)
    owner = run.partition(y)
    report = dict(preparation_ms=p.elapsed(start),
                  sources={key: c.digest((HERE/key).read_bytes()) for key in FILES})
    report["setup"], joined, reduced = run.train_all(x, y, owner)
    check = perf_counter_ns()
    tests = panels(old, repo, labels, held, texts, state)
    prior_assignments, before = {}, {}
    for full, phase, active, (models, records, costs) in (
            (True, "joined", run.FOUR, joined), (False, "reduced", run.THREE, reduced)):
        keep = np.isin(owner, active)
        refs, changes = {}, {}
        for seed in h.SEEDS:
            refs[seed], members = reference.inspect(x[keep], y[keep], seed, owner[keep], active,
                                                    models[seed], records[str(seed)], frozen if full else None)
            if full:
                prior_assignments[seed] = members
            else:
                changes[str(seed)] = {rule: reference.change(prior_assignments[seed][rule][keep],
                                                             members[rule], y[keep]) for rule in a.RULES}
        results = {}
        for tag, panel in tests.items():
            results[tag], answers = evaluate(panel, models, refs, before.get(tag))
            if full:
                before[tag] = answers
        report[phase] = dict(records=records, rows=int(keep.sum()), active=len(active), costs=costs,
                             panels=results, changed_assignments=changes, summary=summarize(records, results))
    report.update(check_ms=p.elapsed(check), experiment_ms=p.elapsed(start),
                  parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  max_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    if any(t["num_threads"] != 1 for t in threadpool_info()):
        raise RuntimeError("reference thread budget")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run_all(args.repo)).decode())
