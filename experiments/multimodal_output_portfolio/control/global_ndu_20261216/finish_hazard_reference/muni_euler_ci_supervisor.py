"""Prospective stdlib supervisor: fixed CPU wheels and bounded MUNI affine adapter gate."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import signal
import subprocess
import sys
import time
import traceback

REFERENCE = "experiments/multimodal_output_portfolio/control/global_ndu_20261216/finish_hazard_reference/"
CONTROL = "experiments/multimodal_output_portfolio/control/"
LOCK = CONTROL+"renewal/torch_adapter_20261216/requirements_cpu.lock"
FLOW = CONTROL+"real_backbone/muni_flow_cursor/upstream/flow.py"
LIMITS = {"cpu_affinity_count": 1, "address_space_bytes": 4*1024**3,
          "cpu_soft_seconds": 90, "cpu_hard_seconds": 100, "wall_seconds": 120,
          "core_bytes": 0, "cleanup_wait_seconds": 5, "nice": 15}
THREADS = {key: "1" for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")}
STAGES = ["paid_field", "bank_and_online", "fixed_baselines", "retained_failures", "domain_rejections"]
SOURCE_COUNT = 18

if sys.flags.optimize:
    raise RuntimeError("unoptimized supervisor required before any child/validation")


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())


def read_json(path):
    def bad_constant(value):
        raise ValueError("nonfinite JSON constant: "+value)
    return json.loads(path.read_bytes(), parse_constant=bad_constant)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")


def input_identities(manifest):
    observed = {}
    for name, expected in manifest["files"].items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or relative.as_posix() != name:
            raise ValueError("noncanonical source path: "+name)
        path = Path(name)
        if path.is_symlink() or not path.is_file():
            raise ValueError("source must be a regular file: "+name)
        observed[name] = identity(path.read_bytes())
        if observed[name] != expected:
            raise ValueError("frozen source identity mismatch: "+name)
    return observed


def group_exists(pgid):
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False


def kill_group(pgid):
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def execute_child(config_path, argv):
    config = read_json(config_path)
    os.sched_setaffinity(0, {config["cpu"]})
    if config["bounded"]:
        os.setpriority(os.PRIO_PROCESS, 0, LIMITS["nice"])
        resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_soft_seconds"], LIMITS["cpu_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    write_json(Path(config["limits_path"]), dict(pid=os.getpid(), python_optimization=sys.flags.optimize,
        affinity=sorted(os.sched_getaffinity(0)),
        address_space=list(resource.getrlimit(resource.RLIMIT_AS)),
        cpu_seconds=list(resource.getrlimit(resource.RLIMIT_CPU)), core=list(resource.getrlimit(resource.RLIMIT_CORE)),
        bounded_gate=config["bounded"], nice=os.getpriority(os.PRIO_PROCESS, 0)))
    os.execv(argv[0], argv)


def command(name, argv, out, deadline, bounded):
    record_path = out/(name+".receipt.json")
    if record_path.exists():
        raise FileExistsError("do not replay an existing child command: "+name)
    started, chosen_cpu = time.monotonic(), min(os.sched_getaffinity(0))
    limits_path = out/(name+".child_limits.json")
    env = dict(os.environ, **THREADS, CUDA_VISIBLE_DEVICES="", PYTHONUNBUFFERED="1",
               PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")
    record = dict(name=name, argv=list(map(str, argv)), state="starting", wall_timeout=False,
                  requested_limits=LIMITS if bounded else {"cpu_affinity_count": 1},
                  requested_cpu=chosen_cpu, thread_environment=THREADS, cuda_visible_devices="",
                  deadline_budget_seconds=deadline-started)
    write_json(record_path, record)
    launch_path = out/(name+".launch.json")
    write_json(launch_path, dict(cpu=chosen_cpu, bounded=bounded, limits_path=str(limits_path.resolve())))
    launcher = [sys.executable, "-I", "-u", "-B", str(Path(__file__).resolve()), "_child", str(launch_path.resolve()), *map(str, argv)]
    record["launcher_argv"] = launcher
    process, usage, status = None, None, None
    try:
        if time.monotonic() >= deadline:
            raise TimeoutError("phase deadline expired before child start")
        with (out/(name+".stdout")).open("xb") as stdout, (out/(name+".stderr")).open("xb") as stderr:
            process = subprocess.Popen(launcher, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                env=env, start_new_session=True)
            record.update(state="running", pid=process.pid)
            write_json(record_path, record)
            while status is None:
                pid, candidate, candidate_usage = os.wait4(process.pid, os.WNOHANG)
                if pid:
                    status, usage = candidate, candidate_usage
                    break
                if time.monotonic() >= deadline:
                    record["wall_timeout"] = True
                    kill_group(process.pid)
                    break
                time.sleep(0.02)
            record["unexpected_live_group_after_leader"] = status is not None and group_exists(process.pid)
            if group_exists(process.pid):
                kill_group(process.pid)
            cleanup_deadline = time.monotonic()+LIMITS["cleanup_wait_seconds"]
            while time.monotonic() < cleanup_deadline and (status is None or group_exists(process.pid)):
                if status is None:
                    pid, candidate, candidate_usage = os.wait4(process.pid, os.WNOHANG)
                    if pid:
                        status, usage = candidate, candidate_usage
                time.sleep(0.02)
            record["owned_group_absent"] = not group_exists(process.pid)
            record["returncode"] = None if status is None else os.waitstatus_to_exitcode(status)
            if status is not None:
                process.returncode = record["returncode"]
            record["state"] = "finished" if status is not None else "cleanup_unverified"
    except Exception as error:
        record["wall_timeout"] = record["wall_timeout"] or isinstance(error, TimeoutError)
        record.update(state="supervisor_error", error_type=type(error).__name__, error=str(error),
                      traceback=traceback.format_exc())
        if process is not None and group_exists(process.pid):
            kill_group(process.pid)
        if process is not None:
            cleanup_deadline = time.monotonic()+LIMITS["cleanup_wait_seconds"]
            while status is None and time.monotonic() < cleanup_deadline:
                pid, candidate, candidate_usage = os.wait4(process.pid, os.WNOHANG)
                if pid:
                    status, usage = candidate, candidate_usage
                else:
                    time.sleep(0.02)
            record["owned_group_absent"] = not group_exists(process.pid)
            record["returncode"] = None if status is None else os.waitstatus_to_exitcode(status)
            if status is not None:
                process.returncode = record["returncode"]
    finally:
        if usage is not None:
            record["rusage"] = dict(user_seconds=usage.ru_utime, system_seconds=usage.ru_stime,
                max_rss_kib_linux=usage.ru_maxrss, max_rss_bytes_linux=usage.ru_maxrss*1024,
                minor_faults=usage.ru_minflt, major_faults=usage.ru_majflt,
                voluntary_context_switches=usage.ru_nvcsw, involuntary_context_switches=usage.ru_nivcsw)
        if limits_path.exists():
            record["child_limits_observed"] = read_json(limits_path)
        record["log_files"] = {suffix: identity((out/(name+suffix)).read_bytes())
            for suffix in (".stdout", ".stderr") if (out/(name+suffix)).exists()}
        finished = time.monotonic()
        record["wall_seconds"] = finished-started
        record["deadline_exceeded_at_final_observation"] = finished > deadline
        record["wall_timeout"] = record["wall_timeout"] or record["deadline_exceeded_at_final_observation"]
        record["passed"] = (record["state"] == "finished" and record.get("returncode") == 0 and not record["wall_timeout"]
            and record.get("owned_group_absent") is True and not record.get("unexpected_live_group_after_leader", False))
        write_json(record_path, record)
    return record



def require(condition, message):
    if not condition:
        raise AssertionError(message)


def near(actual, expected, tolerance):
    require(type(actual) in (int, float) and math.isfinite(actual), "finite numeric evidence")
    require(abs(actual - expected) <= tolerance, "numeric evidence outside frozen tolerance")


def checked_precision(flags):
    require(flags["cpu_autocast"] is False and flags["cuda_autocast"] is False, "autocast")
    require(flags["matmul_precision"] == "highest" and flags["mkldnn_matmul_precision"] == "ieee", "CPU precision")
    require(flags["matmul_tf32"] is False, "matmul TF32")


def good_report(report, batch, queries, updates, outputs, policies, status="complete"):
    require(report["status"] == status and report["integrity_passed"] is True, "positive session status")
    require(report["integrity_errors"] == [] and report["training"] is False, "session integrity")
    require(report["model_provenance"]["mode"] == "engineering_probe", "probe provenance")
    require(report["natural_quality_established"] is False and report["initial_encoder_executed_here"] is False
            and report["scorer_called_here"] is False, "engineering-only report")
    require(report["batch"] == batch and report["torch_version"] == "2.14.1+cpu", "batch/runtime")
    checked_precision(report["precision_at_start"])
    require(report["precision_at_seal"] == report["precision_at_start"], "precision changed at seal")
    actual = {"field_started": queries, "field_completed": queries,
              "backbone_started": 2*queries, "backbone_returned": 2*queries,
              "backbone_sample_started": 2*batch*queries, "backbone_sample_returned": 2*batch*queries,
              "euler_updates": updates, "euler_sample_updates": batch*updates,
              "output_transforms": outputs, "output_sample_transforms": batch*outputs,
              "policy_callbacks": policies}
    require(report["actual"] == actual, "actual field/dispatch/update/output/policy counters")
    calls = report["backbone_calls"]
    require(len(calls) == 2*queries and len(report["updates"]) == updates, "detailed call/update evidence")
    for i, call in enumerate(calls):
        require(call["status"] == "validated" and call["field"] == i//2+1, "validated CFG dispatch")
        require(call["role"] == ("conditional" if i % 2 == 0 else "unconditional"), "CFG ordering")
        require(call["labels"] == [0]*batch, "class zero CFG")
        require((call["context_sha256"] is None) is (i % 2 == 1), "context-only unconditional")


def installed_wheels(out, manifest):
    rows = read_json(out/"install_report.json")["install"]
    actual = {}
    for row in rows:
        name = row["metadata"]["name"].lower().replace("-", "_")
        require(name not in actual, "duplicate installed distribution")
        actual[name] = {"version": row["metadata"]["version"],
                        "sha256": row["download_info"]["archive_info"]["hashes"]["sha256"]}
    require(actual == manifest["expected_wheels"], "exact original hash-locked wheel identities")
    return actual


def validate_result(result, manifest):
    require(result["schema"] == "hepta.muni-finish-adapter.engineering.v1" and result["status"] == "passed", "result status")
    require(result["training"] is False and result["natural_models_loaded"] is False
            and result["random_draws"] == 0 and result["cuda_executed"] is False, "scope")
    runtime = result["runtime"]
    require((runtime["python"], runtime["torch"], runtime["threads"], runtime["python_optimization"])
            == ("3.12.16", "2.14.1+cpu", 1, 0), "actual bounded runtime")
    checked_precision(runtime["explicit_fp32_setup"])
    source_paths = {"muni_euler_field.py": REFERENCE+"muni_euler_field.py",
        "muni_finish_execution.py": REFERENCE+"muni_finish_execution.py",
        "finish_budget.py": REFERENCE+"finish_budget.py", "upstream_flow.py": FLOW,
        "verifier": REFERENCE+"verify_muni_euler_adapter.py"}
    expected = {name: manifest["files"][path] for name, path in source_paths.items()}
    require(result["sources_before"] == expected == result["sources_after"], "result source identity")
    groups = result["groups"]
    require(list(groups) == STAGES, "all five stage records in order")
    paid = groups["paid_field"]
    profiles = [(4, 2, False, [0,1,2,3]), (4, 2, True, [0,1,2,3]),
                (64, 1, False, [63]), (1, 64, False, [0])]
    require(len(paid) == 4, "four paid-field profiles")
    for row, (steps, batch, layout, indices) in zip(paid, profiles):
        require((row["steps"], row["batch"], row["layout3"]) == (steps, batch, layout), "paid profile")
        require([r["index"] for r in row["cases"]] == indices, "ten exact paid field cases")
        good_report(row["report"], batch, len(indices), sum(1 if k == steps-1 else 2 for k in indices), 0, 0, "open")
        for case in row["cases"]:
            require(0 <= case["analytic_error"] <= 2e-6, "F64 affine reference bound")
            require(all(isinstance(case[n], str) and len(case[n]) == 64 for n in ("finish_sha256", "next_sha256")),
                    "endpoint identities")
    budgets = [("last_segment",20,4,2,1,2,1), ("budget",9,8,2,1,2,1),
               ("minimum",5,8,2,1,2,1), ("single_segment",20,1,2,1,2,1),
               ("both_guards",8,2,2,1,2,1), ("zero_fixed_cost",4,4,0,1,1,0),
               ("bank_exceeds_online_cap",14,4,2,1,2,3)]
    bank_rows = groups["bank_and_online"]
    require(len(bank_rows) == 7, "seven integer budget profiles")
    terminal_count, nondegenerate_count = 0, 0
    for row, (name, total, steps, init, policy, field, output) in zip(bank_rows, budgets):
        require(row["profile"] == name, "budget profile order")
        kmax = min(steps-1, (total-init-field-output)//(policy+field))
        bank = row["bank_report"]
        good_report(bank, 2, kmax+1, 2*kmax+1, kmax+1, 0)
        work = init+(kmax+1)*(field+output)
        require(bank["work_spent"] == work and bank["batch_sum_declared_work"] == 2*work, "offline true work")
        require(Fraction(bank["fee_spent"]) == Fraction(1,50)+(kmax+1)*Fraction(3,200), "offline true fee")
        require(bank["inference_budget_caps_bank"] is False, "bank cost distinct from deployment")
        if name == "bank_exceeds_online_cap":
            require(work > total, "counterexample to clamping bank costs")
        require(len(row["online"]) == kmax+1, "all legal terminals")
        for k, item in enumerate(row["online"]):
            report = item["report"]
            policies = k+int(k<kmax)
            good_report(report, 1, k+1, k+1, 1, policies)
            require(item["terminal"] == report["terminal_index"] == k, "terminal position")
            spent = init+output+(k+1)*field+policies*policy
            require(report["work_spent"] == spent and report["work_remaining"] == total-spent, "online work")
            require(Fraction(report["fee_spent"]) == Fraction(1,40)+Fraction(k+1+policies,100), "online fee")
            require(report["joint_policy_log_probability"] == 0 and report["forced_action_probability_added"] is False, "scripted policy law")
            require(report["terminal_reason"] == ("finish" if k<kmax else "forced_finish"), "forced law boundary")
            terminal_count += 1
        if kmax:
            report = row["nondegenerate_forced_path"]
            good_report(report, 1, kmax+1, kmax+1, 1, kmax)
            near(report["joint_policy_log_probability"], kmax*math.log(.75), 1e-14)
            require(report["terminal_reason"] == "forced_finish" and report["forced_action_probability_added"] is False,
                    "nondegenerate forced factor")
            nondegenerate_count += 1
    require((terminal_count, nondegenerate_count) == (15,5), "terminal coverage")
    fixed = groups["fixed_baselines"]
    require([r["steps"] for r in fixed] == [1,7,25], "three complete fixed grids")
    for row in fixed:
        steps, report = row["steps"], row["report"]
        good_report(report, 1, steps, steps, 1, 0)
        require(report["work_spent"] == 3+2*steps and report["work_remaining"] == 0, "fixed plan full cost")
        require(report["policy_bypassed"] is True and report["joint_policy_log_probability"] == 0, "free of fictitious policy")
    failures = groups["retained_failures"]
    expected_failures = [("raise_unconditional",2,1,0), ("mutate_raw",1,1,0), ("nonfinite",1,1,0),
                         ("mutate_model",2,2,1), ("mutate_observation",0,0,0), ("bad_probability",0,0,0)]
    require(len(failures) == 8, "eight retained failure/boundary records")
    for item, (name, started, returned, completed) in zip(failures, expected_failures):
        report, actual = item["report"], item["report"]["actual"]
        require(item["case"] == name and report["status"] == "failed", "expected execution failure")
        require((actual["backbone_started"],actual["backbone_returned"],actual["field_completed"])
                == (started,returned,completed), "failed CFG progress evidence")
        require(actual["policy_callbacks"] == 1 and len(item["partial"]["prefix_states"]) == 1, "failure partial retained")
    require(failures[6] == {"case":"fee_rejected_before_begin","report_unchanged":True}, "fee pre-rejection")
    changed = failures[7]
    require(changed["case"] == "precision_changed_after_construction" and changed["report"]["status"] == "failed", "changed precision rejected")
    require(changed["report"]["actual"]["backbone_started"] == 0 and changed["report"]["actual"]["policy_callbacks"] == 0
            and changed["report"]["work_by_kind"]["field"] == 0, "precision failure before paid field")
    rejected = ["F64_state","requires_grad","context_width","zero_std","model_training","state_pin",
                "input_pin","noninteger_grid","online_batch_two","offline_batch_65",
                "cpu_reduced_matmul_high","cpu_reduced_matmul_medium","cpu_mixed_precision_override",
                "cuda_matmul_guard_without_cuda_execution","cuda_cudnn_guard_without_cuda_execution"]
    require(groups["domain_rejections"] == rejected, "all fifteen exact domain/precision rejections")
    reports = [r["report"] for r in paid] + [r["report"] for r in fixed]
    for row in bank_rows:
        reports += [row["bank_report"]] + [x["report"] for x in row["online"]]
        if "nondegenerate_forced_path" in row:
            reports.append(row["nondegenerate_forced_path"])
    probe_dispatches = sum(r["actual"]["backbone_started"] for r in reports)
    probe_dispatches += sum(r["report"]["actual"]["backbone_started"] for r in failures[:6])
    require(probe_dispatches == 202, "aggregate engineering probe dispatch count")
    return dict(groups=5, paid_profiles=4, paid_field_cases=10, budget_profiles=7,
        online_terminals=15, nondegenerate_forced_paths=5, complete_fixed_baselines=3,
        retained_failure_records=8, domain_rejections=15, result_source_entries=5,
        engineering_probe_dispatches_reported=probe_dispatches, natural_model_dispatches=0,
        scope_verified=True, scientific_quality_verified=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("install", "gate"), required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--venv", type=Path, required=True)
    args = parser.parse_args()
    if sys.flags.optimize:
        raise RuntimeError("assertion checks require Python without -O")
    receipt_path = args.out/(args.phase+"_phase_receipt.json")
    if receipt_path.exists():
        raise FileExistsError("phase already has a receipt; no automatic retry")
    started, raw_manifest = time.monotonic(), args.manifest.read_bytes()
    manifest = json.loads(raw_manifest)
    receipt = dict(phase=args.phase, status="running", manifest=identity(raw_manifest), commands=[],
                   python=platform.python_version(), training_updates=0, rng_draw_calls=0, scientific_trial=False)
    write_json(receipt_path, receipt)
    try:
        assert platform.python_version() == "3.12.16"
        assert manifest["gate_limits"] == LIMITS and manifest["install_timeout_seconds"] == 240
        assert manifest["pip_retries"] == 0 and manifest["expected_stage_names"] == STAGES
        assert len(manifest["files"]) == SOURCE_COUNT == manifest["artifact_contract"]["source_file_count"]
        assert (args.out/args.manifest.name).read_bytes() == raw_manifest
        receipt["source_before"] = input_identities(manifest)
        python = args.venv/"bin/python"
        if args.phase == "install":
            if args.venv.exists():
                raise FileExistsError("installation requires a fresh venv")
            deadline = started+240
            commands = [
                ("install_venv", [sys.executable, "-I", "-m", "venv", str(args.venv)]),
                ("install_wheels", [str(python), "-I", "-m", "pip", "--isolated", "install", "--no-input",
                 "--disable-pip-version-check", "--no-cache-dir", "--only-binary=:all:", "--no-deps",
                 "--require-hashes", "--retries", "0", "--timeout", "30", "--report", str(args.out/"install_report.json"), "-r", LOCK]),
                ("install_check", [str(python), "-I", "-m", "pip", "check"]),
                ("install_freeze", [str(python), "-I", "-m", "pip", "freeze", "--all"])]
            for name, argv in commands:
                outcome = command(name, argv, args.out, deadline, False)
                receipt["commands"].append(outcome); write_json(receipt_path, receipt)
                if not outcome["passed"]:
                    raise RuntimeError("bounded installation command failed: "+name)
        else:
            install = read_json(args.out/"install_phase_receipt.json")
            assert install["status"] == "passed" and install["manifest"] == receipt["manifest"]
            receipt["installed_wheels"] = installed_wheels(args.out, manifest)
            outcome = command("euler_gate", [str(python), "-I", "-u", "-B", REFERENCE+"verify_muni_euler_adapter.py",
                "--flow-source", FLOW, "--output", str(args.out/"result.json")], args.out, time.monotonic()+120, True)
            receipt["commands"].append(outcome)
            if not outcome["passed"]:
                raise RuntimeError("bounded MUNI affine child failed; no retry or budget change")
            observed = outcome["child_limits_observed"]
            assert observed["pid"] == outcome["pid"] and observed["python_optimization"] == 0
            assert observed["affinity"] == [outcome["requested_cpu"]] and observed["bounded_gate"] is True
            assert observed["address_space"] == [LIMITS["address_space_bytes"]]*2
            assert observed["cpu_seconds"] == [90, 100] and observed["core"] == [0, 0]
            assert observed["nice"] == LIMITS["nice"]
            receipt["result"] = identity((args.out/"result.json").read_bytes())
            receipt["validated_actual_counts"] = validate_result(read_json(args.out/"result.json"), manifest)
        receipt["installed_wheels"] = installed_wheels(args.out, manifest)
        receipt["status"] = "passed"
    except Exception as error:
        receipt.update(status="failed", error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
        traceback.print_exc()
    try:
        receipt["source_after"] = input_identities(manifest)
        receipt["source_unchanged"] = receipt.get("source_before") == receipt["source_after"]
        assert receipt["source_unchanged"] and args.manifest.read_bytes() == raw_manifest
    except Exception as error:
        receipt.update(status="failed", final_identity_error=str(error))
    receipt["wall_seconds"] = time.monotonic()-started
    if args.phase == "install":
        receipt["wall_limit_seconds"] = 240
        receipt["wall_limit_exceeded"] = receipt["wall_seconds"] > 240
        if receipt["wall_limit_exceeded"]:
            receipt.update(status="failed", final_wall_error="complete installation phase exceeded 240 seconds")
    write_json(receipt_path, receipt)
    print(json.dumps(dict(phase=args.phase, status=receipt["status"], receipt=str(receipt_path))))
    return 0 if receipt["status"] == "passed" else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["_child"]:
        execute_child(Path(sys.argv[2]), sys.argv[3:])
    else:
        raise SystemExit(main())
