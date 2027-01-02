"""One root-authorized execution of five frozen bridge fixtures; no automatic retry."""
import argparse
import builtins
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import types

HERE = Path(__file__).resolve().parent
SCHEMA = "hepta.fixed-gaussian-finite-bridge-once.v1"
LIMITS = {"wall_seconds": 180, "cpu_soft_seconds": 120, "cpu_hard_seconds": 125,
          "address_space_bytes": 536870912, "single_file_bytes": 33554432,
          "minimum_output_free_bytes": 335544320}
FILES = {
    "storage": ("stage1_run_storage", "stage1_run_storage.py", "dependency"),
    "audit": ("stage1_run_audit", "stage1_run_audit.py", "dependency"),
    "common": ("dyadic_simplex_common", "dyadic_simplex_common.py", "dependency"),
    "reference": ("gaussian_dyadic_reference", "gaussian_dyadic_reference.py", "dependency"),
    "waterfill": ("waterfill_exact", "waterfill_exact.py", "dependency"),
    "waterfill_verifier": ("verify_waterfill_exact", "verify_waterfill_exact.py", "dependency"),
    "bounds": ("bridge_exact_bounds", "bridge_exact_bounds.py", "self"),
    "writer": ("dyadic_simplex_writer", "dyadic_simplex_writer.py", "dependency"),
    "writer_verifier": ("dyadic_simplex_verifier", "dyadic_simplex_verifier.py", "dependency"),
    "fixtures": ("bridge_fixtures", "bridge_fixtures.py", "self"),
    "training": ("bridge_training", "bridge_training.py", "self"),
}
PINS = {
    "storage": "7a4171314f24e2b86494a811a312485bfb6230062c3c2ac50ffcf3f79509da3f",
    "audit": "16019150e529e0fc76b7be6ed01b6232012259e932195ba7a74abf6b252921e3",
    "common": "390320be74b29e368b1857d5185d8bafbc8c27fba38c9ffa34885f6a92af0194",
    "reference": "8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c",
    "waterfill": "a5ab58decd7075b787007296a1fd8abf663a15691b88c900c2ba8ed4f01bdecd",
    "waterfill_verifier": "9bc931e6da891149a832cd5022f6d91afb16706eb39e79d1f68083ba3c48e07c",
    "writer": "ccc63ba58abd21bc7d3cde62de079b192b15bbce5edd61b9948b2c4cf7dd2a82",
    "writer_verifier": "6610d30c8fe0f4639dddaacd6d60e308688832eeb65075ba72245152d38c8383",
}


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def timing(start):
    return {"wall_ns": time.perf_counter_ns()-start[0], "cpu_ns": time.process_time_ns()-start[1]}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    if len(raw) > LIMITS["single_file_bytes"]:
        raise ValueError("receipt byte budget")
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short evidence write")
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError("evidence byte readback differs")
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw), "readback_equal": True}


def verify(args):
    raw = (HERE/"SOURCE_FREEZE.json").read_bytes()
    if len(raw) > 131072 or digest(raw) != args.freeze_sha256:
        raise ValueError("bridge source freeze identity")
    freeze = json.loads(raw)
    if freeze["schema"] != "hepta.fixed-gaussian-finite-bridge-source.v1" or freeze["limits"] != LIMITS:
        raise ValueError("bridge frozen execution contract")
    entries = freeze["files"]
    expected = set(FILES) | {"runner", "spec"}
    if set(entries) != expected:
        raise ValueError("source coverage differs")
    roots = {"self": HERE, "dependency": Path(args.dependency_root).resolve()}
    sources, hashes = {}, {}
    for key, item in entries.items():
        if key in FILES:
            _, name, kind = FILES[key]
        else:
            name, kind = ("run_fixed_gate_bridge_once.py" if key == "runner" else
                          "FIXED_GATE_BRIDGE_SPEC_V1.md"), "self"
        if item["file"] != name or item["root"] != kind:
            raise ValueError("source location differs")
        with (roots[kind]/name).open("rb") as stream:
            content = stream.read(262145)
        if len(content) > 262144 or len(content) != item["bytes"] or digest(content) != item["sha256"]:
            raise ValueError("source byte identity differs: "+key)
        if key in PINS and item["sha256"] != PINS[key]:
            raise ValueError("pinned dependency differs: "+key)
        hashes[key] = digest(content)
        if key in FILES:
            sources[key] = content
    return hashes, sources


def load_verified(sources, dependency_root):
    """Private verified-byte imports; no ambient module with a matching name is used."""
    modules, public = {}, {}
    original_import = builtins.__import__
    source_names = {item[0] for item in FILES.values()}
    def private_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level == 0 and name in public:
            return public[name]
        if name in source_names or name.split(".")[0] in ("numpy", "scipy", "torch",
                "tensorflow", "jax", "gaussian_decoupling_field", "gaussian_probability_field"):
            raise ImportError("unverified or out-of-scope scientific import: "+name)
        return original_import(name, globals, locals, fromlist, level)
    for key, (name, filename, kind) in FILES.items():
        alias = "_pft_probability_pinned_bridge_"+key
        if alias in sys.modules:
            raise RuntimeError("fresh worker process required")
        module = types.ModuleType(alias)
        module.__file__ = str((HERE if kind == "self" else Path(dependency_root))/filename)
        module.__package__ = ""
        module.__builtins__ = dict(vars(builtins), __import__=private_import)
        sys.modules[alias] = module
        exec(compile(sources[key], module.__file__, "exec"), module.__dict__)
        modules[key], public[name] = module, module
    return modules


def install_observers(modules, journal):
    targets = {
        "reference": ("reference_counts",),
        "waterfill": ("probability_step", "to_record"),
        "waterfill_verifier": ("verify_step",),
        "writer": ("quantize_row", "to_record"),
        "writer_verifier": ("verify_row",),
        "bounds": ("validate_parent", "progress_policy", "current_statistics",
                   "current_decision", "raw_update_coefficients", "saved_progress"),
    }
    for key, names in targets.items():
        for name in names:
            journal.install(modules[key], name, key+"."+name, full=True)


def worker(args):
    started, output = clock(), Path(args.output)
    state = {"schema": SCHEMA, "status": "starting", "cases": [], "automatic_retry": False,
             "scientific_fixture_kind": "new synthetic functionality only",
             "additional_consensus_credit": 0, "native_activation": False,
             "independent_model_quality_experiments": 0}
    journal, modules = None, None
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_soft_seconds"], LIMITS["cpu_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["single_file_bytes"],)*2)
        state["source_before"], sources = verify(args)
        modules = load_verified(sources, args.dependency_root)
        journal = modules["audit"].Journal(output)
        install_observers(modules, journal)
        def persist(case_name, update_index, basis_id, coefficients):
            directory = output/case_name
            directory.mkdir(exist_ok=True)
            candidate_id = modules["training"].field_identity(basis_id, coefficients)
            record = {"schema": "hepta.fixed-gaussian-bridge-saved-parent.v1",
                      "case": case_name, "updates_completed": update_index,
                      "basis_identity": basis_id, "candidate_identity": candidate_id,
                      "exact_coefficients": modules["audit"].encode(coefficients),
                      "binary64_hex": [[float(x).hex() for x in row] for row in coefficients]}
            receipt = write_new(directory/("candidate_%03d.json" % update_index), record)
            actual_record = json.loads(Path(receipt["path"]).read_bytes())
            actual = tuple(tuple(modules["common"].F(int(x["__fraction__"][0]),
                                int(x["__fraction__"][1])) for x in row)
                           for row in actual_record["exact_coefficients"])
            if (actual != coefficients or
                    modules["training"].field_identity(basis_id, actual) != candidate_id):
                raise RuntimeError("actual saved Fraction parent differs")
            for values, hexes in zip(actual, actual_record["binary64_hex"]):
                for value, token in zip(values, hexes):
                    decoded = float.fromhex(token)
                    if decoded.hex() != token or modules["common"].F.from_float(decoded) != value:
                        raise RuntimeError("actual binary64 saved parent differs")
            return dict(receipt, candidate_identity=candidate_id, semantic_readback_verified=True)
        persist = journal.wrap(persist, "bridge.persist_saved_parent", full=True)
        cases = modules["fixtures"].frozen_cases()
        if tuple(x["name"] for x in cases) != modules["fixtures"].CASE_NAMES:
            raise RuntimeError("frozen fixture order differs")
        state["frozen_fixtures"] = modules["audit"].encode(cases)
        journal.event("bridge_sources_and_fixtures", source_sha256=state["source_before"],
                      fixtures=state["frozen_fixtures"])
        journal.checkpoint("bridge-observers-ready")
        for case in cases:
            journal.test_id = case["name"]
            case_started = clock()
            result = modules["training"].train_case(case, modules, journal, persist)
            result["case_cost"] = timing(case_started)
            expected = modules["fixtures"].EXPECTED_STATUSES[case["name"]]
            result["frozen_expected_status"], result["expected_status_observed"] = expected, result["status"] == expected
            state["cases"].append(modules["audit"].encode(result))
            write_new(output/(case["name"]+"_RESULT.json"), state["cases"][-1])
            if result["status"] == "failed_implementation_or_evidence" or journal.faults:
                break
        journal.test_id = None
        state["frozen_functional_plan_observed"] = (
            len(state["cases"]) == len(cases) and
            all(x["expected_status_observed"] for x in state["cases"]))
        state["status"] = "functional_plan_passed" if state["frozen_functional_plan_observed"] else "not-passed"
        state["successful_training_cases"] = sum(x["status"] == "gap_passed" for x in state["cases"])
        state["purposeful_inconclusive_cases"] = sum(
            x["expected_status_observed"] and x["frozen_expected_status"].startswith("inconclusive")
            for x in state["cases"])
        state["observed_inconclusive_cases"] = sum(
            x["status"].startswith("inconclusive") for x in state["cases"])
        state["zero_weight_noop_cases"] = sum(x["status"] == "zero_weight_noop" for x in state["cases"])
        state["source_graph_neural_bp_svd_qr_calls"] = 0
        state["no_external_model_or_dataset_loaded"] = True
    except BaseException as error:
        state.update(status="failed", failure={"type": type(error).__name__,
                     "message": str(error), "traceback": traceback.format_exc()[-16000:]})
    finally:
        if journal is not None:
            try:
                journal.close()
            except BaseException as error:
                state.update(status="evidence-finalization-failed", evidence_error=str(error))
            journal.restore()
            state["audit"] = journal.snapshot()
            if journal.faults or journal.active:
                state["status"] = "evidence-incomplete"
        try:
            state["source_after"], _unused = verify(args)
            state["source_unchanged"] = state.get("source_before") == state["source_after"]
            if not state["source_unchanged"]:
                state["status"] = "source-mismatch"
        except BaseException as error:
            state.update(status="source-mismatch", source_after_error=str(error), source_unchanged=False)
        state["worker_cost_before_final_receipt"] = timing(started)
        state["worker_peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        state["runtime"] = {"python": sys.version, "platform": sys.platform,
                            "float_radix": sys.float_info.radix,
                            "float_mantissa_bits": sys.float_info.mant_dig}
        state["nested_timings_must_not_be_added"] = True
        state["historical_work_or_native_execution_authenticated"] = False
        write_new(output/"WORKER_RESULT.json", state)
    return 0 if state["status"] == "functional_plan_passed" else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dependency-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return worker(args)
    output = Path(args.output).resolve()
    if output == HERE or output.is_relative_to(HERE) or output.is_relative_to(Path(args.dependency_root).resolve()):
        raise ValueError("new output must be outside source directories")
    output.mkdir(parents=True, exist_ok=False)
    started, process = clock(), None
    before_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"schema": SCHEMA, "status": "starting", "automatic_retry": False,
              "native_activation": False, "additional_consensus_credit": 0}
    try:
        result["source_before"], _sources = verify(args)
        disk = os.statvfs(output)
        if disk.f_bavail*disk.f_frsize < LIMITS["minimum_output_free_bytes"]:
            raise RuntimeError("insufficient output reserve; worker not started")
        command = [sys.executable, "-I", "-B", str(HERE/"run_fixed_gate_bridge_once.py"),
                   "--dependency-root", str(Path(args.dependency_root).resolve()),
                   "--output", str(output), "--freeze-sha256", args.freeze_sha256, "--worker"]
        result["command"] = command
        write_new(output/"SUPERVISOR_START.json", result)
        with (output/"WORKER_STDOUT.log").open("xb") as stdout, (output/"WORKER_STDERR.log").open("xb") as stderr:
            process = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
            process.wait(timeout=LIMITS["wall_seconds"])
    except BaseException as error:
        result["failure"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
        result["returncode"] = process.returncode if process else None
        after_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(os_child_user_cpu_seconds=after_usage.ru_utime-before_usage.ru_utime,
                      os_child_system_cpu_seconds=after_usage.ru_stime-before_usage.ru_stime,
                      os_child_peak_rss_kib=after_usage.ru_maxrss)
        if (output/"WORKER_RESULT.json").is_file():
            raw = (output/"WORKER_RESULT.json").read_bytes()
            result["worker"], result["worker_result_sha256"] = json.loads(raw), digest(raw)
        result["status"] = "functional_plan_passed" if (
            result["returncode"] == 0 and not result.get("failure") and
            result.get("worker", {}).get("status") == "functional_plan_passed") else "not-passed-or-interrupted"
        result["supervisor_cost_before_final_receipt"] = timing(started)
        result["unknown_uncheckpointed_suffix_if_incomplete"] = result["status"] != "functional_plan_passed"
        write_new(output/"SUPERVISOR_RESULT.json", result)
    print(json.dumps({"status": result["status"], "output": str(output)}, sort_keys=True))
    return 0 if result["status"] == "functional_plan_passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

