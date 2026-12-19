"""Prospective stdlib supervisor: fixed installation and bounded FINISH conditional-action gate."""
import argparse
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
LIMITS = {"cpu_affinity_count": 1, "address_space_bytes": 4*1024**3,
          "cpu_soft_seconds": 90, "cpu_hard_seconds": 100, "wall_seconds": 120,
          "core_bytes": 0, "cleanup_wait_seconds": 5}
THREADS = {key: "1" for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")}
STAGES = ["integer_budget_and_fees","fraction_decimal_values","full_gradient_and_complete_path_scores","central_finite_differences","observation_separation_and_layout","invalid_input_rejections"]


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
        resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_soft_seconds"], LIMITS["cpu_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    write_json(Path(config["limits_path"]), dict(pid=os.getpid(), python_optimization=sys.flags.optimize,
        affinity=sorted(os.sched_getaffinity(0)),
        address_space=list(resource.getrlimit(resource.RLIMIT_AS)),
        cpu_seconds=list(resource.getrlimit(resource.RLIMIT_CPU)), core=list(resource.getrlimit(resource.RLIMIT_CORE)),
        bounded_gate=config["bounded"]))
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
                  requested_cpu=chosen_cpu, thread_environment=THREADS, cuda_visible_devices="")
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
        record["wall_seconds"] = time.monotonic()-started
        if usage is not None:
            record["rusage"] = dict(user_seconds=usage.ru_utime, system_seconds=usage.ru_stime,
                max_rss_kib_linux=usage.ru_maxrss, max_rss_bytes_linux=usage.ru_maxrss*1024,
                minor_faults=usage.ru_minflt, major_faults=usage.ru_majflt,
                voluntary_context_switches=usage.ru_nvcsw, involuntary_context_switches=usage.ru_nivcsw)
        if limits_path.exists():
            record["child_limits_observed"] = read_json(limits_path)
        record["log_files"] = {suffix: identity((out/(name+suffix)).read_bytes())
            for suffix in (".stdout", ".stderr") if (out/(name+suffix)).exists()}
        record["passed"] = (record["state"] == "finished" and record.get("returncode") == 0 and not record["wall_timeout"]
            and record.get("owned_group_absent") is True and not record.get("unexpected_live_group_after_leader", False))
        write_json(record_path, record)
    return record


def finite_vector(value, size):
    assert isinstance(value, list) and len(value) == size
    assert all(type(x) in (int, float) and math.isfinite(x) for x in value)


def near(a, b, atol, rtol):
    assert type(a) in (int, float) and type(b) in (int, float) and math.isfinite(a) and math.isfinite(b)
    assert abs(a-b) <= atol+rtol*abs(b)


def validate_result(result, manifest):
    assert result["status"] == "passed" and result["source_identity_after_verified"] is True
    assert result["python_optimization"] == 0
    assert (result["python"], result["numpy"], result["torch"]) == ("3.12.16", "2.4.6", "2.14.1+cpu")
    assert result["threads"] == 1 and result["rng_state_unchanged"] is True
    assert result["training"] is False and result["scientific_artifacts_examined"] is False
    assert result["actual_backbone_calls"] == 0
    assert set(result["source_sha256"]) == {"finish_budget.py", "finish_hazard.py", "fixtures.json"}
    for name, observed in result["source_sha256"].items():
        assert observed == manifest["files"][REFERENCE+name]["sha256"]
    fixture = read_json(Path(REFERENCE+"fixtures.json"))
    groups = result["groups"]
    assert len(groups) == 6 and [g["name"] for g in groups] == STAGES
    assert all(g["passed"] is True for g in groups)
    profiles = fixture["profiles"]
    pairs = [(p["name"], risk) for p in profiles for risk in ("neutral", "eta3")]
    rows = groups[0]["results"]
    assert len(rows) == 6
    for row, profile in zip(rows, profiles):
        assert row["profile"] == profile["name"] and row["decisions"] == profile["expected_decisions"]
        terminals = row["terminals"]
        assert len(terminals) == row["decisions"]+1
        assert terminals[-1]["forced_causes"] == profile["expected_forced"]
        b = profile["budget"]
        for k, terminal in enumerate(terminals):
            calls = k+int(k < row["decisions"])
            spent = b["init"]+b["output"]+(k+1)*b["field"]+calls*b["policy"]
            assert terminal["planned_spent"] == spent <= b["total"]
            assert terminal["planned_remaining"] == b["total"]-spent
            assert terminal["planned_policy_calls"] == calls
            assert terminal["planned_field_queries"] == k+1 and terminal["planned_backbone_nfe"] == 2*(k+1)
            assert terminal["voluntary"] is (k < row["decisions"])
    decimal_rows = groups[1]["results"]
    assert len(decimal_rows) == 6 and [r["risk"] for r in decimal_rows] == ["neutral", "eta3"]*3
    for row in decimal_rows:
        near(row["actual"], float(row["expected_decimal"]), 5e-13, 0)
    gradients = groups[2]["results"]
    assert len(gradients) == 12 and [(r["profile"],r["risk"]) for r in gradients] == pairs
    indexed = {}
    for row in gradients:
        for name in ("grad", "analytic", "lr", "mean_path_score"):
            finite_vector(row[name], 8)
        for a,b,c,d in zip(row["grad"],row["analytic"],row["lr"],row["mean_path_score"]):
            near(a,b,2e-12,2e-11); near(c,b,2e-12,2e-11); near(d,0,2e-12,0)
        near(row["actual_value"],row["expected_value"],5e-13,0)
        if row["profile"] in ("minimum_budget", "one_segment"):
            assert row["grad"] == [0.0]*8
        indexed[(row["profile"],row["risk"])] = row
    directions = [[float(i == j) for i in range(8)] for j in range(8)]
    for values in fixture["gradient"]["dense_directions"]:
        d = list(map(float,values)); norm = math.sqrt(math.fsum(v*v for v in d))
        directions.append([v/norm for v in d])
    expected_keys = {(p,r,d,h) for p,r in pairs for d in range(10)
                     for h in ("1/100000", "3/1000000")}
    differences = groups[3]["results"]
    keys = [(r["profile"],r["risk"],r["direction"],r["h"]) for r in differences]
    assert len(differences) == 240 and len(set(keys)) == 240 and set(keys) == expected_keys
    for row in differences:
        grad = indexed[(row["profile"],row["risk"])]["analytic"]
        dot = math.fsum(a*b for a,b in zip(grad,directions[row["direction"]]))
        near(row["expected"],dot,2e-12,2e-11)
        near(row["actual"],row["expected"],2e-8,2e-6)
    observations = groups[4]["results"]
    assert len(observations) == 12 and [(r["profile"],r["risk"]) for r in observations] == pairs
    for row in observations:
        assert row["future_quality_not_in_law"] is True
        expected = next(p["expected_decisions"] > 1 for p in profiles if p["name"] == row["profile"])
        assert row["noncontiguous_checked"] is expected
    rejected = groups[5]["results"]
    assert len(rejected) == 27 and [r["case"] for r in rejected] == fixture["invalid_cases"]
    assert len({r["case"] for r in rejected}) == 27
    assert all(r["exception"] in ("TypeError","ValueError") and r["message"] for r in rejected)
    assert (result["full_gradient_cohorts"],result["finite_difference_pairs"],result["rejections"]) == (12,240,27)
    return dict(groups=6, positive_budget_profiles=6, worlds_per_profile=3, parameter_count=8,
        full_gradient_comparisons=12, central_difference_pairs=240, domain_rejections=27,
        source_entries=3, action_expectation_scope="fixed synthetic worlds",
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
        assert (args.out/args.manifest.name).read_bytes() == raw_manifest
        receipt["source_before"] = input_identities(manifest)
        python = args.venv/"bin/python"
        if args.phase == "install":
            if args.venv.exists():
                raise FileExistsError("installation requires a fresh venv")
            deadline = time.monotonic()+240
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
            outcome = command("finish_gate", [str(python), "-I", "-u", "-B", REFERENCE+"verify_finish_hazard.py",
                "--output", str(args.out/"result.json")], args.out, time.monotonic()+120, True)
            receipt["commands"].append(outcome)
            if not outcome["passed"]:
                raise RuntimeError("bounded FINISH child failed; no retry or budget change")
            observed = outcome["child_limits_observed"]
            assert observed["pid"] == outcome["pid"] and observed["python_optimization"] == 0
            assert observed["affinity"] == [outcome["requested_cpu"]] and observed["bounded_gate"] is True
            assert observed["address_space"] == [LIMITS["address_space_bytes"]]*2
            assert observed["cpu_seconds"] == [90, 100] and observed["core"] == [0, 0]
            receipt["result"] = identity((args.out/"result.json").read_bytes())
            receipt["validated_actual_counts"] = validate_result(read_json(args.out/"result.json"), manifest)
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
    write_json(receipt_path, receipt)
    print(json.dumps(dict(phase=args.phase, status=receipt["status"], receipt=str(receipt_path))))
    return 0 if receipt["status"] == "passed" else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["_child"]:
        execute_child(Path(sys.argv[2]), sys.argv[3:])
    else:
        raise SystemExit(main())
