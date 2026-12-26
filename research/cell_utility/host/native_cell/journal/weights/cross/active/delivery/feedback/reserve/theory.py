"""Prefix-by-prefix deletion oracle. Evaluation data never enter SDK admission."""
from collections import Counter
from functools import lru_cache
import json
from time import perf_counter_ns as clock

from ....tree import answer
from ..policy import MAIN, SUPPORT, UNIVERSE, WORLDS, Policy
from ..theory import demos


def matching(x, y):
    return SUPPORT[x] if y else UNIVERSE ^ SUPPORT[x]


def decide(state, x):
    return int(2*(state & SUPPORT[x]).bit_count() > state.bit_count())


class Filter:
    def __init__(self, initial):
        self.zero = Policy("vote", initial).state
        self.one = 0

    def ask(self, x, spare):
        subset = (self.zero | self.one) if spare else self.zero
        yes = subset & SUPPORT[x]
        return bool(yes and yes != subset)

    def record(self, x, y):
        mask = matching(x, y)
        self.one = (self.one & mask) | (self.zero & ~mask)
        self.zero &= mask
        if not self.zero:
            raise ValueError("inconsistent service")


class Trace:
    """One explicit posterior for each single deletion at each completed prefix."""
    def __init__(self, initial):
        self.current = Policy("vote", initial).state
        self.without = []

    def step(self, x, y, observed):
        old = self.current
        if observed:
            mask = matching(x, y)
            self.current &= mask
            self.without = [s & mask for s in self.without]
        self.without.append(old)


@lru_cache(maxsize=8192)
def predictions(state):
    return sum(decide(state, x) << j for j, x in enumerate(MAIN))


@lru_cache(maxsize=8192)
def weights(state):
    policy = Policy("vote")
    policy.state = state
    return policy.weights()


def compare(ref, trial, totals, *, required):
    if len(ref.without) != len(trial.without) or ref.current != trial.current:
        raise ValueError("ordinary service diverged")
    totals.update(prefixes=1, cases=len(ref.without))
    for a, b in zip(ref.without, trial.without, strict=True):
        if a == b:
            continue
        if (a & b) != a or required:
            raise ValueError("unexpected deletion posterior")
        count = (predictions(a) ^ predictions(b)).bit_count()
        totals.update(wider=1, extra=b.bit_count()-a.bit_count(),
                      different_weights=int(weights(a) != weights(b)),
                      changed=int(count > 0), decisions=count)


def route(env, initial, adaptive, *, omit=False, original=None):
    """Counterfactuals use fresh labels at actual inputs. They have no effect on the ledger."""
    current = Policy("vote", initial)
    remainder = list(MAIN if original is None else original)
    path = []
    directions = []
    errors = []
    last = 0
    while remainder:
        x = remainder.pop(-1 if adaptive and last else 0)
        yhat = current.predict(x)
        truth = answer(env, x)
        errors.append(int(yhat != truth))
        if path or not omit:
            current.update(x, truth)
        path.append(x)
        directions.append(yhat)
        last = yhat
    return tuple(path), tuple(directions), sum(errors)


def stream(env, initial, adaptive, counters):
    path, actions, errors = route(env, initial, adaptive)
    ref = Trace(initial)
    trials = {name: (Filter(initial), Trace(initial)) for name in ("ordinary", "reserve")}
    for i, (x, chosen) in enumerate(zip(path, actions, strict=True)):
        y = answer(env, x)
        ref.step(x, y, True)
        for name, (live, trace) in trials.items():
            spare = name == "reserve"
            if decide(live.zero, x) != chosen:
                raise ValueError("different proposed route")
            keep = live.ask(x, spare)
            if keep:
                live.record(x, y)
            trace.step(x, y, keep)
            if trace.current != live.zero or live.one & live.zero:
                raise ValueError("invalid count class")
            union = 0
            for state in trace.without:
                union |= state
            if union != live.zero | live.one:
                raise ValueError("one-deletion filter")
            target = counters[name]
            target["all"].update(stored=int(keep))
            compare(ref, trace, target["all"], required=spare)
            if i+1 == len(path):
                compare(ref, trace, target["last"], required=spare)
    future, alt, new_misses = route(env, initial, adaptive, omit=True)
    fixed, shadow, old_misses = route(env, initial, False, omit=True, original=path)
    if not adaptive and (fixed != future or alt != shadow or old_misses != new_misses):
        raise ValueError("fixed control")
    counters["routing"].update(worlds=1, errors=errors, fresh_errors=new_misses,
                               shadow_errors=old_misses, rerouted=int(path != future),
                               changed_errors=int(new_misses != old_misses),
                               differences=sum(x != y for x, y in zip(path, future)),
                               more=max(new_misses-old_misses, 0),
                               less=max(old_misses-new_misses, 0))


def run():
    start = clock()
    result = {}
    for adaptive, name in ((False, "fixed"), (True, "adaptive")):
        result[name] = {}
        for warm, prefix in ((False, "cold"), (True, "prior")):
            counters = {k: dict(all=Counter(), last=Counter()) for k in ("ordinary", "reserve")}
            counters["routing"] = Counter()
            for env in WORLDS:
                stream(env, demos(env) if warm else (), adaptive, counters)
            result[name][prefix] = counters
    return dict(streams=result, elapsed_ns=clock()-start)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
