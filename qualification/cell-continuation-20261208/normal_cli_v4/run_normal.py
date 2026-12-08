"""Five actual native CLI commands, create-only originals, no retry or adoption."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import time
import traceback

from validate_originals import cold_return, next_task, require, training

SOURCE_COMMIT = "ea53b42d2a323f399a8ac65b45a9e23bf3acd3e1"
CONFIG_SHA = "1d13b8e0d0ae4fbd8a9bbac6edf98b15fd1994b4c4d86a0769f6a1819dcc7bd3"
BINARY = Path("/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust/codex-rs/target/debug/hepta-learning-research")
GATE = Path("/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v7")


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def save(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        require(stream.write(raw) == len(raw), "complete create-only write")
        stream.flush()
        os.fsync(stream.fileno())


def directory_sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read_pinned(path, expected, cap):
    path = Path(path)
    require(not path.is_symlink() and path.is_file(), "ordinary regular pinned input: " + str(path))
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    require(len(raw) <= cap and hashlib.sha256(raw).hexdigest() == expected, "exact frozen bytes: " + str(path))
    return raw


def binary_identity(fd):
    value = os.fstat(fd)
    return [value.st_dev, value.st_ino, value.st_mode, value.st_size, value.st_mtime_ns, value.st_ctime_ns]


def run(root, name, request, commands, binary_fd, binary_pin):
    require(binary_identity(binary_fd) == binary_pin, "retained native executable metadata changed before command")
    raw = encode(request)
    request_path = root / (name + "-REQUEST.json")
    receipt = root / (name + "-RECEIPT.json")
    save(request_path, raw)
    command = [str(BINARY), str(request_path), hashlib.sha256(raw).hexdigest(), str(receipt)]
    intent = {"name": name, "argv": command, "request_bytes": len(raw), "request_sha256": hashlib.sha256(raw).hexdigest(), "retry_authorized": False}
    save(root / (name + "-INTENT.json"), encode(intent))
    directory_sync(root)
    began = time.perf_counter_ns()
    usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    archive_errors = []
    with (root / (name + "-STDOUT.bin")).open("xb") as stdout, (root / (name + "-STDERR.bin")).open("xb") as stderr:
        child = subprocess.Popen(command, executable=f"/proc/self/fd/{binary_fd}", pass_fds=(binary_fd,), stdout=stdout, stderr=stderr)
        commands.append({**intent, "pid": child.pid, "state": "STARTED_TERMINAL_NOT_YET_OBSERVED"})
        try:
            save(root / (name + "-STARTED.json"), encode(commands[-1]))
            directory_sync(root)
        except Exception as error:
            archive_errors.append({"phase": "STARTED archive", "error_type": type(error).__name__, "error": str(error)})
        # A failed STARTED archive must not abandon the already running child.
        code = child.wait()  # Rust commands are not killed or automatically retried.
        for stream in [stdout, stderr]:
            try:
                stream.flush()
                os.fsync(stream.fileno())
            except Exception as error:
                archive_errors.append({"phase": "original stream fsync", "error_type": type(error).__name__, "error": str(error)})
    usage1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    status = {"success": code == 0, "exit_code": code, "pid": child.pid, "wall_ns": time.perf_counter_ns() - began,
        "child_user_seconds": usage1.ru_utime - usage0.ru_utime, "child_system_seconds": usage1.ru_stime - usage0.ru_stime,
        "receipt_present": receipt.is_file(), "archive_errors": archive_errors, "retry_authorized": False}
    commands[-1].update({"state": "TERMINAL_OBSERVED", "status": status})
    try:
        save(root / (name + "-STATUS.json"), encode(status))
        directory_sync(root)
    except Exception as error:
        archive_errors.append({"phase": "terminal status archive", "error_type": type(error).__name__, "error": str(error)})
    # Supervisor stdout also retains the actual terminal even if local archive failed.
    print(json.dumps({"phase": name, **status}), flush=True)
    require(binary_identity(binary_fd) == binary_pin, "retained executable changed; original command return preserved")
    require(not archive_errors, "actual command completed but its original archive failed; no retry")
    require(code == 0, "actual " + name + " failed; all partial originals retained")
    value = json.loads(receipt.read_bytes())
    require(json.loads((root / (name + "-STDOUT.bin")).read_bytes()) == value, "original CLI stdout and receipt agree")
    require(value["request_sha256"] == hashlib.sha256(raw).hexdigest(), "actual returned request identity")
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--binary-sha256", required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    root, owned, commands, binary_fd = None, False, [], None
    try:
        raw = read_pinned(args.config, CONFIG_SHA, 65536)
        config = json.loads(raw)
        root = Path(config["output"])
        require(root.is_absolute() and not os.path.lexists(root), "absent fourth normal execution root")
        require(config["schema"] == "hepta.actual-normal-fresh-readout-source-session-next-task-experiment.v2", "new signed source-session protocol")
        require(config["program"]["directory"] == str(root / "software-task") and config["training"]["directory"] == str(root / "gradient") and config["next_program"]["directory"] == str(root / "software-next-task"), "fixed root roster")
        require(config["program"]["memory"] == {"mode": "initialize", "lifetime_ms": 600000} and config["next_program"]["memory"] == {"mode": "existing"}, "original Memory budgets")
        require(config["program"]["objective_sha256"] == config["next_program"]["objective_sha256"] and config["program"]["run_id"] != config["next_program"]["run_id"] and config["program"]["episode_id"] != config["next_program"]["episode_id"] and config["program"]["workload_sha256"] != config["next_program"]["workload_sha256"], "preselected task pair")
        gate = json.loads((GATE / "RESULT.json").read_bytes())
        require(gate["result"] == "TEST_PASS_POSTFIX_PENDING" and gate["intent"]["source_commit"] == SOURCE_COMMIT
            and gate["targeted_previous_failure"]["executed_tests"] == 1 and gate["targeted_previous_failure"]["returncode"] == 0
            and gate["core"]["executed_tests"] == 494 and gate["core"]["returncode"] == 0
            and gate["cli"]["executed_tests"] == 2 and gate["cli"]["returncode"] == 0
            and gate["source_unchanged"] and gate["old_source_unchanged"], "actual exact-source gate completed")
        postfix = json.loads((GATE / "POSTFIX-RESULT.json").read_bytes())
        require(postfix["compiled_source_commit"] == SOURCE_COMMIT and postfix["build"]["returncode"] == 0 and postfix["fix"]["returncode"] == 0 and postfix["fmt"]["returncode"] == 0 and postfix["tests_after_fix_or_fmt"] == 0 and postfix["actual_binary_unchanged"] is True, "completed original post-test build/fix/fmt phase")
        require(postfix["actual_binary_after_fix"]["sha256"] == args.binary_sha256, "actual built CLI pin")
        native_begin = time.perf_counter_ns()
        require(not BINARY.is_symlink(), "actual regular native binary")
        binary_fd = os.open(BINARY, os.O_RDONLY | os.O_NOFOLLOW)
        binary_pin = binary_identity(binary_fd)
        with os.fdopen(os.dup(binary_fd), "rb") as stream:
            binary = hashlib.file_digest(stream, "sha256").hexdigest()
        require(binary_identity(binary_fd) == binary_pin, "native executable changed while hashing")
        require(binary == args.binary_sha256, "whole actual CLI executable differs")
        native_hash_ns = time.perf_counter_ns() - native_begin
        process = config["process"]
        read_pinned(process["assets"], process["assets_sha256"], 1024 * 1024)
        read_pinned(process["basis"], process["basis_sha256"], 1024 * 1024)
        for relative, digest in process["source_pins"].items():
            require(not Path(relative).is_absolute() and ".." not in Path(relative).parts, "bounded original source path")
            read_pinned(Path(process["project_root"]) / relative, digest, 1024 * 1024)
        for task in [config["program"], config["next_program"]]:
            read_pinned(task["workload"], task["workload_sha256"], 1024 * 1024)
        root.mkdir(mode=0o700)
        owned = True
        save(root / "CONFIG.json", raw)
        save(root / "NATIVE-BINARY.json", encode({"path": str(BINARY), "bytes": BINARY.stat().st_size, "sha256": binary,
            "retained_fd_metadata": binary_pin, "execution": "same retained descriptor passed to every actual CLI child",
            "compiled_source_commit": SOURCE_COMMIT, "whole_hash_ns": native_hash_ns, "all_preflight_ns": time.perf_counter_ns() - started}))
        directory_sync(root)
        policy = {"maximum_anchor_age_ms": 900000, "maximum_wall_clock_skew_ms": 5000}
        context = {"data_directory": str(root / "owners-data"), "custody_directory": str(root / "owners-custody"), "clock_policy": policy}
        created = run(root, "CREATE", {**context, "schema": "hepta.research-learning-command.v1", "operation": "create", "namespace": config["namespace"],
            "purpose_sha256": hashlib.sha256(b"fresh actual software readout learning, signed Artifact, cold next-task shadow; DEV only").hexdigest(),
            "objective_sha256": config["program"]["objective_sha256"], "authority_lifetime_ms": 900000}, commands, binary_fd, binary_pin)
        context["expected_pin"] = created["external_pin"]
        original = run(root, "PROGRAM", {**context, "schema": "hepta.research-frozen-program-command.v1", "operation": "program", "process": process, "task": config["program"]}, commands, binary_fd, binary_pin)
        program = original["program"]["complete_result"]
        require(isinstance(program["actual_actor_goal_error"], bool) and program["research"]["status"] == "original_received", "actual first task Outcome reception")
        task = dict(config["training"])
        authored = root / "software-task/AUTHORED-READOUT-ROOT.bin"
        task.update({"authored_root": str(authored), "authored_root_sha256": hashlib.sha256(authored.read_bytes()).hexdigest(),
            "original_receptions": [{"path": str(root / "software-task/native-reception/ORIGINAL.bundle"), "sha256": program["research"]["bundle_sha256"]}],
            "objective_sha256": config["program"]["objective_sha256"]})
        trained = run(root, "TRAIN", {**context, "schema": "hepta.research-fresh-readout-command.v1", "operation": "train_publish_fresh_readout", "task": task}, commands, binary_fd, binary_pin)
        fit = training(trained, task)
        cold = run(root, "COLD", {"schema": "hepta.research-fresh-readout-command.v1", "operation": "recover_fresh_readout", "directory": str(root / "gradient"), "original_return_sha256": fit["original_return_sha256"]}, commands, binary_fd, binary_pin)
        measurements = cold_return(cold, fit)
        uses = (root / "gradient/REPLAY-USES.json").read_bytes()
        publication = fit["publication"]
        next_return = run(root, "NEXT-PROGRAM", {**context, "schema": "hepta.research-frozen-program-source-session-command.v2", "operation": "program_with_source_session_readout_shadow", "process": process, "task": config["next_program"],
            "shadow": {"payload_sha256": publication["payload_sha256"], "readout_sha256": publication["readout_sha256"], "full_manifest_sha256": publication["descendant"]["original_publication"]["manifest_sha256"], "native_dataset_sha256": fit["native_dataset_sha256"], "maximum_source_bytes": task["maximum_source_bytes"], "maximum_source_elapsed_micros": task["maximum_source_elapsed_micros"]},
            "source_session": {"session_id": "source-session:" + config["next_program"]["run_id"], "maximum_lifetime_seconds": 120}}, commands, binary_fd, binary_pin)
        next_program, shadow = next_task(next_return, config, fit, uses)
        costs = [json.loads((root / name / "FEATURE-COST.json").read_bytes()) for name in ["software-task", "software-next-task"]]
        require(all(value["actual_forwards"] == 2 for value in costs), "four total frozen Qwen forwards")
        result = {"schema": "hepta.actual-normal-direct-cli-current-shadow.v1", "status": "NATIVE_READOUT_CURRENT_SHADOW_MECHANISM_PASS", "compiled_source_commit": SOURCE_COMMIT,
            "commands": commands, "source_authorization": "new-signed-source-session", "normal_commands": 5, "actual_frozen_qwen_forwards": 4, "actual_selected_programs": 2,
            "actual_readout_gradient_steps": task["steps"], "feature_costs": costs, "measurements": measurements, "cold_original": cold["original"], "publication": publication,
            "actual_next_task_shadow": shadow, "actual_next_task_outcome": next_program["actual_actor_goal_error"], "whole_driver_wall_ns_before_result": time.perf_counter_ns() - started,
            "driver_cpu_ns_before_result": time.process_time_ns() - cpu, "encoder_weights_updated": False, "next_task_numerical_use": True, "learned_selector_used": False,
            "system_benefit_established": False, "independent_science_n": 0, "adoption": "NO_ADOPTION", "prior_failed_and_unknown_calls_preserved": True}
        save(root / "RESULT.json", encode(result))
        directory_sync(root)
        print(json.dumps({"phase": "COMPLETE", "status": result["status"], "actual_forwards": 4, "actual_steps": task["steps"], "adoption": "NO_ADOPTION"}), flush=True)
    except BaseException as error:
        failure = {"schema": "hepta.actual-normal-direct-cli-failure.v1", "compiled_source_commit": SOURCE_COMMIT, "owned_output": owned,
            "commands": commands, "error_type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc(),
            "whole_driver_wall_ns": time.perf_counter_ns() - started, "driver_cpu_ns": time.process_time_ns() - cpu,
            "missing_partial_work_is_unknown_not_zero": True, "automatic_retry": False, "independent_science_n": 0, "adoption": "NO_ADOPTION"}
        print(json.dumps(failure), flush=True)
        if owned:
            save(root / "FAILURE.json", encode(failure))
            directory_sync(root)
        raise
    finally:
        if binary_fd is not None:
            os.close(binary_fd)


if __name__ == "__main__":
    main()
