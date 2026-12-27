#!/usr/bin/env python3
"""One pinned entry for the new all147 saved-input exact-word computation."""
import os
import sys
os.write(2, b"shared147_real_entry_reached\n")
import signal
signal.alarm(60)
import collections, copy, dataclasses, decimal, fractions, hashlib, io, json
import linecache, resource, stat, struct, time, tokenize, types, typing, zipfile, zlib
import encodings.ascii, encodings.cp437, encodings.latin_1, encodings.utf_8
from pathlib import Path
sys.dont_write_bytecode = True

KEY = "wsp601614-old33-all147-shared-preimages-20261221-v1"
ORDER = ("planning_contracts", "f32_direct_projection", "exact_rounding", "exact_words",
         "software_backend", "shared147_inverse", "io_support", "provenance_binding",
         "catalog_binding", "outer_binding", "exact_input_words", "family_metadata",
         "qualification_binding", "all147_admission", "state_trace_codec",
         "policy_switch_structure", "bounded_trace_store", "shared147_real_worker")


def need(value, message):
    if not value:
        raise RuntimeError(message)


def read_pin(pin):
    path = Path(pin["path"])
    need(path.is_absolute() and path.resolve() == path, "exact nonsymlink pinned path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_size == pin["bytes"], "single complete frozen file")
        chunks, left = [], before.st_size
        while left:
            block = os.read(fd, min(left, 262144))
            need(block, "complete frozen read")
            chunks.append(block); left -= len(block)
        need(not os.read(fd, 1), "no appended bytes")
        after = os.fstat(fd)
    finally:
        os.close(fd)
    need(all(getattr(before, field) == getattr(after, field) for field in
         ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink")),
         "stable original file identity")
    raw = b"".join(chunks)
    need(hashlib.sha256(raw).hexdigest() == pin["sha256"], "complete frozen file SHA256")
    return raw


def error_record(exc):
    frames, tb = [], exc.__traceback__
    while tb is not None and len(frames) < 32:
        frames.append({"file": tb.tb_frame.f_code.co_filename,
                       "function": tb.tb_frame.f_code.co_name, "line": tb.tb_lineno})
        tb = tb.tb_next
    return {"type": type(exc).__name__, "message": str(exc)[:4096], "frames": frames}


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode()


def write_new(path, value):
    raw = json_bytes(value)
    need(len(raw) <= 262144, "bounded create-only entry receipt")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(raw):
            size = os.write(fd, raw[offset:])
            need(size > 0, "positive entry receipt write")
            offset += size
        os.fsync(fd)
    finally:
        os.close(fd)
    need(Path(path).read_bytes() == raw, "whole entry receipt readback")


def main():
    started_cpu, started_wall = time.process_time(), time.monotonic()
    need(len(sys.argv) == 5 and sys.argv[1] == "--protocol" and sys.argv[3] == "--sha256",
         "one frozen entry request")
    protocol_path = Path(sys.argv[2])
    raw_protocol = protocol_path.read_bytes()
    need(hashlib.sha256(raw_protocol).hexdigest() == sys.argv[4], "full frozen protocol digest")
    protocol = json.loads(raw_protocol)
    need(protocol["scientific_key"] == KEY and protocol["module_order"] == list(ORDER),
         "same all147 execution identity and complete load order")
    need(Path(__file__).resolve() == Path(protocol["control_sources"]["scientific_entry.py"]["path"]),
         "entry has the declared real origin")
    need(protocol["execution_root"] == "$PROVIDER_WORK/" + KEY and
         protocol["physical_venue"] == "normal_colab_private_child", "explicit normal provider path binding")
    root = Path.cwd().parent.resolve()
    need(root.name == KEY and str(root.parent).startswith("/content/"),
         "source-created output root below the normal provider work directory")
    need(Path.cwd() == root / "scientific" and not any(Path.cwd().iterdir()),
         "new empty scientific directory in the sole claimed execution")
    claim = json.loads((root / "CLAIM.json").read_bytes())
    need(claim["scientific_key"] == KEY and claim["protocol_sha256"] == sys.argv[4] and
         claim["launches_permitted"] == 1 and claim["automatic_retry"] is False,
         "same durable single-launch parent claim")
    expected_limits = {resource.RLIMIT_CPU: (45, 46), resource.RLIMIT_AS: (1073741824, 1073741824),
        resource.RLIMIT_FSIZE: (4194304, 4194304), resource.RLIMIT_NOFILE: (64, 64), resource.RLIMIT_CORE: (0, 0)}

    def resource_gate():
        need(all(resource.getrlimit(k) == v for k, v in expected_limits.items()), "exact child process bounds")
        need(len(os.sched_getaffinity(0)) == 1 and protocol["cpu"] == "NORMAL_ALLOCATED_SINGLE_CORE" and
             os.getpriority(os.PRIO_PROCESS, 0) == 15, "one selected CPU with nice15")
        need(len(list(Path("/proc/self/task").iterdir())) == 1, "one actual thread")
        need(not ({"numpy", "scipy", "torch", "jax", "tensorflow", "requests"} & set(sys.modules)),
             "no model, solver or network package")
        return {"limits": {str(k): list(resource.getrlimit(k)) for k in expected_limits},
                "CPU": sorted(os.sched_getaffinity(0)), "nice": 15, "threads": 1}

    before_profile = resource_gate()
    need(Path(sys.executable).resolve() == Path(protocol["interpreter"]["path"]), "exact frozen interpreter")
    need(tuple(sys.version_info[:3]) == tuple(protocol["python_version"]) and
         sys.implementation.name == "cpython" and os.uname().sysname == "Linux" and
         os.uname().machine == "x86_64" and sys.byteorder == "little" and
         struct.calcsize("P") == struct.calcsize("L") == 8,
         "declared LP64 normal CPython image, not an assumed synthetic-test venue")
    all_pins = {"protocol": {"path": str(protocol_path), "bytes": len(raw_protocol), "sha256": sys.argv[4]},
                "interpreter": protocol["interpreter"], "numeric_profile": protocol["numeric_profile"]}
    for group in ("sources", "control_sources", "inputs", "references", "qualified_original_math_sources", "runtime_files"):
        for name, pin in protocol[group].items():
            all_pins[group + "/" + name] = pin
    private_root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
    transport = claim["transport_pins"]
    need(set(transport) == {"ORIGINAL_INPUTS59.zip", "SOURCE_PREPARATION.zip"},
         "the two explicit normal transport files, outside the mathematical data interface")
    for name, pin in transport.items():
        need(Path(pin["path"]) == private_root / name and 0 < pin["bytes"] <= 4194304,
             "only the declared whole normal private archive origin")
        all_pins["normal_transport/" + name] = pin
    initial = {name: read_pin(pin) for name, pin in all_pins.items()}
    read_paths = {Path(pin["path"]) for pin in all_pins.values()} | {root / "CLAIM.json"}
    scientific_names = ("GEOMETRY_DOMAINS.json", "ADMISSION.json", "EVENTS.bin", "STATE_PAGE_INDEX.json",
        "POLICY_SWITCHES.bin", "POLICY_SWITCH_SUMMARY.json", "ALL147_INVERSE_RESULT.json", "RESULT.json",
        "EVIDENCE_MANIFEST.json") + tuple(f"STATE_{n:02d}.bin" for n in range(10))
    write_paths = {root / "scientific" / name for name in scientific_names}
    write_paths |= {root / "entry" / name for name in ("PROFILE_BEFORE.json", "ENTRY_RECEIPT.json")}
    write_paths |= {root / name for name in ("COLLECTION_INDEX.json", "ENTRY_COLLECTION_RECEIPT.json",
                    "CLOUD_SOURCE_RESULT.json") + tuple(f"OUTPUTS.part{n}.zip" for n in range(4))}
    read_paths.add(root / "CLOUD_BEFORE.json")
    denied, opened = [], set()

    def audit(event, args):
        if event == "open":
            name, _, flags = args
            if type(name) not in (str, bytes):
                denied.append({"event": event, "reason": "unbound_descriptor_open"})
                raise PermissionError("unbound descriptor open")
            path = Path(os.fsdecode(name))
            if not path.is_absolute():
                path = Path.cwd() / path
            path = path.resolve()
            mutating = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC))
            if mutating:
                allowed = path in write_paths and path not in opened and bool(flags & os.O_EXCL)
                if allowed:
                    opened.add(path)
            else:
                allowed = path in read_paths or path in write_paths
            if not allowed:
                denied.append({"event": event, "path": str(path), "flags": flags})
                raise PermissionError("only pinned source/data and create-only declared outputs")
        if event.startswith("socket.") or event in ("subprocess.Popen", "os.system", "os.fork", "os.forkpty",
                "os.posix_spawn", "os.exec", "pty.spawn", "ctypes.dlopen"):
            denied.append({"event": event, "reason": "process_network_or_kernel_load"})
            raise PermissionError("additional process, network or native kernel forbidden")
        if event == "import" and args:
            top = str(args[0]).split(".", 1)[0]
            if top.startswith("hepta_") or top in {"numpy", "scipy", "torch", "jax", "tensorflow", "numba",
                    "requests", "httpx", "google", "kaggle", "boto3", "azure"}:
                denied.append({"event": event, "module": top})
                raise PermissionError("SDK, model or solver package forbidden")

    def time_limit(_signum, _frame):
        raise TimeoutError("fixed CPU or wall signal; retain prefix, do not retry")

    signal.signal(signal.SIGALRM, time_limit)
    signal.signal(signal.SIGXCPU, time_limit)
    sys.addaudithook(audit)
    write_new(root / "entry/PROFILE_BEFORE.json", {"scientific_key": KEY,
        "protocol_sha256": sys.argv[4], "resources": before_profile,
        "source_and_data_complete_byte_preflight": True, "target_calls_started": 0,
        "real_model_inputs_read_as_bytes_only_at_this_point": True})
    errors, modules, result = [], {}, None
    worker_started = worker_returned = source_after = runtime_after = resource_after = False
    try:
        for name in ORDER:
            need(name not in sys.modules, "fresh bound module namespace")
            pin = protocol["sources"][name + ".py"]
            module = types.ModuleType(name)
            module.__file__, module.__package__, module.__loader__ = pin["path"], "", None
            sys.modules[name] = module
            try:
                exec(compile(initial["sources/" + name + ".py"], pin["path"], "exec", dont_inherit=True), module.__dict__)
            except BaseException:
                sys.modules.pop(name, None)
                raise
            modules[name] = module
        worker_started = True
        result = modules["shared147_real_worker"].run(protocol, root / "scientific")
        worker_returned = True
    except BaseException as exc:
        errors.append(error_record(exc))
    finally:
        try:
            for name, pin in all_pins.items():
                need(read_pin(pin) == initial[name], "ending complete original bytes")
            source_after = True
            need(Path(sys.executable).resolve() == Path(protocol["interpreter"]["path"]), "ending interpreter identity")
            runtime_after = True
            resource_gate(); resource_after = True
            need(not denied, "no denied input, cache, SDK or native operation")
        except BaseException as exc:
            errors.append(error_record(exc))
    passed = bool(worker_returned and result is not None and result.get("worker_passed") is True and
                  source_after and runtime_after and resource_after and not errors and not denied)
    receipt = {"scientific_key": KEY, "protocol_sha256": sys.argv[4],
        "worker_started": worker_started, "worker_returned": worker_returned,
        "worker_passed": result is not None and result.get("worker_passed") is True,
        "ending_source_data_readback": source_after, "ending_runtime_readback": runtime_after,
        "ending_resource_gate": resource_after, "overall_entry_passed": passed,
        "errors": errors, "denials": denied, "modules_loaded": list(modules),
        "entry_process_CPU_snapshot_seconds": time.process_time(),
        "entry_CPU_increment_seconds": time.process_time() - started_cpu,
        "entry_wall_seconds": time.monotonic() - started_wall,
        "entry_is_not_independent_watchdog": True, "new_native_or_Actor_or_DP_calls": 0,
        "new_exact_source_bindings_and_inverse_math_are_counted_in_worker_result": True}
    write_new(root / "entry/ENTRY_RECEIPT.json", receipt)
    collection_ok, collection_error, collection_index = False, None, None
    post_collection_guards = False
    try:
        name = "shared147_evidence_parts"
        need(name not in sys.modules, "fresh bounded output-collection module")
        spec = protocol["control_sources"]["evidence_parts.py"]
        module = types.ModuleType(name)
        module.__file__, module.__package__, module.__loader__ = spec["path"], "", None
        sys.modules[name] = module
        exec(compile(initial["control_sources/evidence_parts.py"], spec["path"], "exec", dont_inherit=True),
             module.__dict__)
        _, collection_index = module.retain_once(root)
        collection_ok = True
        for name, pin in all_pins.items():
            need(read_pin(pin) == initial[name], "post-collection original bytes still exact")
        resource_gate()
        need(not denied, "no denied operation hidden by source or archive fallback")
        post_collection_guards = True
    except BaseException as exc:
        collection_error = error_record(exc)
    write_new(root / "ENTRY_COLLECTION_RECEIPT.json", {"scientific_key": KEY,
        "entry_passed_before_collection": passed, "collection_completed": collection_ok,
        "post_collection_source_runtime_resource_and_no_denial_guards": post_collection_guards,
        "all_denials_including_collection": denied,
        "collection_index": collection_index, "collection_error": collection_error,
        "new_target_calls_by_collection": 0, "normal_provider_independent_terminal_still_required": True,
        "same_child_CPU_snapshot_after_collection_seconds": time.process_time(),
        "same_child_entry_wall_after_collection_seconds": time.monotonic() - started_wall})
    passed = passed and collection_ok and post_collection_guards
    os.write(2, ("shared147_real_entry_terminal passed=" + str(passed) + "\n").encode())
    signal.alarm(0)
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
