"""The receiver can issue one request per transition. Its input contains no bank of priors."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import cho_factor, cho_solve

from ..growth.model import DEPTH, PENALTY, energy, moments
from ..samples import check
from .wire import GUIDE, LOCAL, MODEL, NODES, PING, TASKS, WIDTH, limit

POLICIES = ("global", "adjacent", "free", "adjacent_skip", "free_skip")
BUDGETS = tuple(range(1, 7))
MAIN = 3
NEUTRAL = np.zeros((WIDTH, TASKS))
NEUTRAL[-1] = .5


class Frame:
    """Memoize a block by the supplied prior's actual bytes, for replaying identical inputs."""
    def __init__(self, g, b, rows):
        self.factor = None if g is None else cho_factor(g+4*np.eye(WIDTH), check_finite=False)
        self.b = b
        self.rows = rows
        self.stat = None
        self.predictions = {}
        self.observed = {}

    def predict(self, prior):
        key = prior.tobytes()
        if key not in self.predictions:
            self.predictions[key] = prior if self.factor is None else cho_solve(
                self.factor, self.b+4*prior, check_finite=False)
        return self.predictions[key]

    def reveal(self, predictions):
        if self.stat is None:
            self.stat = moments(self.rows)
        loss = {}
        for i, w in predictions.items():
            k = w.tobytes()
            if k not in self.observed:
                self.observed[k] = float(energy(self.stat, w)/len(self.rows))
            loss[i] = self.observed[k]
        return loss, self.stat


class Support:
    """The next block is created only after the previous one has been observed."""
    def __init__(self, rows, order):
        self.parts = [[rows[j] for j in block] for block in order]
        self.frames = []

    def __len__(self):
        return len(self.parts)

    def frame(self, t, g, b):
        if len(self.frames) == t:
            self.frames.append(Frame(g, b, self.parts[t]))
        return self.frames[t]


@dataclass
class Run:
    chosen: int
    parent: np.ndarray
    history: list
    fetch: list
    observed: list
    switched: int
    pruned: int
    ejected: int
    estimates: int
    comparisons: int


def query(policy, active, tried, template, profile):
    adjacent = policy.startswith("adjacent")
    options = [j for j in range(1, NODES) if j not in tried and (not adjacent or (j-1)//2 in active)]
    if not options:
        return None, 0
    scores = ((template-profile)**2).mean(axis=1)
    dest = min(options, key=lambda x: (scores[x], x))
    if policy.endswith("_skip") and min(scores[i] for i in active)-scores[dest] < PENALTY:
        return None, len(options)
    return dest, len(options)


def replay(feed, client, policy, budget, fault=None, previous=None):
    check(policy in POLICIES and budget in BUDGETS, "treatment")
    if not client.take(PING, cut=(fault == "version")):
        check(previous is not None, "need prior valid release")
        return previous
    root = client.take(MODEL, 0, cut=(fault == "root"))
    if root is None:
        return Run(LOCAL, NEUTRAL, [LOCAL]*(len(feed)+1), [-1]*len(feed), [], 0, 0, 0, 0, 0)
    guide = client.take(GUIDE) if budget > 1 and policy != "global" else None
    active, tried, gain = {0: root}, {0}, {0: 0.}
    history, fetch, observed = [0], [], []
    g = b = None
    comparisons = estimates = switched = pruned = ejected = 0
    for t in range(len(feed)):
        frame = feed.frame(t, g, b)
        pred = {i: frame.predict(h) for i, h in active.items()}
        estimates += len(pred)
        loss, stat = frame.reveal(pred)
        observed.append(loss[history[-1]])
        g = stat[0] if g is None else g+stat[0]
        b = stat[1] if b is None else b+stat[1]
        for i in active:
            gain[i] += loss[0]-loss[i]
        choice = min(active, key=lambda i: (PENALTY*DEPTH[i]-gain[i]/(t+1), i))
        old = history[-1]
        switched += int(choice != old)
        pruned += int(DEPTH[choice] < DEPTH[old])
        ejected += int(old > 0 and choice == 0)
        history.append(choice)
        nxt = None
        if t+1 < len(feed) and guide is not None and len(tried) < budget:
            nxt, searched = query(policy, active, tried, guide, b[-1, :TASKS]/g[-1, -1])
            comparisons += searched
            if nxt is not None:
                tried.add(nxt)
                candidate = client.take(MODEL, nxt, cut=(fault == "third" and len(tried) == 3))
                if candidate is not None:
                    active[nxt] = candidate
                    gain[nxt] = 0.
        fetch.append(-1 if nxt is None else nxt)
    check(client.link.size <= limit(budget), "cap")
    if not fault and policy in ("adjacent", "free"):
        check(client.link.size == limit(budget), "matched budget")
    return Run(history[-1], active[history[-1]], history, fetch, observed,
               switched, pruned, ejected, estimates, comparisons)
