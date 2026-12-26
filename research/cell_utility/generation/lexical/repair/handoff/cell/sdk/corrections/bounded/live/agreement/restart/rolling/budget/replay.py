"""No old-copy recovery. Lifetime of the single directory spans both attempts and final audit."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now
import json

from ...replay import steps
from ..replay import toy
from ..sole import authority
from ..deadline.custody import owner
from ..deadline.timed import GRACE_NS
from .trace import TARGET, ARMS, NAMES, launch, counters, submit, read

FIRST_MS = dict(warm=(1, 4, 250), cold=(250, 650, 1250), reader_exit=(1, 4, 250))
MAX_NS = 1_500_000_000
SETUP_NS = 15_000_000_000
REPEATS = 6


def prepare(root, arm):
    with owner(root):
        authority.initialize(root, "sole")
    active = launch(root, SETUP_NS, arm == "reader_exit")
    try:
        assert active.open
        for i, op in enumerate(steps(toy()), 1):
            if i == TARGET:
                assert op == b"E"
                break
            assert active.step(i, op, SETUP_NS)
    except BaseException:
        active.close()
        raise
    if arm == "cold":
        active.close()
        return None
    return active


def reference():
    with TemporaryDirectory(prefix="budget-reference-") as root:
        active = prepare(root, "warm")
        active.close()
        before, first = read(root)
        assert before == "unseen"
        app = launch(root, SETUP_NS)
        assert submit(app, b"E", SETUP_NS) == b"K"
        app.close()
        after, last = read(root)
        assert after == "done"
        return (first, last)


def audit(root, states):
    tick = now()
    stage, status = read(root)
    assert status == states[int(stage in ("done", "consumed"))]
    return stage, now()-tick


def call(root, app, cutoff, previous):
    tick = now()
    before = counters(app) if app else Counter()
    new = app is None
    sent = late = recovered = False
    result = None
    if new:
        app = launch(root, max(0, cutoff-now()))
    ready = now()
    if app.open:
        if previous is not None:
            assert app.channel.admitted == TARGET-int(previous == "unseen")
            assert app.channel.endpoint.known == TARGET-int(previous != "done")
            assert app.channel.prefix[2] == int(previous == "consumed")
        remaining = cutoff-now()
        if remaining > 0:
            sent = True
            result = submit(app, b"E" if previous in (None, "unseen") else None, remaining)
            recovered = bool(result and app.channel.detail[-1])
            late = bool(result and now() > cutoff)
        else:
            app.expired("start", tick, cutoff-tick)
    end = now()
    if result:
        assert result == b"K"
    outcome = "late" if late else "ok" if result else app.timeout["phase"]
    held = bool(app.timeout and app.timeout["alive"])
    app.close()
    monitor = counters(app)
    return dict(outcome=outcome, new_entry=new, issued=sent, reused=recovered, old_alive=held,
                reply_seen=bool(result), reader_exited=bool(app.monitor[6]), launch_ns=ready-tick if new else 0,
                elapsed_ns=end-tick, timeout=app.timeout, late_ns=max(0, end-cutoff),
                wire={field: monitor[field]-before.get(field, 0) for field in NAMES},
                closing_ns=now()-end), end


def execute(arm, first_ms, states):
    with TemporaryDirectory(prefix="budget-current-") as root:
        setup = now()
        app = prepare(root, arm)
        start = now()
        deadline = start+MAX_NS
        first, end = call(root, app, start+first_ms*1_000_000, None)
        stage, audit_ns = audit(root, states)
        next_time = now()
        remains = deadline-next_time
        retry = None
        if first["reply_seen"]:
            assert stage == "done"
        if first["outcome"] not in ("ok", "late") and not first["old_alive"] and remains > GRACE_NS:
            retry, end = call(root, None, deadline-GRACE_NS, stage)
            if retry["reply_seen"]:
                assert retry["reused"] == (stage == "consumed")
        elif first["outcome"] not in ("ok", "late"):
            end = next_time
        latest, verify_ns = audit(root, states)
        seen = bool(first["reply_seen"] or (retry and retry["reply_seen"]))
        assert not seen or latest == "done"
        assert ("unseen", "admitted", "consumed", "done").index(stage) <= (
            "unseen", "admitted", "consumed", "done").index(latest)
        elapsed = end-start
        return dict(setup_ns=start-setup, first=first, stage=stage, progress_ns=audit_ns,
                    remaining_ns=remains, available_ns=max(0, remains-GRACE_NS), retry=retry,
                    last=latest, audit_ns=verify_ns, received=seen, timely=seen and elapsed <= MAX_NS,
                    elapsed_ns=elapsed, charged_ns=end-setup, exceeded_ns=max(0, elapsed-MAX_NS),
                    full_ns=now()-setup)


def study():
    tick = now()
    states = reference()
    logs = {arm: {ms: [] for ms in FIRST_MS[arm]} for arm in ARMS}
    groups = [(arm, FIRST_MS[arm][j]) for j in range(3) for arm in ARMS]
    for run in range(REPEATS):
        start = (4*run) % len(groups)
        order = groups[start:]+groups[:start]
        for arm, ms in order if run % 2 == 0 else reversed(order):
            logs[arm][ms].append(execute(arm, ms, states))
    return dict(ceiling=MAX_NS, reserve=GRACE_NS, runs=logs, wall_ns=now()-tick)


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
