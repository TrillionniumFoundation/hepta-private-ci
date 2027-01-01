"""Bounded R2 compiler gate; never loads or executes the emitted candidate."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def write_new(path, raw):
    if not isinstance(raw, bytes):
        raw = json.dumps(raw, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(raw), "sha256": sha(raw)}


def inventory(root):
    rows = []
    def add(path):
        is_link = path.is_symlink()
        raw = os.fsencode(os.readlink(path)) if is_link else path.read_bytes()
        rows.append({"path": str(path.relative_to(root)), "bytes": len(raw),
                     "sha256": sha(raw), "symlink": is_link,
                     "mode": stat.S_IMODE(path.lstat().st_mode)})

    for directory, directories, files in os.walk(root):
        directories[:] = sorted(name for name in directories if name != ".git")
        for name in directories:
            path = Path(directory) / name
            if path.is_symlink():
                add(path)
        for name in sorted(files):
            if name == ".git":
                continue
            add(Path(directory) / name)
    return sorted(rows, key=lambda row: row["path"])


def main():
    manifest_path, output = map(Path, sys.argv[1:])
    manifest_raw = manifest_path.read_bytes()
    manifest = json.loads(manifest_raw)
    output.mkdir(exist_ok=False)
    started = time.monotonic()
    trace = []
    commands = []
    phase = "guards"
    counts = {}
    base = Path(manifest["base"])
    candidate = Path(manifest["candidate"])

    def deadline(signum=None, frame=None):
        if signum is not None or time.monotonic() - started >= 150:
            raise TimeoutError("150 second compiler gate deadline")

    def audit_profile(frame, event, arg):
        name = frame.f_code.co_name
        expected = {
            "assemble_program": "hia_agent_assembly.py",
            "verify_program": "hia_program.py",
            "emit_program_machine": "hia_program_native.py",
            "compile_program_machine": "hia_program_native.py",
        }
        if name not in expected or frame.f_code.co_filename != str(candidate / "hepta" / expected[name]):
            return
        if event == "call" or event == "return" and arg is not None:
            if len(trace) >= 512:
                raise RuntimeError("bounded API trace exhausted")
            kind = "entry" if event == "call" else "successful_return"
            key = phase + ":" + name + ":" + kind
            counts[key] = counts.get(key, 0) + 1
            trace.append({"phase": phase, "api": name, "event": kind})

    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, 150)
    resource.setrlimit(resource.RLIMIT_CPU, (120, 130))
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
                and sys.flags.optimize == 0):
            raise RuntimeError("gate requires isolated, no-site, no-bytecode, non-optimized Python")
        hepta_selectors = sorted(key for key, value in os.environ.items()
                                 if key.startswith("HEPTA_") and value
                                 and key != "HEPTA_RUNTIME_JOB_ID")
        if hepta_selectors:
            raise RuntimeError("nonempty HEPTA environment selectors: " + ",".join(hepta_selectors))
        assert sha(Path(__file__).read_bytes()) == manifest["runner_sha256"]
        assert inventory(base) == manifest["base_files"]
        assert inventory(candidate) == manifest["candidate_files"]
        assert sha(Path(sys.executable).resolve().read_bytes()) == manifest["python_sha256"]
        assert sha(Path("/usr/bin/ld").resolve().read_bytes()) == manifest["linker_sha256"]
        write_new(output / "INPUT_IDENTITY.json", {
            "manifest_sha256": sha(manifest_raw), "compiler_ref": manifest["compiler_ref"],
            "python": sys.version, "python_sha256": manifest["python_sha256"],
            "linker_sha256": manifest["linker_sha256"],
            "base_files": len(manifest["base_files"]),
            "candidate_files": len(manifest["candidate_files"]),
            "nonempty_hepta_environment_selectors": hepta_selectors,
            "runtime_supervisor_job_id": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "main_python_flags": {"isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
                                  "no_user_site": sys.flags.no_user_site, "optimize": sys.flags.optimize,
                                  "dont_write_bytecode": sys.dont_write_bytecode},
            "linker_guard_python_flags": ["-B", "-E", "-s"],
        })
        sys.path.insert(0, str(candidate))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program import verify_program
        from hepta.hia_program_native import compile_program_machine, emit_program_machine
        from hepta import hia_binary64_gaussian_pairwise as profile
        assert profile.SELECTION == "gaussian33-pairwise-rne-r2"
        sys.setprofile(audit_profile)
        phase = "r1_negative_control"
        raw_r1 = Path(manifest["r1_source"]).read_bytes()
        assert sha(raw_r1) == "23044f6892a52839f698a848b07a6e490e63433667003d37b284b381a537c1f5"
        try:
            assemble_program(raw_r1, source_name="retained-r1.hepta")
        except Exception as error:
            assert type(error).__name__ == "HIAAssemblyRejected"
            assert "line 518: expected typed instruction or explicit terminator" in str(error)
            write_new(output / "R1_NEGATIVE_CONTROL.json", {"type": type(error).__name__, "message": str(error)})
        else:
            raise AssertionError("retained R1 unexpectedly assembled")
        phase = "r2"
        source = (candidate / "hepta/hia_binary64_gaussian_pairwise_reference.hepta").read_bytes()
        assert sha(source) == profile.REFERENCE_SHA256 == manifest["r2_source_sha256"]
        checked = assemble_program(source, source_name="gaussian-r2.hepta")
        write_new(output / "ASSEMBLY_RETURNED.json", {"core_sha256": checked.sha256})
        verified = verify_program(checked)
        assert verified.canonical_bytes == checked.canonical_bytes
        write_new(output / "core.json", verified.canonical_bytes)
        write_new(output / "CORE_VERIFIED.json", {
            "core_sha256": verified.sha256,
            "functions": len(verified.as_dict()["functions"]),
            "blocks": sum(len(fn["blocks"]) for fn in verified.as_dict()["functions"]),
        })
        deadline()
        image = emit_program_machine(verified, foreign_buffer_exports=profile.BUFFER_EXPORTS,
                                     binary64_sse2=profile.SELECTION)
        write_new(output / "program.o", image.object_bytes)
        write_new(output / "machine_text.bin", image.text_bytes)
        report = compile_program_machine(
            image, program=verified, output=output / "program.so", kind="shared", linker="/usr/bin/ld",
            command_log=commands, parent_death_guard=True,
            timeout_seconds=min(60, 150 - (time.monotonic() - started)), binary64_sse2=profile.SELECTION,
        )
        sys.setprofile(None)
        assert report["ok"] is True and report["status"] == "native_emitted_not_executed"
        assert report["profile"] == profile.PROFILE
        assert report["core_sha256"] == verified.sha256
        assert report["object_sha256"] == sha(image.object_bytes)
        assert report["machine_text_sha256"] == sha(image.text_bytes)
        assert report["exports"] == [name for name, _ in profile.BUFFER_EXPORTS]
        assert report["foreign_buffer_exports"] == [list(pair) for pair in profile.BUFFER_EXPORTS]
        assert report["parent_death_guarded_linker"] is True
        assert report["toolchain"]["sha256"] == manifest["linker_sha256"]
        assert report["artifact_bytes"] == (output / "program.so").stat().st_size
        assert len(commands) == 2 and all(row["returncode"] == 0 and row["status"] == "completed"
                                           for row in commands)
        assert all(row["process_guard"]["profile"] == "linux-pdeathsig-sigkill-exec-v1"
                   and row["process_guard"]["sha256"] == sha(
                       (candidate / "hepta/hia_agent_exec.py").read_bytes()) for row in commands)
        assert counts["r2:emit_program_machine:successful_return"] == 2
        assert counts["r2:compile_program_machine:successful_return"] == 1
        assert sha((output / "program.so").read_bytes()) == report["artifact_sha256"]
        assert inventory(base) == manifest["base_files"]
        assert inventory(candidate) == manifest["candidate_files"]
        assert sha(Path(sys.executable).resolve().read_bytes()) == manifest["python_sha256"]
        assert sha(Path("/usr/bin/ld").resolve().read_bytes()) == manifest["linker_sha256"]
        write_new(output / "BUILD.json", report)
        write_new(output / "CALL_TRACE.json", trace)
        write_new(output / "COMMANDS.private.json", commands)
        result = {
            "schema": "hepta.gaussian-r2.compiler-only.actual.v1", "gate_checks_passed": True,
            "outer_acceptance": "requires durable exit 0, complete CLOSED.json and no FAILURE.json",
            "compiler_ref": manifest["compiler_ref"], "source_sha256": profile.REFERENCE_SHA256,
            "counts": counts, "linker_processes": len(commands),
            "source_before_after_equal": True, "python_and_linker_before_after_equal": True,
            "artifact_sha256": report["artifact_sha256"], "artifact_bytes": report["artifact_bytes"],
            "vm": 0, "native_execution": 0, "model": 0, "evaluate": 0, "adopt": 0, "owner": 0,
            "automatic_retries": 0, "wall_through_checks_seconds": time.monotonic() - started,
            "runtime_scope": "fixed interpreter and linker plus complete source namespaces; not a closed OS proof",
        }
        write_new(output / "RESULT.json", result)
        closed = [{"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                  for p in sorted(output.iterdir()) if p.is_file()]
        assert sum(row["bytes"] for row in closed) <= 32 << 20
        write_new(output / "CLOSED.json", {"schema": "hepta.gaussian-r2.output-manifest.v1", "files": closed})
        fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        deadline()
        signal.setitimer(signal.ITIMER_REAL, 0)
        print(json.dumps(result, sort_keys=True))
        return 0
    except BaseException as error:
        sys.setprofile(None)
        signal.setitimer(signal.ITIMER_REAL, 0)
        failure = {
            "schema": "hepta.gaussian-r2.compiler-only.failure.v1", "accepted": False,
            "phase": phase, "type": type(error).__name__, "message": str(error),
            "traceback": traceback.format_exc(), "counts": counts,
            "elapsed_at_failure_handler_seconds": time.monotonic() - started,
            "vm": 0, "native_execution": 0, "model": 0, "owner": 0,
        }
        for name, data in (("CALL_TRACE.json", trace), ("COMMANDS.private.json", commands)):
            if not (output / name).exists():
                write_new(output / name, data)
        write_new(output / "FAILURE.json", failure)
        print(json.dumps(failure, sort_keys=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
