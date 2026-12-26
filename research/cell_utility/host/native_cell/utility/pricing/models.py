"""Prefix-only reconstruction, fixed Q24 readouts and offline logistic calibration."""
from collections import Counter, defaultdict
import math

import numpy as np

from host import LEARN, SHADOW
from prefix import ACTIONS, Prefix, Q, read, root, split, task_root
from stream_owner import heads, require
from ..reader import catalog
from ..windows import project

TARGETS = ("gpt", "o4")
TEACHERS = ("gpt", "claude", "o4")
MODELS = ("host", "cell", "pool", "two", "cal_count", "host_cal", "cell_cal", "joint")
BASE = "host_cal"
FULL = "joint"


def load(archive, domain, teacher, phase, roster=None):
    tasks, episodes = read(archive, domain, teacher)
    require(roster is None or tasks == roster, "task mismatch")
    early, test = split(tasks)
    k = len(tasks)//2
    parts = dict(train=tasks[:k], calibrate=early[k:], test=test)
    require(sum(parts.values(), []) == tasks and len(tasks) == len(set(tasks)), "partition")
    selected = parts[phase]
    by_key = defaultdict(list)
    for ep in episodes:
        by_key[task_root(domain, ep["task_id"])].append(ep)
    report = Counter(tasks=len(selected))
    groups = []
    for key in selected:
        episodes = sorted(by_key[key], key=lambda ep: ep["trial"])
        require(len(episodes) == 4, "trial inventory")
        if phase == "train":
            episodes = episodes[:1]
            if episodes[0]["reward_info"]["reward"] != 1:
                report["unsuccessful"] += 1
                continue
        report["trials"] += len(episodes)
        trials = [list(project(ep["messages"], report)) for ep in episodes]
        require(any(trials), "empty task")
        groups.append(trials)
    return tasks, dict(report), groups


def ordinary(counts):
    # Independent half-up division, algebraically equal to the integer expression in Rust.
    values = []
    for no, yes in counts:
        whole, remainder = divmod((yes+1)*Q, no+yes+2)
        values.append(whole+int(2*remainder >= no+yes+2))
    return values


def structural(owner, shadow):
    with owner.host._transaction():
        owner._authorize(shadow, SHADOW)
        stats = owner.host._store._read()[2]
        require((stats[:,64,64] > 0).all(), "missing head")
        return heads(stats)


class HostScores:
    def __init__(self, domain, weights):
        self.alias = ACTIONS[domain].index(next(iter(catalog(domain).values())))
        self.weights = weights
        self.cache = {}

    def at(self, depth, state):
        if (depth, state) not in self.cache:
            history = Prefix()
            # With only one registered action, prior parallel flags except the last are overwritten.
            for i in range(depth):
                history.observe_action(self.alias, i == depth-1 and state in (2,4))
            kind = "tool" if depth else "user"
            x = np.asarray((*history.before(kind), 1), dtype=np.int64)
            values = np.asarray(self.weights["after_"+kind])@x
            winners = np.flatnonzero(values == values.max())
            hint = -1 if len(winners) != 1 else int(winners[0] == self.alias)
            self.cache[depth, state] = (int(values[self.alias]-values[0])/Q, hint)
        return self.cache[depth, state]


def designs(z, p):
    return {"host_cal":[1., z], "cell_cal":[1., 2*p/Q-1], "joint":[1., z, 2*p/Q-1]}


def logistic_fit(X, y):
    x = np.asarray(X, dtype=np.float64)
    labels = np.asarray(y, dtype=np.float64)
    beta = np.zeros(x.shape[1])
    for _ in range(80):
        p = 1/(1+np.exp(-x@beta))
        g = x.T@(p-labels)+beta
        if np.linalg.norm(g, ord=np.inf) < 1e-8:
            return beta.tolist()
        h = x.T@((p*(1-p))[:, None]*x)+np.eye(len(beta))
        beta -= np.linalg.solve(h, g)
    raise ValueError("Newton did not converge")


def calibrate(owner, shadow, feedback, groups, host_scores, cells, *, approved=False):
    require(approved is True, "calibration approval")
    def check():
        with owner.host._transaction():
            owner._authorize(shadow, SHADOW)
            owner._base(shadow[0], feedback, LEARN)
            return owner._epoch(), owner.host._store._read()[-1]

    generation = check()
    xs, labels = defaultdict(list), []
    tally = [[0,0] for _ in range(5)]
    for trials in groups:
        for windows in trials:
            for batches in windows:
                for i, current in enumerate((*batches, 0)):
                    state = 0 if not i else batches[i-1]+2*int(i > 1)
                    z, _ = host_scores.at(i, state)
                    for name, x in designs(z, cells[state]).items():
                        xs[name].append(x)
                    y = int(current > 0)
                    labels.append(y)
                    tally[state][y] += 1
    beta = {name: logistic_fit(x, labels) for name, x in xs.items()}
    require(generation == check(), "changed calibration")
    return dict(beta=beta, counts=tally, direct=ordinary(tally))


def q24(p):
    return max(0, min(Q, math.floor(Q*p+.5)))


def predict(z, state, p, cal):
    result = dict(host=q24((1+z)/2), cell=p, cal_count=cal["direct"][state])
    for k, x in designs(z, p).items():
        logit = math.fsum(i*j for i, j in zip(x, cal["beta"][k], strict=True))
        result[k] = q24(1/(1+math.exp(-logit)))
    return result


def fingerprint(weights, train):
    return root(["host-and-counts-v1", weights, train])
