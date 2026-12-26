"""The simulation process holds a single-use in-memory cache through both phases."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from .......data import require
from ..observation.endpoint import total, paired, limits
from ..observation.fixture import Fixtures
from ..observation.model import MISSING, QUERIES, USAGE, MENU, NTEST
from .meter import Meter
from .model import ARMS, ENCODERS, RECOVER, fit, bit
from .runner import DONE, MISS, sequence


def trial(site, arm, cache, receive, send, counts, clock, codec=None):
    selection = QUERIES[receive(1)[0]] if arm == "C" else "none"
    require(selection in QUERIES[:4], "fixed low-bandwidth control")
    planned = list(sequence(arm, selection)) if arm != "deny" else []
    meter = Meter(site, arm, selection, cache, codec)
    n, answer = 0, MISSING if arm == "deny" else 0
    while True:
        step, = receive(1)
        if step == DONE:
            break
        require(planned and step == planned.pop(0), "approved reads only")
        t = wall()
        result = meter.read(step)
        clock["read_ns"] += wall()-t
        n += 1
        if result == MISSING:
            planned.clear()
            answer = MISSING
        elif result == MISS:
            require(not planned and arm in RECOVER+("limited",), "controlled misses")
            if arm == "limited":
                answer = MISSING
            else:
                planned.append(USAGE)
        else:
            answer = result
        send(bytes([result]))
    invoked, denied = receive(2)
    require(not planned and n == invoked and denied == int(arm == "deny"), "independent read count")
    counts[arm] += n
    site.unchanged()
    return answer, meter


def score(data, answers, predictions):
    # All predictions including the uncompressed and denial controls are committed.
    ys = [data.label(t) for t in data.items]
    costs = {k: total(ys, predictions[k]) for k in ARMS}
    comparison = {k: {ref: paired(ys, v, predictions[ref]) for ref in ("none", "R", "full")}
                  for k, v in predictions.items()}
    bounds = {k: limits(ys, answers[k]) for k in ("none", "joint", "exact", "full")}
    ideal = fit([(r, x, y) for (r, x), y in zip(answers["full"], ys, strict=True)])
    bounds["any_bit"] = {k: dict(hits=sum(t[k].hits for t in ideal.values()),
                                utility=sum(t[k].utility for t in ideal.values())) for k in ENCODERS}
    return dict(totals=costs, paired=comparison, limits=bounds)


def run(repo, receive, send):
    timings, charge = Counter(), Counter()
    t0 = wall()
    data = Fixtures(repo, "train")
    _, fresh = data.sample(data.items[0])
    timings["train_inputs_ns"] = wall()-t0
    send(b"T")
    _, initial = trial(fresh, "setup", None, receive, send, charge, timings)
    cache = initial.cache
    require(cache is not None, "authorized training tariff")
    send(b"K")
    for item in data.items:
        r, site = data.sample(item)
        send(bytes([r]))
        x, _ = trial(site, "full", cache, receive, send, charge, timings)
        require(x in range(8), "training read")
        send(bytes([data.label(item)]))
    length = len(ENCODERS)*len(data.reasons)
    payload = iter(receive(length))
    tables = {r: {k: next(payload) for k in ENCODERS} for r in sorted(data.reasons.values())}
    send(bytes([charge["setup"], charge["full"]]))
    # Do not load test fixtures until the host explicitly acknowledges the training lock.
    if receive(1) == b"A":
        t1 = wall()
        data = Fixtures(repo, "test")
        timings["test_inputs_ns"] = wall()-t1
        send(b"R")
        answers, predictions = defaultdict(list), defaultdict(list)
        paid, checks = Counter(), Counter()
        for task in data.items:
            r, site = data.sample(task)
            send(bytes([r]))
            for arm in ARMS:
                codec = tables.get(r, {}).get(arm, 0)
                x, state = trial(site, arm, cache, receive, send, paid, timings, codec)
                y, = receive(1)
                require(y in MENU, "fixed action-set vocabulary")
                answers[arm].append((r, x))
                predictions[arm].append(y)
                if arm in ENCODERS:
                    checks["correct_projection"] += int(x == bit(codec, state.observed))
                send(b"K")
            for arm in ("full", *RECOVER):
                checks[arm+"_same_read"] += int(answers[arm][-1] == answers["two"][-1])
                checks[arm+"_same_prediction"] += int(predictions[arm][-1] == predictions["two"][-1])
            for arm in ("deny", "limited"):
                checks[arm+"_fallback"] += int(answers[arm][-1][1] == MISSING and
                                              predictions[arm][-1] == predictions["none"][-1])
        require(len(predictions["joint"]) == NTEST, "all predictions before evaluation")
        ts = wall()
        report = score(data, answers, predictions)
        report.update(checks=checks, calls=paid, unchanged=len(ARMS)*NTEST)
        timings["evaluate_ns"] = wall()-ts
    else:
        report = {}
    return dict(summary=report, clock=timings)


def main(repo):
    def receive(n):
        raw = sys.stdin.buffer.read(n)
        require(len(raw) == n, "local order")
        return raw

    def send(raw):
        require(sys.stdout.buffer.write(raw) == len(raw), "complete local message")
        sys.stdout.buffer.flush()
    result = run(repo, receive, send)
    send(json.dumps(result, sort_keys=True, separators=(",", ":")).encode("ascii"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
