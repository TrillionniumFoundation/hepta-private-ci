"""One normal official private job; no allocation, retry or resource widening."""
from pathlib import Path
import hashlib
import importlib
import ctypes
import json
import os
import resource
import signal
import stat
import struct
import sys
import time
import evidence_packets
from evidence_adapter import Evidence
import runtime_inventory

PROFILE = {"CPU": (45, 46), "AS": (1 << 30, 1 << 30),
           "FSIZE": (4 << 20, 4 << 20), "NOFILE": (64, 64), "CORE": (0, 0)}

def need(ok, message):
    if not ok: raise ValueError(message)

def read(path, cap):
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and 0 <= st.st_size <= cap, "bounded ordinary input")
        parts, remaining = [], st.st_size
        while remaining:
            raw = os.read(fd, min(remaining, 65536)); need(bool(raw), "complete input")
            parts.append(raw); remaining -= len(raw)
        need(not os.read(fd, 1), "input did not grow")
        after = os.fstat(fd)
        need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "stable input")
        return b"".join(parts)
    finally: os.close(fd)

def digest(raw): return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def process_identity():
    with open("/proc/self/stat", "rb") as f: raw = f.read(8192)
    need(len(raw) < 8192, "bounded process identity")
    return {"pid": os.getpid(), "start_ticks": raw.decode().rsplit(")", 1)[1].split()[19]}

def numeric_environment():
    need(sys.platform == "linux" and os.uname().machine == "x86_64", "fixed Linux x86_64 fenv layout")
    libc = ctypes.CDLL(None)
    getround, getenv = libc.fegetround, libc.fegetenv
    getround.argtypes, getround.restype = [], ctypes.c_int
    getenv.argtypes, getenv.restype = [ctypes.c_void_p], ctypes.c_int
    buf = ctypes.create_string_buffer(128)
    need(getenv(buf) == 0 and getround() == 0, "actual round-to-nearest fenv observations")
    raw = bytes(buf.raw[:32])
    x87 = struct.unpack_from("<H", raw)[0]
    mxcsr = struct.unpack_from("<I", raw, 28)[0]
    need(x87 & 0x0c00 == 0 and mxcsr & ((3 << 13) | (1 << 15) | (1 << 6)) == 0,
         "actual nearest/gradual-underflow controls")
    return {"fenv32_hex": raw.hex(), "rounding": 0, "x87_control": x87,
            "mxcsr_control_without_status_flags": mxcsr & ~63,
            "scope": "actual boundary observation, not whole-interval instrumentation"}

def run(config, source_root, parent_sources, cloud_path, cloud_start_wall):
    start_cpu, start_wall = time.process_time(), cloud_start_wall
    input_root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve(strict=True)
    attestation = Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]).resolve(strict=True)
    work = attestation.parent
    official = json.loads(read(work / "hepta-process-resources.json", 1 << 20))
    need(official["schema"] == "hepta-colab-private-process-resource-v1"
         and official["profile"]["name"] == "private-cpu-process-60-v1"
         and official["profile"]["wall_seconds"] == 60 and official["pid"] == os.getpid()
         and official["source_imports_before_limits"] is False
         and official["code_sha256"] == digest(read(cloud_path, 2 << 20))["sha256"],
         "actual source-bound official child receipt")
    for name, maximum in PROFILE.items():
        actual = resource.getrlimit(getattr(resource, "RLIMIT_"+name))
        need(all(0 <= v <= cap for v, cap in zip(actual, maximum))
             and list(actual) == official["actual_rlimits"][name], "same official limit "+name)
    need(len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15, "official affinity/nice")
    need(config["key"] == Path(config["key"]).name, "one fixed owned output component")
    output = work/config["key"]
    output.mkdir(mode=0o700, exist_ok=False)
    identity = process_identity()
    clock_ticks = os.sysconf("SC_CLK_TCK")
    need(type(clock_ticks) is int and clock_ticks > 0 and hasattr(time, "CLOCK_BOOTTIME"), "Linux process start clock")
    def child_elapsed():
        # /proc start_ticks is quantized down: this conservatively includes <=1 tick.
        return time.clock_gettime(time.CLOCK_BOOTTIME)-int(identity["start_ticks"])/clock_ticks
    need(0 <= child_elapsed() < 55, "actual child still within original science wall budget")
    count, last = {}, {}
    def budget(phase, ordinal):
        last.update(phase=phase, ordinal=ordinal)
        need(time.process_time() <= 40 and child_elapsed() <= 55,
             "fixed cooperative process40CPU/child55wall")
    def io_budget(phase, ordinal):
        need(time.process_time() <= 44, "finite finalization before official45CPU")
    def deadline(signum, frame): raise TimeoutError("fixed original private process deadline")
    signal.signal(signal.SIGALRM, deadline); signal.signal(signal.SIGXCPU, deadline)
    signal.alarm(max(1, int(58-child_elapsed())))
    sink = evidence_packets.PacketSink(str(output), io_budget)
    evidence = Evidence(sink)
    result, error, before, after, fenv_before, fenv_after = None, None, None, None, None, None
    evidence.json("BOOT_INTENT.json", {"key": config["key"], "phase": config["phase"],
        "process": identity, "official_resource_receipt": official,
        "official_input_attestation": digest(read(attestation, 1 << 20)),
        "cloud_source_actual": digest(read(cloud_path, 2 << 20)),
        "actual_child_elapsed_seconds": child_elapsed(), "clock_ticks_per_second": clock_ticks,
        "no_automatic_retry": True, "new_metadata_jobs": 0})
    def input_reader(item):
        need(set(item) == {"name", "bytes", "sha256"} and type(item["name"]) is str
             and item["name"] == Path(item["name"]).name, "fixed private basename")
        raw = read(input_root / item["name"], 4 << 20)
        need(digest(raw) == {k: item[k] for k in ("bytes", "sha256")}, "fixed private member")
        return raw
    try:
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            os.environ[name] = "1"
        # Import every own worker and ZIP encoding dependency before inventory.
        # No numerical worker, parent constructor, solver or input decode here.
        import encodings.cp437
        np = importlib.import_module("numpy")
        scipy = importlib.import_module("scipy") if config["phase"] == "A" else None
        linprog = importlib.import_module("scipy.optimize").linprog if config["phase"] == "A" else None
        worker = importlib.import_module("job_a_worker" if config["phase"] == "A" else "job_b_worker")
        fenv_before = numeric_environment()
        before = runtime_inventory.inventory([source_root])
        need(before["numpy_loaded"] and sys.byteorder == "little" and np.dtype("<f8").itemsize == 8,
             "observed installed numeric ABI")
        evidence.json("INTENT.json", {"key": config["key"], "phase": config["phase"], "process": identity,
            "official_resource_receipt": official, "runtime_before": before,
            "numeric_environment_before": fenv_before,
            "numpy_version": np.__version__, "scipy_version": None if scipy is None else scipy.__version__,
            "runtime_profile_observed_in_this_science_job": True,
            "previous_runtime_byte_equivalence_claimed": False, "no_automatic_retry": True})
        budget("before_scientific_worker", 0)
        if config["phase"] == "A":
            result = worker.run(np, linprog, config["input_spec"], input_reader,
                parent_sources, output, evidence, budget, count)
        else:
            result = worker.run(config["input_spec"], input_reader, parent_sources,
                evidence, budget, count)
        evidence.flush_all()
        fenv_after = numeric_environment()
        after = runtime_inventory.inventory([source_root])
        need(before == after, "actual runtime module/image bytes stable throughout science")
        need(process_identity() == identity, "same scientific child at completion")
        need(all(fenv_before[k] == fenv_after[k] for k in
                 ("rounding", "x87_control", "mxcsr_control_without_status_flags")), "same boundary fenv controls")
        evidence.json("RUNTIME_AFTER.json", after)
        evidence.json("NUMERIC_ENVIRONMENT_AFTER.json", fenv_after)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:2000], "last_checkpoint": dict(last)}
        try: evidence.flush_all()
        except BaseException as closing: error["row_finalization_error"] = type(closing).__name__+": "+str(closing)[:500]
    completed = error is None and result is not None
    final = {"schema": "reduced-joint-official-private-science-result-v98", "key": config["key"], "phase": config["phase"],
        "completed": completed, "error": error, "counts": count, "scientific_result_present": result is not None,
        "process": identity, "runtime_before_recorded": before is not None,
        "runtime_after_verified": before is not None and after == before,
        "numeric_environment_before": fenv_before, "numeric_environment_after": fenv_after,
        "entry_cpu_seconds": time.process_time()-start_cpu, "process_cpu_seconds": time.process_time(),
        "entry_wall_seconds": time.monotonic()-start_wall,
        "actual_child_wall_seconds": child_elapsed(), "clock_ticks_per_second": clock_ticks,
        "max_rss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "new_metadata_jobs": 0, "profile_widened": False, "Fresh6_read": False, "no_retry": True}
    evidence.json("COMPLETION.json", final)
    index = sink.finish_parts()
    final["index"] = evidence_packets.write_control(str(output), "EVIDENCE_INDEX.json", index)
    final["index"] = {k: final["index"][k] for k in ("bytes", "sha256")}
    final["all_output_bytes_read_back"] = index["all_part_prefix_bytes_read_back"]
    final["completed"] = completed and not index["poisoned"] and index["record_attempts"] == index["completed_records"]
    # This is a success gate after every packet and INDEX readback.  The
    # earlier in-stream COMPLETION remains a pre-finalization observation.
    final["packet_finalization_scope"] = "full readback, then original40CPU/55childwall cooperation"
    final["guarded_slice_is_separate_from_raw_B_admission"] = True
    final["post_packet_process_cpu_seconds"] = time.process_time()
    final["post_packet_child_wall_seconds"] = child_elapsed()
    try:
        budget("after_full_packet_and_index_readback", index["completed_records"])
    except BaseException as exc:
        final["completed"] = False
        final["post_packet_budget_error"] = {"type": type(exc).__name__, "message": str(exc)[:500]}
    result_pin = evidence_packets.write_control(str(output), "RESULT.json", final)
    print(json.dumps({"key": config["key"], "completed": final["completed"], "result": result_pin}, sort_keys=True))
    return 0 if final["completed"] else 2
