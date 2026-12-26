"""Escaped state is limited to per-step projections and aggregate counts."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from .......data import require
from ..observation.fixture import Fixtures
from ..cachebit.endpoint import trial
from ..cachebit.model import ENCODERS
from ..quotient.codec import MAPS, REASONS, unpack_map
from ..transfer.roster import gather, HERE as PRIOR
from . import protocol as p
from .simulated import boot, extend, Local, training_amount
from .verify import terminal, grade



def play(initial, arm, cache, unit, code, quantity, receive, send):
    branch = Local(initial, arm, cache, unit, code, quantity)
    while True:
        step, = receive(1)
        if step == p.SEAL:
            entered, denied = receive(2)
            require(not branch.queue and entered == len(branch.steps) and denied == int(arm == "deny")
                    and branch.seen == (not denied), "independent branch accounting")
            send(b"K")
            return branch
        if step == p.PROPOSE:
            answer = branch.proposal(receive(1)[0])
        else:
            answer = branch.invoke(step)
        send(bytes([answer]))


def score(data, runs, service):
    zero, refused = Counter(), Counter()
    totals = {k: Counter() for k in p.ARMS}
    groups = defaultdict(lambda: Counter())
    pairs = {k: Counter() for k in p.ARMS}
    for record, initial, group, batch in runs:
        target = data.label(record)
        tests = terminal(initial, record)
        zero.update(tasks=1, passed=int(all(q for _, q in tests)), assertions=len(tests))
        rows = {k: grade(case, record, target) for k, case in batch.items()}
        for key, values in rows.items():
            totals[key].update(values)
            groups[group][key] += values["accepted"]
            a, b = values["accepted"], rows["ur"]["accepted"]
            pairs[key].update(both=a*b, only_arm=a*(1-b), only_ur=(1-a)*b, neither=(1-a)*(1-b))
    for record, site in service:
        checks = terminal(site, record)
        refused.update(tasks=1, passed=0, actions=0, denied=1, initial_env=int(all(q for _, q in checks)),
                       assertions=len(checks), needs_action=int("ACTION" in record["evaluation_criteria"]["reward_basis"]))
    require(len(groups) == 8 and set(Counter(x[2] for x in runs).values()) == {8}, "eight balanced groups")
    summary = {k: dict(groups=len(groups), minimum=min(v[k] for v in groups.values()),
                         maximum=max(v[k] for v in groups.values()),
                         full=sum(v[k] == 8 for v in groups.values())) for k in p.ARMS}
    return dict(totals=totals, paired=pairs, groups=summary, initial=zero, service=refused)


def run(repo, receive, send):
    times, calls = Counter(), Counter()
    t = wall()
    data = Fixtures(repo, "train")
    data.lib = extend(repo, data.lib)
    quantity = training_amount(data)
    _, site = data.sample(data.items[0])
    times["inputs_ns"] = wall()-t
    send(b"T")
    cache, unit = boot(site, receive, send)
    send(b"K")
    for task in data.items:
        r, site = data.sample(task)
        send(bytes([r]))
        x, _ = trial(site, "full", cache, receive, send, calls, times)
        require(x in range(8), "training support")
        send(bytes([data.label(task)]))
    entries = iter(receive(len(REASONS)*len(ENCODERS)))
    tables = {r: {k: next(entries) for k in ENCODERS} for r in REASONS}
    for name in MAPS:
        unpack_map(name, receive(receive(1)[0]))
    send(bytes([3, calls["full"]]))
    summary = {}
    if receive(1) == b"A":
        start = wall()
        tasks, groups, panel = gather(repo)
        require(panel == json.loads((PRIOR/"panel.json").read_text()), "unchanged transfer panel")
        times["roster_ns"] = wall()-start
        send(b"R")
        delivered = []
        declined = []
        for task, g in zip(tasks, groups, strict=True):
            r, initial = data.sample(task)
            if r == 3:
                # No device, account or payment-request operation is proposed.
                declined.append((task, initial))
                continue
            require(r == 2, "known simulated speed request")
            batch = {k: play(initial, k, cache, unit, tables[r]["joint"], quantity, receive, send)
                     for k in p.ARMS}
            initial.unchanged()
            delivered.append((task, initial, g, batch))
        require(len(delivered) == 64 and len(declined) == 6, "all branches before targets")
        t = wall()
        summary = score(data, delivered, declined)
        times["grade_ns"] = wall()-t
    return dict(report=summary, times=times)


def main(repo):
    def receive(n):
        raw = sys.stdin.buffer.read(n)
        require(len(raw) == n, "complete local request")
        return raw

    def send(raw):
        require(sys.stdout.buffer.write(raw) == len(raw), "complete local response")
        sys.stdout.buffer.flush()
    result = run(repo, receive, send)
    send(json.dumps(result, sort_keys=True, separators=(",", ":")).encode("ascii"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
