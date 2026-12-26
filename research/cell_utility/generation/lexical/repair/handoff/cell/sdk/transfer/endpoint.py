"""Isolated public simulator and evaluator, with no test label access before predictions."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from .......data import require
from ..cachebit.endpoint import trial
from ..cachebit.runner import DONE
from ..observation.fixture import Fixtures
from ..observation.model import BIND, DETAILS, USAGE, MISSING, MENU, PERMUTATIONS
from ..quotient.codec import MAPS, REASONS, token, unpack_map
from ..quotient.endpoint import transaction
from .metrics import evaluate, semantics
from .model import ARMS, DIRECT, ENCODERS, PROJECT, RECOVER
from .roster import HERE, N, gather


def basic(site, k, receive, send):
    site.start()
    require(receive(1) == bytes([BIND]) and site.observe(BIND, k) == 0, "approved customer lookup")
    send(bytes([0]))
    step = USAGE if k == "U" else DETAILS
    require(receive(1) == bytes([step]), "approved one-bit or two-bit projection")
    x = site.observe(step, k)
    send(bytes([x]))
    require(receive(3) == bytes([DONE, 2, 0]), "matching reads")
    site.unchanged()
    return x


def test(repo, train, cache, tables, mapping, receive, send, clock):
    start = wall()
    tasks, groups, panel = gather(repo)
    require(panel == json.loads((HERE/"panel.json").read_text()), "predeclared external panel")
    clock["roster_ns"] = wall()-start
    send(b"R")
    answers, submitted = defaultdict(list), defaultdict(list)
    reasons, controls = [], []
    calls, checks = Counter(), Counter()
    for item in tasks:
        r = train.reasons.get(item["user_scenario"]["instructions"]["reason_for_call"], 0)
        require(r in REASONS, "existing reason")
        reasons.append(r)
        site = None
        try:
            _, site = train.sample(item)
        except (ValueError, KeyError, AttributeError, AssertionError):
            pass
        valid = site is not None and site.valid
        checks["unsupported"] += int(not valid)
        send(bytes([r, int(valid)]))
        for arm in ARMS:
            if not valid:
                x = MISSING
                pair = receive(2)
            elif arm in PROJECT:
                visible = None if arm in ("blind", "raw", "ur") else r
                y, word = transaction(site, cache, arm, mapping.get(arm), visible, receive, send)
                x = token(arm, word)
                pair = bytes([y, receive(1)[0]])
                calls[arm] += 2
            elif arm in DIRECT:
                x = basic(site, arm, receive, send)
                calls[arm] += 2
                pair = receive(2)
            else:
                table = tables[r][arm] if arm in ENCODERS else None
                x, _ = trial(site, arm, cache, receive, send, calls, clock, table)
                pair = receive(2)
            require(all(z in MENU for z in pair), "two frozen forecasts")
            answers[arm].append((r, x))
            submitted[arm].append(pair)
            if arm == "C":
                controls.append(receive(PERMUTATIONS))
        if valid:
            raw = answers["raw"][-1][1]
            checks["ur_projection"] += int(raw & 3 == answers["ur"][-1][1])
            for k in ("two", *RECOVER):
                checks[k+"_equal"] += int(answers[k][-1][1] == raw and
                                           submitted[k][-1][0] == submitted["raw"][-1][0])
            for k in MAPS:
                checks[k+"_equal"] += int(submitted[k][-1][0] == submitted["raw"][-1][0])
            for k in ("limited", "deny"):
                checks[k+"_fallback"] += int(answers[k][-1][1] == MISSING and
                                              submitted[k][-1] == submitted["none"][-1])
    require(all(len(line) == N for line in submitted.values()) and len(submitted) == len(ARMS),
            "all submissions before references")
    tick = wall()
    old = Fixtures(repo, "test")
    sem = {name: semantics(rows, train.actions) for name, rows in
           (("train", train.items), ("earlier", old.items), ("transfer", tasks))}
    results = evaluate(tasks, train.actions, groups, reasons, answers, submitted, controls)
    results.update(semantics=sem, calls=calls, checks=checks, unchanged=(N-checks["unsupported"])*len(ARMS))
    clock["evaluate_ns"] = wall()-tick
    return results


def run(repo, receive, send):
    clocks, calls = Counter(), Counter()
    a = wall()
    data = Fixtures(repo, "train")
    _, first = data.sample(data.items[0])
    clocks["train_inputs_ns"] = wall()-a
    send(b"T")
    _, opening = trial(first, "setup", None, receive, send, calls, clocks)
    cache = opening.cache
    require(cache is not None, "scoped synthetic tariff")
    send(b"K")
    for task in data.items:
        r, site = data.sample(task)
        send(bytes([r]))
        x, _ = trial(site, "full", cache, receive, send, calls, clocks)
        require(x in range(8), "authorized training feature")
        send(bytes([data.label(task)]))
    payload = iter(receive(len(ENCODERS)*len(REASONS)))
    tables = {r: {k: next(payload) for k in ENCODERS} for r in REASONS}
    mapping = {k: unpack_map(k, receive(receive(1)[0])) for k in MAPS}
    send(bytes([calls["setup"], calls["full"]]))
    enabled = receive(1) == b"A"
    result = test(repo, data, cache, tables, mapping, receive, send, clocks) if enabled else {}
    return dict(clock=clocks, summary=result)


def main(repo):
    def receive(n):
        raw = sys.stdin.buffer.read(n)
        require(len(raw) == n, "local message")
        return raw

    def send(raw):
        require(sys.stdout.buffer.write(raw) == len(raw), "local response")
        sys.stdout.buffer.flush()

    result = run(repo, receive, send)
    send(json.dumps(result, separators=(",", ":"), sort_keys=True).encode("ascii"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
