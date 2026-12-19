"""Bounded first synthetic scoped-evidence interface gate; no model or cloud calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

PINS = {
    "audit_priority_step_projection.py": "9dfee57483d4b97207d4634ebeb39d74004baf80",
    "priority_science_evidence.py": "09091b537cf3d7fedcfc9c52787d1404d86789f1",
    "priority_common.py": "231891c56ecda616bd7601baa145a8c5b1f9e869",
    "science_metrics.py": "0f2b664d79a049f735883f9dcf130db9068b8dd4",
    "verify_priority_science_interface.py": "6bf854bb4f4f7da62b809bc9b5747561b051099b",
    "references/frozen_inventory.json": "daaae20f9e1340eec60b664b7e5addedf7de6a50",
    "references/original_base_manifest.json": "fdeee5dca08ed32289772b54c0746501ae096de3",
    "references/contract_derivation.json": "cc428dd7532f44b7751cdf5ea1e3644eb1a791d8",
    "references/sources/source_manifest.json": "748f3f661c36263132bfc49b665820759b04ae54",
    "references/sources/PROTOCOL.md": "a5a71fe604d19680fdabeb1573f50e167a059ec0",
    "references/sources/run_generator_step_projection.py": "9002f5e822f51b359392649a680084c98b699365",
    "references/sources/run_neural_portfolio.py": "c40eaff83cd2b9a83f28fa1ddec386145819872c",
    "references/sources/projection_contract.py": "8345fc1ca53f24d7ab82bef4c4d2b79130e7dfc1",
    "references/sources/legacy_generator_repair.py": "aed1e8c4103917bb2fa70508e1c74ba8096cd305",
    "references/sources/step_projection.py": "70023b431c4d5c8ccddbb625d43ee47c0a805041",
    "references/sources/train_projection.py": "9ace4ae38b3af878c8a728b0f091cae82ac38d41",
    "references/sources/preflight_projection.py": "6a6c86da37b3489988a3a447ce2fca14527254ea",
}
NAMES = (
    "core_four_aliases_no_arrays", "primary95", "finite131", "full167_bytes_only",
    "primary_does_not_hash_optional_weights", "missing_primary_member",
    "no_primary_to_finite_upgrade", "no_finite_to_full_upgrade",
    "transport_tier_is_not_scientific_tier", "incomplete_science_rejected_by_entry",
    "wrong_report_anchor", "wrong_manifest_anchor", "provider_job_mismatch",
    "core_placeholder_refused", "late_science_file_change", "late_report_change",
    "wrong_optional_metadata_hash", "old_wrapper_refused", "support_source_pin_mismatch",
    "duplicate_key_in_actual_execute",
)
THREADS = {name: "1" for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "NUMEXPR_MAX_THREADS",
    "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")}
MEMORY, CPU, WALL, CLEANUP = 1073741824, (8, 9), 15.0, 2.0
MAX_SOURCE, MAX_SOURCES, MAX_OUTPUT = 262144, 1048576, 16777216
INVENTORY_RESERVE, RECEIPT_RESERVE = 2097152, 131072


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def inputs(root):
    content, records, total = {}, {}, 0
    for name, blob in PINS.items():
        path = root/name
        info = path.lstat()
        need(stat.S_ISREG(info.st_mode) and not path.is_symlink()
             and path.resolve() == root.resolve()/name, "ordinary pinned input required: "+name)
        with path.open("rb") as stream:
            raw = stream.read(MAX_SOURCE+1)
        total += len(raw)
        record = identity(raw)
        need(len(raw) <= MAX_SOURCE and total <= MAX_SOURCES
             and record["git_blob"] == blob, "frozen source mismatch: "+name)
        content[name], records[name] = raw, record
    return content, records


def group_exists(pid):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False


def cleanup(process, until):
    if process.poll() is None or group_exists(process.pid):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    while (process.poll() is None or group_exists(process.pid)) and time.monotonic() < until:
        time.sleep(max(0.0, min(0.01, until-time.monotonic())))
    return {"exit_code": process.poll(), "group_absent": not group_exists(process.pid),
            "cleanup_deadline_exceeded": time.monotonic() > until}


def child(cpu, stage, out):
    need(sys.flags.isolated == 1 and sys.flags.optimize == 0, "isolated nonoptimized child required")
    os.sched_setaffinity(0, {cpu})
    os.setpriority(os.PRIO_PROCESS, 0, 15)
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, CPU)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    observed = {"pid": os.getpid(), "isolated": sys.flags.isolated, "optimize": sys.flags.optimize,
        "cpu_affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
        "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
        "cpu_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "core_bytes": list(resource.getrlimit(resource.RLIMIT_CORE)),
        "thread_environment": {name: os.environ.get(name) for name in THREADS}}
    with (out/"child_limits.json").open("x") as stream:
        json.dump(observed, stream, indent=2)
        stream.write("\n")
    os.execv(sys.executable, [sys.executable, "-I", "-B",
        str(stage/"verify_priority_science_interface.py"), "--output", str(out/"fixtures")])


def validate(result, before):
    cases = result.get("cases", [])
    need(result.get("schema") == "hepta.priority-science-interface-fixtures.v1"
         and result.get("complete") is True and type(cases) is list
         and result.get("cohort") == list(NAMES)
         and [v.get("name") for v in cases] == list(NAMES)
         and all(v.get("passed") is True for v in cases), "incomplete fixed twenty-case cohort")
    for i, case in enumerate(cases):
        need(case.get("expected_outcome") == ("success" if i < 5 else "reject"),
             "unexpected fixture outcome declaration")
        if i < 5:
            need(case.get("expected_rejection") is None, "positive fixture rejected")
        else:
            failure = case.get("expected_rejection")
            need(type(failure) is dict and type(failure.get("message")) is str
                 and bool(failure["message"]), "missing negative-fixture observation")
    expected = {}
    for name, record in before.items():
        if name == "verify_priority_science_interface.py":
            continue
        expected[name] = record if name.startswith("references/") else {
            k: record[k] for k in ("bytes", "sha256")}
    need(result.get("source_before") == expected and result.get("source_after") == expected,
         "fixture source records differ")
    for field in ("scientific_source_executions", "model_calls", "provider_calls"):
        need(type(result.get(field)) is int and result[field] == 0, "nonzero scientific/provider scope")
    for field in ("real_provider_receipts_used", "real_science_arrays_examined", "torch_imported"):
        need(result.get(field) is False, "real data or Torch scope unexpectedly claimed")
    need(result.get("isolated") == 1 and result.get("optimize") == 0
         and isinstance(result.get("numpy_version"), str) and result["numpy_version"],
         "dependency or interpreter observations absent")
    return {"cases": 20, "positive": 5, "negative": 15, "numpy_version": result["numpy_version"],
            "numerical_science_acceptance": False, "original_scientific_source_execution": False}


def artifacts(root):
    records, total = {}, 0
    for path in sorted(root.rglob("*")):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        need(stat.S_ISREG(info.st_mode) and not path.is_symlink() and info.st_nlink == 1,
             "ordinary single-link artifact required")
        name = path.relative_to(root).as_posix()
        need(name not in ("receipt.json", "artifact_inventory.json"), "final publication unexpectedly exists")
        total += info.st_size
        need(total <= MAX_OUTPUT-INVENTORY_RESERVE-RECEIPT_RESERVE and len(records) < 8192, "fixture artifact cap exceeded")
        with path.open("rb") as stream:
            raw = stream.read(MAX_OUTPUT+1)
        need(len(raw) == info.st_size, "artifact changed while inventoried")
        records[name] = {k: v for k, v in identity(raw).items() if k != "git_blob"}
    return records, total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    need(sys.version_info[:3] == (3, 12, 16) and sys.flags.isolated == 1
         and sys.flags.optimize == 0, "Python 3.12.16 -I -B optimize=0 required")
    started = time.monotonic()
    need(args.out.absolute() == args.out.resolve(), "canonical new output required")
    args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
    receipt = {"schema": "hepta.priority-science-interface-bounded.v1", "passed": False,
        "limits": {"one_cpu": True, "nice": 15, "address_space_bytes": MEMORY, "cpu_seconds": list(CPU),
                   "whole_gate_wall_seconds": WALL, "cleanup_only_seconds": CLEANUP,
                   "retained_output_cap_bytes": MAX_OUTPUT, "threads": THREADS},
        "scientific_runs": 0, "model_calls": 0, "provider_calls": 0, "automatic_retries": 0}
    process, expired, cleanup_until, before = None, False, None, None
    runner_raw = Path(__file__).read_bytes()
    stage, runner_copy = args.out/"source_snapshot", args.out/"runner_snapshot.py"
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        original, before = inputs(args.source_root)
        receipt["source_before"] = before
        stage.mkdir(mode=0o700)
        for name, raw in original.items():
            path = stage/name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(raw)
        need(inputs(stage)[1] == before, "source snapshot differs before launch")
        with runner_copy.open("xb") as stream:
            stream.write(runner_raw)
        need(runner_copy.read_bytes() == runner_raw, "runner snapshot differs before launch")
        receipt["runner_before"] = identity(runner_raw)
        cpu = min(os.sched_getaffinity(0))
        argv = [sys.executable, "-I", "-B", str(runner_copy), "_child", str(cpu),
                str(stage.resolve()), str(args.out.resolve())]
        receipt["argv"], receipt["chosen_cpu"] = argv, cpu
        need(time.monotonic() < started+WALL, "deadline expired before child launch")
        environment = dict(os.environ)
        environment.update(THREADS)
        with (args.out/"stdout.txt").open("xb") as stdout, (args.out/"stderr.txt").open("xb") as stderr:
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                       env=environment, start_new_session=True)
            try:
                process.wait(timeout=max(0.0, started+WALL-time.monotonic()))
            except subprocess.TimeoutExpired:
                expired = True
            unexpected = process.poll() is not None and group_exists(process.pid)
            if expired or process.poll() is None or group_exists(process.pid):
                cleanup_until = time.monotonic()+CLEANUP
                receipt.update(cleanup(process, cleanup_until))
            receipt.update(exit_code=process.poll(), group_absent=not group_exists(process.pid),
                           unexpected_group_after_leader=unexpected)
        need(process.returncode == 0 and receipt["group_absent"] and not unexpected and not expired,
             "child failed, exceeded deadline, or left its process group")
        need(not receipt.get("cleanup_deadline_exceeded", False), "cleanup exceeded its shared deadline")
        limits = json.loads((args.out/"child_limits.json").read_bytes())
        expected = {"pid": process.pid, "isolated": 1, "optimize": 0, "cpu_affinity": [cpu], "nice": 15,
            "address_space": [MEMORY, MEMORY], "cpu_seconds": list(CPU), "core_bytes": [0, 0],
            "thread_environment": THREADS}
        need(limits == expected, "actual child limits differ")
        receipt["observed_limits"] = limits
        need((args.out/"stderr.txt").stat().st_size == 0, "unexpected child stderr")
        result = json.loads((args.out/"fixtures/verification.json").read_bytes())
        receipt["actual_cohort"] = validate(result, before)
        receipt["passed"] = True
    except Exception as error:
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
        if process is not None and (process.poll() is None or group_exists(process.pid)):
            if cleanup_until is None:
                cleanup_until = time.monotonic()+CLEANUP
            receipt.update(cleanup(process, cleanup_until))
    finally:
        try:
            if before is not None:
                receipt["source_after"], receipt["staged_after"] = inputs(args.source_root)[1], inputs(stage)[1]
                need(receipt["source_after"] == before == receipt["staged_after"], "sources changed")
            need(Path(__file__).read_bytes() == runner_raw and runner_copy.read_bytes() == runner_raw,
                 "runner original or snapshot changed")
            receipt["runner_after"] = identity(runner_copy.read_bytes())
            records, retained_bytes = artifacts(args.out)
            inventory_raw = (json.dumps({"schema": "hepta.scoped-interface-artifact-inventory.v1",
                "files": records, "total_file_bytes": retained_bytes,
                "scope": "all pre-publication ordinary files; inventory and receipt are separately bound"},
                indent=2, allow_nan=False)+"\n").encode()
            need(len(inventory_raw) <= INVENTORY_RESERVE, "artifact inventory reserve exceeded")
            with (args.out/"artifact_inventory.json").open("xb") as stream:
                stream.write(inventory_raw)
            receipt["artifact_inventory"] = identity(inventory_raw)
            receipt["artifact_files"] = len(records)
            receipt["artifact_bytes_before_receipt"] = retained_bytes+len(inventory_raw)
        except Exception as error:
            receipt.update(passed=False, finalization_error={"type": type(error).__name__, "message": str(error)})
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt.update(cpu_user_seconds=usage.ru_utime-usage_before.ru_utime,
                       cpu_system_seconds=usage.ru_stime-usage_before.ru_stime,
                       max_child_rss_kib=usage.ru_maxrss)
        receipt["elapsed_wall_seconds"] = time.monotonic()-started
        receipt["timed_out"] = expired or receipt["elapsed_wall_seconds"] > WALL
        receipt["passed"] = receipt["passed"] and not receipt["timed_out"]
        receipt["elapsed_observation_scope"] = "before receipt publication; success also requires post-write wall check and exit zero"
        raw = (json.dumps(receipt, indent=2, allow_nan=False)+"\n").encode()
        if len(raw) > RECEIPT_RESERVE:
            receipt.update(passed=False, finalization_error={"type": "ReceiptSize", "message": "receipt reserve exceeded"})
            receipt["source_before"] = receipt["source_after"] = receipt["staged_after"] = {"omitted_from_failed_receipt": True, "files_remain_on_disk": True}
            raw = (json.dumps(receipt, indent=2, allow_nan=False)+"\n").encode()
        with (args.out/"receipt.json").open("xb") as stream:
            stream.write(raw)
        final_elapsed = time.monotonic()-started
        if final_elapsed > WALL:
            receipt.update(passed=False, timed_out=True, elapsed_wall_seconds=final_elapsed,
                           elapsed_observation_scope="after initial receipt publication; failure-only rewrite follows")
            (args.out/"receipt.json").write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"passed": receipt["passed"], "actual_cohort": receipt.get("actual_cohort"),
                      "wall_seconds": final_elapsed, "scientific_runs": 0}))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["_child"]:
        child(int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    else:
        raise SystemExit(main())
