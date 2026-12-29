"""Post hoc failure-alert losses and rankings from the frozen online forecasts."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np


PANEL = "fb65fc1a328662a672f7bef9c340536cc50183801ddcb41f70cdcc1c2ad7612a"
METHODS = ("half", "constant", "markov", "ema", "rare", "frequent", "repeat",
           "no_stem", "compact_mix", "compact", "outside", "inside", "unmodified", "mean_unseen")
CONTROLS = ("always_success", "always_failure")
SIZES = ("0.1B", "0.5B", "1B")
LEVELS = ("event", "workflow", "repository")
# Cost of a false alarm relative to one missed failure. No fitting or optimization.
COSTS = (.05, .1, .2, .5, 1., 2., 5., 10., 20.)
TOL = 1.e-12


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load_panel(folder):
    data = (folder/"panel.json").read_bytes()
    require(sha256(data).hexdigest() == PANEL, "different evaluation panel")
    streams = json.loads(data)
    outcomes, groups = [], []
    for stream in streams:
        y = stream["y"]
        require(len(y) == len(stream["run_ids"]) == len(stream["t"]) and
                48 <= len(y) <= 128 and all(type(x) is int and x in (0, 1) for x in y)
                and stream["t"] == sorted(set(stream["t"])), "malformed stream")
        # Failure is positive. First scored target is the ninth observed outcome.
        alerts = np.array(y[8:]) == 0
        outcomes.append(alerts)
        groups.append(dict(repo=stream["repo"], workflow=stream["workflow"],
                           n=len(alerts), failures=int(alerts.sum())))
    fail = np.concatenate(outcomes)
    require(len(groups) == 17 and len(fail) == 1805, "unexpected panel shape")
    return groups, fail


def load_scores(folder, replays, size, groups, fail):
    card = json.loads((folder/(size+".json")).read_bytes())
    require(card["panel"] == PANEL and card["size"] == size and card["n"] == fail.size
            and set(card["methods"]) == set(METHODS)
            and len(card["streams"]) == len(groups), "scorecard identity")
    scores = {}
    with np.load(replays/(size+".npz"), allow_pickle=False) as archive:
        for key in METHODS:
            values = archive[key]
            require(values.shape == fail.shape and values.dtype.kind == "f"
                    and np.all((values >= 0.) & (values <= 1.))
                    and sha256(values.tobytes()).hexdigest() == card["outputs"][key],
                    "invalid probability payload " + key)
            scores[key] = values.astype(np.float64)
    offset = 0
    for group, row in zip(groups, card["streams"], strict=True):
        require(all(row[k] == group[k] for k in ("repo", "workflow", "n")), "workflow order")
        span = slice(offset, offset+group["n"])
        target = ~fail[span]
        for key in METHODS:
            loss = float(np.mean((scores[key][span]-target)**2))
            require(abs(loss-row["loss"][key]) < TOL, "shifted scores " + key)
        offset = span.stop
    require(offset == fail.size, "unused rows")
    scores["always_success"] = np.ones(len(fail))
    scores["always_failure"] = np.zeros(len(fail))
    return scores, card["parent"], card["pin"]


def weights(groups):
    by_repo = Counter(g["repo"] for g in groups)
    n = sum(g["n"] for g in groups)
    a = np.concatenate([np.full(g["n"], 1./(len(groups)*g["n"])) for g in groups])
    b = np.concatenate([np.full(g["n"], 1./(len(by_repo)*by_repo[g["repo"]]*g["n"]))
                        for g in groups])
    out = np.stack((np.full(n, 1./n), a, b))
    require(np.all(abs(out.sum(axis=1)-1) < TOL), "normalization")
    return out


def classification(fail, p_success, c=1.):
    require(c > 0 and math.isfinite(c), "invalid cost ratio")
    # A tie goes to success, matching the original >= 0.5 rule at equal costs.
    alarm = p_success < 1./(1.+c)
    return np.stack((alarm & fail, alarm & ~fail, ~alarm & fail, ~alarm & ~fail))


def divide(a, b):
    return float(a/b) if b > 0 else None


def exact_confusion(groups, counts, indices=None):
    """Preclude roundoff moving interval endpoints at a cost tie."""
    if indices is None:
        indices = list(range(len(groups)))
    lengths = [groups[i]["n"] for i in indices]
    repo_n = Counter(groups[i]["repo"] for i in indices)
    denominators = ([sum(lengths)]*len(indices),
                    [len(indices)*n for n in lengths],
                    [len(repo_n)*repo_n[groups[i]["repo"]]*n
                     for i, n in zip(indices, lengths, strict=True)])
    return [[sum(Fraction(counts[i][k], div) for i, div in zip(indices, level, strict=True))
             for k in range(4)] for level in denominators]


def omission(groups, counts):
    result = []
    for repo in sorted({g["repo"] for g in groups}):
        keep = [i for i, s in enumerate(groups) if s["repo"] != repo]
        summary = exact_confusion(groups, counts, keep)
        total = [sum(counts[i][k] for i in keep) for k in range(4)]
        # At unit cost, change from always predicting success is FP minus TP.
        result.append(total + [float(t[1]-t[0]) for t in summary])
    return result


def fixed_boundaries(confusion):
    # L = FN + c FP. Compare to each constant policy and to the lower envelope
    # of all fixed 0.5 decisions. Endpoints for the latter include ties.
    result = {}
    for name, (tp, fp, fn, tn) in confusion.items():
        low = divide(fn, tn)
        high = divide(tp, fp)
        possible = (tp > 0 and tn > 0 and fn*fp < tp*tn)
        lo, hi = 0., math.inf
        for other in confusion.values():
            slope = fp-other[1]
            gap = other[2]-fn
            if slope > 0:
                hi = min(hi, gap/slope)
            elif slope < 0:
                lo = max(lo, gap/slope)
            elif gap < 0:
                hi = -1.
        best = None if hi <= 0 or lo > hi else [float(lo), None if math.isinf(hi) else float(hi)]
        result[name] = dict(strictly_beats_both=[low, high] if possible else None,
                            minimum_including_ties=best)
    return result


def rank(fail, p_success, budget):
    """Tie-block AUC, noninterpolated average precision, and tie-averaged top-k hits."""
    n = fail.size
    require(type(budget) is int and 0 <= budget <= n and n > 0, "alarm budget")
    order = np.argsort(p_success, kind="stable")
    sorted_p = p_success[order]
    starts = np.r_[0, np.flatnonzero(np.diff(sorted_p))+1]
    count = np.diff(np.r_[starts, n])
    positives = np.add.reduceat(fail[order].astype(np.int64), starts)
    negatives = count-positives
    picked = np.minimum(count, np.maximum(0, budget-starts))
    hits = float(np.sum(positives*picked/count))
    pos, neg = int(fail.sum()), int((~fail).sum())
    if not pos or not neg:
        return None, None, hits
    # Lower success probability ranks ahead. Each tied positive-negative pair counts 1/2.
    later = neg-np.cumsum(negatives)
    auc = float(np.sum(positives*(later+.5*negatives))/(pos*neg))
    ap = float(np.sum(positives*np.cumsum(positives)/np.cumsum(count))/pos)
    return auc, ap, hits


def means(rows):
    return dict(roc_auc=float(np.mean([r[0] for r in rows])),
                average_precision=float(np.mean([r[1] for r in rows])),
                prevalence=float(np.mean([r[2] for r in rows])))


def ranking(groups, fail, score, budgets):
    auc, ap, pooled_hits = rank(fail, score, sum(budgets))
    eligible, by_repo = [], {}
    hits = chance = 0.
    offset = 0
    for g, k in zip(groups, budgets, strict=True):
        span = slice(offset, offset+g["n"])
        z = fail[span]
        a, b, h = rank(z, score[span], k)
        hits += h
        chance += k*float(z.mean())
        if a is not None:
            item = (a, b, float(z.mean()))
            eligible.append(item)
            by_repo.setdefault(g["repo"], []).append(item)
        offset = span.stop
    ranked = dict(event=dict(roc_auc=auc, average_precision=ap, prevalence=float(fail.mean())),
                  workflow=means(eligible),
                  repository=means([np.mean(r, axis=0) for r in by_repo.values()]))
    matched = dict(alarms=sum(budgets), pooled_hits=pooled_hits,
                   pooled_random_hits=sum(budgets)*float(fail.mean()),
                   fixed_per_stream_hits=hits, fixed_per_stream_random_hits=chance)
    return ranked, matched


def analyze(groups, fail, scores):
    w = weights(groups)
    counts = {k: classification(fail, p) for k, p in scores.items()}
    splits = np.cumsum([g["n"] for g in groups])[:-1]
    budgets = [int((block < .5).sum()) for block in np.split(scores["inside"], splits)]
    totals = {k: w @ values.T for k, values in counts.items()}
    grouped = {k: [v.sum(axis=1).tolist() for v in np.split(values, splits, axis=1)]
               for k, values in counts.items()}
    exact = {k: exact_confusion(groups, blocks) for k, blocks in grouped.items()}
    bounds = [fixed_boundaries({k: values[j] for k, values in exact.items()}) for j in range(3)]
    results = {}
    for key, p in scores.items():
        baseline = counts[key]
        counts_by_stream = grouped[key]
        require(np.max(abs(totals[key]-np.asarray(exact[key], float))) < TOL, "weight mismatch")
        ranking_result, matched = ranking(groups, fail, p, budgets)
        c0 = baseline.sum(axis=1)
        result = dict(counts=c0.tolist(), by_stream=counts_by_stream,
                      leave_one_repository_out=omission(groups, counts_by_stream),
                      rank=ranking_result, matched_alert_budget=matched, fixed_05={}, cost_policy=[])
        for j, level in enumerate(LEVELS):
            tp, fp, fn, tn = totals[key][j]
            result["fixed_05"][level] = dict(confusion=totals[key][j].tolist(),
                                             equal_cost=float(fn+fp), recall=divide(tp, tp+fn),
                                             precision=divide(tp, tp+fp), fpr=divide(fp, fp+tn),
                                             **bounds[j][key])
        for c in COSTS:
            current = classification(fail, p, c)
            if c == 1.:
                require(np.array_equal(current, baseline), "equal-cost inconsistency")
            measures = w @ current.T
            scenario = [c, 1./(1.+c), *current.sum(axis=1).tolist()]
            for j in range(3):
                _, fp, fn, _ = measures[j]
                scenario.extend([float(fn+c*fp), float(totals[key][j, 2]+c*totals[key][j, 1])])
            result["cost_policy"].append(scenario)
        results[key] = result
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research", type=Path, help="folder with panel.json and frozen scorecards")
    parser.add_argument("replays", type=Path, help="folder with the three existing NPZ files")
    args = parser.parse_args()
    groups, fail = load_panel(args.research)
    eligible = [g for g in groups if 0 < g["failures"] < g["n"]]
    metadata = dict(scope="Post hoc on saved forecasts only. Failure positive. Ties predict success.",
                    panel_sha256=PANEL, events=len(fail), failures=int(fail.sum()), streams=groups,
                    ranking_eligible_workflows=len(eligible),
                    ranking_eligible_repositories=len({g["repo"] for g in eligible}),
                    counts_order=["TP", "FP", "FN", "TN"], levels=list(LEVELS),
                    omitted_in_order=sorted({g["repo"] for g in groups}),
                    omission_columns=["TP", "FP", "FN", "TN", "event_delta_vs_always_success",
                                      "workflow_delta_vs_always_success",
                                      "repository_delta_vs_always_success"],
                    cost_policy_columns=["false_alarm_cost_per_miss", "threshold_success",
                                         "TP", "FP", "FN", "TN",
                                         "event_policy", "event_fixed",
                                         "workflow_policy", "workflow_fixed",
                                         "repository_policy", "repository_fixed"],
                    interval_note="null interval is empty. null upper endpoint means infinity.")
    print(json.dumps(metadata, separators=(",", ":"), allow_nan=False))
    for size in SIZES:
        scores, parent, pin = load_scores(args.research, args.replays, size, groups, fail)
        for name, result in analyze(groups, fail, scores).items():
            print(json.dumps(dict(size=size, parent=parent, pin=pin, method=name, **result),
                             separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
