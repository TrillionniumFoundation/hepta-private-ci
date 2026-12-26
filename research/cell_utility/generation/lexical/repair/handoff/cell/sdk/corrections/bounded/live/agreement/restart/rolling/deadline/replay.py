"""One-shot synthetic interruptions. No source archive is needed."""
from pathlib import Path
import json
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ...durable import Refused
from ...replay import steps
from ..replay import toy
from ..combine.recover import double
from ..delta.replay import final
from ..sole import authority, recover
from ..startup.recover import duplicate
from ..startup.start import CASES
from .custody import owner, Busy, independent, publisher_exit
from .timed import Attempt, ROLES, READY_NS, REPLY_NS, GRACE_NS

ROOT = Path(__file__).resolve().parent
EXTENDED = 15_000_000_000
STATUS = {"host": (1, 0, 0), "sender": (0, 0, 0), "reader": (1, 0, 1)}


def timing_control():
    old = json.loads((ROOT.parent/"startup"/"results.json").read_text())
    return {case: max(row["costs"][case]["elapsed_ns"] for group in old["streams"].values()
                      for row in group["paired"]) for case in CASES}


def resume(root, case, operations, index, expected, budget):
    tick = perf_counter_ns()
    app = Attempt(root, case, budget=budget)
    wait = REPLY_NS if budget == READY_NS else EXTENDED
    try:
        if not app.open:
            return app.timeout, None
        stage = app.channel
        assert stage.prefix == expected
        admitted, finished = stage.admitted == index, stage.endpoint.known == index
        ready = perf_counter_ns()
        reply = app.step(index, budget=wait)
        if not admitted:
            assert reply == b""
            reply = app.step(index, operations[index-1], wait)
        if reply is None:
            return app.timeout, None
        elapsed = perf_counter_ns()-tick
        sent, returned, lower_sent, lower_returned, repeated = stage.detail
        log = dict(admitted=admitted, finished=finished, reader_ahead=bool(stage.prefix[2]),
                   ready_ns=ready-tick, elapsed_ns=elapsed, host_bytes=sent+returned,
                   child_bytes=lower_sent+lower_returned, repeated=repeated)
        assert bool(repeated) == bool(stage.prefix[2])
        assert not finished or not log["child_bytes"]
        out = [reply]
        for j, op in enumerate(operations[index:], index+1):
            got = app.step(j, op, wait)
            if got is None:
                return app.timeout, None
            out.append(got)
        return log, (out, final(root, "delta")[0])
    finally:
        app.close()


def clean_reference(dual):
    with TemporaryDirectory(prefix="deadline-reference-") as root:
        with owner(root):
            authority.initialize(root, "sole")
            original = authority.Channel(root, "sole")
            outputs = [original.step(i, op) for i, op in enumerate(steps(double() if dual else toy()), 1)]
            original.close()
            return outputs, final(root, "delta")[0]


def normal(fault, cases, reference):
    dual = fault in ("first_ack", "second_staged")
    ops = list(steps(double() if dual else toy()))
    with TemporaryDirectory(prefix="deadline-stop-") as root:
        with owner(root):
            authority.initialize(root, "sole")
            original = authority.Channel(root, "sole", fault)
            earlier = []
            for i, op in enumerate(ops, 1):
                got = original.step(i, op)
                if got is None:
                    break
                earlier.append(got)
            assert original.failed
            original.close()
        out = {}
        for case in cases:
            miss = None
            for budget in (READY_NS, EXTENDED):
                with TemporaryDirectory(prefix="deadline-copy-") as copy:
                    report, trace = resume(duplicate(root, copy), case, ops, i, recover.PREFIX[fault], budget)
                if trace is not None:
                    assert (earlier+trace[0], trace[1]) == reference
                    out[case] = dict(recovered=report, missed=miss)
                    break
                assert budget == READY_NS
                miss = report
        return out


def exclusion(root, case, app):
    assert app.group.owner.fd is None and not app.open
    try:
        app.step(1, b"B")
    except Refused:
        pass
    else:
        raise AssertionError("late admission")
    assert app.group.pause.noticed.wait(3) and app.group.alive() > 0
    assert app.timeout["alive"] > 0
    try:
        contender = Attempt(root, case)
    except Busy:
        pass
    else:
        contender.close()
        raise AssertionError("second writer")
    assert independent(root) and app.group.alive() > 0
    return dict(rejected_old=True, denied_local=True, denied_independent=True, held=True)


def stalled(root, case, role, phase, reference, longer):
    with owner(root):
        authority.initialize(root, "sole")
    begin = perf_counter_ns()
    budget = (5_000_000_000 if longer else READY_NS)
    app = Attempt(root, case, role, phase, budget)
    try:
        if phase == "reply" and app.open:
            if app.step(1, b"B") is not None:
                assert app.step(2, b"M\x01") is None
        if app.open or not app.group.pause.arrived.is_set() or app.timeout["phase"] != phase:
            return None, app.timeout
        recorded = dict(app.timeout)
        recorded["total_ns"] = perf_counter_ns()-begin
        checks = exclusion(root, case, app)
        release = perf_counter_ns()
    finally:
        app.close()
    stop = perf_counter_ns()-release
    assert not app.group.alive()
    expected = (0, 0, 0) if phase == "start" else STATUS[role]
    ops = list(steps(toy()))
    # Keep this same store. The long budget isolates repair time after the intentional stall.
    position = 1 if phase == "start" else 2
    result, trace = resume(root, case, ops, position, expected, EXTENDED)
    prefix = [] if phase == "start" else [b"K"]
    assert trace and (prefix+trace[0], trace[1]) == reference
    assert result["admitted"] == (phase == "reply")
    assert result["finished"] == (phase == "reply" and role == "sender")
    return dict(timeout=recorded, exclusion=checks, retirement_ns=stop, readback=result), None


def exercise(case, role, phase, reference):
    missed = None
    for longer in (False, True):
        with TemporaryDirectory(prefix="deadline-held-") as root:
            stats, issue = stalled(root, case, role, phase, reference, longer)
            if stats is not None:
                return dict(**stats, initial_miss=missed)
            assert not longer and issue is not None
            missed = issue


def study():
    started = perf_counter_ns()
    with TemporaryDirectory(prefix="deadline-peer-") as root:
        exit_test = publisher_exit(root)
    references = {dual: clean_reference(dual) for dual in (False, True)}
    controls, delays = {}, {}
    for i, fault in enumerate(recover.FAULTS):
        start = i % len(CASES)
        controls[fault] = normal(fault, CASES[start:]+CASES[:start],
                                 references[fault in ("first_ack", "second_staged")])
    for j, phase in enumerate(("start", "reply")):
        delays[phase] = {}
        for i, role in enumerate(ROLES):
            start = (i+j) % len(CASES)
            delays[phase][role] = {k: exercise(k, role, phase, references[False])
                                   for k in CASES[start:]+CASES[:start]}
    return dict(controls=controls, delays=delays, publisher_exit=exit_test, old_max_ns=timing_control(),
                ready_ns=READY_NS, reply_ns=REPLY_NS, grace_ns=GRACE_NS, wall_ns=perf_counter_ns()-started)


if __name__ == "__main__":
    print(json.dumps(study(), sort_keys=True, indent=2))
