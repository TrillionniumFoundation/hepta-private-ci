"""Build/link the frozen bounded PoUW mixture integer kernel once; no VM or generated-code calls."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import traceback

MAX_FILE = 4 * 1024 * 1024
MAX_RETAINED = 8 * 1024 * 1024
COMPILER_COMMIT = "4959d90065628ef211531e7272e74d4f980d11b3"
COMPILER_ROOT_TREE = "fdff72db1a19bb025a975bceb5e6e7366ddf7549"

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def regular_bytes(path, maximum=16 * 1024 * 1024):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > maximum:
        raise ValueError("bounded regular input required: " + str(path))
    raw = path.read_bytes()
    if len(raw) != info.st_size or len(raw) > maximum:
        raise ValueError("input changed during read")
    return raw

def safe_relative(name):
    path = PurePosixPath(name)
    if path.is_absolute() or str(path) != name or any(x in ("", ".", "..") for x in name.split("/")):
        raise ValueError("unsafe compiler source path")
    return name

def usage(kind):
    value = resource.getrusage(kind)
    return {"user_seconds": value.ru_utime, "system_seconds": value.ru_stime,
            "peak_rss_KiB": value.ru_maxrss}

def interrupted(signum, frame):
    raise RuntimeError("build/link interrupted by signal " + str(signum))

def save_bytes(out, name, body):
    if "/" in name or not name or len(body) > MAX_FILE:
        raise ValueError("bounded output name/size required")
    total = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    if total + len(body) > MAX_RETAINED:
        raise ValueError("retained output budget would be exceeded")
    with (out / name).open("xb") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    if regular_bytes(out / name, MAX_FILE) != body:
        raise ValueError("output readback differs")
    return identity(body)

def save(out, name, document):
    raw = (json.dumps(document, sort_keys=True, ensure_ascii=True,
                      indent=2, allow_nan=False) + "\n").encode()
    return save_bytes(out, name, raw)

def source_check(root, plan):
    for name, expected in plan["study_inputs"].items():
        raw = regular_bytes(root / safe_relative(name))
        if identity(raw) != expected:
            raise ValueError("frozen input differs: " + name)
    manifest = json.loads(regular_bytes(root / "COMPILER_SOURCE_MANIFEST.json"))
    resources = json.loads(regular_bytes(root / "COMPILER_RESOURCE_MANIFEST_002.json"))
    clarification = json.loads(regular_bytes(root / "SOURCE_IDENTITY_CLARIFICATION_003.json"))
    if (manifest["repository"] != "TrillionniumFoundation/Hepta"
            or manifest["source_tree"] != COMPILER_COMMIT
            or resources["source_tree"] != COMPILER_COMMIT
            or clarification["source_commit"] != COMPILER_COMMIT
            or clarification["actual_root_tree"] != COMPILER_ROOT_TREE):
        raise ValueError("compiler commit/tree identity differs")
    entries = manifest["files"] + resources["files"]
    if (len(entries) != 335 or len({x["path"] for x in entries}) != 335
            or sum(x["bytes"] for x in entries) != 5080659):
        raise ValueError("compiler closure count differs")
    directory = Path(plan["compiler_directory"])
    wanted = {safe_relative(x["path"]) for x in entries}
    actual = {str(p.relative_to(directory)) for p in directory.rglob("*") if p.is_file()}
    if actual != wanted:
        raise ValueError("compiler snapshot contains missing or extra files")
    for item in entries:
        raw = regular_bytes(directory / item["path"])
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if identity(raw) != {"bytes": item["bytes"], "sha256": item["sha256"]} or blob != item["blob"]:
            raise ValueError("compiler byte identity differs: " + item["path"])
    return {"source_commit": COMPILER_COMMIT, "actual_root_tree": COMPILER_ROOT_TREE,
            "files": 335, "bytes": 5080659, "all_exact": True,
            "study_inputs": plan["study_inputs"], "compiler_directory": str(directory)}

def tool_check(item):
    path = Path(item["resolved"])
    if path.resolve(strict=True) != path:
        raise ValueError("tool path is not the fixed resolved file")
    got = identity(regular_bytes(path))
    if got != {"bytes": item["bytes"], "sha256": item["sha256"]}:
        raise ValueError("host tool identity differs")
    return {"path": str(path), **got}

def require_compiler_origins(directory):
    expected = directory.resolve()
    rows = []
    for name, module in sorted(sys.modules.items()):
        if name != "hepta" and not name.startswith("hepta."):
            continue
        location = getattr(module, "__file__", None)
        if location is None:
            raise RuntimeError("compiler module has no source origin")
        path = Path(location).resolve()
        if not path.is_relative_to(expected):
            raise RuntimeError("compiler imported outside fixed snapshot")
        rows.append({"module": name, "source": str(path.relative_to(expected))})
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic_ns()
    plan_raw = regular_bytes(args.plan, 65536)
    if hashlib.sha256(plan_raw).hexdigest() != args.plan_sha256:
        raise ValueError("external frozen plan identity differs")
    plan = json.loads(plan_raw)
    if (plan["schema"] != "hepta.hia.pouw-anytime16.build-link001.plan.v1"
            or str(args.root) != plan["root"] or str(args.output) != plan["output"]
            or identity(regular_bytes(Path(__file__))) != plan["driver"]):
        raise ValueError("fixed invocation or driver differs")
    if not (sys.platform == "linux" and sys.flags.isolated and sys.flags.no_site
            and sys.flags.dont_write_bytecode and not sys.flags.optimize):
        raise RuntimeError("isolated Linux no-site/no-bytecode interpreter required")
    if any(name == "hepta" or name.startswith("hepta.") for name in sys.modules):
        raise RuntimeError("compiler was loaded before source admission")
    out = args.output
    out.mkdir(exist_ok=False)
    log = []
    result = {"schema": "hepta.hia.pouw-anytime16.build-link001.result.v1", "status": "STARTED",
              "plan_sha256": args.plan_sha256, "started_unix_ns": time.time_ns(),
              "vm_calls": 0, "native_calls": 0, "dataset_evaluations": 0,
              "assembly_entry_attempts": 0, "core_verify_entry_attempts": 0,
              "explicit_emission_entry_attempts": 0,
              "object_publication_entry_attempts": 0, "shared_publication_entry_attempts": 0,
              "expected_internal_reemissions_on_success": 2, "command_log": log,
              "automatic_retries": 0, "parent_usage_at_entry": usage(resource.RUSAGE_SELF),
              "children_usage_at_entry": usage(resource.RUSAGE_CHILDREN)}
    save(out, "START.json", {"plan": plan, "driver": plan["driver"],
                            "execution": "build/link only; no HIA VM or generated code entry",
                            "old_root_artifact_qualification_inherited": False})
    guard_installed = False
    try:
        blocked = signal.pthread_sigmask(signal.SIG_BLOCK, set())
        result["blocked_signals_at_entry"] = sorted(int(value) for value in blocked)
        if blocked.intersection({signal.SIGALRM, signal.SIGTERM, signal.SIGINT, signal.SIGXCPU}):
            raise RuntimeError("a required build guard signal is inherited blocked")
        for signum in (signal.SIGALRM, signal.SIGTERM, signal.SIGINT, signal.SIGXCPU):
            signal.signal(signum, interrupted)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
        resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
        resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        if libc.prctl(4, 0, 0, 0, 0) != 0 or libc.prctl(3, 0, 0, 0, 0) != 0:
            raise RuntimeError("parent nondumpable readback failed")
        signal.setitimer(signal.ITIMER_REAL, 30)
        guard_installed = True
        os.environ.clear()
        os.environ.update({"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8",
                           "PYTHONDONTWRITEBYTECODE": "1"})
        os.sched_setaffinity(0, {plan["limits"]["single_cpu_id"]})
        result["affinity"] = sorted(os.sched_getaffinity(0))
        if result["affinity"] != [plan["limits"]["single_cpu_id"]]:
            raise RuntimeError("single CPU affinity differs")
        result["outer_timeout_before"] = tool_check(plan["outer_timeout"])
        result["linker_before"] = tool_check(plan["linker"])
        result["python_before"] = tool_check(plan["python"])
        result["runtime_libraries_before"] = [tool_check(item) for item in plan["runtime_libraries"]]
        if Path(sys.executable).resolve() != Path(plan["python"]["resolved"]):
            raise RuntimeError("running interpreter is not the pinned file")
        result["source_before"] = source_check(args.root, plan)
        save(out, "SOURCE_BEFORE.json", result["source_before"])
        save(out, "BUILD_INTENT.json", {"limits": plan["limits"], "linker": result["linker_before"],
                                      "python": result["python_before"], "operations": plan["operations"]})
        compiler = Path(plan["compiler_directory"])
        sys.path.insert(0, str(compiler))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program import verify_program
        from hepta.hia_program_native import emit_program_machine, compile_program_machine
        result["assembly_entry_attempts"] += 1
        program = assemble_program((args.root / "pouw_anytime16.hepta").read_bytes(),
                                   source_name="pouw_anytime16.hepta")
        result["core_verify_entry_attempts"] += 1
        core = verify_program(json.loads((args.root / "pouw_anytime16.core.json").read_text()))
        if program.as_dict() != core.as_dict():
            raise ValueError("assembly and frozen JSON admissions differ")
        save(out, "ADMISSION.json", {"assembly_and_core_equal": True})
        save(out, "EMISSION_INTENT.json", {"foreign_buffer_exports": [["hepta_pouw_anytime16", 512]]})
        result["explicit_emission_entry_attempts"] += 1
        image = emit_program_machine(program, foreign_buffer_exports=(("hepta_pouw_anytime16", 512),))
        result["emitted_object"] = save_bytes(out, "emitted_object.o", image.object_bytes)
        save(out, "OBJECT_PUBLICATION_INTENT.json", {"kind": "object", "timeout_seconds": 15})
        result["object_publication_entry_attempts"] += 1
        result["object_build"] = compile_program_machine(
            image, program=program, output=out / "pouw_anytime16.o", kind="object", timeout_seconds=15)
        save(out, "OBJECT_PUBLICATION.json", result["object_build"])
        if regular_bytes(out / "pouw_anytime16.o") != image.object_bytes:
            raise ValueError("published object differs from this run's emitted bytes")
        save(out, "SHARED_PUBLICATION_INTENT.json", {"kind": "shared", "timeout_seconds": 15,
                  "linker": plan["linker"], "parent_death_guard": True,
                  "expected_gnu_flags": plan["expected_gnu_flags"]})
        result["shared_publication_entry_attempts"] += 1
        result["shared_build"] = compile_program_machine(
            image, program=program, output=out / "pouw_anytime16.so", kind="shared",
            linker=plan["linker"]["resolved"], command_log=log,
            parent_death_guard=True, timeout_seconds=15)
        save(out, "SHARED_PUBLICATION.json", result["shared_build"])
        if (result["shared_build"]["toolchain"]["mode"] != "gnu-ld"
                or result["shared_build"]["flags"] != plan["expected_gnu_flags"]
                or len(log) != 2 or any(x["status"] != "completed" or x["returncode"] != 0 for x in log)):
            raise ValueError("actual original compiler linkage differs from frozen GNU route")
        result["object"] = identity(regular_bytes(out / "pouw_anytime16.o"))
        result["shared"] = identity(regular_bytes(out / "pouw_anytime16.so"))
        if (result["object"]["sha256"] != result["object_build"]["artifact_sha256"]
                or result["shared"]["sha256"] != result["shared_build"]["artifact_sha256"]):
            raise ValueError("retained artifact differs from compiler publication receipt")
        result["compiler_origins"] = require_compiler_origins(compiler)
        result["source_after"] = source_check(args.root, plan)
        save(out, "SOURCE_AFTER.json", result["source_after"])
        result["outer_timeout_after"] = tool_check(plan["outer_timeout"])
        result["linker_after"] = tool_check(plan["linker"])
        result["python_after"] = tool_check(plan["python"])
        result["runtime_libraries_after"] = [tool_check(item) for item in plan["runtime_libraries"]]
        if libc.prctl(3, 0, 0, 0, 0) != 0:
            raise RuntimeError("parent nondumpable state changed")
        blocked_after = signal.pthread_sigmask(signal.SIG_BLOCK, set())
        result["blocked_signals_at_exit"] = sorted(int(value) for value in blocked_after)
        if blocked_after.intersection({signal.SIGALRM, signal.SIGTERM, signal.SIGINT, signal.SIGXCPU}):
            raise RuntimeError("a required build guard signal became blocked")
        result["status"] = "SUCCEEDED_NEW_HOST_BUILD_LINK_ONLY"
    except BaseException as error:
        result["status"] = "FAILED_NEW_HOST_BUILD_LINK_ONLY"
        result["error"] = {"type": type(error).__name__, "message": str(error)[:8192],
                           "traceback": traceback.format_exc()[-16384:]}
        report = getattr(error, "report", None)
        try:
            json.dumps(report, allow_nan=False)
            result["error"]["original_report"] = report
        except (TypeError, ValueError):
            result["error"]["report_unserializable"] = {"type": type(report).__name__, "repr": repr(report)[:4096]}
        for key, check in (
                ("source_after_failure", lambda: source_check(args.root, plan)),
                ("outer_timeout_after_failure", lambda: tool_check(plan["outer_timeout"])),
                ("linker_after_failure", lambda: tool_check(plan["linker"])),
                ("python_after_failure", lambda: tool_check(plan["python"])),
                ("runtime_libraries_after_failure",
                 lambda: [tool_check(item) for item in plan["runtime_libraries"]])):
            try:
                result[key] = check()
            except BaseException as check_error:
                result[key + "_error"] = {"type": type(check_error).__name__, "message": str(check_error)}
    finally:
        # No claim that a fatal signal can always reach this failure receipt.
        result["guard_installed"] = guard_installed
        save(out, "COMMAND_LOG.json", log)
        result["wall_ns_before_final_receipt"] = time.monotonic_ns() - started
        result["parent_usage_before_final_receipt"] = usage(resource.RUSAGE_SELF)
        result["children_usage_before_final_receipt"] = usage(resource.RUSAGE_CHILDREN)
        result["retained_files_before_final_receipt"] = [
            {"path": str(path.relative_to(out)), **identity(regular_bytes(path, MAX_FILE))}
            for path in sorted(out.rglob("*")) if path.is_file()]
        save(out, "RESULT.json", result)
    print(json.dumps({key: result[key] for key in ("status", "vm_calls", "native_calls",
          "dataset_evaluations", "wall_ns_before_final_receipt",
          "parent_usage_before_final_receipt", "children_usage_before_final_receipt")}))
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if result["status"] == "SUCCEEDED_NEW_HOST_BUILD_LINK_ONLY" else 1)

if __name__ == "__main__":
    main()
