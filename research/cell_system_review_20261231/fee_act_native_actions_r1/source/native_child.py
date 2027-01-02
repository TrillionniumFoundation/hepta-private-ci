"""Exactly 8,633 fixed ACT native calls; no generated cases or reference calls."""
import time
START = time.monotonic()
CPU = time.process_time()
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import traceback

OUT = None
LAST = None
COUNTS = {"entered": 0, "completed": 0, "success": 0, "core_refusal": 0,
          "abi_extent": 0, "abi_alias": 0, "uncertain": 0, "unexpected": 0}
C = None
LOGS = None


def expire(signum, frame):
    raise TimeoutError("native child wall deadline")


def bootstrap():
    request_path = Path(sys.argv[1])
    raw = request_path.read_bytes()
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
        raise ValueError("child request bytes")
    request = json.loads(raw)
    root = Path(request["frozen_root"])
    protocol_raw = (root / "PROTOCOL_R0.private.json").read_bytes()
    if hashlib.sha256(protocol_raw).hexdigest() != request["protocol_sha256"]:
        raise ValueError("child protocol identity")
    protocol = json.loads(protocol_raw)
    before = (root / "source/native_common.py").read_bytes()
    wanted = protocol["files"]["source/native_common.py"]
    if len(before) != wanted["bytes"] or hashlib.sha256(before).hexdigest() != wanted["sha256"]:
        raise ValueError("common controller before import")
    sys.path.insert(0, str(root / "source"))
    import native_common
    return request, protocol, protocol_raw, native_common


class Ledger:
    def __init__(self, root):
        self.root = root
        self.active = None
        self.streams = {}
        self.rows = {"intent": 0, "return": 0}
        self.bytes = 0

    def write(self, kind, ordinal, value):
        C.need(kind in self.rows and self.rows[kind] == ordinal, "ledger order")
        shard = ordinal // C.SHARD_ROWS
        name = f"{kind}_{shard:02d}.jsonl"
        if name not in self.streams:
            if len(self.streams) >= 2:
                for old in tuple(self.streams):
                    if int(old.split("_")[1].split(".")[0]) < shard:
                        os.fsync(self.streams[old].fileno())
                        self.streams[old].close()
                        del self.streams[old]
            self.streams[name] = (self.root / name).open("xb", buffering=0)
        raw = C.encode(value)
        C.need(len(raw) <= C.LINE_CAP and self.bytes + len(raw) <= C.TOTAL_CAPTURE_CAP,
               "fixed capture byte bound")
        remaining = memoryview(raw)
        while remaining:
            n = self.streams[name].write(remaining)
            C.need(type(n) is int and n > 0, "complete ledger write")
            remaining = remaining[n:]
        os.fsync(self.streams[name].fileno())
        self.rows[kind] += 1
        self.bytes += len(raw)

    def close(self):
        for stream in self.streams.values():
            if not stream.closed:
                os.fsync(stream.fileno())
                stream.close()
        self.streams.clear()


def buffers_for(row):
    logical = [bytes.fromhex(row[key]) for key in
               ("source_hex", "output_before_hex", "workspace_before_hex")]
    canary = b"\xc7" * 32
    if row["layout"] == "disjoint":
        payloads = [raw if raw else b"\x5d" for raw in logical]
        before = [canary + raw + canary for raw in payloads]
        ranges = [{"allocation": i, "offset": 32, "length": len(raw)}
                  for i, raw in enumerate(logical)]
        wanted = list(before)
        for i, key in ((1, "output_after_hex"), (2, "workspace_after_hex")):
            observed = bytes.fromhex(row[key])
            C.need(len(observed) == len(logical[i]), "expected logical extent")
            if logical[i]:
                wanted[i] = canary + observed + canary
    elif row["layout"] == "source_output_overlap":
        C.need(row["ordinal"] == 8632 and row["expected_return_code"] == 4 << 32,
               "one frozen ABI alias")
        origin = row["origin"]
        shared = bytes.fromhex(origin["shared_before_hex"])
        C.need(len(shared) == origin["shared_allocation_bytes"] == 104 and
               origin["source_offset"] == 0 and origin["output_offset"] == 8 and
               shared[:32] == logical[0] and shared[8:104] == logical[1] and
               logical[2] == b"", "coherent single live alias allocation")
        before = [canary + shared + canary, canary + b"\x5d" + canary]
        ranges = [{"allocation": 0, "offset": 32, "length": 32},
                  {"allocation": 0, "offset": 40, "length": 96},
                  {"allocation": 1, "offset": 32, "length": 0}]
        wanted = list(before)
        C.need(row["output_after_hex"] == row["output_before_hex"] and
               row["workspace_after_hex"] == row["workspace_before_hex"],
               "alias rejects before every write")
    else:
        raise ValueError("unfrozen native buffer layout")
    C.need(sum(map(len, before)) <= 389, "full owned allocation bound")
    owned = [ctypes.create_string_buffer(raw, len(raw)) for raw in before]
    args = []
    for r in ranges:
        C.need(0 <= r["offset"] <= len(before[r["allocation"]]) and
               0 <= r["length"] <= len(before[r["allocation"]]) - r["offset"],
               "live allocation covers complete foreign range")
        args.extend((ctypes.addressof(owned[r["allocation"]]) + r["offset"], r["length"]))
    return before, wanted, owned, ranges, args


def main():
    global OUT, C, LOGS, LAST
    request, protocol, protocol_raw, C = bootstrap()
    C.need(request["schema"] == "fee-act.native-child-request.r0" and
           protocol["schema"] == "fee-act.native-protocol.r0", "fixed child schemas")
    root = Path(request["frozen_root"])
    OUT = Path(request["output"])
    OUT.mkdir(mode=0o700)
    (OUT / "calls").mkdir(mode=0o700)
    C.need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
           "fresh isolated no-site/no-write interpreter")
    C.need(signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL, "default child disposition")
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 200 - (time.monotonic() - START)))
    compiler = Path(request["compiler_root"])
    inventory_raw = C.read_regular(root / "inputs/COMPILER_SOURCE_INVENTORY.json")
    C.guard_compiler(compiler, inventory_raw)
    assembly, program_module, native, runner = C.preload_official(compiler)
    # Parent initially retains a CPU hard limit >=180 until this child is forked.
    # This official routine sets PDEATHSIG/checks the original parent and lowers
    # AS to512MiB, CPU to180/180, core to0, dumpability to0 and each file to8MiB.
    runner._child_setup(request["parent_pid"], 512 * C.MiB, 180)
    C.need(os.getppid() == request["parent_pid"], "original parent identity")
    frozen_environment = C.strict_json(C.read_regular(root / "FROZEN_ENVIRONMENT_R0.private.json"))
    C.save(OUT / "INTENT.private.json", {
        "schema": "fee-act.native-child-intent.r0", "request": C.pin(C.read_regular(sys.argv[1])),
        "protocol_sha256": request["protocol_sha256"], "planned_calls": 8633,
        "warmup_calls": 0, "automatic_retries": 0,
        "limits": {"CPU_soft_hard": [180, 180], "wall_seconds": 200,
                   "AS_bytes": 512 * C.MiB, "per_file_bytes": 8 * C.MiB}})
    before_inputs = C.guard_inputs(root, protocol, C.pin(protocol_raw))
    C.save(OUT / "INPUTS_BEFORE.private.json", before_inputs)
    C.save(OUT / "ENVIRONMENT_BEFORE.private.json",
           C.audit_environment(frozen_environment, compiler, root, protocol))
    artifact = C.read_regular(request["artifact"], 4 * C.MiB)
    C.need(C.pin(artifact) == request["artifact_pin"], "actual retained native artifact")
    records = C.expected_records(C.read_regular(root / "inputs/MATHEMATICAL_EXPECTATIONS_R2.zip"))
    signatures = {"f0": {"abi": runner.BUFFER_PROFILE,
                         "params": ["readbuf", "mutbuf", "mutbuf"], "returns": ["u32"]}}
    LOGS = Ledger(OUT / "calls")
    success_modes = {}
    groups = {}
    total_native_ns = 0
    with runner._sealed_native_functions(artifact, signatures) as functions:
        function = functions["f0"]
        C.need(function.restype is ctypes.c_uint64, "packed ABI unsigned64 return")
        C.save(OUT / "SEALED_MAPPING_OBSERVATION.private.json", {
            "artifact": C.pin(artifact), "loader": "official _sealed_native_functions",
            "actual_entry_address": ctypes.cast(function, ctypes.c_void_p).value,
            "maps": C.mappings(), "binding_verified_before_first_call": True})
        for line, row in records:
            ordinal = row["ordinal"]
            C.need(COUNTS["entered"] == COUNTS["completed"] == ordinal, "sole call order")
            before, wanted, allocations, ranges, arguments = buffers_for(row)
            intent = {"ordinal": ordinal, "group": row["group"], "layout": row["layout"],
                      "expected_record_sha256": C.sha(line), "ranges": ranges,
                      "owned_before_hex": [x.hex() for x in before]}
            LOGS.write("intent", ordinal, intent)
            COUNTS["entered"] += 1
            call_start = time.monotonic_ns()
            value = function(*arguments)
            elapsed = time.monotonic_ns() - call_start
            COUNTS["completed"] += 1
            after = [ctypes.string_at(ctypes.addressof(buf), len(raw))
                     for buf, raw in zip(allocations, before)]
            LAST = {"ordinal": ordinal, "expected_record_sha256": C.sha(line),
                    "return_code": value, "native_elapsed_ns": elapsed,
                    "owned_after_hex": [x.hex() for x in after]}
            # Actual return and every live allocation are saved before comparison.
            LOGS.write("return", ordinal, LAST)
            total_native_ns += elapsed
            category = {96: "success", 0xffffffff: "core_refusal",
                        1 << 32: "abi_extent", 4 << 32: "abi_alias",
                        0xfffffffd: "uncertain"}.get(value, "unexpected")
            COUNTS[category] += 1
            C.need(value == row["expected_return_code"], "exact packed return at " + str(ordinal))
            C.need(after == wanted, "all owned bytes/redzones at " + str(ordinal))
            if value == 96:
                output = after[ranges[1]["allocation"]][ranges[1]["offset"]:
                         ranges[1]["offset"] + ranges[1]["length"]]
                mode = int.from_bytes(output[56:64], "little")
                success_modes[str(mode)] = success_modes.get(str(mode), 0) + 1
            groups[row["group"]] = groups.get(row["group"], 0) + 1
        function = None
    LOGS.close()
    C.need(COUNTS == {"entered": 8633, "completed": 8633, "success": 8591,
           "core_refusal": 39, "abi_extent": 2, "abi_alias": 1,
           "uncertain": 0, "unexpected": 0}, "complete fixed native call counts")
    C.need(LOGS.rows == {"intent": 8633, "return": 8633}, "complete capture rows")
    C.save(OUT / "INPUTS_AFTER.private.json", C.guard_inputs(root, protocol, C.pin(protocol_raw)))
    C.save(OUT / "COMPILER_AFTER.private.json", C.guard_compiler(compiler, inventory_raw))
    C.save(OUT / "ENVIRONMENT_AFTER.private.json",
           C.audit_environment(frozen_environment, compiler, root, protocol))
    result = {"schema": "fee-act.native-child-result.r0", "status": "passed",
              "calls": COUNTS, "groups": groups, "success_modes": success_modes,
              "native_elapsed_ns_sum": total_native_ns, "captures": LOGS.rows,
              "captured_bytes": LOGS.bytes, "artifact": C.pin(artifact),
              "full_redzones_and_zero_length_dummy_preserved": True,
              "single_alias_allocation_checked": True,
              "wall_seconds": time.monotonic() - START,
              "CPU_seconds": time.process_time() - CPU,
              "maximum_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "reference_calls": 0, "VM_calls": 0, "warmup_calls": 0,
              "new_samples": 0, "fit_calls": 0, "owner_calls": 0}
    C.save(OUT / "RESULT.json", result)
    C.fsync_directory(OUT / "calls")
    C.fsync_directory(OUT)
    C.need(time.monotonic() - START < 200, "child final wall check")
    print(C.encode({"status": "passed", "calls": COUNTS}).decode(), end="", flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if LOGS is not None:
            try:
                LOGS.close()
            except BaseException:
                pass
        if C is not None and OUT is not None:
            try:
                C.save(OUT / "FAILURE.json", {"type": type(error).__name__,
                    "message": str(error), "calls": COUNTS,
                    "last_observation": LAST, "traceback": traceback.format_exc()})
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
