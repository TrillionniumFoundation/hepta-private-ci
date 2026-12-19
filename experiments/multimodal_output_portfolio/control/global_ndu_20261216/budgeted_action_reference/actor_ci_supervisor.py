"""Prospective stdlib supervisor: fixed installation and bounded actor gate."""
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

ACTOR = "experiments/multimodal_output_portfolio/control/global_ndu_20261216/budgeted_action_reference/"
CONTROL = "experiments/multimodal_output_portfolio/control/"
LOCK = CONTROL+"renewal/torch_adapter_20261216/requirements_cpu.lock"
LIMITS = {"cpu_affinity_count": 1, "address_space_bytes": 4*1024**3,
          "cpu_soft_seconds": 90, "cpu_hard_seconds": 100, "wall_seconds": 120,
          "core_bytes": 0, "cleanup_wait_seconds": 5}
THREADS = {key: "1" for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")}
STAGES = ["replay {}", 'replay {"budget": 20}', 'replay {"horizon": 0}', 'replay {"budget": 4}',
          "supplied bases default_two_paths", "supplied bases horizon_only_text_path",
          "static STOP comparison", "domain and first-order rejections"]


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
    write_json(Path(config["limits_path"]), dict(pid=os.getpid(), affinity=sorted(os.sched_getaffinity(0)),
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
    assert result["status"] == "passed" and result["source_unchanged"] is True
    assert result["source_before"] == result["source_after"]
    for name, observed in result["source_before"].items():
        repo_name = ACTOR+name if "/" not in name else CONTROL+name
        assert observed == manifest["files"][repo_name]
    assert len(result["source_before"]) == 11
    assert (result["python"], result["numpy"], result["torch"]) == ("3.12.16", "2.4.6", "2.14.1+cpu")
    assert result["threads"] == 1 and result["training_updates"] == result["rng_draw_calls"] == 0
    for name in ("scientific_trial", "iid_expectation_validation", "uniform_numeric_error_bound", "gpu_requested"):
        assert result[name] is False
    assert result["root_center"] == 0 and result["etas"] == [0.0, 0.7, 3.0]
    assert result["fd_steps"] == [1e-5, 5e-6]
    assert result["predeclared_counts"] == dict(replay_histories=8, separate_profiles=4, supplied_base_profiles=2, rejections=46)
    finite_vector(result["parameters"], 147)
    assert result["parameters"] == [(((17*i+11)%53)-26)/1000 for i in range(147)]
    stages = result["stages"]
    assert len(stages) == 8 and [stage["name"] for stage in stages] == STAGES
    assert all(stage["status"] == "passed" for stage in stages)
    cohorts = [
        ["voluntary_stop", "text_then_stop", "three_text_budget_forced", "audio_image_budget_forced", "video_then_stop"],
        ["four_text_horizon_only"], ["zero_horizon"], ["initialization_and_decoder_only_budget"]]
    profiles = [(14, 4), (20, 4), (14, 0), (4, 4)]
    vjps, differences, trajectories = 0, 0, 0
    for stage, names, expected_profile in zip(stages[:4], cohorts, profiles):
        metrics = stage["metrics"]
        assert metrics["names"] == names and metrics["center"] == 0
        trace = metrics["trace"]
        assert (trace["profile"]["budget"], trace["profile"]["horizon"]) == expected_profile
        assert trace["mode"] == "fixed_history_replay"
        assert len(trace["trajectories"]) == len(names)
        trajectories += len(names)
        directions = metrics["directions"]
        assert len(directions) == 3
        for j, direction in enumerate(directions):
            finite_vector(direction, 147)
            expected_signs = [1 if j == 0 else (-1)**(i if j == 1 else i.bit_count()) for i in range(147)]
            for x, sign in zip(direction, expected_signs):
                near(x, sign/math.sqrt(147), 2e-15, 0)
                assert x != 0
        assert [row["eta"] for row in metrics["utility_checks"]] == [0.0, 0.7, 3.0]
        for row in metrics["utility_checks"]:
            finite_vector(row["gradient"], 147); finite_vector(row["independent_gradient"], 147)
            for a, b in zip(row["gradient"], row["independent_gradient"]):
                near(a, b, 2e-11, 2e-9)
            vjps += 1
            fd = row["lr_differences"]
            assert len(fd) == 6 and [x["step"] for x in fd] == [1e-5, 5e-6]*3
            for j, observation in enumerate(fd):
                dot = math.fsum(a*b for a, b in zip(row["gradient"], directions[j//2]))
                near(observation["vjp"], dot, 2e-11, 2e-9)
                near(observation["finite_difference"], observation["vjp"], 3e-6, 3e-4)
                near(observation["absolute_error"], abs(observation["finite_difference"]-observation["vjp"]), 1e-15, 1e-12)
                differences += 1
    assert (trajectories, vjps, differences) == (8, 12, 72)
    n0 = stages[0]["metrics"]["n0_partial_check"]
    assert n0["direct_barrier_partial"] == 0 and abs(n0["full_barrier_partial"]) > 1e-10
    near(n0["full_barrier_partial"], n0["independent_chain"], 2e-11, 2e-9)
    for stage, name in zip(stages[4:6], ("default_two_paths", "horizon_only_text_path")):
        metrics = stage["metrics"]
        assert metrics["name"] == name and [x["eta"] for x in metrics["comparisons"]] == [0.0, 0.7, 3.0]
        assert all(math.isfinite(x["gradient_error"]) and x["gradient_error"] >= 0 for x in metrics["comparisons"])
    static = stages[6]["metrics"]
    near(static["raw_reward_difference"], static["policy_fee"], 2e-11, 2e-9)
    assert static["raw_reward_difference"] > 0
    assert [x["eta"] for x in static["checks"]] == [0.0, 0.7, 3.0]
    for row in static["checks"]:
        for name in ("raw_static_jacobian", "raw_learned_jacobian", "static_gradient", "learned_gradient"):
            finite_vector(row[name], 147)
        assert row["full_law_gradient_difference"] > 1e-10
        if row["eta"] > 0:
            assert row["transformed_path_difference"] > 1e-12
    rejected = stages[7]["metrics"]
    assert rejected["count"] == len(rejected["rejections"]) == 46
    assert len({row["name"] for row in rejected["rejections"]}) == 46
    higher = [row for row in rejected["rejections"] if row["name"].startswith("create_graph ")]
    assert {row["name"] for row in higher} == {"create_graph density", "create_graph utility"}
    assert all(row["exception"] == "RuntimeError" and "first-order" in row["message"] for row in higher)
    assert all(row["exception"] in {"ValueError", "TypeError", "ArithmeticError"} for row in rejected["rejections"] if row not in higher)
    return dict(stages=8, replay_histories=trajectories, full_147_vjps=vjps, lr_central_difference_pairs=differences,
                supplied_base_profiles=2, domain_rejections=44, higher_order_rejections=2,
                source_entries=11, scope_verified=True, scientific_quality_verified=False)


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
            outcome = command("actor_gate", [str(python), "-I", "-u", "-B", ACTOR+"verify_budgeted_actor.py",
                "--output", str(args.out/"result.json")], args.out, time.monotonic()+120, True)
            receipt["commands"].append(outcome)
            if not outcome["passed"]:
                raise RuntimeError("bounded actor child failed; no retry or budget change")
            observed = outcome["child_limits_observed"]
            assert observed["pid"] == outcome["pid"]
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
