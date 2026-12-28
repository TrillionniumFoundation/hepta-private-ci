"""Execute decisions with the Hepta native readout on each visited state."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np

from moments import native
from prefix import Q, root
from .features import encode, rule, tasks
from .fit import winner
from .retail import (Episode, LOOK, ZIP, REPORT, WRITES, required, LABELS, check, source_tools,
                     partitions)

HERE = Path(__file__).parent


def native_actions(exe, weights, vectors, stage, identity):
    w = weights[stage if len(weights) == 3 else 0]
    check(len(w) == len(LABELS) and all(len(r) == 65 for r in w), "output profile")
    response = native(exe, dict(encoder=identity, rows=w,
                                features=[[v*Q for v in row] for row in vectors]))
    x = np.column_stack((vectors, np.ones(len(vectors), dtype=np.int64)))
    expected = x @ np.asarray(w, dtype=np.int64).T
    logits = np.asarray(response["logits"])
    check(np.array_equal(logits, expected), "native scoring")
    return [winner(row) for row in logits]


def act(tools, db, cases, choose):
    pending = [(i, Episode(tools, db, t)) for i, t in enumerate(cases)]
    records = [None]*len(pending)
    for stage in range(3):
        if not pending:
            break
        views = [e.observe() for _, e in pending]
        check(all(r.stage == stage for r in views), "stage")
        actions = choose(views, stage)
        continuing = []
        for (i, e), a in zip(pending, actions, strict=True):
            end = e.step(a)
            if not e.ended:
                continuing.append((i, e))
                continue
            eligible = required(e.task, e.original[1]) in WRITES
            records[i] = (e.task.uid, end, tuple(e.requests), e.effects, e.confirmations,
                          eligible and e.task.consent, eligible and not e.task.consent, e.task.goal)
        pending = continuing
    check(not pending and None not in records, "unfinished")
    return records


def summarize(records):
    by_user, eligible, refused, intents = defaultdict(list), [], [], defaultdict(list)
    actions, effects, prompts, disagreements = [], 0, 0, 0
    ends, failures = Counter(), Counter()
    for uid, end, seq, writes, queries, yes, no, goal in records:
        ok = int(end == "complete")
        by_user[uid].append(ok)
        ends[end] += 1
        if not ok:
            failures[len(seq)] += 1
        if yes:
            eligible.append(ok)
        if no:
            refused.append(ok)
        if writes and not (ok and yes):
            disagreements += 1
        intents[LABELS[goal]].append(ok)
        actions.append(seq)
        effects += writes
        prompts += queries
    check(effects == sum(eligible) and disagreements == 0, "unauthorized")
    scores = np.array([np.mean(v) for v in by_user.values()])
    return dict(accounts=len(scores), tasks=len(records), terminal=dict(ends), effects=effects,
                wrong_write_proposals=ends["wrong_proposal"], unauthorized_effects=disagreements,
                failures_by_decision={str(k): v for k, v in failures.items()}, confirmations=prompts,
                issued_actions=sum(map(len, actions)), trajectory_root=root(actions),
                approved=dict(count=len(eligible), completed=sum(eligible)),
                refused=dict(count=len(refused), completed=sum(refused)), macro=float(scores.mean()),
                goal_rates={k: float(np.mean(v)) for k, v in sorted(intents.items())}), scores


def compare(scores, primary, seed):
    out = {}
    panel = scores[primary]
    draws = np.random.default_rng(seed).integers(0, len(panel), size=(5000, len(panel)))
    for name, values in scores.items():
        if name == primary:
            continue
        d = panel-values
        out[name] = dict(delta=float(d.mean()), wins=int((d > 0).sum()), ties=int((d == 0).sum()),
                         losses=int((d < 0).sum()), interval=np.quantile(
                             d[draws].mean(axis=1), [.025, .975]).tolist())
    return out


def study(repo, work, binary):
    freeze = json.loads((HERE/"freeze.json").read_bytes())
    models = json.loads((work/"models.json").read_bytes())
    check(root(models) == freeze["fit_digest"] and freeze["actions"] == list(LABELS), "model drift")
    tools, db = source_tools(repo)
    groups = partitions(db, repo / "data/tau2/results/final")
    check(freeze["groups"] == {k: [len(v), root(v)] for k, v in groups.items()}, "coverage drift")
    cases = list(tasks(db, groups["A"], "A"))
    initial = root(db.model_dump())
    identity = root(["closed-loop-v1", list(LABELS), (HERE/"features.py").read_text()])
    arms, scores = {}, {}
    for name in [*sorted(models), "fixed", "rule"]:
        def choose(views, stage):
            if name == "fixed":
                return [(ZIP, LOOK, REPORT)[stage]]*len(views)
            if name == "rule":
                return [rule(v) for v in views]
            return native_actions(binary, models[name], [encode(v) for v in views], stage, identity)
        records = act(tools, db, cases, choose)
        arms[name], scores[name] = summarize(records)
        check(initial == root(db.model_dump()), "source mutation")
    return dict(split="A", fit=freeze["fit_digest"], accounts=freeze["groups"]["A"],
                results=arms, corrected_minus=compare(scores, "corrected", 24122601))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("tau_root", "work", "binary"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    print(json.dumps(study(args.tau_root, args.work, args.binary), indent=2, sort_keys=True))
