"""One bounded synthetic transport gate; frozen science sources are byte fixtures only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

PINS = {
    "priority_common.py": (10494, "5d4a74a429bb453e4d863d6569c9cf762e70c3962c2e574e60fc08375ce01b4e"),
    "priority_writer.py": (13175, "d0486a1e847da35e97f0100418b4df15e06ccd8d45a2d6b7c873432c1d08d46a"),
    "priority_reader.py": (20262, "bd35ae69e64de72150a107220ecdfde5302815e1a9041403acbaa1bb09a22f1a"),
    "verify_priority_transport.py": (23212, "564be5a016af2e1c3dbf3bff04f41c79cb33a9b35c3172c377ebd5286bed8efe"),
    "references/frozen_inventory.json": (26093, "fa3a594f21f21681ca3c93823dafb5a8bb37e1842801619951912f362296ff9c"),
    "references/original_base_manifest.json": (2155, "520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"),
    "references/contract_derivation.json": (2518, "856492a0197fea1eb97cbcd550e1e9271d9cdcb4751721c7ba8b636644155a1d"),
    "references/sources/source_manifest.json": (3561, "12710d79c2158bbd1a8c2fb129adcb83fd87a4f9410e8cfcc0153e48d3d66ea7"),
    "references/sources/run_neural_portfolio.py": (19981, "9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"),
    "references/sources/legacy_generator_repair.py": (47643, "1b9fc429d1c57f712790f743b56057157ff509f80a3160d914ff30f8b6ab2563"),
    "references/sources/run_generator_step_projection.py": (27393, "527c5e06ec502814a62fb5e3fce1537733879acb1e8cde706ff86da6da498f3e"),
    "references/sources/projection_contract.py": (4718, "cd730e1ccc81f5d620b4ebbbc271b3960fc654baffa161419a38f3fa3c7150a2"),
    "references/sources/step_projection.py": (9698, "65ca4743a3ec350d7e81b32fee4287a89d0a4a7d8471d7afbf40124c3bc360c1"),
    "references/sources/train_projection.py": (10949, "0978083012220e1b8ce49a604f721153befa6e1e9d27a9e5f287082c68a2626b"),
    "references/sources/preflight_projection.py": (7796, "a35571c22bb05be0fc46b079dff6bc5905e8415216ba569b54a1f1bc8a6e42b9"),
    "references/sources/PROTOCOL.md": (15037, "32c5b7e28e8e4bbf8db328af90fddc97a1634cd8596b2f3568003abd4473c04d"),
}
GROUPS = tuple(f"T{i}" for i in range(1, 9))
MEMORY, CPU, WALL, CLEANUP = 268435456, (5, 6), 10, 2


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def inputs(root):
    content, identities = {}, {}
    for name, (size, sha) in PINS.items():
        with (root/name).open("rb") as stream:
            raw = stream.read(size+1)
        if identity(raw) != {"bytes": size, "sha256": sha}:
            raise RuntimeError("frozen source mismatch: " + name)
        content[name], identities[name] = raw, identity(raw)
    return content, identities


def group_exists(pid):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False


def kill_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def child(cpu, stage, out):
    if sys.flags.optimize or not sys.flags.isolated:
        raise RuntimeError("isolated nonoptimized child required")
    os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, CPU)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    observed = {"pid": os.getpid(), "optimize": sys.flags.optimize, "isolated": sys.flags.isolated,
                "cpu_affinity": sorted(os.sched_getaffinity(0)),
                "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
                "cpu_seconds": list(resource.getrlimit(resource.RLIMIT_CPU))}
    (out/"child_limits.json").write_text(json.dumps(observed, indent=2)+"\n")
    argv = [sys.executable, "-I", "-B", str(stage/"verify_priority_transport.py"),
            "--reference-root", str(stage/"references"), "--output", str(out/"verification.json")]
    os.execv(sys.executable, argv)


def validate(result):
    groups = result.get("groups", [])
    if (result.get("schema") != "hepta-priority-transport-synthetic-gate-v1"
            or result.get("complete") is not True or type(groups) is not list
            or tuple(g.get("id") for g in groups) != GROUPS
            or any(g.get("pass") is not True for g in groups)):
        raise RuntimeError("incomplete declared cohort")
    if groups[0].get("declared_paths") != 30 or groups[1].get("exact_original_files") != 181:
        raise RuntimeError("transport file counts differ")
    if [groups[1]["tiers"][k]["received"] for k in ("core", "primary", "finite", "full")] != [4, 95, 131, 167]:
        raise RuntimeError("original-manifest tier counts differ")
    if ([v["case"] for v in groups[2]["cases"]] !=
            ["missing_weight", "missing_core", "reported_failure", "unbound_original_row"]
            or any(v["required_exit_code"] != 1 for v in groups[2]["cases"])):
        raise RuntimeError("partial/source-failure cohort differs")
    if groups[3].get("reserved_cap") != 2097152 or groups[3].get("exit") != 1 or groups[4].get("core_first_raw_four") is not True:
        raise RuntimeError("budget or core-first fixture missing")
    if (groups[3].get("primary_and_finite_retained") is not True
            or groups[3].get("declared_partial_sizes", 0) <= 2097152
            or groups[3].get("alias_cap") != 65536
            or not groups[3].get("actual_alias_sums_after_each_publication")
            or any(v > 65536 for v in groups[3]["actual_alias_sums_after_each_publication"])):
        raise RuntimeError("partial-tail or alias-reservation regression missing")
    if [v["case"] for v in groups[5]["rejections"]] != ["alias_changed", "inner_chunk_changed", "path_escape", "duplicate_json", "succeeded_missing_export"]:
        raise RuntimeError("transport-negative cohort differs")
    if [v["case"] for v in groups[7]["rejections"]] != ["bool_budget", "raised_cap", "old_source_identity", "reused_writer", "small_initial_item", "small_initial_total", "infinite_deadline", "nan_deadline", "staging_source_overlap"]:
        raise RuntimeError("domain-negative cohort differs")
    expected_pins = {Path(k).stem: v[1] for k, v in PINS.items() if k in
                     ("priority_common.py", "priority_writer.py", "priority_reader.py")}
    if result.get("source_pins") != expected_pins or result.get("optimize") != 0:
        raise RuntimeError("gate source or optimize mismatch")
    if any(type(result.get(k)) is not int or result[k] != 0 for k in
           ("model_calls", "real_provider_requests", "scientific_source_imports")):
        raise RuntimeError("unexpected execution scope")
    if (result.get("science_arrays_examined") is not False
            or result.get("durable_collector_restart_tested") is not False
            or result.get("fixed_sources_were_copied_as_bytes_only") is not True):
        raise RuntimeError("scope declaration mismatch")
    return {"groups": 8, "original_files": 181, "provider_exports": 30,
            "transport_negative_cases": 5, "domain_negative_cases": 9}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if sys.flags.optimize or not sys.flags.isolated or sys.version_info[:3] != (3, 12, 16):
        raise RuntimeError("run once with Python 3.12.16 -I -B and optimization zero")
    started = time.monotonic()
    original, before = inputs(args.source_root)
    args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
    stage = args.out/"source_snapshot"
    stage.mkdir(mode=0o700)
    for name, raw in original.items():
        destination = stage/name
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(raw)
    _, staged_before = inputs(stage)
    runner_raw = Path(__file__).read_bytes()
    runner_copy = args.out/"runner_snapshot.py"
    runner_copy.write_bytes(runner_raw)
    cpu = min(os.sched_getaffinity(0))
    argv = [sys.executable, "-I", "-B", str(runner_copy), "_child", str(cpu), str(stage.resolve()), str(args.out.resolve())]
    receipt = {"schema": "hepta.priority-transport-bounded-gate.v1", "passed": False,
               "source_before": before, "runner": identity(runner_raw), "argv": argv,
               "limits": {"child_cpu_affinity": [cpu], "address_space_bytes": MEMORY, "cpu_seconds": list(CPU),
                          "whole_gate_wall_seconds": WALL, "child_wall_is_remaining_phase_budget": True,
                          "cleanup_only_seconds": CLEANUP},
               "model_calls": 0, "native_calls": 0, "training_updates": 0, "automatic_retries": 0}
    process, expired, unexpected = None, False, False
    cleanup_until = None
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        runner_snapshot_before = runner_copy.read_bytes()
        if runner_snapshot_before != runner_raw:
            raise RuntimeError("runner snapshot differs before execution")
        receipt["runner_snapshot_before"] = identity(runner_snapshot_before)
        if time.monotonic() >= started+WALL:
            expired = True
            raise TimeoutError("gate deadline expired before child launch")
        with (args.out/"stdout.txt").open("xb") as stdout, (args.out/"stderr.txt").open("xb") as stderr:
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                process.wait(timeout=max(0, started+WALL-time.monotonic()))
            except subprocess.TimeoutExpired:
                expired = True
            unexpected = process.poll() is not None and group_exists(process.pid)
            if expired or group_exists(process.pid):
                kill_group(process.pid)
            cleanup_until = time.monotonic()+CLEANUP
            while (process.poll() is None or group_exists(process.pid)) and time.monotonic() < cleanup_until:
                time.sleep(0.01)
            receipt.update(exit_code=process.poll(), group_absent=not group_exists(process.pid),
                           unexpected_group_after_leader=unexpected)
        result = json.loads((args.out/"verification.json").read_bytes())
        receipt["actual_cohort"] = validate(result)
        observed = json.loads((args.out/"child_limits.json").read_bytes())
        if observed != {"pid": process.pid, "optimize": 0, "isolated": 1, "cpu_affinity": [cpu],
                        "address_space": [MEMORY, MEMORY], "cpu_seconds": list(CPU)}:
            raise RuntimeError("observed child limits differ")
        receipt["observed_limits"] = observed
        if (args.out/"stderr.txt").stat().st_size:
            raise RuntimeError("unexpected child stderr")
        receipt["passed"] = receipt["exit_code"] == 0 and receipt["group_absent"] and not unexpected
    except Exception as error:
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
        if process is not None and group_exists(process.pid):
            kill_group(process.pid)
        if process is not None:
            if cleanup_until is None:
                cleanup_until = time.monotonic()+CLEANUP
            while (process.poll() is None or group_exists(process.pid)) and time.monotonic() < cleanup_until:
                time.sleep(0.01)
            receipt.update(exit_code=process.poll(), group_absent=not group_exists(process.pid))
    finally:
        try:
            _, receipt["source_after"] = inputs(args.source_root)
            _, receipt["staged_after"] = inputs(stage)
            runner_snapshot_after = runner_copy.read_bytes()
            receipt["runner_snapshot_after"] = identity(runner_snapshot_after)
            if (receipt["source_after"] != before or receipt["staged_after"] != staged_before
                    or Path(__file__).read_bytes() != runner_raw or runner_snapshot_after != runner_raw):
                raise RuntimeError("sources changed")
        except Exception as error:
            receipt.update(passed=False, final_identity_error=str(error))
        usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["artifacts"] = {name: identity((args.out/name).read_bytes()) for name in
            ("stdout.txt", "stderr.txt", "verification.json", "child_limits.json") if (args.out/name).is_file()}
        receipt["elapsed_wall_seconds"] = time.monotonic()-started
        receipt["wall_exceeded_at_final_observation"] = receipt["elapsed_wall_seconds"] > WALL
        receipt["timed_out"] = expired or receipt["wall_exceeded_at_final_observation"]
        receipt["passed"] = receipt["passed"] and not receipt["timed_out"]
        receipt["cpu_user_seconds"] = usage_after.ru_utime-usage_before.ru_utime
        receipt["cpu_system_seconds"] = usage_after.ru_stime-usage_before.ru_stime
        receipt["max_child_rss_kib"] = usage_after.ru_maxrss
        receipt["elapsed_observation_scope"] = "before initial receipt write; success also requires post-write wall check and process exit zero"
        receipt_path = args.out/"receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2)+"\n")
        final_elapsed = time.monotonic()-started
        if final_elapsed > WALL:
            receipt.update(passed=False, timed_out=True, wall_exceeded_at_final_observation=True,
                           elapsed_wall_seconds=final_elapsed,
                           elapsed_observation_scope="after initial receipt write; failure-only rewrite follows")
            receipt_path.write_text(json.dumps(receipt, indent=2)+"\n")
    print(json.dumps({"passed": receipt["passed"], "actual_cohort": receipt.get("actual_cohort"),
                      "wall_seconds": final_elapsed, "model_calls": 0, "native_calls": 0}))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["_child"]:
        child(int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    else:
        raise SystemExit(main())

