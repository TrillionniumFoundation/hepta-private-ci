"""One bounded source-model qualification child; retain partial and failure evidence."""
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
MEMORY = 512 * 1024 * 1024
FILES = {"core_model_source.py", "wide64.core.json", "AST_SELECTION_V1.json", "THEORY_ZH.md",
         "PROTOCOL_V1_ZH.md", "SOURCE_MODEL_BINDING_V1.json",
         "check_full_source_model.py", "run_full_source_model.py"}
SOLVER = {"name": "Z3", "version": "4.15.4",
          "binding_sha256": "47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61",
          "library_sha256": "56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3"}
STATUSES = {"source_model_all_inputs_passed": 0, "source_model_unknown": 2,
            "source_model_counterexample": 3, "failed": 1}
NAMES = ["whole_source_terminal_and_memory", "return_less", "return_equal",
         "return_greater", "reject_low64_only_oracle", "full_source_product_comparison"]
EXPECTED = ["unsat", "sat", "sat", "sat", "sat", "unsat"]

def require(test, message):
    if not test:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}

def snapshot(trace):
    trace.update(completed=False, files={})
    path = ROOT / "FULL_SOURCE_FREEZE_V1.json"
    require(path.is_file() and not path.is_symlink(), "freeze file kind")
    raw = path.read_bytes()
    trace["freeze"] = identity(raw)
    frozen = json.loads(raw)
    require(frozen["schema"] == "hia-wide64-source-freeze-v1" and set(frozen["files"]) == FILES,
            "exact frozen source inventory")
    for name in sorted(FILES):
        path = ROOT / name
        require(path.is_file() and not path.is_symlink(), "source kind: " + name)
        observed = identity(path.read_bytes())
        trace["files"][name] = observed
        require(observed == frozen["files"][name], "frozen source identity: " + name)
    trace["completed"] = True

def child_limits():
    cpus = os.sched_getaffinity(0)
    if not cpus:
        raise RuntimeError("no CPU affinity")
    os.sched_setaffinity(0, {min(cpus)})
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, (65, 66))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

def kill_group(child):
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass

def collect(child, receipt):
    try:
        return child.communicate(timeout=70)
    except subprocess.TimeoutExpired as first:
        receipt["child_wall_timeout"] = True
        kill_group(child)
        try:
            return child.communicate(timeout=5)
        except subprocess.TimeoutExpired as second:
            receipt["post_kill_communicate_timeout"] = True
            for pipe in (child.stdout, child.stderr):
                if pipe is not None:
                    pipe.close()
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                receipt["bounded_reap_timeout"] = True
            return second.output or first.output or b"", second.stderr or first.stderr or b""

def checked_output(out, item):
    require(set(item) == {"file", "bytes", "sha256"} and "/" not in item["file"]
            and "\\" not in item["file"], "artifact descriptor")
    path = out / item["file"]
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 1024 * 1024,
            "query artifact file/cap")
    require(identity(path.read_bytes()) == {"bytes": item["bytes"], "sha256": item["sha256"]},
            "query artifact identity")

def validate_report(report, exit_code, out):
    require(report["schema"] == "hia-wide64-full-source-model-v1", "report schema")
    status = report["status"]
    require(status in STATUSES and exit_code == STATUSES[status], "child status/exit consistency")
    resources = report["resources_observed"]
    require(len(resources["affinity"]) == 1 and resources["rlimit_as"] == [MEMORY, MEMORY]
            and resources["rlimit_cpu"] == [65, 66]
            and resources["rlimit_fsize"] == [16 * 1024 * 1024] * 2
            and resources["rlimit_core"] == [0, 0] and resources["executable"] == sys.executable
            and resources["cgroup_independently_observed"] is False, "observed child profile")
    scope = report["scope"]
    require(scope == {"full_original_program": True, "whole_checker_module_import": False,
            "canonical_admission": False, "x64_machine_model_loaded": False,
            "new_native_execution": False, "new_model_forward": False, "new_npz_decode": False,
            "new_weight_change": False, "live_configuration_change": False}, "scope")
    counts = report["counts"]
    require(all(type(value) is int and value >= 0 for value in counts.values()), "integer counts")
    require(0 <= counts["solver_checks_completed"] <= counts["solver_checks_attempted"]
            <= counts["queries_prepared"] <= 6, "query count order")
    queries = report["queries"]
    require(len(queries) == counts["queries_prepared"], "prepared query records")
    if counts["solver_checks_attempted"]:
        require(report["solver"] == SOLVER, "solver binding/library identity")
    for index, query in enumerate(queries):
        require(query["index"] == index and query["name"] == NAMES[index]
                and query["expected"] == EXPECTED[index]
                and 0 < query["timeout_ms"] <= (50000 if index == 5 else 1000), "query identity")
        require(query["smt2"]["file"] == "query_%02d.smt2" % index, "SMT2 path")
        checked_output(out, query["smt2"])
        if index in (0, 5):
            require(query["additional_input_constraints"] == [], "unconstrained full input domain")
        if "model" in query:
            require(query["model"]["file"] == "query_%02d.model.smt2" % index, "model path")
            checked_output(out, query["model"])
    if status != "failed":
        require(report["source_unchanged"] is True, "child source post-check")
    if status == "source_model_all_inputs_passed":
        require(len(queries) == counts["solver_checks_attempted"] == counts["solver_checks_completed"] == 6,
                "six complete checks")
        require(all(q["status"] == q["expected"] for q in queries), "expected query results")
        for name in ("shape_checks", "ast_loads", "profile_calls", "theory_instances",
                     "arguments_calls", "reference_calls", "merge_calls"):
            require(counts[name + "_attempted"] == counts[name + "_completed"] == 1, "one model call: " + name)
        require(report["all_inputs_free_final_query"] is True
                and report["intermediate_lemmas_added_as_assumptions"] == 0
                and report["full_program_reference_completed"] is True, "complete source scope")
    return status

def inventory(out):
    entries, total, result = sorted(out.iterdir()), 0, {}
    require(len(entries) <= 32, "output file count cap")
    for path in entries:
        require(path.is_file() and not path.is_symlink(), "output file kind")
        size = path.stat().st_size
        total += size
        require(size <= 16 * 1024 * 1024 and total <= 24 * 1024 * 1024, "output byte cap")
        result[path.name] = identity(path.read_bytes())
    return result

def main():
    require(len(sys.argv) == 2, "one absolute fresh output directory")
    out = Path(sys.argv[1])
    require(out.is_absolute() and not out.is_symlink(), "output path")
    out.mkdir(mode=0o700, exist_ok=False)
    receipt = {"schema": "hia-wide64-full-source-operator-v1", "status": "running",
               "source_before": {}, "source_after": {}, "child_spawn_attempted": False,
               "child_spawn_completed": False, "child_reaped": False,
               "child_wall_timeout": False, "source_unchanged": False,
               "cost_scope": "wall includes pre-source check, child, bounded cleanup and report validation; excludes post-source check, final inventory and receipt write",
               "cgroup_independently_observed": False}
    child, stdout, stderr = None, b"", b""
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    try:
        snapshot(receipt["source_before"])
        receipt["child_spawn_attempted"] = True
        child = subprocess.Popen([sys.executable, "-I", "-B", str(ROOT / "check_full_source_model.py"), str(out)],
                    cwd=ROOT, env={"PATH": os.environ.get("PATH", "")}, stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, start_new_session=True, preexec_fn=child_limits)
        receipt["child_spawn_completed"] = True
        stdout, stderr = collect(child, receipt)
        receipt["child_exit_code"] = child.returncode
        require(child.returncode is not None, "child terminal status unknown")
        report_path = out / "FULL_SOURCE_MODEL_RESULTS_V1.json"
        require(report_path.is_file() and not report_path.is_symlink()
                and report_path.stat().st_size <= 4 * 1024 * 1024, "child report missing/kind/cap")
        raw = report_path.read_bytes()
        receipt["child_report"] = identity(raw)
        report = json.loads(raw)
        receipt["child_counts"] = report.get("counts")
        receipt["status"] = validate_report(report, child.returncode, out)
        require(not receipt["child_wall_timeout"], "operator wall deadline exceeded")
    except BaseException as exc:
        receipt["status"], receipt["error"] = "failed", type(exc).__name__ + ": " + str(exc)
    finally:
        if child is not None and child.poll() is None:
            try:
                kill_group(child)
                child.wait(timeout=2)
            except BaseException as exc:
                receipt["cleanup_error"] = type(exc).__name__ + ": " + str(exc)
            finally:
                for pipe in (child.stdout, child.stderr):
                    if pipe is not None:
                        pipe.close()
        receipt["child_reaped"] = child is not None and child.returncode is not None
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["cost"] = {"operator_wall_seconds": time.monotonic() - started,
              "child_cpu_seconds": (after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime)
                                    if receipt["child_reaped"] else None,
              "child_maxrss_kib": after.ru_maxrss if receipt["child_reaped"] else None,
              "child_rusage_known": receipt["child_reaped"]}
        try:
            snapshot(receipt["source_after"])
            receipt["source_unchanged"] = receipt["source_before"] == receipt["source_after"]
            require(receipt["source_unchanged"], "source before/after mismatch")
        except BaseException as exc:
            receipt["status"], receipt["post_source_error"] = "failed", type(exc).__name__ + ": " + str(exc)
        for name, data in (("CHILD_STDOUT.txt", stdout), ("CHILD_STDERR.txt", stderr)):
            try:
                with (out / name).open("xb") as handle:
                    handle.write(data)
            except BaseException as exc:
                receipt["status"], receipt[name + "_write_error"] = "failed", type(exc).__name__ + ": " + str(exc)
        try:
            receipt["output_files_before_receipt"] = inventory(out)
        except BaseException as exc:
            receipt["status"], receipt["inventory_error"] = "failed", type(exc).__name__ + ": " + str(exc)
        with (out / "FULL_SOURCE_OPERATOR_V1.json").open("x", encoding="utf-8") as handle:
            json.dump(receipt, handle, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n"); handle.flush(); os.fsync(handle.fileno())
    code = STATUSES.get(receipt["status"], 1)
    print(json.dumps({"status": receipt["status"], "source_unchanged": receipt["source_unchanged"],
                      "cost": receipt["cost"], "exit_code": code}), flush=True)
    return code

if __name__ == "__main__":
    sys.exit(main())
