"""One bounded native child, immutable inputs, wait4 receipt; no acquisition."""
import argparse
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import subprocess
import sys
import time

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
import joint_native_inputs as I
from wire_process_cleanup_v2 import cleanup_child, finalize_cost, observe_terminal

TOTAL = 24 << 20
META = 1572864
RECEIPT_CAP = 65536
LIMITS = {
    "INTENT.json": 16384, "native.stdout": 262144, "native.stderr": 1048576,
    "science/PROCESS_LIMITS.json": 16384, "science/LOAD_SCHEMA.private.json": 262144,
    "science/EXCEPTION.private.json": 262144, "science/JOINT_NATIVE_RESULTS.json": 1048576,
    "science/FORWARD_EVENTS.jsonl": 1048576,
    "science/KL_TEACHER.npz": 12 * 201736 + 698,
    "science/KL_PROTECT.npz": 32 * 201736 + 698,
    "science/KL_NEW32.npz": 32 * 201736 + 698,
    "science/KL_FREE.npz": 12 * 201736 + 698,
}


def fail(result, stage, error):
    result["errors"].append({"stage": stage, "type": type(error).__name__,
                             "message": str(error)[:1024]})


def constrain():
    def bound(kind, soft, hard):
        a, b = resource.getrlimit(kind)
        hard = hard if b == resource.RLIM_INFINITY else min(hard, b)
        soft = soft if a == resource.RLIM_INFINITY else min(soft, a)
        resource.setrlimit(kind, (min(soft, hard), hard))
        return list(resource.getrlimit(kind))
    out = {"CPU": bound(resource.RLIMIT_CPU, 500, 510),
           "AS": bound(resource.RLIMIT_AS, 8 << 30, 8 << 30),
           "FSIZE": bound(resource.RLIMIT_FSIZE, 32 << 20, 32 << 20),
           "CORE": bound(resource.RLIMIT_CORE, 0, 0),
           "NOFILE": bound(resource.RLIMIT_NOFILE, 128, 128)}
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    I.require(len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15, "PARENT_AFFINITY_NICE")
    return {"rlimits": out, "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.nice(0), "AS_is_not_RSS_limit": True}


def snapshot(path, cap, result):
    counts = result["io"]
    I.bump(counts, "artifact_opens_attempted")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    I.bump(counts, "artifact_opens_returned")
    try:
        a = os.fstat(fd)
        I.require(stat.S_ISREG(a.st_mode) and 0 <= a.st_size <= cap, "ARTIFACT_TYPE_SIZE")
        I.bump(counts, "artifact_reads_attempted")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(cap + 1)
            I.bump(counts, "artifact_reads_returned")
            I.bump(counts, "artifact_bytes_returned", len(raw))
        b = os.fstat(fd)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        I.require(fields(a) == fields(b) and len(raw) == b.st_size, "ARTIFACT_STABLE_READ")
        I.bump(counts, "artifact_hashes_attempted")
        pin = I.identity(raw)
        I.bump(counts, "artifact_hashes_returned")
        return pin, raw
    finally:
        I.bump(counts, "artifact_closes_attempted")
        os.close(fd)
        I.bump(counts, "artifact_closes_returned")


def scan(out, result, hash_files):
    """Finite owned-output scan. Never follows symlinks or deletes partial files."""
    records, pending, entries, total, metadata = {}, [("", out)], 0, 0, 0
    if hash_files:
        result["artifacts"] = records
    while pending:
        rel, parent = pending.pop()
        I.bump(result["io"], "output_scans_attempted")
        with os.scandir(parent) as iterator:
            for entry in iterator:
                entries += 1
                I.bump(result["io"], "output_entries_examined")
                I.require(entries <= 32, "OUTPUT_ENTRY_CAP")
                name = str(Path(rel) / entry.name)
                s = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(s.st_mode):
                    I.require(name in {"science", "science/empty_hf_cache",
                                      "science/empty_hf_cache/hub"}, "UNEXPECTED_OUTPUT_DIRECTORY")
                    pending.append((name, Path(entry.path)))
                    continue
                I.require(stat.S_ISREG(s.st_mode) and name in LIMITS, "UNEXPECTED_OUTPUT_FILE")
                total += s.st_size
                if not name.endswith(".npz") and name not in ("native.stdout", "native.stderr"):
                    metadata += s.st_size
                I.require(s.st_size <= LIMITS[name], "OUTPUT_FILE_CAP")
                I.require(total + RECEIPT_CAP <= TOTAL and metadata + RECEIPT_CAP <= META,
                          "OUTPUT_AGGREGATE_CAP")
                I.require(len(records) < 24, "OUTPUT_FILE_COUNT_CAP")
                records[name] = {"bytes": s.st_size}
                if hash_files:
                    try:
                        records[name], _ = snapshot(Path(entry.path), LIMITS[name], result)
                    except BaseException as error:
                        fail(result, "artifact:" + name, error)
                        records[name]["identity_unavailable"] = True
        I.bump(result["io"], "output_scans_completed")
    result["last_output_size_observation"] = {"file_count": len(records),
        "bytes": total, "metadata_bytes": metadata, "receipt_bytes_reserved": RECEIPT_CAP}
    return records


def check_child(result, raw):
    child = I.parse(raw)
    result["child_reported"] = {k: child.get(k) for k in
        ("status", "completed", "all_stages_completed", "scientific_gates_passed",
         "scientific_gates", "stage", "forward_counts", "load_counts",
         "candidate_install_attempted", "candidate_install_completed",
         "parent_restored_bitwise", "failure", "cleanup_errors")}
    I.require(child.get("completed") is True and child.get("all_stages_completed") is True and
              child.get("cleanup_errors") == [] and child.get("parent_restored_bitwise") is True,
              "CHILD_COMPLETION_AND_RESTORE")
    I.require(child["source_before"] == child["source_after"] == result["source_before"] and
              child["source_freeze_sha256"] == result["source_freeze_sha256"] and
              child["input_manifest_identity"] == result["input_manifest_identity"], "CHILD_SOURCE_CHAIN")
    protocol = result["protocol"]
    I.require(child["input_before"] == child["input_after"] == protocol["inputs"] and
              child["all_input_assets_present_and_hashed_before_numeric_imports"] is True,
              "CHILD_INPUT_CHAIN")
    f = child["forward_counts"]
    I.require(80 <= f["attempted"] <= 88 and
              f["attempted"] == f["invoked"] == f["returned"] == f["native_schema_validated"] and
              f["reserved_input_positions"] == f["invoked_input_positions"] ==
              f["returned_input_positions"] == f["validated_input_positions"] <= 680,
              "CHILD_CALL_COUNTS")
    stages = child["legacy_evaluator_counts"]["by_stage"]
    for name in ("kl_teacher", "kl_protect", "kl_new32"):
        I.require(all(stages[name][k] == I.STAGES[name] for k in
                      ("attempted", "returned", "invocations", "validated")), "CHILD_STAGE_COUNT")
    free_calls = sum(r["forward_calls"] for r in child["free"])
    I.require(len(child["teacher"]) == 12 and len(child["old32_protection"]) ==
              len(child["exposed32_protection"]) == 32 and len(child["free"]) == 4 and
              4 <= free_calls <= 12 and f["attempted"] == 76 + free_calls and
              all(stages["kl_free"][k] == free_calls for k in
                  ("attempted", "returned", "invocations", "validated")) and
              all(stages[s]["attempted"] == 0 for s in ("parent_new32", "v3_new32")),
              "FOUR_STAGE_COMPLETE_COVERAGE")
    I.require(child["candidate_install_attempted"] == child["candidate_install_completed"] == 1 and
              all(child["load_counts"][k] == 1 for k in
                  ("model_init_attempted", "model_init_completed", "safetensors_load_attempted",
                   "safetensors_load_completed", "strict_state_load_attempted", "strict_state_load_completed")) and
              child["setup_counts"]["prior_npz_decodes_completed"] == 1 and
              child["setup_counts"]["prior_npz_arrays_returned"] == 3, "CHILD_SETUP_COUNTS")
    I.require(all(child[k] == 0 for k in ("tokenizer_operations", "candidate_constructions",
              "new_rounding_calls", "solver_calls", "optimizer_or_backprop_calls",
              "old_model_forward_replays")), "CHILD_FORBIDDEN_WORK_COUNTS")
    for stage, artifact in child["stage_artifacts"].items():
        I.require(stage in I.STAGES, "CHILD_ARTIFACT_STAGE")
        name = "science/" + stage.upper() + ".npz"
        I.require(result["artifacts"][name] ==
                  {k: artifact[k] for k in ("bytes", "sha256")}, "CHILD_ARTIFACT_BINDING")
    I.require(set(child["stage_artifacts"]) == set(I.STAGES), "FOUR_NATIVE_ARTIFACTS")
    gates = child["scientific_gates"]
    I.require(set(gates) == {"teacher12_margin_at_least_one", "old32_protection",
              "exposed32_development_protection", "four_recursive_sequences_including_eos"} and
              all(type(v) is bool for v in gates.values()) and
              child["scientific_gates_passed"] is all(gates.values()), "SCIENTIFIC_GATE_SCHEMA")
    expected = "completed_passed" if all(gates.values()) else "completed_with_failed_scientific_gates"
    I.require(child["status"] == expected, "SCIENTIFIC_STATUS")
    result["scientific_completed"] = True
    result["scientific_gates_passed"] = child["scientific_gates_passed"]
    return child


def main():
    parser = argparse.ArgumentParser()
    for name in ("inputs", "inputs-sha256", "freeze-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    result = {"schema": "pft.joint76.native-outer.v1", "status": "preparing", "completed": False,
        "scientific_completed": False, "scientific_gates_passed": False,
        "errors": [], "io": {}, "artifacts": {}, "automatic_retry": False,
        "source_freeze_sha256": args.freeze_sha256, "owned_output_created": False, "child_start_attempted": 0,
        "child_handle_returned": 0, "child_terminal_received": False,
        "terminal_unknown": False, "complete_child_cost_available": False,
        "observed_wait4_usage": None, "normal_provider_or_monetary_cost": None,
        "runtime": {"python": platform.python_version(), "executable": sys.executable,
                    "platform": sys.platform, "isolated": sys.flags.isolated,
                    "dont_write_bytecode": sys.dont_write_bytecode},
        "scope": "one native candidate evaluation; no provider allocation, download or installation"}
    process = freeze = manifest_pin = None
    stdout = stderr = None
    out, manifest = Path(args.out).resolve(), Path(args.inputs).resolve()
    children_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_started = None
    os.umask(0o077)

    def alarm(_signal, _frame):
        raise TimeoutError("PARENT_550_SECOND_ALARM")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(550)
    try:
        I.require(sys.platform.startswith("linux") and sys.flags.isolated == 1 and
                  sys.dont_write_bytecode, "PARENT_RUNTIME_FLAGS")
        I.require(out != SOURCE and SOURCE not in out.parents and
                  out != manifest and out not in manifest.parents, "OUTPUT_SOURCE_INPUT_OVERLAP")
        result["parent_limits"] = constrain()
        out.mkdir(mode=0o700, parents=False, exist_ok=False)
        result["owned_output_created"] = True
        freeze = I.read_freeze(SOURCE, args.freeze_sha256, result["io"])
        result["source_before"] = I.verify_sources(SOURCE, freeze, result["io"])
        result["protocol"] = I.parse(I.read_bound(SOURCE / "PROTOCOL_V1.json",
                                    freeze["files"]["PROTOCOL_V1.json"], result["io"], 65536))
        manifest_raw = I.read_bound(manifest, {"bytes": manifest.stat().st_size,
                    "sha256": args.inputs_sha256}, result["io"], 65536)
        manifest_pin = I.identity(manifest_raw)
        result["input_manifest_identity"] = manifest_pin
        result["argv"] = [sys.executable, "-I", "-B", str(SOURCE / "joint_native_driver.py"),
                         "--inputs", str(manifest), "--inputs-sha256", args.inputs_sha256,
                         "--freeze-sha256", args.freeze_sha256, "--out", str(out / "science")]
        I.write_bound(out / "INTENT.json", {"schema": "pft.joint76.native-intent.v1",
            "argv": result["argv"], "source_freeze_sha256": args.freeze_sha256,
            "source_before": result["source_before"], "input_manifest": manifest_pin,
            "stage_caps": I.STAGES, "max_forward_calls": 88, "max_reserved_positions": 680,
            "resource_limits": result["protocol"]["resources"],
            "automatic_retry": False, "created_before_child_start": True}, result["io"], 16384)
        stdout = (out / "native.stdout").open("xb")
        stderr = (out / "native.stderr").open("xb")
        child_started = time.monotonic()
        result["child_start_attempted"] = 1
        process = subprocess.Popen(result["argv"], cwd=SOURCE, stdin=subprocess.DEVNULL,
            stdout=stdout, stderr=stderr, start_new_session=True, close_fds=True)
        result["child_handle_returned"] = 1
        result["owned_child_pid"] = process.pid
        result["wait4_attempted"] = result["wait4_returned"] = 0
        deadline = child_started + 480
        while True:
            I.require(result["wait4_attempted"] < 12000, "PARENT_WAIT_POLL_CAP")
            if time.monotonic() >= deadline:
                raise TimeoutError("CHILD_480_SECOND_WALL_CAP")
            result["wait4_attempted"] += 1
            waited = os.wait4(process.pid, os.WNOHANG)
            result["wait4_returned"] += 1
            terminal = observe_terminal(process, result, waited, "normal_poll")
            if time.monotonic() >= deadline:
                raise TimeoutError("CHILD_TERMINAL_OBSERVED_AFTER_WALL_CAP")
            scan(out, result, False)
            if terminal:
                break
            time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
        I.require(result["child_exit_code"] == 0, "NATIVE_CHILD_EXIT")
    except BaseException as error:
        fail(result, "run", error)
    finally:
        try:
            cleanup_child(process, result)
        except BaseException as error:
            fail(result, "cleanup", error)
            result["terminal_unknown"] = process is not None and not result["child_terminal_received"]
        result["cleanup_errors"] = result.get("cleanup_errors", [])
        for name, stream in (("stdout", stdout), ("stderr", stderr)):
            if stream is not None:
                try:
                    stream.close()
                except BaseException as error:
                    fail(result, "close_" + name, error)
        child_wall = 0.0 if child_started is None else time.monotonic() - child_started
        try:
            finalize_cost(process, result, children_before,
                          resource.getrusage(resource.RUSAGE_CHILDREN), child_wall)
        except BaseException as error:
            fail(result, "finalize_cost", error)
            result.update(complete_child_cost_available=False,
                          whole_child_tree_cpu_seconds=None, waited_process_peak_rss_kib=None)
        if result["child_start_attempted"] and not result["child_handle_returned"]:
            result.update(terminal_unknown=True, complete_child_cost_available=False,
                          whole_child_tree_cpu_seconds=None, waited_process_peak_rss_kib=None,
                          partial_child_work_may_be_unknown=True,
                          no_handle_scope="Popen attempted without returned handle; no assumed zero child work")
        if freeze is not None:
            try:
                result["source_after"] = I.verify_sources(SOURCE, freeze, result["io"])
                I.read_freeze(SOURCE, args.freeze_sha256, result["io"])
                I.require(result["source_after"] == result["source_before"], "PARENT_SOURCE_AFTER")
            except BaseException as error:
                fail(result, "source_after", error)
        if manifest_pin is not None:
            try:
                result["input_manifest_after"] = I.identity(
                    I.read_bound(manifest, manifest_pin, result["io"], 65536))
            except BaseException as error:
                fail(result, "manifest_after", error)
        if result["owned_output_created"]:
            try:
                result["artifacts"] = scan(out, result, True)
            except BaseException as error:
                fail(result, "artifact_inventory", error)
            child_pin = result["artifacts"].get("science/JOINT_NATIVE_RESULTS.json", {})
            if "sha256" in child_pin:
                try:
                    _, raw = snapshot(out / "science/JOINT_NATIVE_RESULTS.json", 1048576, result)
                    I.require(I.identity(raw) == child_pin, "CHILD_RESULT_SECOND_READ")
                    result["child_result_identity"] = child_pin
                    check_child(result, raw)
                except BaseException as error:
                    fail(result, "child_receipt", error)
        result["completed"] = (not result["errors"] and not result["cleanup_errors"] and
            result["child_terminal_received"] and result.get("child_exit_code") == 0 and
            result["scientific_completed"] and result["complete_child_cost_available"] and
            not result["terminal_unknown"])
        result["status"] = ("accepted_scientific_terminal" if result["completed"] else
                            "terminal_unknown" if result["terminal_unknown"] else "failed")
        result["artifact_scope"] = "all observed owned files except this self-referential outer receipt"
        result["artifact_size_enforcement"] = (
            "32MiB kernel per-file limit; smaller per-output/24MiB aggregate admission polled at <=50ms; "
            "an overshoot is retained and rejected, never reported as a budget-success")
        u = resource.getrusage(resource.RUSAGE_SELF)
        result["parent_cost_before_final_receipt"] = {
            "wall_seconds": time.monotonic() - started,
            "cpu_user_seconds": u.ru_utime, "cpu_system_seconds": u.ru_stime,
            "peak_rss_kib": u.ru_maxrss,
            "scope": "parent wall starts at main; self CPU includes startup; excludes final serialization/output"}
        try:
            raw = I.encoded(result)
            I.require(len(raw) <= RECEIPT_CAP, "OUTER_RECEIPT_CAP")
            if result["owned_output_created"]:
                I.write_bound(out / "OUTER_RECEIPT.json", result, result["io"], RECEIPT_CAP)
            else:
                raise FileNotFoundError("OWNED_OUTPUT_DIRECTORY_UNAVAILABLE")
        except BaseException as error:
            fail(result, "receipt_write", error)
            result["completed"] = False
            result["status"] = "failed_receipt_publication"
        raw = I.encoded(result)
        if len(raw) > RECEIPT_CAP:
            raw = I.encoded({"schema": result["schema"], "completed": False,
                "status": "receipt_over_cap", "full_receipt_identity": I.identity(raw),
                "terminal_unknown": result["terminal_unknown"],
                "child_terminal_received": result["child_terminal_received"],
                "full_receipt_not_available_on_stdout": True,
                "errors": result["errors"][:8]})
            result["completed"] = False
        I.require(len(raw) <= RECEIPT_CAP, "FINAL_STDOUT_CAP")
        sys.stdout.write(raw.decode())
        sys.stdout.flush()
        signal.alarm(0)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
