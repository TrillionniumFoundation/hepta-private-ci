"""Active correction of observable states, never an action grant."""
import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path

import numpy as np

from prefix import root, Q
from .evaluate import act, compare, native_actions, summarize
from .features import encode, rule, tasks, cues, TEXT, PHRASES
from .fit import winner
from .retail import (Episode, check, source_tools, partitions, LABELS, REPORT, CANCEL, MOVE, RETURN)

HERE = Path(__file__).parent
REQUESTS = {
    "familiar": ("Where is my purchase?", "Void this purchase.",
                 "Deliver to a different destination.", "I need to send it back."),
    "novel": ("Give me an update on the parcel.", "Scrap this purchase.",
              "Reroute the parcel to my new home.", "Take these goods back."),
    "conflicting": ("Do not cancel it. Track this package.", "I am not asking for status. Cancel it.",
                    "Do not return it. Change the address.", "Do not change the address. Return it."),
}
STATUS = ("pending", "delivered", "processed", "cancelled")
CAP = 33


def index(v):
    if v.stage == 0:
        check(v.email ^ v.zip_code, "single identity scheme required")
        return int(v.zip_code)
    if v.stage == 1:
        return 2
    check(v.stage == 2 and v.status in STATUS, "current status required")
    flags = cues(v.text)
    return 3 + 4*STATUS.index(v.status) + flags.index(1) if sum(flags) == 1 else None


def basis(v):
    j = index(v)
    return tuple(int(i == j) for i in range(64))


def estimate(rows):
    counts = np.zeros((19, len(LABELS)), dtype=np.int64)
    for idx, y in rows:
        check(type(idx) is int and 0 <= idx < 19 and type(y) is int and 0 <= y < len(LABELS),
              "invalid label")
        counts[idx, y] += 1
    check(np.all((counts != 0).sum(axis=1) <= 1), "conflicting labels")
    # One-hot observations make the Gram matrix diagonal. Bias is fixed at zero.
    readout = np.zeros((len(LABELS), 65), dtype=np.int64)
    readout[:, :19] = np.rint(Q*counts.T/(4+counts.sum(axis=1))).astype(np.int64)
    return [readout.tolist()]


def model_a(work):
    arms = json.loads((work/"models.json").read_bytes())
    freeze = json.loads((HERE/"freeze.json").read_bytes())
    check(freeze["fit_digest"] == root(arms), "base version changed")
    return arms, freeze


def collect(tools, db, panel, original):
    pairs, memory, stats, all_rows = [], {}, Counter(), []
    for task in panel:
        e = Episode(tools, db, task)
        available = True
        while not e.ended:
            v = e.observe()
            idx = index(v)
            if idx in memory:
                action = memory[idx]
                stats["remembered"] += 1
            elif idx is not None and available and len(pairs) < CAP:
                action = e.target()
                memory[idx] = action
                pairs.append((idx, action))
                stats["queries"] += 1
                available = False
            else:
                action = winner(np.array(original[v.stage]) @ np.array(encode(v)+(1,)))
                stats["base"] += 1
            outcome = e.step(action)
        stats[outcome] += 1
    for task in panel:
        e = Episode(tools, db, task)
        while not e.ended:
            j, y = index(e.observe()), e.target()
            all_rows.append((j, y))
            e.step(y)
    keep = np.random.default_rng(24122600).permutation(len(all_rows))[:len(pairs)]
    return pairs, [all_rows[i] for i in keep], dict(stats)


def prepare(repo, work):
    original, freeze = model_a(work)
    tools, db = source_tools(repo)
    groups = partitions(db, repo/"data/tau2/results/final")
    check(all(freeze["groups"][k] == [len(p), root(p)] for k, p in groups.items()), "partition drift")
    panel = list(tasks(db, groups["feedback"], "feedback"))
    active, passive, stats = collect(tools, db, panel, original["combined"])
    weights = dict(coverage=estimate(active), random_basis=estimate(passive), empty=estimate([]))
    model = dict(weights=weights, memory=active)
    result = dict(base=freeze["fit_digest"], records_root=root(model), stats=stats,
                  models={k: root(v) for k, v in weights.items()}, slots=len(active),
                  passive_slots=len(set(i for i, _ in passive)), budget=len(passive),
                  templates=root(REQUESTS), encoding=root((HERE/"coverage.py").read_text()))
    (work/"basis.json").write_text(json.dumps(model, separators=(",", ":")))
    return result


def plan_records(tools, db, cases, arms, learned, exe):
    memory = dict(learned["memory"])
    scores, results = {}, {}
    for key in [*sorted(arms), "rule", "fixed", "coverage", "table", "random_basis", "empty", "fallback"]:
        stats = Counter()

        def choose(views, stage):
            if key == "rule":
                return [rule(v) for v in views]
            if key == "fixed":
                return [(1, 2, 3)[stage]]*len(views)
            if key == "table":
                return [memory.get(index(v), -1) for v in views]
            if key in arms:
                return native_actions(exe, arms[key], [encode(v) for v in views],
                                      stage, root(["closed-loop-v1", LABELS, (HERE/"features.py").read_text()]))
            w = learned["weights"]["coverage" if key == "fallback" else key]
            actions = native_actions(exe, w, [basis(v) for v in views], stage,
                                     root(["basis-v1", LABELS, STATUS, list(PHRASES)]))
            if key == "fallback":
                missing = [i for i, v in enumerate(views) if index(v) not in memory]
                if missing:
                    alt = native_actions(exe, arms["combined"], [encode(views[i]) for i in missing], stage,
                                         root(["closed-loop-v1", LABELS, (HERE/"features.py").read_text()]))
                    for i, a in zip(missing, alt, strict=True):
                        actions[i] = a
                    stats["calls"] += len(missing)
            return actions

        records = act(tools, db, cases, choose)
        results[key], scores[key] = summarize(records)
        if key == "fallback":
            results[key]["fallback_calls"] = stats["calls"]
    check(results["coverage"] == results["table"], "table and Q24 differ")
    rescued = scores["fallback"]-scores["coverage"]
    return dict(results=results, coverage_minus=compare(scores, "coverage", 24122601),
                fallback_delta=float(rescued.mean()))


def clarify(tools, db, cases, learned, exe):
    order = sorted(set(t.uid for t in cases), key=lambda uid: root(["clarify-v1", uid]))
    panel = {}
    # Ask only after reaching the operation state. The menu response exposes
    # just the request, not validity, order status, consent or the action.
    for percent in (0, 25, 50, 75, 100):
        responsive = set(order[:len(order)*percent//100])
        active = list(range(len(cases)))
        episodes = [Episode(tools, db, t) for t in cases]
        successes = queries = answers = 0
        for stage in range(3):
            if not active:
                break
            views = [episodes[i].observe() for i in active]
            for i, v in enumerate(views):
                if v.stage == 2 and index(v) is None:
                    queries += 1
                    t = cases[active[i]]
                    if t.uid in responsive:
                        views[i] = replace(v, text=TEXT["feedback"][t.goal])
                        answers += 1
            chosen = native_actions(exe, learned["weights"]["coverage"], [basis(v) for v in views],
                                    stage, root(["basis-v1", LABELS, STATUS, list(PHRASES)]))
            remaining = []
            for i, y in zip(active, chosen, strict=True):
                result = episodes[i].step(y)
                successes += result == "complete"
                if result == "continue":
                    remaining.append(i)
            active = remaining
        check(not active, "incomplete clarification")
        n = len(cases)
        panel[str(percent)] = dict(responsive_accounts=len(responsive), asked=queries, answered=answers,
                                   success=successes, attempts=n,
                                   utility={str(p): (successes-p*queries)/n for p in (0., .05, .2)})
    return panel


def evaluate(repo, work, exe):
    arms, freeze = model_a(work)
    learned = json.loads((work/"basis.json").read_bytes())
    stamp = json.loads((HERE/"freeze_B.json").read_bytes())
    check(stamp["records_root"] == root(learned) and stamp["templates"] == root(REQUESTS)
          and stamp["base"] == root(arms) and stamp["encoding"] == root((HERE/"coverage.py").read_text()),
          "unregistered version")
    tools, db = source_tools(repo)
    initial = root(db.model_dump())
    groups = partitions(db, repo/"data/tau2/results/final")
    check(freeze["groups"]["B"] == [len(groups["B"]), root(groups["B"])], "group drift")
    result = {}
    for scenario, words in REQUESTS.items():
        by_intent = dict(zip((REPORT, CANCEL, MOVE, RETURN), words, strict=True))
        cases = [replace(t, utterance=by_intent[t.goal]) for t in tasks(db, groups["B"], "feedback")]
        out = plan_records(tools, db, cases, arms, learned, exe)
        out["clarification"] = clarify(tools, db, cases, learned, exe)
        check(out["clarification"]["0"]["success"] == out["results"]["coverage"]["terminal"].get("complete", 0)
              and root(db.model_dump()) == initial, "clarification or pristine state")
        result[scenario] = out
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("repo", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--evaluate", type=Path)
    args = p.parse_args()
    result = (evaluate(args.repo, args.work, args.evaluate) if args.evaluate
              else prepare(args.repo, args.work))
    print(json.dumps(result, sort_keys=True, indent=2))
