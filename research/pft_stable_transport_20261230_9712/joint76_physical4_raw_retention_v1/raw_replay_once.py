"""One prepared physical4 replay retaining every original JSON reply.
No solver/model/NPZ/RNE/network/subprocess. A reviewed owning outer must observe
full process termination and wait4; self timing below stops before final output.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import resource
import signal
import stat
import sys
import time

MIB = 1 << 20
SCHEMA = "pft.physical4.raw-retained-once.v1"
PINS = {
    "input": (86463, "1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316"),
    "witness": (2778927, "7dabb75f9ca4d16675b3b6fda055dc914668eedbdc5d1797c8dcabed1d4b3031"),
    "summary": (8293, "a1436bcc61852f468775cde188afd1c1f2a6388b8cf695fae5bbb7d3f2550c21"),
    "terminal": (6414, "bc8f378e67c796da6ed0e6e8f3f494b57178e38fd8817d6021535c9c9f08fd0a"),
}
INPUT_NAMES = {"input": "AFFINE_INPUT_V1.json", "witness": "SCHUR_WITNESS.private.json",
               "summary": "SCHUR_SUMMARY.json", "terminal": "OUTER_RUN_RECEIPT.json"}
SOURCE_PINS = {
    "physical_replay.py": (21338, "acc41f5d45c6f30ddbe2d49e7f1d385fb5bb76b4bed7bdce7b80174bb88540ae"),
    "affine_actual_spec.py": (6193, "1bfb7eef2eb77531b6650ba5bdd153fcee112e716df28ae1011b84d686feb0c2"),
    "raw_archive.py": (9288, "f33189baeb46ed7f4cb7620222a912d7a74cf7fec1291550130b43f0b72a8b8c"),
    "FIXED_WITNESS_CAPACITY_V1.json": (27230, "4b60717e09d22803773600635dd27ee369c53a783fcde40d56f8d111339d6129"),
    "ORIGINAL_SOURCE_FREEZE_V1.json": (1162, "ac4edb580c4756123946df77c03ec65f846030e4f5b3e554487bfeb9732f1488"),
}
SOURCE_NAMES = set(SOURCE_PINS) | {"raw_replay_once.py"}
SHA = re.compile(r"[0-9a-f]{64}")
R = {"schema": SCHEMA, "status": "entered", "phase": "entry", "errors": [],
     "calls": {"prepare": {"attempted": 0, "returned": 0, "validated": 0},
               "generate": {"attempted": 0, "returned": 0, "validated": 0},
               "merge": {"attempted": 0, "returned": 0, "validated": 0}},
     "io": {}, "source_before": {}, "source_after": {}, "input_before": {},
     "input_after": {}, "retained": {}, "core_traces": [],
     "physical_network_calls": 0, "worker_processes": 1,
     "automatic_retry": False, "scientific_execution_kind": "same_process_four_physical_blocks"}
OUT = None


class Rejected(Exception):
    pass


def need(ok, code):
    if not ok:
        raise Rejected(code)


def tick(key, n=1):
    R["io"][key] = R["io"].get(key, 0) + n


def identity(raw):
    tick("sha_attempted")
    got = hashlib.sha256(raw).hexdigest()
    tick("sha_returned"); tick("sha_returned_bytes", len(raw))
    return {"bytes": len(raw), "sha256": got}


def error(exc, phase):
    item = {"phase": phase, "type": type(exc).__name__[:80],
            "code": str(exc) if isinstance(exc, Rejected) else "ORDINARY_EXCEPTION"}
    eno = getattr(exc, "errno", None)
    if type(eno) is int and -(1 << 31) <= eno < (1 << 31):
        item["errno"] = eno
    R["errors"].append(item)


def opened(path, mode):
    flags = os.O_NOFOLLOW | (os.O_RDONLY if mode == "rb" else os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    tick("open_attempted")
    fd = os.open(path, flags, 0o600)
    tick("open_returned")
    try:
        need(stat.S_ISREG(os.fstat(fd).st_mode), "REGULAR_FILE")
        handle = os.fdopen(fd, mode)
    except BaseException:
        os.close(fd)
        raise
    return handle


def read_bound(path, maximum):
    tick("file_read_attempted")
    with opened(path, "rb") as handle:
        raw = handle.read(maximum + 1)
        tick("file_read_returned"); tick("file_read_returned_bytes", len(raw))
    need(len(raw) <= maximum, "READ_CAP")
    tick("file_read_closed_and_within_cap")
    return raw


def pinned(path, pin):
    raw = read_bound(path, pin[0])
    got = identity(raw)
    need(got == {"bytes": pin[0], "sha256": pin[1]}, "FILE_PIN")
    tick("pinned_file_validated")
    return raw, got


def json_bytes(value, cap):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    need(len(raw) <= cap, "JSON_CAP")
    return raw


def store_raw(name, raw, cap):
    need(OUT is not None and type(raw) is bytes and len(raw) <= cap, "OUTPUT_CAP")
    need(re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", name), "OUTPUT_NAME")
    record = {"write_attempted": True, "write_closed": False, "readback_verified": False}
    R["retained"][name] = record
    with opened(OUT / name, "wb") as handle:
        offset = 0
        while offset < len(raw):
            piece = raw[offset:offset+65536]
            tick("file_write_attempted"); n = handle.write(piece); tick("file_write_returned")
            need(type(n) is int and 0 < n <= len(piece), "WRITE_PROGRESS")
            tick("file_write_returned_bytes", n); offset += n
        handle.flush(); os.fsync(handle.fileno())
    record["write_closed"] = True
    expected = identity(raw)
    again = read_bound(OUT / name, cap)
    need(identity(again) == expected and again == raw, "OUTPUT_READBACK")
    record.update(expected, readback_verified=True)
    return expected


def load_module(name, root):
    need(name not in sys.modules, "PRELOADED_MODULE")
    location = root / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, location)
    need(spec is not None and spec.loader is not None, "IMPORT_SPEC")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    need(Path(module.__file__).resolve() == location.resolve(), "IMPORT_ORIGIN")
    return module


def timeout(unused_signal, unused_frame):
    raise Rejected("WALL_DEADLINE")


def limits():
    need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize, "PYTHON_FLAGS")
    need(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 13, 18), "PYTHON_VERSION")
    need(sys.platform == "linux" and os.uname().machine == "x86_64", "PLATFORM")
    resource.setrlimit(resource.RLIMIT_CPU, (120, 125))
    resource.setrlimit(resource.RLIMIT_AS, (256 * MIB, 256 * MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * MIB, 8 * MIB))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    affinity = sorted(os.sched_getaffinity(0))
    need(bool(affinity), "AFFINITY_EMPTY")
    os.sched_setaffinity(0, {affinity[0]})
    current = os.getpriority(os.PRIO_PROCESS, 0)
    if current < 15:
        os.nice(15-current)
    R["actual_limits"] = {
        "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "as": list(resource.getrlimit(resource.RLIMIT_AS)),
        "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.getpriority(os.PRIO_PROCESS, 0),
    }
    need(R["actual_limits"]["cpu"] == [120, 125]
         and R["actual_limits"]["as"] == [256*MIB, 256*MIB]
         and R["actual_limits"]["fsize"] == [8*MIB, 8*MIB]
         and len(R["actual_limits"]["affinity"]) == 1
         and R["actual_limits"]["nice"] >= 15, "LIMIT_READBACK")
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(150)


def scientific(core, inputs, freeze_sha):
    trace = {}; R["core_traces"].append(trace)
    R["phase"] = "prepare"; R["calls"]["prepare"]["attempted"] += 1
    made = core.prepare(inputs["input"], inputs["witness"], inputs["summary"],
                        inputs["terminal"], freeze_sha, trace)
    R["calls"]["prepare"]["returned"] += 1
    need(type(made) is dict and type(made["common"]) is bytes
         and len(made["packets"]) == 4 and SHA.fullmatch(made["context_sha256"]), "PREPARE_RESULT")
    R["calls"]["prepare"]["validated"] += 1
    common, packets, context = made["common"], made["packets"], made["context_sha256"]
    R["context_sha256"] = context
    R["logical_outbound_wire_bytes"] = made["wire_bytes"]
    store_raw("COMMON.json", common, 4*MIB)
    for block, packet in enumerate(packets):
        store_raw("PACKET_%d.json" % block, packet, 32768)
    # All common/packets are fully persisted and read back before any worker.
    replies = []
    for block, packet in enumerate(packets):
        R["phase"] = "generate_%d" % block
        trace = {}; R["core_traces"].append(trace)
        R["calls"]["generate"]["attempted"] += 1
        raw = core.generate(common, packet, context, trace)
        R["calls"]["generate"]["returned"] += 1
        need(type(raw) is bytes and len(raw) <= 8*MIB, "REPLY_BYTES")
        if len(raw) > 3*MIB:
            # Preserve a counterexample to the fixed-input size proof verbatim.
            # Stop before any later worker or merge; no codec/summary substitutes.
            R["phase"] = "reply_%d_fixed_bound_failure" % block
            store_raw("REPLY_%d.bound_failed.json" % block, raw, 8*MIB)
            raise Rejected("FIXED_REPLY_BOUND")
        store_raw("REPLY_%d.json" % block, raw, 3*MIB)
        R["calls"]["generate"]["validated"] += 1
        replies.append(raw)
    R["phase"] = "merge"
    trace = {}; R["core_traces"].append(trace)
    R["calls"]["merge"]["attempted"] += 1
    merged = core.merge(common, packets, tuple(replies), context, trace)
    R["calls"]["merge"]["returned"] += 1
    need(type(merged) is bytes and len(merged) <= 8*MIB, "MERGED_BYTES")
    store_raw("MERGED.json", merged, 8*MIB)
    R["calls"]["merge"]["validated"] += 1
    R["core_completed"] = True
    R["logical_reply_bytes"] = [len(raw) for raw in replies]
    R["retained_reply_bytes"] = [len(raw) for raw in replies]
    R["reply_encoding_changed"] = False
    R["scope"] = {"exact_sealed_candidate_replay": True, "new_solver": False,
                  "new_f32_rounding": False, "model_forward": False,
                  "physical_network": False, "live_owner_cas": False,
                  "multi_host_execution": False}


def main():
    global OUT
    wall0, cpu0 = time.monotonic(), time.process_time()
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    source_pins, inputs = {}, {}
    try:
        limits()
        need(SHA.fullmatch(args.freeze_sha256), "FREEZE_SHA")
        freeze_raw = read_bound(root / "SOURCE_FREEZE_RAW_V1.json", 65536)
        freeze_id = identity(freeze_raw)
        need(freeze_id["sha256"] == args.freeze_sha256, "FREEZE_PIN")
        freeze = json.loads(freeze_raw)
        need(freeze["schema"] == "pft.physical4.raw-retention.execution-freeze.v1"
             and set(freeze["files"]) == SOURCE_NAMES, "FREEZE_FIELDS")
        for name in sorted(SOURCE_NAMES):
            pin = freeze["files"][name]
            need(type(pin) is dict and set(pin) == {"bytes", "sha256"}
                 and type(pin["bytes"]) is int and 0 < pin["bytes"] <= 65536
                 and type(pin["sha256"]) is str and SHA.fullmatch(pin["sha256"]), "SOURCE_PIN_SCHEMA")
            source_pins[name] = (pin["bytes"], pin["sha256"])
            if name in SOURCE_PINS:
                need(source_pins[name] == SOURCE_PINS[name], "FROZEN_SOURCE_IDENTITY")
            unused, got = pinned(root / name, source_pins[name])
            R["source_before"][name] = got
        need(sum(x[0] for x in source_pins.values()) + len(freeze_raw) <= 131072, "SOURCE_TOTAL")
        args.output.mkdir(mode=0o700, parents=False, exist_ok=False)
        OUT = args.output
        R["execution_freeze"] = freeze_id
        store_raw("EXECUTION_FREEZE.json", freeze_raw, 65536)
        for name in sorted(source_pins):
            raw, unused = pinned(root / name, source_pins[name])
            store_raw("SOURCE__" + name, raw, 65536)
        for name in PINS:
            raw, got = pinned(args.inputs / INPUT_NAMES[name], PINS[name])
            inputs[name] = raw; R["input_before"][name] = got
            store_raw("INPUT__" + INPUT_NAMES[name], raw, PINS[name][0])
        store_raw("INTENT.json", json_bytes({
            "schema": SCHEMA, "status": "intent",
            "execution_freeze": freeze_id, "input_before": R["input_before"],
            "planned_calls": {"prepare": 1, "generate": 4, "merge": 1},
            "original_source_freeze_sha256": SOURCE_PINS["ORIGINAL_SOURCE_FREEZE_V1.json"][1],
            "physical_blocks": [[0,32],[32,64],[64,96],[96,128]],
            "retry": False, "partial_reply_is_global": False}, 16384), 16384)
        load_module("affine_actual_spec", root)
        core = load_module("physical_replay", root)
        need(core.PINS == PINS and core.REPLY_CAP == 8*MIB
             and core.BLOCKS == ((0,32),(32,64),(64,96),(96,128)), "MODULE_CONSTANTS")
        scientific(core, inputs, args.freeze_sha256)
    except BaseException as exc:
        error(exc, R["phase"])
    finally:
        signal.alarm(0)
        for name, pin in source_pins.items():
            try:
                unused, got = pinned(root / name, pin)
                R["source_after"][name] = got
            except BaseException as exc:
                error(exc, "source_after_" + name)
        for name in R["input_before"]:
            try:
                unused, got = pinned(args.inputs / INPUT_NAMES[name], PINS[name])
                R["input_after"][name] = got
            except BaseException as exc:
                error(exc, "input_after_" + name)
    complete = (R.get("core_completed") is True and not R["errors"]
                and R["source_before"] == R["source_after"]
                and R["input_before"] == R["input_after"]
                and R["calls"] == {
                    "prepare": {"attempted":1,"returned":1,"validated":1},
                    "generate": {"attempted":4,"returned":4,"validated":4},
                    "merge": {"attempted":1,"returned":1,"validated":1}})
    R["status"] = "completed_exact_replay" if complete else "failed"
    R["self_cost_before_final_serialization"] = {
        "wall_seconds": time.monotonic()-wall0, "cpu_seconds": time.process_time()-cpu0,
        "maxrss_kib_observed": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "whole_process_cost": False}
    try:
        if OUT is not None:
            store_raw("TRACE.json", json_bytes(R, MIB-65536-16384), MIB-65536-16384)
    except BaseException as exc:
        complete = False; error(exc, "trace_retention"); R["status"] = "failed"
    small = {"schema": SCHEMA, "status": R["status"], "calls": R["calls"],
             "errors": R["errors"], "context_sha256": R.get("context_sha256"),
             "whole_process_wait4_required_from_outer": True,
             "self_cost_before_final_serialization": R["self_cost_before_final_serialization"],
             "trace_name": "TRACE.json" if OUT is not None else None,
             "scientific_replay_complete": complete}
    # File and stdout are independent; neither a missing file nor failed flush
    # can be reclassified as a successful transport.
    try:
        if OUT is not None:
            store_raw("STATUS.json", json_bytes(small, 65536), 65536)
    except BaseException as exc:
        complete = False; error(exc, "status_retention")
        small["status"] = "failed"; small["scientific_replay_complete"] = False
    try:
        sys.stdout.buffer.write(json_bytes(small, 65536)); sys.stdout.buffer.flush()
    except BaseException:
        return 1
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
