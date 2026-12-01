"""One source-bound compile and one process containing three fixed public controls.

Reuse the original single-child owner unchanged. The separate leaf_exec.py narrows
each compiler/control leaf to 512 MiB before exec; this wrapper remains within the
original owner 2-GiB address-space envelope. No model, private input or provider.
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
    write(output / "EXECUTION_CLAIM.json", dict(schema="hepta-bundle-planner-ci-single-claim-v1",
        protocol_sha256=protocol_sha, unix_time=time.time(), no_retry=True))
    result = dict(schema="hepta-bundle-planner-ci-result-v1", status="FAILED", stages=[],
        protocol_sha256=protocol_sha, original_python_science_calls=0,
        private_inputs=0, source_authenticated=False, cleanup_certain=True,
        new_public_control_processes_attempted=0, archive=None)
    waited_cpu = 0.0
    protocol = None
    try:
        raw_protocol = Path(protocol_path).read_bytes()
        if hashlib.sha256(raw_protocol).hexdigest() != protocol_sha:
            raise ValueError("whole frozen Rust protocol")
        protocol = json.loads(raw_protocol)
        if protocol["status"] != "FROZEN_FOR_ONE_CI_BUNDLE_QUALIFICATION":
            raise ValueError("Rust study remains DRAFT")
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("declared official Linux x86_64 runner")
        if shutil.disk_usage(output).free < protocol["free_bytes_required"]:
            raise OSError("unchanged fixed free-space gate")
        source_dir = output / "SOURCE"; source_dir.mkdir()
        def authenticate(copy=False):
            for name, expected in protocol["source_files"].items():
                rel = Path(name)
                if rel.is_absolute() or ".." in rel.parts or str(rel) != name:
                    raise ValueError("normalized relative source closure")
                raw = (here / name).read_bytes()
                if pin(raw) != expected:
                    raise ValueError("source whole pin: " + name)
                if copy:
                    (source_dir / name).parent.mkdir(parents=True, exist_ok=True)
                    with (source_dir / name).open("xb") as stream:
                        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        authenticate(True)
        with (source_dir / "PROTOCOL.json").open("xb") as stream:
            stream.write(raw_protocol); stream.flush(); os.fsync(stream.fileno())
        result["source_authenticated"] = True
        spec = importlib.util.spec_from_file_location("original_single_child_owner", here / "owned_process.py")
        owner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(owner)
        # Literal source-authenticated path from the completed official run.
        # No caller/environment-selected toolchain, shim, installation or fallback.
        rustc_path = Path("/home/runner/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin/rustc")
        if not rustc_path.is_file():
            raise ValueError("fixed already-installed stable rustc unavailable; no shim/install fallback")
        rustc = str(rustc_path.resolve())
        result["rustc_command"] = rustc
        result["runner"] = dict(python=sys.version, platform=platform.platform(),
            affinity=sorted(os.sched_getaffinity(0)),
            rustc_command_file=pin(Path(rustc).read_bytes()),
            direct_installed_toolchain="stable-x86_64-unknown-linux-gnu", rustup_shim_called=False,
            automatic_toolchain_install_requested=False)
        compiler_identity = protocol["execution_plan"]["compiler_admission"]
        if (rustc != compiler_identity["command"]
                or result["runner"]["rustc_command_file"] != compiler_identity["command_file"]):
            raise ValueError("predeclared direct compiler path and whole executable identity")
        def stage(name, argv, wall, cpu):
            nonlocal waited_cpu
            if time.monotonic() - START > 40:
                raise TimeoutError("40-second inner chain acceptance")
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
        limiter = str(here / "leaf_exec.py")
        stage("COMPILER_VERSION", [sys.executable, "-B", limiter, "compiler", rustc, "--version", "--verbose"], 5, (3, 4))
        version = (output / "COMPILER_VERSION" / "STDOUT.log").read_bytes()
        result["compiler_version_stdout"] = pin(version)
        if len(version) > 16384 or result["compiler_version_stdout"] != compiler_identity["version_stdout"]:
            raise ValueError("complete predeclared compiler version identity")
        binary = output / "bundle_controls"
        stage("COMPILE", [sys.executable, "-B", limiter, "compiler", rustc,
            "--edition=2021", "-C", "opt-level=0", "-C", "debuginfo=0",
            "-C", "codegen-units=1", "-C", "overflow-checks=yes",
            str(here / "src" / "controls.rs"), "-o", str(binary)], 30, (20, 22))
        authenticate()
        info = binary.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 16 << 20:
            raise ValueError("compiled regular binary bound")
        result["compiled_binary"] = pin(binary.read_bytes())
        result["new_public_control_processes_attempted"] = 1
        stage("CONTROLS", [sys.executable, "-B", limiter, "controls", str(binary)], 8, (5, 7))
        stdout = (output / "CONTROLS" / "STDOUT.log").read_bytes()
        stderr = (output / "CONTROLS" / "STDERR.log").read_bytes()
        if len(stdout) > 262144 or len(stderr) > 262144:
            raise ValueError("complete public mechanism output bound")
        lines = stdout.decode("utf-8").splitlines()
        expected = [
            "CONTROL complementarity_and_retention PASS",
            "CONTROL frozen_input_and_budget_gates PASS",
            "CONTROL compensation_and_unknown PASS",
        ]
        observed = [line for line in lines if line.startswith("CONTROL ")]
        summary = "SUMMARY controls=3 failed=0 production_adoption=false private_models=0"
        result["control_stdout"] = pin(stdout)
        result["control_stderr"] = pin(stderr)
        result["observed_control_records"] = observed
        result["observed_summary_records"] = [line for line in lines if line.startswith("SUMMARY ")]
        if observed != expected or not lines or lines[-1] != summary or stderr:
            raise ValueError("complete fixed three-control results required")
        if result["observed_summary_records"] != [summary]:
            raise ValueError("single fixed summary")
        result["declared_census_when_all_checks_pass"] = protocol["planned_if_all_sites_reached"]
        result["census_is_source_derived_not_exhaustive_instruction_count"] = True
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
                or result["whole_cpu_seconds_before_write"] > 27
                or result["whole_wall_seconds_before_write"] > 40):
            result["status"] = "FAILED"
        write(output / "RESULT.json", result)
    archive = None
    pack_error = None
    try:
        if result["cleanup_certain"]:
            # Only after every spawned stage is fully reaped and ECHILD is established.
            members = owner.inventory(output)
            manifest = {str(p.relative_to(output)):pin(p.read_bytes()) for p in members}
            if sum(value["bytes"] for value in manifest.values()) > 16 << 20:
                raise ValueError("sixteen-MiB original artifact closure")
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
            if archive["bytes"] > 16 << 20:
                raise ValueError("sixteen-MiB complete archive")
    except BaseException:
        pack_error = traceback.format_exc()
        write(output / "PACK_ERROR.json", dict(error=pack_error))
    final = dict(schema="hepta-bundle-planner-ci-final-v1", scientific_status=result["status"],
        cleanup_certain=result["cleanup_certain"], archive=archive, pack_error=pack_error,
        owner_self_cpu_seconds=time.process_time()-CPU_START,
        waited_child_cpu_seconds=waited_cpu if result["cleanup_certain"] else None,
        wall_seconds=time.monotonic()-START, final_write_and_interpreter_tail_unmeasured=True)
    final["whole_cpu_seconds"] = final["owner_self_cpu_seconds"]+waited_cpu if result["cleanup_certain"] else None
    final["qualified"] = (result["status"]=="COMPLETE" and result["cleanup_certain"]
        and archive is not None and pack_error is None and final["whole_cpu_seconds"]<=27 and final["wall_seconds"]<=40)
    write(output / "CI_FINAL.json", final)
    print("HEPTA_CI_RESULT " + base64.b64encode((output / "RESULT.json").read_bytes()).decode(), flush=True)
    print("HEPTA_CI_FINAL " + base64.b64encode((output / "CI_FINAL.json").read_bytes()).decode(), flush=True)
    print(json.dumps(final, sort_keys=True), flush=True)
    return 0 if final["qualified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
