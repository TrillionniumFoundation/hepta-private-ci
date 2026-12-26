"""One paired worker group at a time. The issuer outlives the interrupted workers."""
from contextlib import ExitStack
from dataclasses import replace
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now
from unittest.mock import patch

from ...durable import Refused
from ..branch.replay import prepare
from ..branch.timing import DIRECT, PHASES
from ..deadline.custody import owner, CTX
from ..deadline.timed import Attempt
from ..direct.fixtures import CASE, LIMIT, SIDES, crash, launch, snapshot_locked
from ..direct.replay import FIELDS, MeasuredWorker, Meter
from ..host import storage
from ..startup import start, workers
from .finish import CUTS, complete, inspect_locked, source

AFTER = dict(zip(CUTS, ("unseen", "admitted", "admitted", "consumed", "consumed", "done"), strict=True))


def stamp(root):
    # A killed, uncommitted transaction can leave a non-hot rollback journal.
    # Preserve and compare it too. SQLite itself handles any needed recovery on open.
    with owner(root):
        tables = snapshot_locked(root)
        required = {side+".sqlite" for side in SIDES}
        optional = {name+"-journal" for name in required}
        files = sorted(Path(root).iterdir())
        assert required <= {p.name for p in files} <= required | optional
        return tables, tuple((p.name, p.read_bytes()) for p in files)


def origin(base):
    # prepare creates the Grant before any B, M, R or E. Keep it independent of all copies.
    root = base/"unseen"
    root.mkdir()
    _, original = prepare(root, "cold")
    permitted = replace(source(original.scope), request=original)
    renewed = source(original.scope)
    with owner(root):
        control = copytree(root, base/"reference")
    app = launch(control)
    try:
        assert app.step(32, b"E", LIMIT) == b"K"
    finally:
        app.close()
    expected = stamp(control)[0]
    return permitted, renewed, expected


def regular(root, original, current):
    tick = now()
    checked = []

    def header(path):
        phase, _ = inspect_locked(path, original, current)
        checked.append(phase)
        return 31 if phase == "unseen" else 32

    counts = CTX.RawArray("Q", 7)
    with ExitStack() as stack:
        stack.enter_context(patch.object(start, "header", header))
        for side in SIDES:
            stack.enter_context(patch.object(workers, side, MeasuredWorker(side, counts)))
        app = Attempt(root, CASE, budget=LIMIT)
    try:
        assert app.open and len(checked) == 1
        ready = sum(counts)
        assert ready == app.channel.stats["ready_bytes"]
        app.channel.tx = Meter(app.channel.tx, counts, 6)
        phase, = checked
        answer = app.step(32, current.request.command if phase == "unseen" else None, LIMIT)
        end = now()
        assert answer == b"K" and app.channel.detail[-1] == int(phase == "consumed")
        wire = sum(counts)
    finally:
        work = app.close()
    full = now()
    costs = {side: {key: work[side][key] for key in FIELDS} for side in SIDES}
    return dict(phase=phase, reply_ns=end-tick, full_ns=full-tick, costs=costs,
                ready=ready, business=wire-ready, shutdown=sum(counts)-wire)


def local(root, original, current):
    tick = now()
    answer, phase, costs = complete(root, original, current)
    wall = now()-tick
    assert answer == b"K"
    return dict(phase=phase, reply_ns=wall, full_ns=wall, costs=costs, ready=0, business=0, shutdown=0)


def denied(root, original, current, method=local):
    before = stamp(root)
    try:
        method(root, original, current)
    except Refused:
        assert stamp(root) == before
        return True
    raise AssertionError("authorization mismatch was not rejected")


def event_count(root):
    from ..delta.transport import canonical
    with owner(root):
        _, stats = canonical(root, "delta")
        return stats["events"]


def check(root, original, current, expected):
    assert stamp(root)[0] == expected
    answer, phase, costs = complete(root, original, replace(current, consume=False, admit=False))
    assert answer == b"K" and phase == "done" and not any(sum(entry.values()) for entry in costs.values())
    assert stamp(root)[0] == expected and event_count(root) == 8


def fixture(base, phase, original):
    if phase == "unseen":
        return base/phase
    root = copytree(base/"unseen", base/phase)
    crash(root, original.request, phase)
    return root


def limited(source_root, original, current, phase, expected):
    with TemporaryDirectory(prefix="confirm-only-") as folder:
        root = copytree(source_root, Path(folder)/"trial")
        restricted = replace(current, consume=False, admit=False)
        if phase not in DIRECT:
            denied(root, original, restricted)
            denied(root, original, restricted, regular)
            return dict(refused=True, events=event_count(root))
        result = local(root, original, restricted)
        assert result["phase"] == phase
        check(root, original, current, expected)
        return dict(refused=False, events=event_count(root))


def pair(source_root, original, current, expected, phase, repeat, first):
    before = stamp(source_root)
    records = {}
    order = (local, regular) if first else (regular, local)
    for implementation in order:
        with TemporaryDirectory(prefix="one-approved-") as folder:
            root = copytree(source_root, Path(folder)/"trial")
            assert stamp(root) == before
            initial = event_count(root)
            row = implementation(root, original, current)
            assert row["phase"] == phase
            final = event_count(root)
            assert final == 8 and final-initial == int(phase not in DIRECT)
            assert tuple(row["costs"][s]["transactions"] for s in ("host", "reader", "sender")) == (
                int(phase == "unseen"), int(phase not in DIRECT), int(phase != "done"))
            check(root, original, current, expected)
            records[implementation.__name__] = dict(row, initial=initial, final=final)
    assert stamp(source_root) == before
    for side in SIDES:
        assert records["local"]["costs"][side]["logical"] == records["regular"]["costs"][side]["logical"]
    return dict(phase=phase, repeat=repeat, first=order[0].__name__, **records)


def stop(root, original, current, side):
    with owner(root):
        storage.stop(root, "input", through=side)
    try:
        complete(root, original, current)
    except Refused:
        ledger = stamp(root)[0]
        assert all(tables[0][0][-1] and not any(tables[1:]) for tables in ledger)
        return True
    raise AssertionError("withdrawal not respected")


def interrupted(root, original, current, expected, fault):
    intended = AFTER[fault]
    with TemporaryDirectory(prefix="interrupted-only-") as folder:
        active = copytree(root, Path(folder)/"trial")
        item = CTX.Process(target=complete, args=(active, original, current, fault))
        item.start()
        item.join(20)
        try:
            assert item.exitcode == (91 if fault.endswith("_commit") else 96)
        finally:
            if item.is_alive():
                item.terminate()
                item.join()
            item.close()
        # First ledger check on the same activity, including rollback of any hot journal.
        with owner(active):
            assert inspect_locked(active, original, current)[0] == intended
        initial = event_count(active)
        journals = [len(data) for name, data in stamp(active)[1] if name.endswith("-journal")]
        assert initial == 7+int(intended in DIRECT)
        foreign = source(original.request.scope+1)
        assert denied(active, foreign, foreign) and denied(active, original, foreign)
        assert denied(active, original, replace(current, acknowledge=False))
        if intended not in DIRECT:
            assert denied(active, original, replace(current, consume=False))
        if intended == "unseen":
            assert denied(active, original, replace(current, admit=False))
        # Negative controls on distinct copies. No return to an earlier copy in the authorized run.
        retired = copytree(active, Path(folder)/"withdrawn")
        assert stop(retired, original, current, 1)
        result = local(active, original, current)
        assert result["phase"] == intended
        check(active, original, current, expected)
        return dict(fault=fault, phase=intended, initial=initial, final=event_count(active),
                    completion=result, rejected_mismatch=True, withdrawal_refused=True,
                    retained_journals=len(journals), journal_bytes=sum(journals))


def study():
    tick = now()
    with TemporaryDirectory(prefix="one-declared-end-") as folder:
        base = Path(folder)
        original, current, expected = origin(base)
        setup = now()
        outcomes, only, cuts = [], {}, []
        for index, phase in enumerate(PHASES):
            state = fixture(base, phase, original)
            only[phase] = limited(state, original, current, phase, expected)
            for repeat in range(2):
                outcomes.append(pair(state, original, current, expected, phase, repeat, (index+repeat) % 2))
        for fault in CUTS:
            cuts.append(interrupted(base/"unseen", original, current, expected, fault))
    return dict(paired=outcomes, confirmation_only=only, interrupted=cuts,
                initial_setup_ns=setup-tick, wall_ns=now()-tick)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("verification requires active assertions")
    print(json.dumps(study(), indent=2, sort_keys=True))
