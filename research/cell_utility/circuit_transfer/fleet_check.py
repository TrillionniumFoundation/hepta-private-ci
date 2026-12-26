"""Reproduce the arithmetic locally, or check the actual replies from the external workers."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import device_math as dm
from fleet_frames import check_leaves, proposals, read, requests
from teachers import HERE, NAMES, mean, metric, moments, prepare, require, summarize, weights


def verify_model(value, expected, c):
    raw = dm.decode(value["model"], 65*c*4)
    check = dm.decode(expected["model"], 65*c*4)
    require(raw == check and len(raw) == 65*c*4 and value["exact"] is True
            and value["determinant_bits"] == expected["determinant_bits"]
            and value["numerator_id"] == expected["numerator_id"], "replica mismatch")
    return np.frombuffer(raw, dtype="<i4").astype(np.int64).reshape(65, c)


def evaluate(study, held, retained, receipt, reference, heads):
    c = study.actions
    rows = [s for i in retained for s in study.collect(NAMES[i], 0, True)]
    m = summarize(rows, c)
    exact = dm.solve(np.column_stack((m.g, m.h)).tolist(), c)
    w = verify_model(receipt, exact, c)
    expected = weights(m)
    diff = int((w != expected).sum())
    name = "+".join(NAMES[i] for i in retained)
    baseline = sha256(np.stack([expected, expected]).astype("<i8").tobytes()).hexdigest()
    require(heads[name] == baseline, "prior head")
    test = study.collect(NAMES[held], 2)
    x, y = moments.matrix(test, c)
    prediction, original = (x@w).argmax(1), (x@expected).argmax(1)
    changed = int((prediction != original).sum())
    recorded = {}
    for label in ("all", "tool"):
        def rate(output):
            return mean(metric(study, test, output, tools=label == "tool"))
        require(rate(original) == Q(reference[label]["rates"][name]), "old panel")
        recorded[label] = str(rate(prediction))
    return dict(owners=list(retained), training=len(rows), positions=len(test),
                hits=int((prediction == y.argmax(1)).sum()), rates=recorded, q24_diff=diff,
                action_diff=changed, numerator=exact["numerator_id"], entries=w.size,
                determinant_bits=exact["determinant_bits"], model=sha256(w.astype("<i4").tobytes()).hexdigest())


def run(folder, directory=None):
    plans = proposals(folder)
    leaves = read(directory, "leaf", plans) if directory else [dm.compute(p) for p in plans]
    check_leaves(folder, leaves)
    routed = requests(leaves)
    values = read(directory, "root", routed) if directory else [dm.compute(p) for p in routed]
    prior = json.loads((HERE/"teacher_scores.json").read_bytes())
    models = json.loads((HERE/"teacher_lock.json").read_bytes())
    require(prior["lock_sha256"] == sha256((HERE/"teacher_lock.json").read_bytes()).hexdigest(), "lock")
    seen = {i: set() for i in range(4)}
    cases = {}
    for domain, c in dm.DOMAINS.items():
        study = prepare(folder, domain)
        for held, target in enumerate(NAMES):
            label = domain+"_"+str(held)
            indices = [(held+t) % 4 for t in (1, 2)]
            replicas = [values[j][label] for j in indices]
            for j in indices:
                seen[j].add(label)
            ref = prior["scores"][domain][target]
            heads = models["domains"][domain]["folds"][target]["model_sha256"]
            case = dict(roots=indices)
            for tag, excluded in (("full", {held}), ("removed", {held, (held+3) % 4})):
                active = sorted(set(range(4))-excluded)
                verify_model(replicas[1][tag], replicas[0][tag], c)
                decision = evaluate(study, held, active, replicas[0][tag], ref, heads)
                check_count = "n" if tag == "full" else "retained"
                require(all(v["drop"] == (held+3) % 4 and v[check_count] == decision["training"]
                            for v in replicas), "participant counts")
                case[tag] = decision
            cases[label] = case
    require(all(seen[j] == set(v) for j, v in enumerate(values)), "extra case")
    counts = {k: sum(r[tag][k] for r in cases.values() for tag in ("full", "removed"))
              for k in ("entries", "positions", "action_diff", "q24_diff")}
    files = ("FLEET_PLAN.md", "device_math.py", "fleet_frames.py", "fleet_check.py", "teachers.py",
             "sources.json", "teacher_scores.json", "teacher_lock.json", "../moments.py", "../prefix.py")
    return dict(cases=cases, counts=counts, sources=[{d: part["n"] for d, part in frames.items()}
                for frames in leaves], inputs={f: sha256((HERE/f).read_bytes()).hexdigest() for f in files})


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, indent=2))
