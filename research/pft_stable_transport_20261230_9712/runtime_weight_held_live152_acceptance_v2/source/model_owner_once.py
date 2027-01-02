"""One owned live held152 worker; exact inputs, no retries or saved-query replay."""
import argparse
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acceptance_common import (create_bytes, create_json, directory, encoded, error,
                               loads, need, pin, read_exact, tree_inventory)
import owned_children as owned

PACKAGE_DIGEST = "49075b81aaa54ed74591090d212dfc4369c3996f5021f236e8117fd93f6cf185"
HELD_FREEZE = {"bytes": 8687,
    "sha256": "2fa1004195988d93f40a35f560fd9bccc0bb0823faa32d0c7b06550983fd406f"}
FIXTURE_PIN = {"bytes": 42643,
    "sha256": "35e297322206ee9d06a7d71463650114695c4eeb77694de2cfeef7ea2ba7c274"}
CLOSURE_PIN = {"bytes": 76439,
    "sha256": "50c838f40619204279a84537caf6a73395bb6547007681d0bb4b1e7deedda7f7"}
PROFILE_PIN = {"bytes": 25560,
    "sha256": "9845ae0c5af26a2e704e1d46e25bfef05184393094425ddd64a7e734d7bde570"}
LIMITS = {"wall_seconds": 700, "cleanup_seconds": 5,
    "owner_cpu_soft": 30, "owner_cpu_hard": 40,
    "worker_cpu_soft": 500, "worker_cpu_hard": 550,
    "owner_as_bytes": 512 << 20, "worker_as_bytes": 8 << 30,
    "file_bytes": 16 << 20, "output_bytes": 160 << 20,
    "stdout_bytes": 65536, "stderr_bytes": 2 << 20,
    "result_bytes": 2 << 20, "owner_result_bytes": 2 << 20,
    "max_output_files": 8192, "affinity_count": 1, "nice_minimum": 15,
    "model_probes": 152, "token_positions": 2032, "field_queries": 88,
    "parent_counterfactuals": 64, "RPC_operations": 155}
SOURCES = {"source/acceptance_common.py", "source/owned_children.py",
           "source/model_owner_once.py", "source/run_held_fixture152.py",
           "source/FIXTURES_V1.json"}


def source_state(held, own, source_freeze, io):
    raw = read_exact(held / "SOURCE_FREEZE_V2.json", HELD_FREEZE, io=io)
    frozen = loads(raw)
    need(frozen["schema"] == "pft.held-generation-source-freeze.v2" and
         len(frozen["files"]) == 48 and frozen["candidate_file_count"] == 38 and
         frozen["worker_package_sha256"] == PACKAGE_DIGEST, "HELD_SOURCE_ROSTER")
    result = {"held_freeze": pin(raw), "held_files": {}, "owner_files": {}}
    for rel, expected in sorted(frozen["files"].items()):
        need(type(rel) is str and not Path(rel).is_absolute() and
             ".." not in Path(rel).parts, "SOURCE_RELATIVE_PATH")
        result["held_files"][rel] = pin(read_exact(held / rel, expected, io=io))
    raw = read_exact(own / "MODEL152_OWNER_FREEZE_V2.json", source_freeze, io=io)
    local = loads(raw)
    need(local["schema"] == "pft.held152-owner-source-freeze.v2" and
         set(local["files"]) == SOURCES and local["source_only"] is True,
         "OWNER_SOURCE_ROSTER")
    result["owner_freeze"] = pin(raw)
    for rel, expected in sorted(local["files"].items()):
        result["owner_files"][rel] = pin(read_exact(own / rel, expected, io=io))
    need(result["owner_files"]["source/FIXTURES_V1.json"] == FIXTURE_PIN, "ORIGINAL_FIXTURE")
    return result


def data_state(admission, held, io):
    runtime = held / "candidate/workers/weight/weight_runtime"
    profile_raw = read_exact(runtime / "PYTHIA_INDEXED12_PROFILE_V1.json", PROFILE_PIN, io=io)
    profile = loads(profile_raw)
    need(profile["generation"] == "2" and len(profile["parent_state"]) == 76 and
         set(admission["assets"]) == set(profile["assets"]) and
         admission["assets_pins"] == profile["assets"], "SEVEN_ASSETS_AND_PARENT_PROFILE")
    result = {"profile": pin(profile_raw), "assets": {}, "hepta_sources": {}}
    for name, expected in sorted(profile["assets"].items()):
        path = Path(admission["assets"][name])
        need(path.is_absolute() and path.name == name, "ASSET_PATH")
        result["assets"][name] = {"path": str(path),
            **pin(read_exact(path, expected, io=io))}
    hepta_root = directory(admission["hepta_root"])
    package = directory(hepta_root / "hepta")
    manifest = loads(read_exact(runtime / "HEPTA_SOURCE_CLOSURE_V1.json", CLOSURE_PIN, io=io))
    rows = manifest["files"]
    need(type(rows) is list and len(rows) == 339 and
         manifest["files_count"] == 339 and manifest["total_bytes"] == 5242035,
         "HEPTA_FIXED_CLOSURE")
    names = [x["path"] for x in rows]
    need(len(set(names)) == 339 and set(x.name for x in package.iterdir()) == set(names) and
         all(Path(n).name == n and n not in (".", "..") for n in names),
         "HEPTA_COMPLETE_DIRECTORY_ROSTER")
    for item in rows:
        result["hepta_sources"][item["path"]] = pin(read_exact(package / item["path"],
            {"bytes": item["bytes"], "sha256": item["sha256"]}, io=io))
    result["hepta_total_bytes"] = sum(x["bytes"] for x in result["hepta_sources"].values())
    need(result["hepta_total_bytes"] == 5242035, "HEPTA_TOTAL_BYTES")
    expected_roots = {str(hepta_root)} | {str(Path(p).parent) for p in admission["assets"].values()}
    need(type(admission["input_roots"]) is list and
         set(admission["input_roots"]) == expected_roots and
         len(admission["input_roots"]) == len(expected_roots), "DECLARED_INPUT_ROOTS")
    for root in admission["input_roots"]:
        directory(root)
    result["input_roots"] = sorted(expected_roots)
    result["software_contract"] = profile["software"]
    result["software_runtime_observed_by_owner"] = False
    result["parent_state_contract"] = profile["parent_state"]
    result["parent_tensor_observation_by_owner"] = False
    return result


def controls_gate(admission, io):
    records = admission["controls34_evidence"]
    expected = {"owner_result", "shell_exit", "combined_result", "original24_result",
                "raw10_result", "original24_details"}
    need(type(records) is dict and set(records) == expected, "CONTROLS_EVIDENCE_ROSTER")
    raw = {k: read_exact(Path(v["path"]), v["identity"], cap=2 << 20, io=io)
           for k, v in records.items()}
    need(raw["shell_exit"] == b"0\n", "CONTROLS_OWNING_PROCESS_EXIT")
    owner, combined = loads(raw["owner_result"]), loads(raw["combined_result"])
    old, new = loads(raw["original24_result"]), loads(raw["raw10_result"])
    need(owner["schema"] == "pft.held34-owned-execution.v2" and
         owner["accepted_control_result"] is True and owner["primary_exit_code"] == 0 and
         owner["primary_terminal_received"] is True and owner["terminal_unknown"] is False and
         owner["owned_tree_empty"] is True and owner["complete_owned_cost_available"] is True and
         owner["retention_complete"] is True and owner["source_unchanged"] is True and
         owner["errors"] == [] and owner["control_calls"] == 34 and
         owner["original_control_calls"] == 24 and owner["additional_raw_retention_calls"] == 10 and
         owner["source_before"]["held_freeze"] == owner["source_after"]["held_freeze"] == HELD_FREEZE,
         "ACTUAL_34_CONTROLS_REQUIRED")
    need(owner["controls"] == pin(raw["combined_result"]) and
         owner["original_controls"] == pin(raw["original24_result"]) and
         owner["raw_retention_controls"] == pin(raw["raw10_result"]) and
         owner["delivery_details"] == pin(raw["original24_details"]),
         "CONTROL_RAW_BINDINGS")
    need(combined["status"] == "controls_passed" and
         combined["planned"] == combined["passed"] == 34 and
         old["planned"] == old["passed"] == len(old["controls"]) == 24 and
         all(x["pass"] is True for x in old["controls"]) and
         sum(x["returned"] is True for x in old["controls"]) == 15 and
         sum(x["returned"] is False for x in old["controls"]) == 9 and
         new["planned"] == new["passed"] == len(new["controls"]) == 10 and
         all(x["pass"] is True for x in new["controls"]),
         "CONTROL_EXACT_ROSTERS")
    return {k: {"source_path": records[k]["path"], **pin(v)} for k, v in raw.items()}



def completed_worker_result(out, report, io):
    """Read saved records only; no tensor/float/model evaluation in the owner."""
    raw = read_exact(out / "worker/HELD152_RESULT.json",
                     cap=LIMITS["result_bytes"], io=io)
    value = loads(raw)
    stdout = read_exact(out / "logs/worker.stdout", cap=LIMITS["stdout_bytes"], io=io)
    stderr = read_exact(out / "logs/worker.stderr", cap=LIMITS["stderr_bytes"], io=io)
    summary = {k: value.get(k) for k in
               ("schema", "status", "counts", "scientific_gates_passed")}
    need(stdout == encoded(summary) and
         value["schema"] == "pft.held-indexed152-acceptance.v2" and
         value["status"] in ("completed_passed", "completed_negative") and
         value["errors"] == [], "COMPLETE_WORKER_RESULT")
    c, rows = value["counts"], value["forward_records"]
    integer_fields = ("helper_spawn_attempts", "model_attempted", "model_returned",
        "model_validated", "positions_attempted", "positions_validated",
        "field_validated", "parent_counterfactual_validated", "native_replies_validated")
    need(all(type(c[k]) is int for k in integer_fields), "EXACT_COUNTER_TYPES")
    n, q = c["model_validated"], c["native_replies_validated"]
    need(144 <= n <= 152 and 80 <= q <= 88 and c["helper_spawn_attempts"] == 1 and
         c["model_attempted"] == c["model_returned"] == n == len(rows) and
         c["parent_counterfactual_validated"] == 64 and c["field_validated"] == q and
         n == 64 + q and c["positions_attempted"] == c["positions_validated"] ==
         sum(len(x["input_ids"]) for x in rows) <= 2032 and
         sum(x["role"] == "parent_counterfactual" for x in rows) == 64 and
         sum(x["role"] == "field" for x in rows) == q and
         all(x["all_76_restored"] is True and x["provisional"] is True for x in rows),
         "COMPLETE_FIXED_WORKLOAD_COUNTS")
    rpc = value["rpc_records"]
    need(value["rpc_attempts"] == n + 3 == len(rpc) and
         [x["request"]["op"] for x in rpc] == ["open"] + ["probe"] * n + ["seal", "close"] and
         all(x["returned"] is True and x["successful_done_verified"] is True for x in rpc) and
         len({x["request"]["id"] for x in rpc}) == len(rpc), "ALL_DURABLE_RPC_OUTCOMES")
    need(len(value["teacher"]) == 12 and len(value["protection"]) == 64 and
         len(value["recursive"]) == 4 and
         sum(len(x["steps"]) for x in value["recursive"]) == q - 76 and
         all(1 <= len(x["steps"]) <= 3 for x in value["recursive"]) and
         len(value["native_u64_records"]) == q, "COMPLETE_RESULT_ROSTERS")
    seal = value["seal"]
    response, proc, custody = seal["response"], seal["helper_process"], seal["raw_custody"]
    need(response["generation_finalized"] is True and response["provisional"] is False and
         response["status"] == "locally_committed_by_durable_done" and
         response["accepted_queries"] == q and response["complete_probe_count"] == n and
         response["termination_confirmed"] is True and
         response["all_76_parent_fields_restored"] is True and
         proc["primary_terminal_received"] is True and proc["primary_exit_code"] == 0 and
         proc["terminal_unknown"] is False and proc["owned_tree_empty"] is True and
         proc["complete_owned_cost_available"] is True and len(proc["wait4"]) == 1 and
         custody["schema"] == "hepta.weight.held-raw-custody.v2" and
         custody["complete"] is True and custody["observed_file_inventory_complete"] is True and
         custody["stream_capture_complete"] is True and
         custody["capture"]["stream_capture_complete"] is True and
         custody["capture"]["output_eof_observed"] == ["stderr", "stdout"],
         "FINAL_HELPER_AND_RAW_ACCEPTANCE")
    done_path = Path(seal["done"]["path"])
    need(done_path.is_relative_to(out / "worker/artifacts/requests"), "SEAL_DONE_PATH")
    done_raw = read_exact(done_path, seal["done"], cap=65536, io=io)
    need(loads(done_raw)["response"]["result"] == response, "SEAL_DONE_SAVED_RESPONSE")
    gate_names = {"teacher12_margin_ge1", "protection64_parent_route",
        "protection64_complete_parent_bytes", "protection64_difference_le_1_over5000",
        "protection64_argmax", "four_live_recursive_eos", "positive_full_workload",
        "final_durable_seal", "all_returns_restore76"}
    gates = value["gates"]
    need(set(gates) == gate_names and all(type(v) is bool for v in gates.values()) and
         gates["final_durable_seal"] and gates["all_returns_restore76"] and
         value["scientific_gates_passed"] is all(gates.values()) and
         (value["status"] == "completed_passed") is value["scientific_gates_passed"],
         "HONEST_POSITIVE_OR_NEGATIVE_RESULT")
    need(gates["positive_full_workload"] is
         (n == 152 and q == 88 and c["positions_validated"] == 2032),
         "POSITIVE_152_2032_ONLY")
    need(value["external_runtime_generation_authority"] is False and
         value["new_weight_constructions"] == value["new_weight_RNE"] == 0 and
         value["model_training"] is False and value["saved88_replay"] is False and
         value["fresh_holdout"] is False and
         value["general_knowledge_preservation_claim"] is False and
         value["native_per_query_cpu_or_rss"] is None and value["whole_worker_wait4"] is None,
         "FIXTURE_AND_COST_SCOPE")
    report.update(worker_result=pin(raw), worker_stdout=pin(stdout), worker_stderr=pin(stderr),
        stdout_matches_worker_summary=True, model_counts=c, RPC_operations=len(rpc),
        scientific_gates=gates, scientific_gates_passed=value["scientific_gates_passed"],
        worker_completed_status=value["status"], helper_wait4=proc,
        helper_wait4_is_contained_in_whole_worker_wait4=True,
        final_seal_done={"path": str(done_path), **pin(done_raw)},
        native_reply_records=q, external_runtime_generation_authority=False)
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--admission", required=True)
    args = parser.parse_args()
    started, cpu_started = time.monotonic(), time.process_time()
    deadline = started + LIMITS["wall_seconds"]
    report = {"schema": "pft.held152-owned-execution.v2", "status": "entered",
        "source_only_template": False, "limits": LIMITS, "start_attempted": False,
        "handle_returned": False, "primary_terminal_received": False,
        "terminal_unknown": False, "owned_tree_empty": False, "wait4": [], "errors": [],
        "io": {}, "accepted_completed_result": False, "scientific_gates_passed": None,
        "model_counts": None, "retries": 0, "retention_complete": False,
        "observed_file_inventory_complete": False, "worker_log_files_fsynced": False,
        "all_required_completed_evidence_retained": False}
    out = process = stdout = stderr = None
    before = input_before = admission = None
    own = held = exe = None
    ownership_enabled = False
    alarm_count = 0

    def alarm(signum, frame):
        nonlocal alarm_count
        alarm_count += 1
        if alarm_count > 1:
            os._exit(124)
        raise TimeoutError("OWNER_WALL_OR_CPU_LIMIT")

    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGXCPU, alarm)
    signal.setitimer(signal.ITIMER_REAL, LIMITS["wall_seconds"], LIMITS["cleanup_seconds"])
    try:
        need(sys.platform == "linux" and sys.implementation.name == "cpython" and
             platform.python_version() == "3.13.18" and platform.machine() == "x86_64" and
             sys.byteorder == "little" and sys.flags.isolated and
             sys.flags.dont_write_bytecode and not sys.flags.no_site and hasattr(os, "wait4"),
             "EXACT_MODEL_INTERPRETER")
        # Child must be able to select its declared larger soft limit before exec.
        # A hard 512 MiB/40 s inherited limit would make the child gates impossible.
        resource.setrlimit(resource.RLIMIT_CPU,
            (LIMITS["owner_cpu_soft"], LIMITS["worker_cpu_hard"]))
        resource.setrlimit(resource.RLIMIT_AS,
            (LIMITS["owner_as_bytes"], LIMITS["worker_as_bytes"]))
        resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["file_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        cpus = os.sched_getaffinity(0)
        need(bool(cpus), "CPU_AFFINITY")
        os.sched_setaffinity(0, {min(cpus)})
        nice = os.getpriority(os.PRIO_PROCESS, 0)
        if nice < LIMITS["nice_minimum"]:
            os.nice(LIMITS["nice_minimum"] - nice)
        os.umask(0o077)
        admission = loads(read_exact(Path(args.admission), cap=65536, io=report["io"]))
        need(admission["authorized"] is True and admission["mode"] == "model152" and
             admission["schema"] == "pft.held152-owner-admission.v2" and
             admission["worker_package_sha256"] == PACKAGE_DIGEST and
             admission["limits"] == LIMITS and admission["no_retry"] is True and
             type(admission["session_id"]) is str and
             admission["session_id"].startswith("pft971240-held152-v2-"),
             "ROOT_ADMISSION_REQUIRED")
        own = directory(Path(__file__).resolve().parent.parent)
        held = directory(admission["held_root"])
        out = Path(admission["output_root"])
        directory(out.parent)
        need(out.is_absolute() and not out.exists() and not out.is_symlink(),
             "CREATE_ONLY_OUTPUT")
        out.mkdir(mode=0o700)
        (out / "logs").mkdir(mode=0o700)
        create_json(out / "ROOT_ADMISSION_COPY.json", admission, 65536, report["io"])
        before = source_state(held, own, admission["owner_freeze"], report["io"])
        report["source_before"] = before
        report["controls34_evidence"] = controls_gate(admission, report["io"])
        input_before = data_state(admission, held, report["io"])
        report["input_before"] = input_before
        exe = Path(admission["python"])
        need(exe.resolve(strict=True) == exe and
             exe == Path(sys.executable).resolve(strict=True),
             "OWNER_AND_WORKER_SAME_EXACT_EXECUTABLE")
        report["executable_before"] = pin(read_exact(exe, admission["python_pin"],
                                                   system=True, io=report["io"]))
        report["runtime"] = {"python": sys.version, "executable": str(exe),
            "python_version": platform.python_version(), "machine": platform.machine(),
            "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "flags": {"isolated": bool(sys.flags.isolated),
                      "dont_write_bytecode": bool(sys.flags.dont_write_bytecode),
                      "no_site": bool(sys.flags.no_site)}}
        report["ownership"] = owned.enable()
        ownership_enabled = True
        child_admission = {k: admission[k] for k in
            ("authorized", "mode", "worker_package_sha256", "held_root", "session_id",
             "assets", "assets_pins", "hepta_root", "input_roots")}
        child_admission["worker_output"] = str(out / "worker")
        child_admission_path = out / "WORKER_ADMISSION.json"
        create_json(child_admission_path, child_admission, 65536, report["io"])
        argv = [str(exe), "-I", "-B", str(own / "source/run_held_fixture152.py"),
                str(child_admission_path)]
        environment = {k: v for k, v in os.environ.items()
            if not k.startswith(("PYTHON", "HEPTA_HIA_"))}
        environment.update(PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0",
            OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
            TOKENIZERS_PARALLELISM="false", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        report["argv"] = argv
        create_json(out / "START_INTENT.json", {"argv": argv, "limits": LIMITS,
            "source": before, "input": input_before, "executable": report["executable_before"],
            "controls34_evidence": report["controls34_evidence"],
            "worker_environment_changes": {k: environment[k] for k in
                ("PYTHONDONTWRITEBYTECODE", "PYTHONHASHSEED", "OMP_NUM_THREADS",
                 "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "TOKENIZERS_PARALLELISM",
                 "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")},
            "no_retry": True, "fixture_forward_cap": 152, "native_query_cap": 88,
            "helper_process_cap": 1, "saved_query_replay": False}, 262144, report["io"])
        stdout = (out / "logs/worker.stdout").open("xb", buffering=0)
        stderr = (out / "logs/worker.stderr").open("xb", buffering=0)

        def child_limits():
            resource.setrlimit(resource.RLIMIT_CPU,
                (LIMITS["worker_cpu_soft"], LIMITS["worker_cpu_hard"]))
            resource.setrlimit(resource.RLIMIT_AS, (LIMITS["worker_as_bytes"],) * 2)
            resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["file_bytes"],) * 2)
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

        need(time.monotonic() < deadline, "PREPARATION_DEADLINE")
        launch = time.monotonic()
        report["start_attempted"] = True
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
            env=environment, cwd=str(out), close_fds=True, start_new_session=True,
            preexec_fn=child_limits)
        report.update(handle_returned=True, pid=process.pid)
        # Only this owner lowers its inherited hard ceilings after the child exists.
        resource.setrlimit(resource.RLIMIT_CPU,
            (LIMITS["owner_cpu_soft"], LIMITS["owner_cpu_hard"]))
        resource.setrlimit(resource.RLIMIT_AS, (LIMITS["owner_as_bytes"],) * 2)
        last_inventory = 0.0
        while not report["primary_terminal_received"]:
            need(time.monotonic() < deadline, "MODEL_WORKER_WALL_DEADLINE")
            need(os.fstat(stdout.fileno()).st_size <= LIMITS["stdout_bytes"] and
                 os.fstat(stderr.fileno()).st_size <= LIMITS["stderr_bytes"],
                 "WORKER_STREAM_CAP")
            observed = time.monotonic()
            if observed - last_inventory >= 1.0:
                tree_inventory(out, LIMITS["output_bytes"], report["io"],
                               max_files=LIMITS["max_output_files"])
                last_inventory = observed
            waited = os.wait4(process.pid, os.WNOHANG)
            if waited[0]:
                owned.retain_wait(report, waited, "whole_model_worker")
                process.returncode = report["primary_exit_code"]
                report["worker_terminal_observed_within_wall"] = time.monotonic() < deadline
                break
            time.sleep(0.05)
        report["worker_wall_through_terminal_observation_seconds"] = time.monotonic() - launch
        need(report["worker_terminal_observed_within_wall"], "LATE_WORKER_TERMINAL")
    except BaseException as exc:
        report["status"] = "failed_or_unknown"
        report["errors"].append(error(exc, "owning_execution"))
    finally:
        try:
            if report["start_attempted"]:
                need(ownership_enabled, "OWNERSHIP_REQUIRED_FOR_CLEANUP")
                owned.cleanup(report, process,
                    seconds=max(0, min(LIMITS["cleanup_seconds"],
                                       deadline + LIMITS["cleanup_seconds"] - time.monotonic())))
            else:
                report.update(owned_tree_empty=True, terminal_unknown=False)
        except BaseException as exc:
            report["terminal_unknown"] = bool(report["start_attempted"])
            report["errors"].append(error(exc, "owned_cleanup"))
        streams_ok = True
        for name, stream in (("stdout", stdout), ("stderr", stderr)):
            if stream is None:
                streams_ok = False
                continue
            try:
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException as exc:
                streams_ok = False
                report["errors"].append(error(exc, "worker_" + name + "_fsync"))
            finally:
                try:
                    stream.close()
                except BaseException as exc:
                    streams_ok = False
                    report["errors"].append(error(exc, "worker_" + name + "_close"))
        report["worker_log_files_fsynced"] = streams_ok
        try:
            if out is not None:
                if before is not None:
                    report["source_after"] = source_state(held, own,
                        admission["owner_freeze"], report["io"])
                    report["source_unchanged"] = report["source_after"] == before
                    need(report["source_unchanged"], "FINAL_SOURCE_CHANGED")
                if input_before is not None:
                    report["input_after"] = data_state(admission, held, report["io"])
                    report["input_unchanged"] = report["input_after"] == input_before
                    need(report["input_unchanged"], "FINAL_INPUT_CHANGED")
                if exe is not None and "executable_before" in report:
                    report["executable_after"] = pin(read_exact(exe, admission["python_pin"],
                        system=True, io=report["io"]))
                    need(report["executable_after"] == report["executable_before"],
                         "FINAL_EXECUTABLE_CHANGED")
                inventory = tree_inventory(out,
                    LIMITS["output_bytes"] - LIMITS["owner_result_bytes"], report["io"],
                    full=True, max_files=LIMITS["max_output_files"])
                report["inventory_before_owner_result"] = inventory
                report["observed_file_inventory_complete"] = inventory["complete"]
                report["retention_complete"] = bool(inventory["complete"] and
                    not report["terminal_unknown"] and
                    (not report["start_attempted"] or
                     (report["primary_terminal_received"] and streams_ok)))
                if report["primary_terminal_received"] and report.get("primary_exit_code") == 0:
                    need(len(report["wait4"]) == 1 and
                         report["wait4"][0]["pid"] == report["pid"] and
                         report["wait4"][0]["origin"] == "whole_model_worker",
                         "ONE_WORKER_WITH_NO_ORPHAN_COST")
                    completed_worker_result(out, report, report["io"])
                    report["all_required_completed_evidence_retained"] = True
                report["accepted_completed_result"] = bool(not report["errors"] and
                    report.get("primary_exit_code") == 0 and report["owned_tree_empty"] and
                    report.get("complete_owned_cost_available") and
                    report.get("worker_terminal_observed_within_wall") and
                    report.get("source_unchanged") and report.get("input_unchanged") and
                    report["retention_complete"] and
                    report["all_required_completed_evidence_retained"] and
                    time.monotonic() < deadline)
                report["status"] = (
                    ("completed_passed_pending_outer_exit" if report["scientific_gates_passed"]
                     else "completed_negative_pending_outer_exit")
                    if report["accepted_completed_result"] else "failed_or_unknown")
        except BaseException as exc:
            report["accepted_completed_result"] = False
            report["status"] = "failed_or_unknown"
            report["errors"].append(error(exc, "post_terminal_custody"))
        report["owner_prefix_wall_seconds"] = time.monotonic() - started
        report["owner_prefix_cpu_seconds"] = time.process_time() - cpu_started
        report["cost_scope"] = {
            "owner_prefix": "main entry through this snapshot, excluding imports/final encode/write/stdout",
            "whole_worker": "one wait4 of the real worker; includes its waited helper, imports, model and all fixture analyses",
            "helper": "inner separate wait4 is a subset; never add it again to whole-worker CPU",
            "per_query_cpu_or_rss": None,
            "source_input_IO": "both full owner scans plus the separately reported worker/helper I/O",
            "retention": "inventory covers all observed files before OWNER_RESULT; failure prefixes are not successful raw capture",
            "budget": "700 s covers preparation, compute, done publication and final custody; shared cleanup extends only to 705 s",
            "hard_stop": "a blocked syscall or second alarm may leave no final receipt; outside process terminal remains authoritative",
            "final_acceptance": "requires this owner exit0, full immutable receipt and complete artifact; seal alone is insufficient",
            "external_runtime_lease": False}
        raw = encoded(report)
        try:
            need(len(raw) <= LIMITS["owner_result_bytes"], "OWNER_RESULT_CAP")
            if out is not None:
                create_bytes(out / "OWNER_RESULT.json", raw, LIMITS["owner_result_bytes"])
            sys.stdout.buffer.write(raw)
            sys.stdout.buffer.flush()
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    return 0 if report["accepted_completed_result"] and time.monotonic() < deadline else 1


if __name__ == "__main__":
    raise SystemExit(main())
