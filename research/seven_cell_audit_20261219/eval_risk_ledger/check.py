"""Fixed, label-free process qualification of the evaluation risk ledger."""

import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import sqlite3
import subprocess
import sys
import time
import traceback


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, obj):
    with Path(path).open("x") as stream:
        json.dump(obj, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def verify_freeze(path):
    record = json.loads(path.read_bytes())
    require(record["schema"] == "hepta.eval-risk.freeze.v1", "freeze schema")
    require(
        set(record["files"]) == {"ledger.py", "check.py", "PROTOCOL.md"},
        "source inventory",
    )
    for name, expected in record["files"].items():
        require(
            sha(Path(__file__).parent / name) == expected, "source identity " + name
        )
    return record


def family():
    return {
        "schema": "hepta.eval-risk-family.v1",
        "family_id": "fixed-functional-v1",
        "objective_id": "bounded-loss-v1",
        "evaluation_unit": "fresh-episode",
        "data_owner_id": "declared-fixture-owner",
        "numeric_profile_id": "exact-rational-v1",
        "alpha": ["1", "20"],
        "max_rounds": 1024,
    }


def plan(name):
    return {
        "request_id": name,
        "panel_id": "panel:" + name,
        "candidate_set_id": "candidate-set-v1",
        "source_freeze_id": "source-v1",
        "evaluation_profile_id": "single-look-v1",
        "claims": ["claim:a", "claim:b"],
        "sample_count": 64,
    }


def limits(child=False):
    resource.setrlimit(resource.RLIMIT_CPU, (10 if child else 60,) * 2)
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def child(args):
    verify_freeze(args.freeze)
    limits(True)
    from ledger import RiskLedger

    require(sys.stdin.buffer.read(1) == b"g", "parent launch gate")
    if args.transport_fixture:
        print("invalid-json-fixture", flush=True)
        return 0
    f = json.loads(args.family_file.read_bytes())
    p = json.loads(args.plan_file.read_bytes())
    db = RiskLedger(args.ledger_path, f)
    ticket = db.allocate(p)
    if args.crash:
        os._exit(71)
    db.close()
    print(json.dumps(ticket, sort_keys=True), flush=True)
    return 0


def launch_group(args, directory, names, *, crash=False, transport_fixture=False):
    directory.mkdir()
    processes, records = [], []

    def collect(entry, timeout=20):
        p, index = entry["process"], entry["index"]
        stdout, stderr = p.communicate(timeout=timeout)
        entry["collected"] = True
        record = {
            "index": index,
            "pid": p.pid,
            "command": entry["command"],
            "exit_code": p.returncode,
            "cleanup_terminated": entry["terminated"],
            "cleanup_killed": entry["killed"],
            "stdout_sha256": hashlib.sha256(stdout).hexdigest(),
            "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
            "ticket": None,
        }
        records.append(record)
        (directory / f"child-{index}.stdout").write_bytes(stdout)
        (directory / f"child-{index}.stderr").write_bytes(stderr)
        return record, stdout

    try:
        for index, name in enumerate(names):
            pf = directory / f"plan-{index}.json"
            write(pf, plan(name))
            command = [
                sys.executable,
                "-B",
                str(Path(__file__).resolve()),
                "--child",
                "--freeze",
                str(args.freeze.resolve()),
                "--ledger-path",
                str(args.output.resolve() / "main.db"),
                "--family-file",
                str(args.output.resolve() / "family.json"),
                "--plan-file",
                str(pf.resolve()),
            ]
            if crash:
                command.append("--crash")
            if transport_fixture:
                command.append("--transport-fixture")
            processes.append(
                {
                    "process": subprocess.Popen(
                        command,
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                    ),
                    "command": command,
                    "index": index,
                    "collected": False,
                    "terminated": False,
                    "killed": False,
                }
            )
        require(
            all(entry["process"].poll() is None for entry in processes),
            "all children alive before release",
        )
        for entry in processes:
            p = entry["process"]
            p.stdin.write(b"g")
            p.stdin.flush()
        if transport_fixture:
            # Fixed short replies cannot fill a pipe. Both children must have exited
            # before the first parse fails, exercising collection of exited siblings.
            for entry in processes:
                entry["process"].wait(timeout=20)
        for entry in processes:
            record, stdout = collect(entry)
            if not crash and record["exit_code"] == 0:
                record["ticket"] = json.loads(stdout)
        require(
            all(r["exit_code"] == (71 if crash else 0) for r in records),
            "child exit codes",
        )
        return records
    finally:
        for entry in processes:
            if not entry["collected"]:
                p = entry["process"]
                if p.poll() is None:
                    p.terminate()
                    entry["terminated"] = True
                try:
                    collect(entry, timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    entry["killed"] = True
                    collect(entry, timeout=5)
        write(directory / "PROCESS_RECEIPTS.json", {"children": records})


def sequential_cases(args, RiskLedger):
    f = family()
    write(args.output / "family.json", f)
    db = RiskLedger(args.output / "main.db", f, create=True)
    require(db.audit()["rounds"] == 0, "empty ledger")
    p = plan("first")
    first = db.allocate(p)
    require(
        first["round"] == 1
        and first["alpha_round"] == ["1", "40"]
        and first["alpha_per_claim"] == ["1", "80"],
        "exact first allocations",
    )
    require(
        db.allocate(p) == first and db.readback("first") == first, "idempotent first"
    )
    detached = db.readback("first")
    detached["family"]["max_rounds"] = 1
    detached["plan"]["claims"].append("changed")
    require(db.readback("first") == first, "returned data cannot mutate owner state")
    rejected = []

    def reject(label, action):
        before = db.audit()
        try:
            action()
        except (ValueError, TypeError, FileExistsError):
            require(db.audit() == before, "rejection changed budget: " + label)
            rejected.append(label)
        else:
            raise AssertionError("invalid operation accepted: " + label)

    for key in (
        "panel_id",
        "candidate_set_id",
        "source_freeze_id",
        "evaluation_profile_id",
    ):
        changed = dict(p, **{key: "other"})
        reject("changed_" + key, lambda changed=changed: db.allocate(changed))
    for key, value in [("sample_count", 65), ("claims", ["claim:a"])]:
        changed = dict(p, **{key: value})
        reject("changed_" + key, lambda changed=changed: db.allocate(changed))
    reject("panel_reuse", lambda: db.allocate(dict(p, request_id="other")))
    for key, value in [
        ("sample_count", 0),
        ("sample_count", True),
        ("claims", []),
        ("claims", ["claim:a", "claim:a"]),
        ("request_id", "bad id"),
    ]:
        changed = dict(p, **{key: value})
        reject(
            "malformed_" + key + "_" + str(len(rejected)),
            lambda changed=changed: db.allocate(changed),
        )
    for key, value in [
        ("alpha", ["2", "40"]),
        ("alpha", ["1", "1"]),
        ("max_rounds", True),
        ("objective_id", "changed"),
    ]:
        changed = dict(f, **{key: value})
        reject(
            "family_" + key + "_" + str(len(rejected)),
            lambda changed=changed: RiskLedger(args.output / "main.db", changed),
        )
    reject("replace_file", lambda: RiskLedger(args.output / "main.db", f, create=True))
    require(
        db.record_outcome("first", "UNKNOWN", "receipt:unknown")["round"] == 1,
        "unknown",
    )
    require(
        db.record_outcome("first", "UNKNOWN", "receipt:unknown")["status"] == "UNKNOWN",
        "unknown idem",
    )
    reject(
        "unknown_identity",
        lambda: db.record_outcome("first", "UNKNOWN", "receipt:other"),
    )
    hold = db.record_outcome("first", "HOLD", "receipt:hold")
    require(db.record_outcome("first", "HOLD", "receipt:hold") == hold, "terminal idem")
    reject(
        "terminal_rewrite",
        lambda: db.record_outcome("first", "ACCEPT", "receipt:accept"),
    )
    require(db.allocate(p) == hold, "terminal allocation never resets")
    db.allocate(plan("failed"))
    db.record_outcome("failed", "FAILED", "receipt:failed")
    db.close()
    db = RiskLedger(args.output / "main.db", f)
    require(
        db.audit()["rounds"] == 2 and db.readback("failed")["status"] == "FAILED",
        "reopen retains failure",
    )
    db.close()
    small = dict(f, max_rounds=1)
    tiny = RiskLedger(args.output / "capacity.db", small, create=True)
    tiny.allocate(plan("only"))
    before = tiny.audit()
    try:
        tiny.allocate(plan("exhausted"))
    except ValueError:
        require(tiny.audit() == before, "capacity rejection changed budget")
        rejected.append("capacity_exhausted")
    else:
        raise AssertionError("capacity exceeded")
    tiny.close()
    denominator = 10**80 - 1
    wide = dict(f, alpha=["1", str(denominator)])
    edge = RiskLedger(args.output / "wide-derived-fraction.db", wide, create=True)
    first_wide = edge.allocate(plan("wide:one"))
    require(
        len(first_wide["alpha_round"][1]) == 81,
        "derived denominator grows beyond input bound",
    )
    edge.allocate(plan("wide:two"))
    audited_wide = edge.audit()
    exact_wide = Fraction(*map(int, audited_wide["spent"]))
    require(
        exact_wide == Fraction(2, 3 * denominator),
        "wide exact budget remains auditable",
    )
    edge.close()
    return rejected


def qualify(args):
    frozen = verify_freeze(args.freeze)
    source = Path(__file__).resolve().parent
    require(
        args.output.resolve() != source and source not in args.output.resolve().parents,
        "output outside source",
    )
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    child_start = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = {
        "schema": "hepta.eval-risk-qualification.v1",
        "status": "FAIL",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "source_freeze_sha256": sha(args.freeze),
        "source_files": frozen["files"],
        "labels_read": False,
        "native_or_model_calls": 0,
        "production_integration": False,
        "independence_established": False,
    }
    try:
        limits()
        from ledger import RiskLedger

        report["rejected_operations"] = sequential_cases(args, RiskLedger)
        transport_dir = args.output / "invalid-reply-collection"
        try:
            launch_group(
                args,
                transport_dir,
                ["transport:0", "transport:1"],
                transport_fixture=True,
            )
        except json.JSONDecodeError:
            recorded = json.loads(
                (transport_dir / "PROCESS_RECEIPTS.json").read_bytes()
            )["children"]
            require(
                len(recorded) == 2 and {r["index"] for r in recorded} == {0, 1},
                "all exited siblings collected",
            )
            for row in recorded:
                require(
                    row["exit_code"] == 0 and not row["cleanup_terminated"],
                    "transport fixture already exited",
                )
                require(
                    (transport_dir / f"child-{row['index']}.stdout").read_bytes()
                    == b"invalid-json-fixture\n",
                    "original invalid stdout retained",
                )
                require(
                    (transport_dir / f"child-{row['index']}.stderr").read_bytes()
                    == b"",
                    "original stderr retained",
                )
            report["invalid_reply_negative_control"] = {
                "expected_parse_failure": True,
                "processes": 2,
                "all_original_logs_retained": True,
            }
        else:
            raise AssertionError("invalid child reply parsed")
        report["lost_reply_process"] = launch_group(
            args, args.output / "lost-reply", ["lost"], crash=True
        )
        snapshot = args.output / "crash-window"
        snapshot.mkdir()
        for path in sorted(args.output.glob("main.db*")):
            shutil.copyfile(path, snapshot / path.name)
        report["crash_snapshot_sha256"] = {p.name: sha(p) for p in snapshot.iterdir()}
        db = RiskLedger(args.output / "main.db", family())
        lost = db.readback("lost")
        require(
            lost is not None
            and lost["round"] == 3
            and db.allocate(plan("lost")) == lost,
            "lost reply recovered once",
        )
        require(db.audit()["rounds"] == 3, "lost reply did not repeat spend")
        db.close()
        same = launch_group(args, args.output / "same-request", ["shared"] * 8)
        require(
            {r["ticket"]["round"] for r in same} == {4}, "concurrent identical round"
        )
        require(
            all(r["ticket"] == same[0]["ticket"] for r in same),
            "concurrent identical binding",
        )
        distinct = launch_group(
            args, args.output / "distinct-requests", [f"distinct:{i}" for i in range(8)]
        )
        require(
            {r["ticket"]["round"] for r in distinct} == set(range(5, 13)),
            "concurrent distinct rounds",
        )
        db = RiskLedger(args.output / "main.db", family())
        audited = db.audit()
        require(
            audited["rounds"] == 12
            and audited["spent"] == ["3", "65"]
            and audited["remaining_infinite_schedule"] == ["1", "260"],
            "exact final budget",
        )
        db.close()
        with sqlite3.connect(
            (args.output / "main.db").resolve().as_uri() + "?mode=ro", uri=True
        ) as sql:
            rows = sql.execute(
                "SELECT round, request_id, alpha_n, alpha_d, plan FROM allocation ORDER BY round"
            ).fetchall()
            require(
                [r[0] for r in rows] == list(range(1, 13)), "independent SQL ordering"
            )
            require(len({r[1] for r in rows}) == 12, "independent unique requests")
            spent = sum((Fraction(int(r[2]), int(r[3])) for r in rows), Fraction(0))
            require(spent == Fraction(3, 65), "independent SQL budget sum")
            for ordinal, request, numerator, denominator, raw in rows:
                expected = Fraction(1, 20 * ordinal * (ordinal + 1))
                require(
                    Fraction(int(numerator), int(denominator)) == expected,
                    "independent per-round fraction",
                )
                require(
                    json.loads(raw)["request_id"] == request, "independent SQL binding"
                )
            require(
                sql.execute("SELECT COUNT(*) FROM outcome").fetchone()[0] == 3,
                "outcome history count",
            )
        require(
            verify_freeze(args.freeze) == frozen, "source changed during qualification"
        )
        report.update(
            status="PASS",
            source_drift=False,
            child_processes=19,
            ledger_child_processes=17,
            log_collection_negative_control_processes=2,
            controlled_lost_reply_exits=1,
            successful_ledger_child_exits=16,
            concurrent_group_size=8,
            final_audit=audited,
            same_request_round=4,
            distinct_request_rounds=sorted(r["ticket"]["round"] for r in distinct),
            sqlite_version=sqlite3.sqlite_version,
            python=sys.version,
        )
    except Exception:
        report["error"] = traceback.format_exc()
    finally:
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        report.update(
            wall_seconds=time.perf_counter() - started,
            parent_cpu_seconds=time.process_time() - cpu,
            child_cpu_user_seconds=usage.ru_utime - child_start.ru_utime,
            child_cpu_system_seconds=usage.ru_stime - child_start.ru_stime,
            finished_utc=datetime.now(timezone.utc).isoformat(),
        )
        write(args.output / "RESULT.json", report)
        print(
            json.dumps(
                {k: report[k] for k in ("status", "wall_seconds", "parent_cpu_seconds")}
            )
        )
    return 0 if report["status"] == "PASS" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--crash", action="store_true")
    parser.add_argument("--transport-fixture", action="store_true")
    for name in ("ledger-path", "family-file", "plan-file"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    if args.child:
        require(
            all((args.ledger_path, args.family_file, args.plan_file)), "child paths"
        )
        return child(args)
    require(args.output is not None, "new output path required")
    return qualify(args)


if __name__ == "__main__":
    sys.exit(main())
