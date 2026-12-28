"""Independent-process crash, retry and contention checks for the local journal."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

if __package__:
    from .journal import Journal, canonical, digest
else:
    from journal import Journal, canonical, digest

SCOPE = {"principal": "qualification", "run": "journal", "cell": "a"}
MODEL = hashlib.sha256(b"journal-fixture-model").hexdigest()


def initialize(path):
    store = Journal(path)
    try:
        return store.transact(SCOPE, "initial", -1, 1, {"op": "initialize"},
            lambda state: ({"generation": 1, "model_identity": MODEL, "count": 0}, {"count": 0}))
    finally:
        store.close()


def increment(store, request_id, revision):
    def transition(state):
        state["count"] += 1
        return state, {"count": state["count"]}
    return store.transact(SCOPE, request_id, revision, 1, {"op": "increment"}, transition)


def worker(args):
    store = Journal(args.db)
    try:
        if args.gate:
            deadline = time.monotonic() + 10
            while not Path(args.gate).exists():
                if time.monotonic() > deadline:
                    raise TimeoutError("contention gate timeout")
                time.sleep(.002)
        if args.worker == "before_commit":
            def terminate_before_commit(statement):
                if statement == "COMMIT":
                    os._exit(73)
            store.connection.set_trace_callback(terminate_before_commit)
        result = increment(store, args.request_id, args.revision)
        if args.worker == "after_commit":
            os._exit(74)
        print(canonical(result), flush=True)
        return 0
    except Exception as error:
        print(canonical({"error": type(error).__name__, "message": str(error)}), flush=True)
        return 2
    finally:
        store.close()


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    records = []
    command = [sys.executable, str(Path(__file__).resolve())]

    def spawn(kind, db, request, revision, gate=None):
        argv = command + ["--worker", kind, "--db", str(db),
                          "--request-id", request, "--revision", str(revision)]
        if gate:
            argv += ["--gate", str(gate)]
        return subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def finish(process):
        stdout, stderr = process.communicate(timeout=20)
        return dict(exit_code=process.returncode, stdout=stdout, stderr=stderr)

    def case(name, operation):
        try:
            evidence = operation()
            records.append(dict(name=name, passed=True, evidence=evidence))
        except Exception as error:
            records.append(dict(name=name, passed=False, error=type(error).__name__, message=str(error)))

    def crash_before():
        db = output / "before.sqlite"
        initialize(db)
        execution = finish(spawn("before_commit", db, "advance", 0))
        if execution["exit_code"] != 73:
            raise AssertionError(execution)
        store = Journal(db)
        try:
            before = store.read(SCOPE)
            if before["revision"] != 0 or before["state"]["count"] != 0:
                raise AssertionError("uncommitted mutation escaped")
            resumed = increment(store, "advance", 0)
            if resumed["revision"] != 1 or resumed["count"] != 1:
                raise AssertionError(resumed)
            return dict(execution=execution, after_reopen=before, resumed=resumed, audit=store.audit(SCOPE))
        finally:
            store.close()

    def crash_after():
        db = output / "after.sqlite"
        initialize(db)
        execution = finish(spawn("after_commit", db, "advance", 0))
        if execution["exit_code"] != 74:
            raise AssertionError(execution)
        store = Journal(db)
        try:
            committed = store.read(SCOPE)
            replay = increment(store, "advance", 0)
            if committed["revision"] != 1 or committed["state"]["count"] != 1:
                raise AssertionError(committed)
            if replay["revision"] != 1 or replay["count"] != 1 or store.audit(SCOPE)["committed_events"] != 2:
                raise AssertionError(replay)
            return dict(execution=execution, committed=committed, replay=replay, audit=store.audit(SCOPE))
        finally:
            store.close()

    def contention():
        db, gate = output / "race.sqlite", output / "race.gate"
        initialize(db)
        processes = [spawn("normal", db, name, 0, gate) for name in ("left", "right")]
        gate.write_text("start")
        executions = [finish(p) for p in processes]
        if sorted(p["exit_code"] for p in executions) != [0, 2]:
            raise AssertionError(executions)
        store = Journal(db)
        try:
            state = store.read(SCOPE)
            if state["revision"] != 1 or state["state"]["count"] != 1:
                raise AssertionError(state)
            return dict(executions=executions, final=state, audit=store.audit(SCOPE))
        finally:
            store.close()

    def binding_and_failures():
        db = output / "binding.sqlite"
        initialize(db)
        store = Journal(db)
        try:
            first = increment(store, "first", 0)
            increment(store, "second", 1)
            if first != increment(store, "first", 0):
                raise AssertionError("idempotent response changed after a later request")
            before = store.read(SCOPE)
            rejected = []
            cases = {
                "stale_revision": lambda: increment(store, "stale", 0),
                "bool_revision": lambda: increment(store, "boolean", True),
                "generation_zero": lambda: store.transact(SCOPE, "g0", 2, 0, {}, lambda x: (x, {})),
                "stale_generation": lambda: store.transact(SCOPE, "g2", 2, 2, {}, lambda x: (x, {})),
                "duplicate_different_payload": lambda: store.transact(SCOPE, "first", 0, 1, {"other": 1}, lambda x: (x, {})),
                "unknown_scope": lambda: store.read({**SCOPE, "cell": "b"}),
                "nonfinite_request": lambda: store.transact(SCOPE, "nan", 2, 1, {"x": float("nan")}, lambda x: (x, {})),
                "reserved_response_binding": lambda: store.transact(SCOPE, "shadow", 2, 1, {}, lambda x: (x, {"generation": 9})),
                "model_change_without_generation": lambda: store.transact(SCOPE, "changed", 2, 1, {}, lambda x: ({**x, "model_identity": digest("new")}, {})),
            }
            for name, callback in cases.items():
                try:
                    callback()
                except (ValueError, KeyError) as error:
                    rejected.append(dict(name=name, type=type(error).__name__, message=str(error)))
                else:
                    raise AssertionError("invalid request accepted: " + name)
            if store.read(SCOPE) != before or store.audit(SCOPE)["committed_events"] != 3:
                raise AssertionError("a rejected operation changed the committed state")
            return dict(rejections=rejected, unchanged=before, audit=store.audit(SCOPE))
        finally:
            store.close()

    def generation_and_history():
        db = output / "generation.sqlite"
        initialize(db)
        store = Journal(db)
        try:
            increment(store, "observe", 0)
            original = store.snapshot_at(SCOPE, 1)
            adopted = store.transact(SCOPE, "adopt", 1, 1, {"op": "adopt"},
                lambda s: ({**s, "generation": 2, "model_identity": digest("candidate")}, {"count": s["count"]}))
            restored = store.transact(SCOPE, "rollback", 2, 2, {"op": "rollback"},
                lambda s: ({**s, "generation": 3, "model_identity": original["model_identity"]}, {"count": s["count"]}))
            if adopted["generation"] != 2 or restored["generation"] != 3 or restored["count"] != 1:
                raise AssertionError("model rollback lost history or reused an old generation")
            return dict(adopted=adopted, restored=restored, audit=store.audit(SCOPE))
        finally:
            store.close()

    def corruption_detection():
        db = output / "corruption.sqlite"
        initialize(db)
        connection = sqlite3.connect(db)
        connection.execute("UPDATE sessions SET state_json=?", (canonical({"generation": 1, "model_identity": MODEL, "count": 99}),))
        connection.commit()
        connection.close()
        store = Journal(db)
        try:
            try:
                store.audit(SCOPE)
            except ValueError as error:
                return dict(detected=True, message=str(error), scope="accidental state/event divergence")
            raise AssertionError("corrupt session head accepted")
        finally:
            store.close()

    def callback_alias_isolation():
        db = output / "alias.sqlite"
        initialize(db)
        store = Journal(db)
        try:
            before = store.read(SCOPE)
            def change_in_place(state):
                state["model_identity"] = digest("silent replacement")
                return state, {}
            try:
                store.transact(SCOPE, "bad-in-place", 0, 1, {}, change_in_place)
            except ValueError:
                pass
            else:
                raise AssertionError("in-place model replacement bypassed generation fencing")
            if store.read(SCOPE) != before:
                raise AssertionError("rejected in-place edit changed committed state")
            caller_scope = dict(SCOPE)
            def mutate_caller_scope(state):
                caller_scope["cell"] = "changed-by-callback"
                state["count"] += 1
                return state, {"count": state["count"]}
            response = store.transact(caller_scope, "scope-alias", 0, 1, {}, mutate_caller_scope)
            if response["scope"] != SCOPE or store.read(SCOPE)["state"]["count"] != 1:
                raise AssertionError("callback changed durable scope bindings")
            return dict(in_place_model_edit_rejected=True, scope_binding_frozen=True,
                        audit=store.audit(SCOPE))
        finally:
            store.close()

    for name, function in [("crash_before_commit", crash_before), ("crash_after_commit_before_reply", crash_after),
                           ("independent_process_revision_race", contention), ("bindings_and_atomic_rejection", binding_and_failures),
                           ("monotone_generation_and_weight_rollback", generation_and_history),
                           ("state_corruption_detection", corruption_detection),
                           ("callback_alias_isolation", callback_alias_isolation)]:
        case(name, function)
    report = dict(schema="hepta.hcsn.journal-qualification.v1", cases=records,
                  passed=all(r["passed"] for r in records),
                  source_sha256={name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                                 for name in ("journal.py", "qualify_journal.py")},
                  scope="local journal semantics; not production authentication, remote effects or HCSN task quality")
    (output / "QUALIFICATION.json").write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n")
    print(canonical({"passed": report["passed"], "cases": len(records), "output": str(output)}))
    return 0 if report["passed"] else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output")
    parser.add_argument("--worker", choices=("normal", "before_commit", "after_commit"))
    parser.add_argument("--db")
    parser.add_argument("--request-id")
    parser.add_argument("--revision", type=int)
    parser.add_argument("--gate")
    args = parser.parse_args()
    return worker(args) if args.worker else run(Path(args.output))


if __name__ == "__main__":
    raise SystemExit(main())
