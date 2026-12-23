#!/usr/bin/env python3
"""Explicitly gated, single-process 34-case qualification; never imports scientific packages before GO."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

BASE = Path("/home/qian-qi/hepta-cell-fcf2-learn-baselines-20261223-v1")
SOURCE = BASE / "source-v2"
SOURCE_VERSION = "BASELINES_QUALIFICATION_V2"
OLD_MANIFEST_SHA = "8bf6d6b18bddea9bf53b56d9dcb9020209d67e2b47b9549c771071d33b6b58ec"


def need(value, message):
    if not value:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def ordinary(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= 8 << 20, "ordinary bounded input")
    before = path.stat()
    data = path.read_bytes()
    after = path.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
         == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "input changed while reading")
    return data


def load_json(path):
    return json.loads(ordinary(path))


def source_guard(manifest):
    expected = {row["path"]: row for row in manifest["files"]}
    need(len(expected) == len(manifest["files"]) == 15, "exact complete source count")
    observed = {path.name for path in SOURCE.iterdir() if not path.name.startswith(".hepta-lock-")}
    need(observed == set(expected), "exact frozen source member set")
    for name, row in expected.items():
        need(Path(name).name == name, "flat frozen source path")
        data = ordinary(SOURCE / name)
        need(len(data) == row["bytes"] and digest(data) == row["sha256"], "source drift: " + name)
    old_bytes = ordinary(BASE / "SOURCE_DRAFT_MANIFEST_V1.json")
    need(digest(old_bytes) == OLD_MANIFEST_SHA, "original eight-source manifest")
    old = json.loads(old_bytes)
    for row in old["files"]:
        need(expected[row["path"]]["bytes"] == row["bytes"]
             and expected[row["path"]]["sha256"] == row["sha256"], "original eight sources changed")
    return expected


def resource_contract(contract):
    need(not any(name in sys.modules for name in ("numpy", "scipy", "autograd")), "fresh process before packages")
    need(sys.platform == "linux" and sys.flags.isolated == 1 and sys.flags.optimize == 0
         and sys.dont_write_bytecode, "isolated, unoptimized Linux Python -I -B")
    environment = contract["environment"]
    for key, value in environment.items():
        need(os.environ.get(key) == value, "fixed environment key: " + key)
    prefixes = ("OMP_", "OPENBLAS_", "MKL_", "BLIS_", "VECLIB_", "NUMEXPR_", "NPY_", "SCIPY_", "AUTOGRAD_", "LD_")
    unexpected = sorted(key for key in os.environ if key.startswith(prefixes) and key not in environment)
    need(not unexpected, "unreviewed numerical/loader override keys: " + repr(unexpected))
    groups = [line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
              if line.startswith("0::")]
    need(len(groups) == 1, "one unified cgroup")
    group = Path("/sys/fs/cgroup") / groups[0].lstrip("/")
    memory = (group / "memory.max").read_text().strip()
    cpu = (group / "cpu.max").read_text().strip()
    limits = contract["outer_limits"]
    need(memory == str(limits["memory_max_bytes"]), "actual cgroup MemoryMax")
    quota, period = cpu.split()
    need(quota != "max" and int(quota) == int(period) and limits["cpu_quota_percent"] == 100,
         "actual aggregate one-CPU quota")
    need(os.getpriority(os.PRIO_PROCESS, 0) == limits["nice"], "actual nice")
    internal = contract["process_limits"]
    changes = ((resource.RLIMIT_CPU, (internal["cpu_soft_seconds"], internal["cpu_hard_seconds"])),
               (resource.RLIMIT_FSIZE, (internal["file_bytes"], internal["file_bytes"])),
               (resource.RLIMIT_CORE, (0, 0)))
    original = {}
    for kind, requested in changes:
        before = resource.getrlimit(kind)
        original[str(kind)] = list(before)
        need(before[1] == resource.RLIM_INFINITY or requested[1] <= before[1], "cannot raise an inherited hard limit")
    for kind, requested in changes:
        resource.setrlimit(kind, requested)
    return {"platform": platform.platform(), "python": sys.version, "executable": sys.executable,
            "python_flags": {"isolated": sys.flags.isolated, "optimize": sys.flags.optimize,
                             "dont_write_bytecode": sys.dont_write_bytecode},
            "cgroup": groups[0], "memory_max": memory, "cpu_max": cpu,
            "nice": os.getpriority(os.PRIO_PROCESS, 0), "affinity_count_observed": len(os.sched_getaffinity(0)),
            "affinity_is_not_claimed_single_core": True, "fixed_environment": environment,
            "unexpected_override_keys": unexpected, "original_rlimits": original,
            "actual_rlimits": {str(kind): list(resource.getrlimit(kind)) for kind, _ in changes},
            "timeout_scope": "180-second HeptaRuntime job timeout is a required outer launch contract"}


def verify_retained(output, plan, result):
    expected_calls = {"grad_factory_intents": 8, "grad_factory_returns": 8,
                      "grad_invocation_intents": 8, "grad_returns": 8,
                      "bvls_invocation_intents": 5, "bvls_returns": 5}
    need(result["status"] == "PASS_ARTIFICIAL_NUMERICAL_QUALIFICATION"
         and result["completed_named_cases"] == 34 and result["package_calls"] == expected_calls,
         "actual qualification complete")
    groups = (
        ("reverse", [row["id"] for row in plan["reverse_ad_cases"]]),
        ("bvls", [row["id"] for row in plan["bvls_cases"]]),
        ("gate", [row["id"] for row in plan["numerical_gate_cases"]]),
        ("refusal", plan["input_refusals"]),
    )
    keys = [group + "/" + name for group, names in groups for name in names]
    need([row["case"] for row in result["completed"]] == keys, "all fixed cases in order")
    expected_events = []
    reverse_events = ("autograd_grad_factory_intent", "autograd_grad_factory_return",
                      "autograd_gradient_intent", "autograd_gradient_return")
    for group, names in groups:
        for name in names:
            directory = output / "cases" / group / name
            status = load_json(directory / "RESULT.json")
            need(status["status"] == "PASS_EXPECTED_OUTCOME" and status["case"] == group + "/" + name,
                 "complete case result")
            for filename in ("INPUT.json", "RAW.json", "REFERENCE.json", "RESULT.json"):
                ordinary(directory / filename)
            need(not (directory / "CASE_FAILURE.json").exists(), "no hidden case failure")
            events = reverse_events if group == "reverse" else ("scipy_bvls_intent", "scipy_bvls_return") if group == "bvls" else ()
            expected_events.extend((group + "/" + name, event) for event in events)
    lines = ordinary(output / "CALLS.jsonl").decode().splitlines()
    need(len(lines) == len(expected_events) == 42, "exact retained call journal length")
    counts = {name: 0 for name in expected_calls}
    counters = {"autograd_grad_factory_intent": "grad_factory_intents",
                "autograd_grad_factory_return": "grad_factory_returns",
                "autograd_gradient_intent": "grad_invocation_intents", "autograd_gradient_return": "grad_returns",
                "scipy_bvls_intent": "bvls_invocation_intents", "scipy_bvls_return": "bvls_returns"}
    for index, (line, expected) in enumerate(zip(lines, expected_events), 1):
        entry = json.loads(line)
        need(entry["sequence"] == index and (entry["case"], entry["event"]) == expected,
             "exact original intent/return sequence")
        directory = output / "cases" / entry["case"]
        need(entry["input_sha256"] == digest(ordinary(directory / "INPUT.json")), "original input binding")
        counts[counters[entry["event"]]] += 1
        need(entry["counts"] == counts, "independent cumulative call count")
        raw = load_json(directory / "RAW.json")
        if entry["event"] == "autograd_gradient_return":
            returned = entry["material"]["raw_gradient"]
            need([float(value).hex() for value in returned] == raw["gradient_float64_hex"],
                 "actual Autograd returned gradient is the consumed gradient")
        elif entry["event"] == "scipy_bvls_return":
            need(entry["material"]["raw_result"] == raw["raw_solver_result"],
                 "actual SciPy raw result is the consumed raw result")
        elif entry["event"] == "scipy_bvls_intent":
            matrix = [[float.fromhex(value) for value in row] for row in raw["phi_float64_hex"]]
            design = [[value / 16.0 for value in row] for row in matrix]
            design += [[(1.0 / 32.0) if row == col else 0.0 for col in range(25)] for row in range(25)]
            response = [value / 16.0 for value in raw["targets"]]
            response += [value / (1 << 24) / 32.0 for value in raw["fixed_generation_parent_q24"]]
            material = entry["material"]
            need(material["design"] == design and material["response"] == response, "same actual BVLS design and response")
            need(material["options"] == {
                "bounds": [[-1.0] * 24 + [0.25], [1.0] * 24 + [0.75]],
                "method": "bvls", "lsq_solver": "exact", "tol": 1e-10, "max_iter": 500, "verbose": 0},
                "actual frozen solver options")
    need(counts == expected_calls, "all actual returns")
    need(result["actual_reader_calls"] == result["actual_hia_f0_calls"]
         == result["uci_records_read"] == result["task_training_runs"] == result["actual_parameter_adoptions"] == 0,
         "artificial qualification only")
    return {"status": "PASS_RETAINED_COUNTS_AND_BINDINGS", "cases": 34, "journal_events": 42,
            "actual_grad_returns": 8, "actual_bvls_returns": 5, "new_package_calls_by_verifier": 0}


def main():
    started_wall, started_cpu = time.perf_counter_ns(), time.process_time_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--execution-go", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    need(Path(__file__).resolve() == SOURCE / "run_qualification_v1.py", "fixed runner location")
    need(Path(args.source_manifest) == BASE / "QUALIFICATION_SOURCE_MANIFEST_V2.json"
         and Path(args.execution_go) == BASE / "ROOT_QUALIFICATION_GO_V2.json"
         and Path(args.output) == BASE / "qualification-v2", "fixed explicit execution paths")
    source_bytes = ordinary(args.source_manifest)
    manifest = json.loads(source_bytes)
    identities = source_guard(manifest)
    contract = load_json(SOURCE / "EXECUTION_CONTRACT_V1.json")
    go_bytes = ordinary(args.execution_go)
    go = json.loads(go_bytes)
    need(go["schema"] == "hepta.learn.baselines.synthetic-execution-go.v1" and go["status"] == "GO"
         and go["source_version"] == SOURCE_VERSION, "explicit same-version root GO")
    need(go["source_manifest_sha256"] == digest(source_bytes)
         and go["execution_contract_sha256"] == identities["EXECUTION_CONTRACT_V1.json"]["sha256"],
         "GO pins complete source and execution contract")
    need(go["expected_counts"] == contract["expected_counts"] and go["output"] == str(BASE / "qualification-v2"),
         "GO fixed cases and destination")
    need(go["automatic_retry"] is False and go["a1_third_reader_build"] is False
         and all(type(go[key]) is int and go[key] == 0
                 for key in ("public_data_reads", "task_training_runs", "reader_calls", "hia_f0_calls")),
         "GO limits to synthetic cases")
    lock = load_json(SOURCE / "DEPENDENCY_LOCK.json")
    need(str(Path(sys.executable).resolve()) == lock["python"]["path"]
         and digest(ordinary(lock["python"]["path"])) == lock["python"]["sha256"], "original Python binary")
    need(platform.platform() == lock["platform"], "declared platform")
    observation = resource_contract(contract)
    output = Path(args.output)
    need(not output.exists(), "new output directory; never overwrite failure")
    output.mkdir()
    # First import of any local helper occurs only after full source, resource and GO checks.
    sys.path.insert(0, str(SOURCE))
    from qualification_io import inventory, resources, write_json
    write_json(output / "ENTRY_BEGIN.json", {
        "schema": "hepta.learn.baselines.runner-entry.v1", "source_manifest_sha256": digest(source_bytes),
        "execution_go_sha256": digest(go_bytes), "execution_contract": contract,
        "observation": observation, "package_imports_before_entry": 0,
        "initial_wall_monotonic_ns": started_wall, "initial_process_cpu_ns": started_cpu})
    inputs = output / "inputs"
    inputs.mkdir()
    for name, data in (("SOURCE_MANIFEST.json", source_bytes), ("ROOT_GO.json", go_bytes),
                       ("OLD_EIGHT_SOURCE_MANIFEST.json", ordinary(BASE / "SOURCE_DRAFT_MANIFEST_V1.json"))):
        with (inputs / name).open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    for name in identities:
        path = output / "source_snapshot" / name
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as handle:
            handle.write(ordinary(SOURCE / name))
            handle.flush()
            os.fsync(handle.fileno())
    for spec in lock["installed_packages"]:
        path = inputs / (spec["name"].upper() + "_FILES.json")
        with path.open("xb") as handle:
            handle.write(ordinary(spec["manifest_path"]))
            handle.flush()
            os.fsync(handle.fileno())
    wheel = lock["autograd_wheel"]
    with (inputs / Path(wheel["path"]).name).open("xb") as handle:
        handle.write(ordinary(wheel["path"]))
        handle.flush()
        os.fsync(handle.fileno())
    error = None
    result = None
    retained = None
    try:
        from qualify_baselines_v1 import run
        result = run(SOURCE, manifest, output)
        need(result["status"] == "PASS_ARTIFICIAL_NUMERICAL_QUALIFICATION", "qualifier failed; stop without retry")
        retained = verify_retained(output, load_json(SOURCE / "QUALIFICATION_PLAN.json"), result)
        write_json(output / "RETAINED_CHECK.json", retained)
    except BaseException as failure:
        error = {"type": type(failure).__name__, "error": str(failure), "traceback": traceback.format_exc()}
    finally:
        try:
            source_guard(manifest)
            source_unchanged = True
        except BaseException as failure:
            source_unchanged = False
            if error is None:
                error = {"type": type(failure).__name__, "error": str(failure), "traceback": traceback.format_exc()}
            else:
                error["source_after_error"] = traceback.format_exc()
        members = inventory(output)
        manifest_record = write_json(output / "ARTIFACT_MANIFEST.json", {
            "schema": "hepta.learn.baselines.synthetic-artifacts.v1", "members_before_final_receipt": members,
            "manifest_and_final_receipt_not_self_included": True})
        after = resources()
        final = {
            "schema": "hepta.learn.baselines.runner-result.v1",
            "status": "PASS_ARTIFICIAL_ONLY" if error is None else "FAIL_RETAINED_NO_RETRY",
            "error": error, "source_unchanged_after": source_unchanged, "retained_check": retained,
            "source_manifest_sha256": digest(source_bytes), "execution_go_sha256": digest(go_bytes),
            "artifact_manifest": manifest_record, "resources_at_end": after,
            "wall_ns_through_manifest": after["wall_monotonic_ns"] - started_wall,
            "process_cpu_ns_through_manifest": after["process_cpu_ns"] - started_cpu,
            "time_scope": "includes all import/reference/hash/serialization and artifact manifest; this final receipt/fsync/exit is covered separately by original HeptaRuntime outer job",
            "automatic_retry": False, "reader_calls": 0, "hia_f0_calls": 0, "uci_records": 0, "training_runs": 0}
        final_record = write_json(output / "EXECUTION_RESULT.json", final)
        print(json.dumps({"status": final["status"], "result": final_record}, sort_keys=True))
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
