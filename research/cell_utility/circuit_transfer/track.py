"""Causal, per-episode weighted experts. No access to hidden teacher identity."""
from collections import Counter, defaultdict
from fractions import Fraction as Q
from functools import lru_cache

import numpy as np

from teachers import mean, metric, moments, prefix, require

RULES = ("fixed_sum", "fixed_vote", "track_sum", "track_vote", "once")
SCALE = 1 << 32


@lru_cache(None)
def log_upper(n, d):
    """Rational upper bound on ln(n/d) for n >= d > 0 by range reduction and positive terms."""
    require(type(n) is int and type(d) is int and n >= d > 0, "log domain")
    if n > 2*d:
        return log_upper(2, 1)+log_upper(n, 2*d)
    z = Q(n-d, n+d)
    terms = 16
    lower = sum(2*z**(2*j+1)/(2*j+1) for j in range(terms))
    return lower+2*z**(2*terms+1)/((2*terms+1)*(1-z*z))


def guarantee(prior, after, total, errors, product):
    """Verify the exact normalization identity and the exponential-weights loss bound."""
    n = sum(prior)
    require(len(prior) == len(after) and total > 0 and
            product == Q(sum(after), n*(1 << total)), "normalizer")
    terms = []
    for a, b in zip(prior, after):
        ratio, rem = divmod(b, a)
        require(rem == 0 and ratio > 0 and ratio & (ratio-1) == 0, "weight")
        mistakes = total-(ratio.bit_length()-1)
        require(0 <= mistakes <= total and product >= Q(a, n*(1 << mistakes)), "expert floor")
        terms.append(2*(log_upper(n, a)+mistakes*log_upper(2, 1)))
    cap = min(terms)
    require(0 <= errors <= min(Q(total), cap), "expected error bound")
    return cap


def ballot(labels, weights, classes):
    tally = [0]*classes
    for label, w in zip(labels, weights, strict=True):
        tally[label] += w
    return tally.index(max(tally))


def blend(scores, weights):
    # In the rare long episode case, use unbounded integer arithmetic.
    bound = 65*8*prefix.Q*sum(weights)
    if bound >= 1 << 63:
        return int(np.argmax(np.asarray(weights, dtype=object)@scores.astype(object)))
    return int((np.asarray(weights, dtype=np.int64)@scores).argmax())


def path(logits, prior, labels):
    """Each logit row is computed on the pre-action prefix. This loop reads one new label at a time."""
    steps, m, classes = logits.shape
    require(len(prior) == m and 1 <= m <= 24 and all(type(t) is int and t > 0 for t in prior)
            and sum(prior) == 24 and steps == len(labels) and 0 < steps < 512
            and logits.dtype == np.int64 and 1 < classes <= 16
            and logits.max() <= 65*8*prefix.Q and logits.min() >= -65*8*prefix.Q, "expert input")
    predictions = {r: [] for r in RULES}
    after = list(prior)
    choice = None
    error, product = Q(), Q(1)
    probabilities, any_change = [], 0
    for t, row in enumerate(logits):
        pred = row.argmax(1).tolist()
        fixed = blend(row, prior)
        predictions["fixed_sum"].append(fixed)
        predictions["fixed_vote"].append(ballot(pred, prior, classes))
        predictions["track_sum"].append(blend(row, after))
        predictions["track_vote"].append(ballot(pred, after, classes))
        if t == 3:
            choice = after.index(max(after))
        predictions["once"].append(fixed if choice is None else pred[choice])
        # Only here is the teacher action at this position observed.
        y = int(labels[t])
        require(0 <= y < classes, "action")
        good = [int(v == y) for v in pred]
        right = Q(sum(w*r for w, r in zip(after, good)), sum(after))
        error += 1-right
        product *= (1+right)/2
        probabilities.append(right)
        any_change += int(0 < sum(good) < len(good) and t+1 < steps)
        after = [v << b for v, b in zip(after, good)]
    cap = guarantee(prior, after, steps, error, product)
    info = dict(episodes=1, positions=steps, feedback_with_disagreement=any_change,
                multiplications_full=m*steps, multiplications_once=m*min(3, steps)+max(0, steps-3),
                multiplications_single=steps, routed=max(0, steps-3),
                bound_shorter=int(cap < steps), verified=1)
    return predictions, probabilities, info


def groups(study, rows, probabilities, tools):
    # Exact fractions are evaluated inside each task. Only the reported summary is rounded down.
    counter = defaultdict(list)
    for row, value in zip(rows, probabilities, strict=True):
        if not tools or row.y != 0:
            counter[row.source].append(value)
    scores = defaultdict(list)
    for key, group in counter.items():
        scores[study.cluster[key]].append(sum(group)/len(group))
    value = mean({k: sum(v)/len(v) for k, v in scores.items()})
    require(0 <= value <= 1, "expected fraction")
    return Q((value*SCALE).__floor__(), SCALE)


class Replay:
    def __init__(self, study, episodes, target):
        rows, bounds = [], []
        for ep in episodes:
            if prefix.task_root(study.domain, ep["task_id"]) in study.blocks[2]:
                before = len(rows)
                rows.extend(prefix.project(study.domain, target, ep))
                require(len(rows) > before, "empty episode")
                bounds.append(slice(before, len(rows)))
        archive = study.collect(target, 2)
        require(len(rows) == len(archive) and set(rows) == set(archive), "coverage")
        self.study, self.rows, self.bounds = study, rows, bounds
        self.x, y = moments.matrix(rows, study.actions)
        self.y = y.argmax(1)

    def measure(self, heads, sizes):
        bank = np.stack([self.x@h for h in heads], axis=1)
        predictions = {r: [] for r in RULES}
        info, probabilities = Counter(), []
        for ix in self.bounds:
            out, p, costs = path(bank[ix], sizes, self.y[ix])
            for name in RULES:
                predictions[name].extend(out[name])
            probabilities.extend(p)
            info.update(costs)
        for name, seq in predictions.items():
            for tools in (True, False):
                suffix = "_tools" if tools else "_full"
                info[name+suffix] = mean(metric(self.study, self.rows, seq, tools=tools))
            info[name+"_hits"] = int((self.y == seq).sum())
        info["sample_full_floor"] = groups(self.study, self.rows, probabilities, False)
        info["sample_tools_floor"] = groups(self.study, self.rows, probabilities, True)
        for name, base in (("track_vote", "fixed_vote"), ("track_sum", "fixed_sum"), ("once", "fixed_sum")):
            a, b = np.array(predictions[name]), np.array(predictions[base])
            info[name+"_changed"] = int((a != b).sum())
            info[name+"_corrected"] = int(((a == self.y) & (b != self.y)).sum())
            info[name+"_lost"] = int(((b == self.y) & (a != self.y)).sum())
            require(info[name+"_hits"]-info[base+"_hits"] == info[name+"_corrected"]-info[name+"_lost"],
                    "change ledger")
        return dict(info)
