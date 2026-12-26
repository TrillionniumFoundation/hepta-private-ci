"""Fork only a stopped, audited state and charge equal residual budgets independently."""
from contextlib import closing
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now

from ...replay import steps
from ..budget import replay as prior
from ..budget.trace import ARMS, TARGET, launch, read
from ..deadline.custody import owner
from ..direct.confirm import Grant
from ..direct.fixtures import snapshot_locked
from ..host import storage
from ..replay import toy
from ..sole import authority
from .timing import PHASES, ROUTES, recover

CEILING = prior.MAX_NS
GRACE = prior.GRACE_NS


def prepare(root, arm):
    with owner(root):
        authority.initialize(root, "sole")
        with closing(storage.host_db(root)) as db:
            scope, = db.execute("SELECT scope FROM meta").fetchone()
        grant = Grant(True, scope, TARGET, b"E", authority.HOST_VERSION, authority.NEW)
    app = launch(root, prior.SETUP_NS, arm == "reader_exit")
    try:
        assert app.open
        for i, op in enumerate(steps(toy()), 1):
            if i == TARGET:
                assert op == grant.command
                break
            assert app.step(i, op, prior.SETUP_NS)
    except BaseException:
        app.close()
        raise
    if arm == "cold":
        app.close()
        app = None
    return app, grant


def audit(root, states):
    stage, status = read(root)
    consumed = stage in ("consumed", "done")
    assert status == states[int(consumed)]
    return stage, 7+int(consumed)


def stamp(root):
    # Only in memory. Record file names, whole bytes and all SQL business records, never output them.
    with owner(root):
        tables = snapshot_locked(root)
        paths = sorted(Path(root).iterdir())
        assert {p.name for p in paths} == {"sender.sqlite", "reader.sqlite", "host.sqlite"}
        return tables, tuple((p.name, p.read_bytes()) for p in paths)


def duplicate(root, base, states, expected):
    begin = now()
    original = stamp(root)
    readback = now()
    with owner(root):
        locations = {name: copytree(root, base/name) for name in ROUTES}
    copied = now()
    for clone in locations.values():
        assert stamp(clone) == original and audit(clone, states) == expected
    assert original == stamp(root)
    return locations, original, dict(snapshot_ns=readback-begin, copy_ns=copied-readback,
                                     verify_ns=now()-copied, bytes_per_copy=sum(len(v) for _, v in original[1]))


def branch(root, grant, stage, route, available, overhead, states):
    tick = now()
    result = recover(root, grant, stage, route, available)
    elapsed = overhead+result["elapsed_ns"]
    inspected = now()
    last, events = audit(root, states)
    assert PHASES.index(last) >= PHASES.index(stage)
    assert not result["seen"] or last == "done"
    return dict(result, last=last, events=events, timely=result["seen"] and elapsed <= CEILING,
                total_ns=elapsed, stop_ns=elapsed+result["close_ns"], verify_ns=now()-inspected,
                measured_ns=now()-tick)


def execute(arm, first_ms, states, order):
    setup = now()
    with TemporaryDirectory(prefix="stopped-branch-") as folder:
        base = Path(folder)
        root = base/"source"
        root.mkdir()
        active, grant = prepare(root, arm)
        begin = now()
        first, answer = prior.call(root, active, begin+first_ms*1_000_000, None)
        stopped = now()
        stage, events = audit(root, states)
        checked = now()
        overhead = checked-begin
        available = max(0, CEILING-overhead-GRACE)
        eligible = not first["reply_seen"] and not first["old_alive"] and bool(available)
        assert not first["reply_seen"] or stage == "done"
        data = dict(first=first, stage=stage, events=events, overhead_ns=overhead, eligible=eligible,
                    available_ns=available, first_ms=first_ms, first_ns=answer-begin,
                    first_cleanup_ns=stopped-answer, first_audit_ns=checked-stopped, setup_ns=begin-setup,
                    arm=arm, first_timely=first["reply_seen"] and answer-begin <= CEILING)
        if eligible:
            locations, original, copy = duplicate(root, base, states, (stage, events))
            routes = ROUTES[::-1] if order % 2 else ROUTES
            data.update(copy=copy, order=routes[0])
            for route in routes:
                recheck = now()
                assert stamp(locations[route]) == original
                rechecked = now()
                data[route] = branch(locations[route], grant, stage, route, available, overhead, states)
                data[route]["origin_check_ns"] = rechecked-recheck
            verify = now()
            assert stamp(root) == original and audit(root, states) == (stage, events)
            data["original_verify_ns"] = now()-verify
        ending = now()
    terminal = now()
    data.update(remove_ns=terminal-ending, wall_ns=terminal-setup)
    return data


def study():
    start = now()
    states = prior.reference()
    groups = [(arm, prior.FIRST_MS[arm][j]) for j in range(3) for arm in ARMS]
    rows = []
    for repeat in range(prior.REPEATS):
        offset = (4*repeat) % len(groups)
        order = groups[offset:]+groups[:offset]
        for arm, ms in order if repeat % 2 == 0 else reversed(order):
            rows.append(dict(execute(arm, ms, states, repeat+groups.index((arm, ms))), repeat=repeat))
    return dict(ceiling=CEILING, reserve=GRACE, rows=rows, wall_ns=now()-start)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("verification requires active assertions")
    print(json.dumps(study(), indent=2, sort_keys=True))
