"""One official compile plus three public coupled-DAG controls, with waited costs.

This file authenticates sources, owns subprocesses, and retains all failure prefixes.
It does not read a model, infer uncertainty bounds, or run the previous event study or the predecessor's four-test module.
"""
import time
START, CPU_START = time.monotonic(), time.process_time()
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import stat
import sys
import traceback
import zipfile


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write(path, value):
    raw = encoded(value)
    if len(raw) > 1 << 20:
        raise ValueError("one-MiB owner receipt")
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return pin(raw)


def main():
    protocol_path, protocol_sha = sys.argv[1:]
    here = Path(__file__).resolve().parent
    output = here / "OUTPUT"
    output.mkdir(mode=0o700)
    write(output / "EXECUTION_CLAIM.json", dict(schema="hepta-coupled-dag-rust-ci-single-claim-v1",
        protocol_sha256=protocol_sha, unix_time=time.time(), no_retry=True))
    result = dict(schema="hepta-coupled-dag-rust-ci-result-v1", status="FAILED", stages=[],
        protocol_sha256=protocol_sha, original_model_calls=0,
        private_inputs=0, source_authenticated=False, cleanup_certain=True,
        new_public_control_processes_attempted=0, archive=None)
    waited_cpu = 0.0
    protocol = None
    try:
        raw_protocol = Path(protocol_path).read_bytes()
        if hashlib.sha256(raw_protocol).hexdigest() != protocol_sha:
            raise ValueError("whole frozen Rust protocol")
        protocol = json.loads(raw_protocol)
        if protocol["status"] != "FROZEN_FOR_ONE_CI_CONTROL_RUN":
            raise ValueError("Rust study remains DRAFT")
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("declared official Linux x86_64 runner")
        if shutil.disk_usage(output).free < protocol["free_bytes_required"]:
            raise OSError("unchanged fixed free-space gate")
        source_dir = output / "SOURCE"; source_dir.mkdir()
        def authenticate(copy=False):
            for name, expected in protocol["source_files"].items():
                if Path(name).name != name:
                    raise ValueError("flat source closure")
                raw = (here / name).read_bytes()
                if pin(raw) != expected:
                    raise ValueError("source whole pin: " + name)
                if copy:
                    with (source_dir / name).open("xb") as stream:
                        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        authenticate(True)
        with (source_dir / "PROTOCOL.json").open("xb") as stream:
            stream.write(raw_protocol); stream.flush(); os.fsync(stream.fileno())
        result["source_authenticated"] = True
        spec = importlib.util.spec_from_file_location("original_single_child_owner", here / "owned_process.py")
        owner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(owner)
        rustup_root = Path(os.environ.get("RUSTUP_HOME", str(Path.home() / ".rustup")))
        rustc_path = rustup_root / "toolchains" / "stable-x86_64-unknown-linux-gnu" / "bin" / "rustc"
        if not rustc_path.is_file():
            raise ValueError("fixed already-installed stable rustc unavailable; no shim/install fallback")
        rustc = str(rustc_path.resolve())
        result["rustc_command"] = rustc
        result["runner"] = dict(python=sys.version, platform=platform.platform(),
            affinity=sorted(os.sched_getaffinity(0)),
            rustc_command_file=pin(Path(rustc).read_bytes()),
            direct_installed_toolchain="stable-x86_64-unknown-linux-gnu", rustup_shim_called=False,
            automatic_toolchain_install_requested=False)
        def stage(name, argv, wall, cpu):
            nonlocal waited_cpu
            if time.monotonic() - START > 75:
                raise TimeoutError("75-second complete CI owner acceptance")
            write(output / ("STAGE_REQUEST_" + name + ".json"), dict(name=name, argv=argv,
                wall_seconds=wall, cpu_rlimit=list(cpu), cleanup_seconds=3))
            try:
                observed = owner.supervise(argv, output / name, wall, child_cpu=cpu, cleanup_seconds=3)
            except BaseException:
                result["cleanup_certain"] = False
                raise
            result["stages"].append(dict(name=name, process=observed))
            if observed["cleanup_certain"]:
                for filename in ("STDOUT.log", "STDERR.log", "PROCESS_RESULT.json"):
                    with (output / name / filename).open("rb") as stream:
                        prefix = stream.read(262145)
                    complete = len(prefix) <= 262144
                    raw = prefix[:262144]
                    print("HEPTA_CLOSED_STAGE " + json.dumps(dict(stage=name, file=filename,
                        complete=complete, observed=pin(raw), base64=base64.b64encode(raw).decode()),
                        sort_keys=True), flush=True)
            if not observed["cleanup_certain"]:
                result["cleanup_certain"] = False
            if observed["scientific_cpu_seconds"] is not None:
                waited_cpu += observed["scientific_cpu_seconds"]
            if not (observed["cleanup_certain"] and not observed["unexpected_descendants"]
                    and observed["child_exit_code"] == 0 and not observed["timed_out"]):
                raise RuntimeError("stage did not cleanly complete: " + name)
            return observed
        stage("COMPILER_VERSION", [rustc, "--version", "--verbose"], 10, (5, 7))
        version = (output / "COMPILER_VERSION" / "STDOUT.log").read_bytes()
        if len(version) > 16384 or not version.startswith(b"rustc "):
            raise ValueError("bounded actual compiler identity")
        result["compiler_version_stdout"] = pin(version)
        binary = output / "controls"
        stage("COMPILE", [rustc, "--edition=2021", "--test", "-C", "opt-level=2", "-C", "debuginfo=0",
            "-C", "codegen-units=1", "-C", "overflow-checks=yes", str(here / "lib.rs"), "-o", str(binary)], 45, (30, 35))
        authenticate()
        info = binary.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 16 << 20:
            raise ValueError("compiled regular binary bound")
        result["compiled_binary"] = pin(binary.read_bytes())
        result["new_public_control_processes_attempted"] = 1
        stage("CONTROLS", [str(binary), "--test-threads=1", "--nocapture"], 8, (5, 7))
        stdout = (output / "CONTROLS" / "STDOUT.log").read_bytes()
        stderr = (output / "CONTROLS" / "STDERR.log").read_bytes()
        if len(stdout) > 262144 or len(stderr) > 262144:
            raise ValueError("complete public control output bound")
        expected = [
            "strict_shared_reward_cancellation_against_independent_corners",
            "negative_cross_zero_and_different_action_boundaries",
            "new_pass_budget_upper_overflow_and_return_prefixes",
        ]
        records = []
        for line in stderr.splitlines():
            if line.startswith(b"HEPTA_COUPLED_CONTROL "):
                records.append(json.loads(line[len(b"HEPTA_COUPLED_CONTROL "):]))
        result["returned_public_control_records"] = records
        if (len(records) != 3 or sorted(x["name"] for x in records) != sorted(expected)
                or any(x["status"] != "PASS" for x in records)):
            raise ValueError("three complete named public controls")
        if b"test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;" not in stdout:
            raise ValueError("complete original Rust harness success")
        result["control_stdout"] = pin(stdout)
        result["control_stderr"] = pin(stderr)
        if (sum(x["coupled_api_attempts"] for x in records) != 9
                or sum(x["original_guard_calls"] for x in records) != 8):
            raise ValueError("complete actual new-attempt and original-guard counts")
        result["work"] = dict(public_control_tests=3, control_processes=1,
            coupled_api_attempts=sum(x["coupled_api_attempts"] for x in records),
            original_guard_calls_in_new_fixtures=sum(x["original_guard_calls"] for x in records),
            predecessor_four_control_tests_reexecuted=0,
            uncertainty_estimation_calls=0, original_checkpoint_reads=0,
            model_forward_calls=0, neural_gradient_calls=0, fresh_worlds=0,
            event_mechanism_reexecutions=0)
        authenticate()
        result["status"] = "COMPLETE"
    except BaseException:
        result["status"] = "FAILED"
        result["error"] = traceback.format_exc()
    finally:
        result["owner_self_cpu_seconds_before_write"] = time.process_time() - CPU_START
        result["waited_child_cpu_prefix_seconds"] = waited_cpu
        result["whole_cpu_seconds_before_write"] = result["owner_self_cpu_seconds_before_write"] + waited_cpu if result["cleanup_certain"] else None
        result["whole_wall_seconds_before_write"] = time.monotonic() - START
        result["costs_nested_not_added"] = True
        result["final_write_pack_and_interpreter_tail_excluded_here"] = True
        if (result["whole_cpu_seconds_before_write"] is None
                or result["whole_cpu_seconds_before_write"] > 45
                or result["whole_wall_seconds_before_write"] > 75):
            result["status"] = "FAILED"
        write(output / "RESULT.json", result)
    archive = None
    pack_error = None
    try:
        if result["cleanup_certain"]:
            # Only after every spawned stage is fully reaped and ECHILD is established.
            members = owner.inventory(output)
            manifest = {str(p.relative_to(output)):pin(p.read_bytes()) for p in members}
            archive_path = output / "RESULTS.zip"
            with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED) as z:
                for path in members: z.write(path, str(path.relative_to(output)))
                z.writestr("ARTIFACT_MEMBERS.json", encoded(manifest))
            with zipfile.ZipFile(archive_path) as z:
                if z.testzip() is not None or set(z.namelist()) != set(manifest)|{"ARTIFACT_MEMBERS.json"}:
                    raise ValueError("complete owned archive membership")
                for name, expected in manifest.items():
                    if pin(z.read(name)) != expected:
                        raise ValueError("whole archived member")
            archive = pin(archive_path.read_bytes())
    except BaseException:
        pack_error = traceback.format_exc()
        write(output / "PACK_ERROR.json", dict(error=pack_error))
    final = dict(schema="hepta-coupled-dag-rust-ci-final-v1", scientific_status=result["status"],
        cleanup_certain=result["cleanup_certain"], archive=archive, pack_error=pack_error,
        owner_self_cpu_seconds=time.process_time()-CPU_START,
        waited_child_cpu_seconds=waited_cpu if result["cleanup_certain"] else None,
        wall_seconds=time.monotonic()-START, final_write_and_interpreter_tail_unmeasured=True)
    final["whole_cpu_seconds"] = final["owner_self_cpu_seconds"]+waited_cpu if result["cleanup_certain"] else None
    final["qualified"] = (result["status"]=="COMPLETE" and result["cleanup_certain"]
        and archive is not None and pack_error is None and final["whole_cpu_seconds"]<=45 and final["wall_seconds"]<=75)
    write(output / "CI_FINAL.json", final)
    print("HEPTA_CI_RESULT " + base64.b64encode((output / "RESULT.json").read_bytes()).decode(), flush=True)
    print("HEPTA_CI_FINAL " + base64.b64encode((output / "CI_FINAL.json").read_bytes()).decode(), flush=True)
    print(json.dumps(final, sort_keys=True), flush=True)
    return 0 if final["qualified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
