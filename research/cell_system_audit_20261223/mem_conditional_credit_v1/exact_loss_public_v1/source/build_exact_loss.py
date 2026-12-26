"""Two separately authorized phases: render static Core, then build that exact artifact."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from exact_native import save, save_json
from exact_custody import source_guard

B3_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
MODULE = "mem_direct_quarter_exact_loss_v1"
CAPACITY = 1 << 20


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compiler_guard(args):
    pins = json.loads((Path(__file__).parent / "REFERENCE_PINS.json").read_bytes())["compiler"]
    if sha(args.recovery_receipt) != pins["recovery_receipt_sha256"]:
        raise ValueError("original recovery receipt changed")
    recovery = json.loads(args.recovery_receipt.read_bytes())
    if recovery["status"] != "PASS" or recovery["compiler_revision"] != pins["revision"]:
        raise ValueError("recovered compiler identity differs")
    for name, expected in recovery["source_manifest"].items():
        if sha(args.compiler_root / name) != expected:
            raise ValueError("recovered compiler export differs: " + name)
    if args.bootstrap.stat().st_size != 679927 or sha(args.bootstrap) != B3_SHA:
        raise ValueError("fixed B3 image differs")
    return recovery["source_manifest"]


def once(command, cwd, output, label, timeout):
    started = time.perf_counter_ns()
    result = {"argv": [str(x) for x in command], "timeout_seconds": timeout}
    with (output / (label + ".stdout")).open("xb") as stdout, (output / (label + ".stderr")).open("xb") as stderr:
        try:
            completed = subprocess.run(command, cwd=cwd, stdout=stdout, stderr=stderr,
                                       timeout=timeout, check=False)
            result.update(exit_code=completed.returncode, timed_out=False)
        except subprocess.TimeoutExpired:
            result.update(exit_code=None, timed_out=True)
        finally:
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
    result["wall_ns"] = time.perf_counter_ns() - started
    for stream in ("stdout", "stderr"):
        path = output / (label + "." + stream)
        result[stream] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    save_json(output / (label + ".command.json"), result)
    if result["timed_out"] or result["exit_code"] != 0:
        raise RuntimeError("single command failed; no retry: " + label)
    return result


def render(args, output):
    sys.path.insert(0, str(args.compiler_root.resolve()))
    from hepta.hia_agent_assembly import assemble_program
    from emitter import render_module
    from generate_exact_loss import entry
    items = [entry()]
    raw = render_module(items, MODULE).encode()
    if raw != (Path(__file__).parent / "exact_loss.hepta").read_bytes():
        raise ValueError("frozen HIA text differs from actual Python emitter")
    program = assemble_program(raw).as_dict()
    first = program["functions"][0]
    if (program["module"] != MODULE or first["name"] != "f0" or first["returns"] != ["u32"]
            or [x["type"] for x in first["params"]] != ["readbuf", "mutbuf", "mutbuf"]):
        raise ValueError("rendered module/ABI differs")
    prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + raw.split(b"\n", 1)[1]
    save(output / "exact_loss.hepta", raw)
    save(output / "prepared.hepta", prepared)
    save_json(output / "program.json", program)
    return {
        "stage": "render", "generated_core_modules": 1, "compiler_f0_calls": 0,
        "raw_sha256": sha(output / "exact_loss.hepta"), "prepared_sha256": sha(output / "prepared.hepta"),
        "program_sha256": sha(output / "program.json"),
        "function_counters": [{"ssa": f.next, "instructions": f.instruction_count, "blocks": f.block_count}
                              for f in items],
    }


def build(args, output):
    if args.render_directory is None or args.render_receipt_sha256 is None or args.linker is None or args.linker_sha256 is None:
        raise ValueError("build requires exact render receipt and linker identities")
    receipt_path = args.render_directory / "BUILD_RESULT.json"
    if sha(receipt_path) != args.render_receipt_sha256:
        raise ValueError("render receipt differs")
    rendered = json.loads(receipt_path.read_bytes())
    if (rendered["status"] != "PASS" or rendered["result"]["stage"] != "render"
            or rendered["source_manifest_sha256"] != args.source_manifest_sha256):
        raise ValueError("render was not the frozen source snapshot")
    fields = rendered["result"]
    for name, field in (("exact_loss.hepta", "raw_sha256"), ("prepared.hepta", "prepared_sha256"),
                        ("program.json", "program_sha256")):
        if sha(args.render_directory / name) != fields[field]:
            raise ValueError("render artifact differs: " + name)
    if sha(args.linker) != args.linker_sha256:
        raise ValueError("pinned linker differs")
    once([str(args.linker), "--version"], output, output, "LINKER_VERSION", 10)
    prepared = (args.render_directory / "prepared.hepta").read_bytes()
    save(output / "prepared.hepta", prepared)
    request = {
        "format": "flat-x86-64", "image": str(args.bootstrap.resolve()), "image_sha256": B3_SHA,
        "source": str((output / "prepared.hepta").resolve()),
        "source_sha256": hashlib.sha256(prepared).hexdigest(),
        "capacity": CAPACITY, "workspace_size": CAPACITY, "workspace_fill": 0,
        "output": str((output / "compiler.output.bin").resolve()),
        "before_call_marker": str((output / "COMPILER_BEFORE_CALL").resolve()),
    }
    save_json(output / "compiler.request.json", request)
    command = [sys.executable, "-I", "-S", "-B",
               str(Path(__file__).parent / "b3_transport.py"),
               str((output / "compiler.request.json").resolve())]
    save_json(output / "COMPILER_DISPATCH_INTENT.json", {
        "argv": command, "source_sha256": request["source_sha256"], "image_sha256": B3_SHA,
        "monotonic_ns_before_spawn": time.monotonic_ns(), "call_interval_if_no_return": [0, 1],
    })
    once(command, output, output, "COMPILER", 20)
    returned = json.loads((output / "COMPILER.stdout").read_bytes())
    full = returned.get("result_u64")
    size = returned.get("core_u32")
    data = (output / "compiler.output.bin").read_bytes()
    if (returned.get("status") != "returned" or type(full) is not int or not 0 <= full < (1 << 64)
            or full >> 32 != 0 or type(returned.get("abi_status")) is not int or returned["abi_status"] != 0
            or type(size) is not int or size != (full & 0xffffffff) or not 0 < size <= CAPACITY
            or len(data) != CAPACITY or returned.get("source_unchanged") is not True
            or returned.get("image_sha256") != B3_SHA or returned.get("source_sha256") != request["source_sha256"]
            or returned.get("output_sha256") != hashlib.sha256(data).hexdigest()
            or returned.get("forbidden_compiler_modules_loaded") != []):
        raise ValueError("actual full-u64 compiler receipt rejected")
    sys.path.insert(0, str(args.compiler_root.resolve()))
    from tools.qualify_hia_selfhost import inspect_selfhost_object
    obj = data[:size]
    inspection = inspect_selfhost_object(obj)
    save(output / "exact_loss.o", obj)
    save_json(output / "OBJECT_INSPECTION.json", inspection)
    library = output / "libmem_exact_loss.so"
    once([str(args.linker), "-m", "elf_x86_64", "-shared", "-z", "defs",
          "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none",
          str((output / "exact_loss.o").resolve()), "-o", str(library.resolve())],
         output, output, "LINK", 30)
    if sha(args.linker) != args.linker_sha256:
        raise ValueError("linker changed")
    if sha(output / "prepared.hepta") != request["source_sha256"]:
        raise ValueError("compiler source changed after invocation")
    for name, field in (("exact_loss.hepta", "raw_sha256"), ("prepared.hepta", "prepared_sha256"),
                        ("program.json", "program_sha256")):
        if sha(args.render_directory / name) != fields[field]:
            raise ValueError("render artifact changed after build: " + name)
    if sha(receipt_path) != args.render_receipt_sha256:
        raise ValueError("render receipt changed after build")
    raw_library = library.read_bytes()
    if not raw_library.startswith(b"\x7fELF") or len(raw_library) > CAPACITY:
        raise ValueError("linked library is outside the ELF byte profile")
    return {"stage": "build", "compiler_f0_calls": 1, "application_f0_calls": 0,
            "library": {"path": str(library.resolve()), "bytes": len(raw_library), "sha256": sha(library)},
            "object": inspection, "compiler_receipt": returned, "linker_sha256": args.linker_sha256}


def confirmed_compiler_return(output):
    """A missing marker after a durable dispatch intent never means zero calls."""
    try:
        request = json.loads((output / "compiler.request.json").read_bytes())
        returned = json.loads((output / "COMPILER.stdout").read_bytes())
        data = (output / "compiler.output.bin").read_bytes()
        full, size = returned.get("result_u64"), returned.get("core_u32")
        return (
            returned.get("status") == "returned" and type(full) is int and 0 <= full < (1 << 64)
            and full >> 32 == 0 and type(returned.get("abi_status")) is int
            and returned["abi_status"] == 0 and type(size) is int
            and size == (full & 0xffffffff) and 0 < size <= CAPACITY and len(data) == CAPACITY
            and returned.get("source_unchanged") is True and returned.get("image_sha256") == B3_SHA
            and returned.get("source_sha256") == request["source_sha256"]
            and sha(output / "prepared.hepta") == request["source_sha256"]
            and returned.get("output_sha256") == hashlib.sha256(data).hexdigest()
            and returned.get("forbidden_compiler_modules_loaded") == []
        )
    except (OSError, ValueError, TypeError, KeyError):
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=("render", "build"), required=True)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--compiler-root", required=True, type=Path)
    parser.add_argument("--bootstrap", required=True, type=Path)
    parser.add_argument("--recovery-receipt", required=True, type=Path)
    parser.add_argument("--render-directory", type=Path)
    parser.add_argument("--render-receipt-sha256")
    parser.add_argument("--linker", type=Path)
    parser.add_argument("--linker-sha256")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not __debug__ or platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("unoptimized Python on Linux x86_64 is required")
    args.output = args.output.resolve()
    args.output.mkdir()
    started = time.perf_counter_ns()
    cpu0 = time.process_time_ns()
    usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"status": "FAIL", "stage": args.stage, "source_manifest_sha256": args.source_manifest_sha256}
    try:
        source_before = source_guard(args.source_manifest, args.source_manifest_sha256)
        compiler_before = compiler_guard(args)
        save_json(args.output / "BUILD_INPUT.json", {
            "argv": sys.argv, "source_files": source_before, "compiler_files": compiler_before,
            "python": sys.version, "platform": platform.platform(),
            "inherited_limits": {name: list(resource.getrlimit(getattr(resource, "RLIMIT_" + name)))
                                 for name in ("CPU", "AS", "STACK", "FSIZE", "NOFILE", "CORE")},
        })
        outcome = render(args, args.output) if args.stage == "render" else build(args, args.output)
        if source_guard(args.source_manifest, args.source_manifest_sha256) != source_before:
            raise ValueError("source drift after phase")
        if compiler_guard(args) != compiler_before:
            raise ValueError("compiler source drift after phase")
        result.update(status="PASS", result=outcome)
    except Exception as exc:
        result.update(error=repr(exc), traceback=traceback.format_exc())
    usage1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    attempted = (args.output / "COMPILER_DISPATCH_INTENT.json").exists()
    compiler_interval = [0, 1] if attempted else [0, 0]
    if attempted and confirmed_compiler_return(args.output):
        compiler_interval = [1, 1]
    result.update(
        compiler_f0_call_interval=compiler_interval, application_f0_calls=0,
        wall_ns_through_report=time.perf_counter_ns() - started,
        coordinator_cpu_ns=time.process_time_ns() - cpu0,
        children_cpu_seconds=(usage1.ru_utime + usage1.ru_stime - usage0.ru_utime - usage0.ru_stime),
        coordinator_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        child_max_individual_peak_rss_bytes=usage1.ru_maxrss * 1024,
        rss_scope="separate process peaks, not a simultaneous tree peak",
    )
    save_json(args.output / "BUILD_RESULT.json", result)
    print(json.dumps({"status": result["status"], "stage": args.stage,
                      "compiler_f0_call_interval": compiler_interval}))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
