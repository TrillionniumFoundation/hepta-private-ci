"""Spawn independent local clients. The only communications are trusted IPC."""
from dataclasses import replace
import multiprocessing as mp
from pathlib import Path
import sqlite3
import time

from .authority import (Authority, Denied, descendants, empty, kernel, native, registry, require)

CTX = mp.get_context("spawn")


def plan_for(model):
    base = dict(encoder=model["encoder"], weights=[model["weights"][0]]*8)
    # Public readout copied through two simulated authorization paths. These
    # grants do not assert independent training or ownership of the same data.
    return registry([("a", base, []), ("b", base, []), ("common", base, []),
                     ("left", model, ["a"]), ("copy", model, ["left"]),
                     ("join", model, ["copy", "common"]), ("right", model, ["b"]),
                     ("other", base, ["right"])]), base


def reopen(db):
    return Authority(db.path, db.site, db.plan, db.binary)


def denied(f, *args, **kwargs):
    try:
        f(*args, **kwargs)
    except Denied as exc:
        return str(exc)
    raise AssertionError("expected denial")


def log(db):
    with db.transaction() as c:
        return c.execute("SELECT n,kind,name,op FROM log ORDER BY n").fetchall()


def disabled(db):
    out = []
    for name in db.plan:
        try:
            db.state(name)
        except Denied as e:
            require(str(e) == "retired", "unrelated failure")
            out.append(name)
    return sorted(out)


def child(pipe, db, command, params, sync=None, fault=None):
    # The barrier sits after the native computation, immediately before the
    # second transactional check. Withdrawal competes for that same writer.
    def ready():
        if sync is not None:
            sync.wait(30)
        elif command.startswith("paused"):
            pipe.send("computed")
            require(pipe.poll(30) and pipe.recv() == "go", "missing release")
    try:
        if command == "retire":
            ready()
            result = db.invalidate("a", "grant", fault=fault)
        else:
            h, model, op, bits, labels = params
            if command == "paused_service":
                result = db.serve(h, model, op, bits, ready=ready)["ordinal"]
            else:
                result = db.feedback(h, model, op, bits, labels, ready=ready, fault=fault)["ordinal"]
        pipe.send(("ok", result))
    except Denied as exc:
        pipe.send(("denied", str(exc)))
    finally:
        pipe.close()


def start(db, command, params, *, sync=None, fault=None):
    rx, tx = CTX.Pipe()
    p = CTX.Process(target=child, args=(tx, db, command, params, sync, fault))
    p.start()
    tx.close()
    return p, rx


def collect(job, crash=False):
    p, rx = job
    try:
        p.join(40)
        require(p.exitcode == (73 if crash else 0), f"worker failure {p.exitcode}")
        if not crash:
            require(rx.poll(1), "worker missing result")
            return rx.recv()
    finally:
        if p.is_alive():
            p.terminate()
            p.join(5)
        rx.close()
        p.close()


def history_and_aliases(db, model, alt, bits, labels):
    h, _ = db.state("join")
    twin, _ = db.state("right")
    refusals = {}
    refusals["cross_model"] = denied(db.snapshot, h, alt)
    refusals["renamed_snapshot"] = denied(db.snapshot, replace(h, grant="right"), model)
    view = db.serve(h, model, "join-1", bits)
    other = db.serve(twin, model, "right-1", bits)
    require(view["result"] == other["result"] and h.pointer != twin.pointer, "alias distinctness")
    refusals["cross_feedback"] = denied(db.feedback, twin, model, "join-1", bits, labels)
    refusals["changed_prefix"] = denied(db.feedback, h, model, "join-1", bits+[0], labels+[0])
    original = db.feedback(h, model, "join-1", bits, labels)
    h, img = db.state("join")
    require(img["cells"] and db.state("right")[1] == empty(), "unintended shared memo")
    db.serve(h, model, "join-2", bits)
    db.invalidate("common", "rotate")
    refusals["changed_parent"] = denied(db.feedback, h, model, "join-2", bits, labels)
    current, state = db.state("join")
    require(current.epoch == 2 and state == empty() and db.state("right")[0] == twin, "wrong rotation")
    db.serve(current, model, "join-3", bits)
    db.invalidate("a", "grant")
    db = reopen(db)
    first = disabled(db)
    require(first == sorted(descendants(db.plan, ["a"])), "incomplete descendant withdrawal")
    refusals["late_descendant"] = denied(db.feedback, current, model, "join-3", bits, labels)
    refusals["reinstall"] = denied(db.serve, current, model, "join-4", bits)
    db.invalidate("a", "rotate")
    require(disabled(db) == first, "resurrected through rotation")
    live = db.feedback(twin, model, "right-1", bits, labels)
    require(live["result"] == original["result"], "independent grant damaged")
    db.invalidate("left", "weights")
    second = disabled(reopen(db))
    require(second == ["a", "copy", "join", "left", "other", "right"], "missed weight alias")
    with db.transaction() as c:
        retained = sorted(k for k, in c.execute("SELECT name FROM body"))
    require(retained == ["b", "common"], "retired snapshot retained")
    return dict(denials=refusals, grant_closure=first, cumulative_after_weights=second,
                retained=retained, identical_scores=True)


def faults(make, model, bits, labels):
    tested = {}
    expected = kernel(make("dry").binary, model, bits, empty(), labels)[0]["image"]
    for command, stages in (("advance", ("body", "before_commit", "after_commit")),
                            ("retire", ("one_child", "before_commit", "after_commit"))):
        for stage in stages:
            name = f"{command}_{stage}"
            db = make(name)
            h, _ = db.state("join")
            db.serve(h, model, name, bits)
            params = (h, model, name, bits, labels)
            collect(start(db, command, params, fault=stage), crash=True)
            db = reopen(db)
            committed = stage == "after_commit"
            with db.transaction() as c:
                require(c.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "damaged file")
                status, = c.execute("SELECT status FROM requests").fetchone()
            events = log(db)
            require(len(events) == 1+int(committed), "unpaired transaction event")
            if command == "advance":
                now, img = db.state("join")
                require(now.sequence == int(committed) and img == (expected if committed else empty()),
                        "torn snapshot")
                require(status == ("done" if committed else "pending"), "inconsistent feedback status")
                if committed:
                    denied(db.feedback, *params)
                else:
                    db.feedback(*params)
                require(db.state("join")[1] == expected and len(log(db)) == 2, "recovery mismatch")
            else:
                require(disabled(db) == (["a", "copy", "join", "left"] if committed else []),
                        "partial closure")
                require(status == ("retired" if committed else "pending"), "wrong retirement status")
                if committed:
                    denied(db.feedback, *params)
                else:
                    db.feedback(*params)
            tested[name] = dict(status=status, events=len(events), committed=committed)
    return tested


def races(make, model, bits, labels):
    reports = {"same_feedback": [], "retirement": [], "forced": []}
    for mode in ("same_feedback", "retirement"):
        for i in range(4):
            op = f"{mode}-{i}"
            db = make(op)
            h, _ = db.state("join")
            db.serve(h, model, op, bits)
            data = (h, model, op, bits, labels)
            sync = CTX.Barrier(2)
            commands = ("advance", "advance" if mode == "same_feedback" else "retire")
            jobs = [start(db, item, data, sync=sync) for item in commands]
            pair = [collect(job) for job in jobs]
            events = [kind for _, kind, _, _ in log(db)]
            if mode == "same_feedback":
                require(sorted(k for k, _ in pair) == ["denied", "ok"] and
                        events == ["service", "feedback"] and db.state("join")[0].sequence == 1,
                        "duplicate feedback committed")
            else:
                require(pair[1][0] == "ok" and disabled(db) == ["a", "copy", "join", "left"],
                        "withdrawal race")
                require(events == (["service", "feedback", "grant"] if pair[0][0] == "ok" else
                                   ["service", "grant"]), "commit after retirement")
            reports[mode].append(dict(results=pair, events=events))
    for command in ("paused_service", "paused_feedback"):
        db = make(command)
        h, _ = db.state("join")
        if command == "paused_feedback":
            db.serve(h, model, command, bits)
        job = start(db, command, (h, model, command, bits, labels))
        require(job[1].poll(30) and job[1].recv() == "computed", "missing stale result")
        db.invalidate("a", "grant")
        job[1].send("go")
        outcome = collect(job)
        require(outcome == ("denied", "retired") and log(db)[-1][1] == "grant", "stale commit")
        reports["forced"].append(dict(operation=command, result=outcome))
    return reports


def expiry(db, model, bits, labels):
    h, _ = db.state("join")
    deadline = db.serve(h, model, "expire", bits, ttl_ns=500_000_000)["deadline"]
    def wait():
        remaining = deadline-time.monotonic_ns()
        require(remaining > 0, "could not stage before expiry")
        time.sleep(remaining / 1e9 + .005)
    reason = denied(db.feedback, h, model, "expire", bits, labels, ready=wait)
    require(reason == "expired" and db.state("join") == (h, empty()), "stale expiry")
    db.serve(h, model, "fresh", bits)
    db.feedback(h, model, "fresh", bits, labels)
    require(db.state("join")[0].sequence == 1, "fresh retry after expiry")
    with db.transaction() as c:
        statuses = dict(c.execute("SELECT op,status FROM requests"))
    require(statuses == {"expire": "expired", "fresh": "done"}, "expiry history")
    return statuses


def corrupt(make):
    db = make("corrupt")
    with db.transaction() as c:
        # Copy both valid fields from the alias. The envelope owner still differs.
        c.execute("UPDATE body SET image=(SELECT image FROM body WHERE name='right') WHERE name='left'")
        c.execute("UPDATE head SET ptr=(SELECT ptr FROM head WHERE name='right') WHERE name='left'")
        c.execute("UPDATE body SET image=x'00' WHERE name='join'")
    results = {"swap": denied(db.state, "left"), "damaged": denied(db.state, "join"),
               "wrong_site": denied(replace(db, site="other").state, "right")}
    recovered = make("restored")
    with recovered.transaction() as c:
        old_head = c.execute("SELECT * FROM head WHERE name='join'").fetchone()
        old_body = c.execute("SELECT * FROM body WHERE name='join'").fetchone()
    recovered.invalidate("a", "grant")
    with recovered.transaction() as c:
        c.execute("REPLACE INTO head VALUES(?,?,?,?,?)", old_head)
        c.execute("REPLACE INTO body VALUES(?,?)", old_body)
    results["old_child"] = denied(recovered.state, "join")
    require(results["old_child"] == "inactive ancestor", "restored child")
    db.path.unlink()
    try:
        db.state("right")
    except sqlite3.OperationalError:
        require(not db.path.exists(), "log recreated")
        results["missing"] = "unavailable"
    else:
        raise AssertionError("missing log accepted")
    return results


def challenge(folder, binary, model, bits, labels):
    plan, alternate = plan_for(model)
    def make(name):
        return Authority.create(Path(folder)/(name+".sqlite"), plan, binary)
    raw = dict(**model, bits=bits, labels=None, image=empty())
    volatile = native(binary, raw, "volatile-withdraw")[0]
    after = native(binary, raw)[0]
    require(volatile["volatile_reinstall_denied"] and len(after["served"]) == len(bits),
            "volatile control")
    return dict(volatile=dict(**volatile, served_after_restart=len(after["served"])),
                lineage=history_and_aliases(make("rights"), model, alternate, bits, labels),
                faults=faults(make, model, bits, labels), races=races(make, model, bits, labels),
                expiry=expiry(make("expiry"), model, bits, labels), corrupt=corrupt(make))
