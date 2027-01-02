"""Read and preserve the failed first artifact; never execute its tests or models."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import sqlite3
import stat
import zipfile


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def inspect_database(path, run_id):
    before = identity(path.read_bytes())
    with sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        db.row_factory = sqlite3.Row
        result = {
            "run": dict(
                db.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
            )
        }
        for table, order in (
            ("processes", "process_id"),
            ("operations", "operation_id"),
            ("events", "sequence"),
        ):
            result[table] = [
                dict(row)
                for row in db.execute(
                    "SELECT * FROM " + table + " WHERE run_id=? ORDER BY " + order,
                    (run_id,),
                )
            ]
    result["run"]["initial"] = json.loads(result["run"]["initial"])
    result["run"]["remaining"] = json.loads(result["run"]["remaining"])
    for row in result["processes"]:
        row["binding"], row["actions"] = (
            json.loads(row["binding"]),
            json.loads(row["actions"]),
        )
    for row in result["operations"]:
        row["ticket"] = json.loads(row["ticket"])
    for row in result["events"]:
        row["payload"] = json.loads(row["payload"])
    assert identity(path.read_bytes()) == before
    return result, before


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("zip", "source-lock", "old-lock", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    archive_bytes = args.zip.read_bytes()
    assert identity(archive_bytes) == {
        "bytes": 103285,
        "sha256": "238d828c439eecb68c26703427b90168df278bb12fd7daddaa91f53f4498e22c",
    }
    members = []
    with zipfile.ZipFile(args.zip) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) == 46
        for member in archive.infolist():
            relative = PurePosixPath(member.filename)
            assert (
                not relative.is_absolute()
                and ".." not in relative.parts
                and "\\" not in member.filename
            )
            assert not member.is_dir() and not stat.S_ISLNK(member.external_attr >> 16)
            raw = archive.read(member)
            target = args.output / "raw" / Path(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(raw)
            members.append({"path": member.filename, **identity(raw)})
    root = args.output / "raw/native-compute-attempt1"
    manifest = json.loads((root / "ARTIFACTS.json").read_bytes())
    assert {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()} == set(
        manifest
    ) | {"ARTIFACTS.json"}
    for name, expected in manifest.items():
        assert identity((root / name).read_bytes()) == expected
    lock, old = (
        json.loads(args.source_lock.read_bytes()),
        json.loads(args.old_lock.read_bytes()),
    )
    groups = {
        "SOURCE": lock["repository_files"],
        "RUNTIME": lock["runtime_files"],
        "LEGACY": old["legacy_files"],
        "POINT": old["point_files"],
    }
    for label in ("BEFORE", "AFTER"):
        repo = json.loads((root / ("REPOSITORY_" + label + ".json")).read_bytes())
        assert (
            repo["head"] == "703718b8808df99c9e36f888d806ea12d1e6aa20"
            and not repo["dirty"]
        )
        assert repo["source_lock"] == identity(args.source_lock.read_bytes())
        for name, expected in groups.items():
            snapshot = json.loads((root / (name + "_" + label + ".json")).read_bytes())
            assert snapshot["files"] == expected and snapshot["errors"] == []
    assert (root / "AUTHORITY_BEFORE.json").read_bytes() == (
        root / "AUTHORITY_AFTER.json"
    ).read_bytes()
    result = json.loads((root / "qualification/RESULT.json").read_bytes())
    assert (
        result["tests"],
        result["failures"],
        result["errors"],
        result["skipped"],
        result["success"],
    ) == (2, 1, 0, 0, False)
    cases = []
    for case_name in ("test_native_handoff", "test_native_future_start_fenced"):
        directory = root / "qualification" / case_name
        case = json.loads((directory / "CASE.json").read_bytes())
        database, database_identity = inspect_database(
            directory / "ledger.sqlite", case_name
        )
        assert database == case["ledger"]
        trace_bytes = (directory / "TRACE.jsonl").read_bytes()
        trace = [json.loads(line) for line in trace_bytes.splitlines()]
        assert [row["sequence"] for row in trace] == list(range(len(trace)))
        entered = [row for row in trace if row["event"] == "ffi_enter"]
        returned = [row for row in trace if row["event"] == "ffi_return"]
        injected = [row for row in trace if row["event"] == "injection_before_ffi"]
        assert len(entered) == len(returned)
        for entry, ret in zip(entered, returned):
            assert (entry["kind"], entry["stage"], entry["ledger"]) == (
                ret["kind"],
                ret["stage"],
                ret["ledger"],
            )
            assert entry["sequence"] + 1 == ret["sequence"]
            (process,) = entry["ledger"]["processes"]
            (operation,) = [
                row
                for row in entry["ledger"]["operations"]
                if row["outcome"] == "pending"
            ]
            assert (
                process["status"] == "pending"
                and process["pending_operation"] == operation["operation_id"]
            )
            assert (
                entry["ledger"]["events"]
                == database["events"][: len(entry["ledger"]["events"])]
            )
        counts = {
            kind: sum(row["kind"] == kind for row in returned)
            for kind in ("program", "point")
        }
        assert case["counts"]["entered"] == case["counts"]["returned"] == counts
        assert case["counts"]["injected_before_ffi"] == len(injected)
        if case_name == "test_native_handoff":
            assert counts == {"program": 2, "point": 2}
            assert (
                database["run"]["remaining"]["neural_calls"],
                database["run"]["used_operations"],
            ) == (16, 2)
        else:
            assert counts == {"program": 3, "point": 2} and len(injected) == 1
            assert case["counts"]["closed_refusals"] == 2
            assert (
                database["run"]["remaining"]["neural_calls"],
                database["run"]["used_operations"],
            ) == (14, 3)
            assert (
                case["snapshot"]["pending"] is not None
                and case["snapshot"]["completed"] == []
            )
            assert (
                case["compute"]["closed"]
                and case["compute"]["settlement"] == "failed_recorded"
            )
            last_program = [row for row in returned if row["kind"] == "program"][-1]
            assert last_program["event_index"] == 4 and last_program["result"] & 15 == 4
            assert (last_program["result"] >> 4) & 63 == 8
            assert last_program["sequence"] < injected[0]["sequence"]
        cases.append(
            {
                "name": case_name,
                "counts": counts,
                "injected": len(injected),
                "closed_refusals": case["counts"]["closed_refusals"],
                "reserved": 20 - database["run"]["remaining"]["neural_calls"],
                "operations": database["run"]["used_operations"],
                "database": database_identity,
                "trace": identity(trace_bytes),
                "trace_records": len(trace),
            }
        )
    report = {
        "schema": "hepta.native-workflow.first-attempt-readback.v1",
        "run_id": 53268591017,
        "job_id": 164963681201,
        "artifact_id": 18453543981,
        "source_head": "703718b8808df99c9e36f888d806ea12d1e6aa20",
        "zip": identity(archive_bytes),
        "members": members,
        "manifest_members": len(manifest),
        "source_and_inputs_unchanged": {k: len(v) for k, v in groups.items()},
        "original_tests": {
            "run": 2,
            "passed": 1,
            "failed": 1,
            "errors": 0,
            "skipped": 0,
        },
        "cases": cases,
        "actual_ffi_returns": {"program": 5, "point": 4},
        "reserved_total": 10,
        "operations": 5,
        "readback_model_executions": 0,
        "qualification_reruns": 0,
        "status": "original_failure_preserved_and_saved_records_verified",
    }
    (args.output / "READBACK.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )
    print(
        json.dumps({k: v for k, v in report.items() if k != "members"}, sort_keys=True)
    )


if __name__ == "__main__":
    main()
