"""Real-process crash/readback checks; requires measured native/reference drivers."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

from native_memory_operations import encode, sha
from run_owner_next_use import create_case


def snapshot(root):
    return {
        str(p.relative_to(root)): sha(p.read_bytes())
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def run(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    script = Path(__file__).with_name("native_memory_operations.py")
    report = {
        "schema": "hepta.memory.operation-validation.v1",
        "passed": False,
        "checks": [],
    }
    index = 0

    def call(store, command, expected=0):
        nonlocal index
        index += 1
        started = time.monotonic_ns()
        process = subprocess.run(
            [sys.executable, "-B", str(script), "--store", str(store)] + command,
            capture_output=True,
            timeout=45,
        )
        label = "%03d" % index
        (root / (label + ".stdout")).write_bytes(process.stdout)
        (root / (label + ".stderr")).write_bytes(process.stderr)
        (root / (label + ".process.json")).write_bytes(
            encode(
                {
                    "exit_code": process.returncode,
                    "outer_wall_ns": time.monotonic_ns() - started,
                    "stdout_sha256": sha(process.stdout),
                    "stderr_sha256": sha(process.stderr),
                }
            )
        )
        assert (
            process.returncode != 0
            if expected == "reject"
            else process.returncode == expected
        ), process.stderr.decode()
        return json.loads(process.stdout) if process.stdout else None

    def init(name, binary):
        store = root / name
        result = call(
            store,
            [
                "init",
                "--binary",
                str(binary.resolve()),
                "--model",
                str(root / "fixture/model.bin"),
                "--manifest",
                str(root / "fixture/manifest.json"),
                "--build-evidence",
                str(args.build_evidence.resolve()),
                "--partition-digest",
                "a" * 64,
                "--epoch",
                "7",
                "--caller-component-digest",
                "b" * 64,
            ],
        )
        return store, result

    def request(identity, name, feature=2048):
        return {
            "operation_id": "operation." + name,
            "request_id": "request." + name,
            "native_component_digest": identity["native_component_digest"],
            "caller_component_digest": identity["caller_component_digest"],
            "partition_digest": "a" * 64,
            "epoch": 7,
            "features_q12": [feature],
            "logical_work_budget": 10,
            "wall_budget_seconds": 15,
        }

    def execute(store, value, *, fault="none", expected=0):
        path = root / ("request-%03d.json" % (index + 1))
        path.write_bytes(encode(value))
        return call(
            store, ["execute", "--request", str(path), "--fault", fault], expected
        )

    def read(store, value):
        return call(store, ["readback", "--operation-id", value["operation_id"]])

    try:
        create_case(root, "fixture", 1, 1, 2, [1, 0, 1, -1, 0, 0], [[-2048]], [[2048]])
        store, identity = init("completed-owner", args.native_binary)
        first_request = request(identity, "first")
        first = execute(store, first_request)
        assert first["state"] == "completed"
        assert first["receipt"]["raw_output"]["reads"][0]["raw_logits_q24"] == [1, -1]
        assert first["receipt"]["original_cost"]["work_units"] == 10
        assert first["receipt"]["original_cost"]["elapsed_ns"] > 0
        before = snapshot(store)
        assert read(store, first_request) == first
        assert execute(store, first_request) == first
        assert snapshot(store) == before
        report["checks"].append(
            "completed cold readback and equal execute preserve exact receipt, original cost and state"
        )
        for key, value in (
            ("features_q12", [2047]),
            ("partition_digest", "c" * 64),
            ("caller_component_digest", "c" * 64),
            ("native_component_digest", "c" * 64),
            ("epoch", 8),
            ("logical_work_budget", 9),
        ):
            execute(store, dict(first_request, **{key: value}), expected="reject")
            assert snapshot(store) == before
        execute(
            store,
            dict(first_request, operation_id="operation.other"),
            expected="reject",
        )
        assert snapshot(store) == before
        report["checks"].append(
            "identity, epoch, partition, input, duplicate request and pre-execution budget conflicts reject without state change"
        )
        second_request = request(identity, "ack-loss", -2049)
        execute(store, second_request, fault="after_complete", expected=71)
        after_ack_loss = snapshot(store)
        second = read(store, second_request)
        assert second["state"] == "completed"
        assert second["receipt"]["raw_output"]["sequence_after"] == 2
        assert second["receipt"]["raw_output"]["reads"][0]["raw_logits_q24"] == [-1, 1]
        assert execute(store, second_request) == second
        assert snapshot(store) == after_ack_loss
        assert read(store, first_request) == first
        report["checks"].append(
            "durable-complete then process exit 71 before acknowledgement recovers exact original receipt without tick"
        )
        third = execute(store, request(identity, "next", 4096))
        assert third["receipt"]["raw_output"]["sequence_after"] == 3
        assert (
            third["receipt"]["raw_output"]["reads"][0]["checkpoint_before"]
            == second["receipt"]["raw_output"]["checkpoint_after"]
        )
        assert (
            len(
                {
                    x["receipt"]["raw_output"]["process_id"]
                    for x in (first, second, third)
                }
            )
            == 3
        )
        report["checks"].append(
            "next fresh operation uses the committed checkpoint in a third native process"
        )
        unknown_store, unknown_identity = init("unknown-owner", args.native_binary)
        unknown_request = request(unknown_identity, "unknown")
        execute(unknown_store, unknown_request, fault="after_child", expected=72)
        unknown_snapshot = snapshot(unknown_store)
        unknown = read(unknown_store, unknown_request)
        assert (
            unknown["state"] == "UNKNOWN" and unknown["reexecution_permitted"] is False
        )
        assert (
            unknown["original_cost"]["elapsed_ns"] > 0
            and unknown["original_cost"]["work_units"] is None
        )
        raw = json.loads(
            (
                unknown_store
                / "operations"
                / sha(unknown_request["operation_id"].encode())
                / "result.stdout"
            ).read_bytes()
        )
        assert raw["sequence_after"] == 1
        assert execute(unknown_store, unknown_request) == unknown
        execute(
            unknown_store, request(unknown_identity, "after-unknown"), expected="reject"
        )
        assert snapshot(unknown_store) == unknown_snapshot
        report["checks"].append(
            "native commit before complete receipt remains UNKNOWN; equal and new operations never reexecute"
        )
        rejected_store = root / "reference-rejected"
        call(
            rejected_store,
            [
                "init",
                "--binary",
                str(args.reference_binary.resolve()),
                "--model",
                str(root / "fixture/model.bin"),
                "--manifest",
                str(root / "fixture/manifest.json"),
                "--build-evidence",
                str(args.build_evidence.resolve()),
                "--partition-digest",
                "a" * 64,
                "--epoch",
                "7",
                "--caller-component-digest",
                "b" * 64,
            ],
            "reject",
        )
        assert not (rejected_store / "native-state").exists()
        assert not (rejected_store / "identity.json").exists()
        report["checks"].append(
            "reference-feature binary rejected during enrollment before any owner tick"
        )
        report.update(
            passed=True,
            native_owner_ticks=4,
            completed_operations=3,
            unknown_operations=1,
            automatic_unknown_recovery=False,
            native_component_digest=identity["native_component_digest"],
            caller_component_digest=identity["caller_component_digest"],
            retained_receipts=[first, second, third],
            unknown=unknown,
            serving_admission=False,
            performance_benefit_claimed=False,
        )
    except Exception:
        report["error"] = traceback.format_exc()
    report["adapter_processes"] = index
    (root / "RESULT.json").write_bytes(encode(report))
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "checks": len(report["checks"]),
                "adapter_processes": index,
                "error": report.get("error"),
            }
        ),
        flush=True,
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-binary", type=Path, required=True)
    parser.add_argument("--reference-binary", type=Path, required=True)
    parser.add_argument("--build-evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
