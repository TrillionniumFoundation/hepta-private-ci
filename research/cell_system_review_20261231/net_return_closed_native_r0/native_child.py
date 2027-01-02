"""Fixed net-return retention batch using the original sealed-image loader."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time

START = time.monotonic()
CPU = time.process_time()
COUNTS = {"entered": 0, "completed": 0, "success": 0, "core_refusal": 0,
          "abi_refusal": 0, "idempotence": 0, "adjacency": 0}
OUT = None
LEDGER = None
OBSERVATIONS = None
LAST_OBSERVATION = None


def need(value, message):
    if not value:
        raise ValueError(message)


def raw_json(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def save(name, value):
    with (OUT / name).open("xb") as stream:
        stream.write(raw_json(value))
        stream.flush()
        os.fsync(stream.fileno())


def deadline(signum, frame):
    raise TimeoutError("native child wall budget")


def main():
    global OUT, LEDGER, OBSERVATIONS
    request_path = Path(sys.argv[1])
    request_raw = request_path.read_bytes()
    need(hashlib.sha256(request_raw).hexdigest() == sys.argv[2], "request bytes")
    request = json.loads(request_raw)
    OUT = Path(request["output"])
    OUT.mkdir(mode=0o700)
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "isolated interpreter")
    sys.path.insert(0, request["compiler"])
    from hepta.hia_agent_runner import BUFFER_PROFILE, _child_setup, _sealed_native_functions
    _child_setup(request["parent_pid"], 256 * 1024 * 1024, 30)
    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, 35)
    for path, expected in request["inputs"].items():
        need(identity(Path(path)) == expected, "child input changed: " + path)
    save("INTENT.json", {"schema": "hepta.net-return-closed.native-intent.r0",
                        "request_sha256": sys.argv[2], "native_calls_planned": 4095})
    data = Path(request["artifact"]).read_bytes()
    need(hashlib.sha256(data).hexdigest() == request["artifact_sha256"], "native artifact bytes")
    frozen = [json.loads(line) for line in Path(request["expected"]).read_bytes().splitlines()]
    need(len(frozen) == 2056 and [r["ordinal"] for r in frozen] == list(range(2056)),
         "complete fixed case order")
    LEDGER = (OUT / "CALL_INTENTS.jsonl").open("xb", buffering=0)
    OBSERVATIONS = (OUT / "CALL_RETURNS.jsonl").open("xb", buffering=0)
    signatures = {"f0": {"abi": BUFFER_PROFILE,
                         "params": ["readbuf", "mutbuf", "mutbuf"], "returns": ["u32"]}}
    with _sealed_native_functions(data, signatures) as functions:
        fn = functions["f0"]

        def invoke(cargs, call_identity, owned):
            global LAST_OBSERVATION
            call_id = COUNTS["entered"]
            intent = {"call_id": call_id, "identity": call_identity,
                      "range_lengths": cargs[1::2],
                      "owned_before_hex": [b.raw[:len(v)].hex() for b, v in owned]}
            LEDGER.write(raw_json(intent))
            os.fsync(LEDGER.fileno())
            LAST_OBSERVATION = {"phase": "entered", **intent}
            COUNTS["entered"] += 1
            value = fn(*cargs)
            COUNTS["completed"] += 1
            returned = {"call_id": call_id, "return_code": value,
                        "owned_after_hex": [b.raw[:len(v)].hex() for b, v in owned]}
            OBSERVATIONS.write(raw_json(returned))
            os.fsync(OBSERVATIONS.fileno())
            LAST_OBSERVATION = {"phase": "returned", **intent, **returned}
            if value == 112:
                COUNTS["success"] += 1
            elif value == 0xffffffff:
                COUNTS["core_refusal"] += 1
            else:
                COUNTS["abi_refusal"] += 1
            return value

        def separate(row, kind):
            original = [bytes.fromhex(row[k]) for k in
                        ("source_hex", "output_before_hex", "workspace_before_hex")]
            prefix, suffix = bytes([0xda]) * 32, bytes([0xcd]) * 32
            allocations = [prefix + raw + suffix for raw in original]
            buffers = [ctypes.create_string_buffer(raw, len(raw)) for raw in allocations]
            arguments = [v for buf, raw in zip(buffers, original)
                         for v in (ctypes.addressof(buf) + 32, len(raw))]
            value = invoke(arguments, {"kind": kind, "ordinal": row["ordinal"],
                                      "loan_offsets": [32, 32, 32]},
                           list(zip(buffers, allocations)))
            complete = [buf.raw[:len(raw)] for buf, raw in zip(buffers, allocations)]
            for raw, body in zip(complete, original):
                need(raw[:32] == prefix and raw[32 + len(body):] == suffix,
                     "source/output/workspace redzones")
            after = [raw[32:32 + len(body)] for raw, body in zip(complete, original)]
            actual = {"ordinal": row["ordinal"], "source_hex": after[0].hex(),
                      "output_before_hex": original[1].hex(),
                      "output_after_hex": after[1].hex(),
                      "workspace_before_hex": original[2].hex(),
                      "workspace_after_hex": after[2].hex(), "return_code": value}
            need(actual == row, "native full-byte mismatch at " + str(row["ordinal"]))
            return actual

        with (OUT / "BASE_RECORDS.jsonl").open("xb") as base_log, \
                (OUT / "IDEMPOTENCE_RECORDS.jsonl").open("xb") as repeat_log:
            for row in frozen:
                actual = separate(row, "base")
                base_log.write(raw_json(actual))
                if row["return_code"] == 112:
                    source = bytearray.fromhex(row["source_hex"])
                    expected = bytearray.fromhex(row["output_after_hex"])
                    selected = expected[48:56]
                    source[24:32] = selected
                    expected[24:32] = selected
                    repeated = dict(row, source_hex=source.hex(),
                                    output_after_hex=expected.hex())
                    result = separate(repeated, "idempotence")
                    COUNTS["idempotence"] += 1
                    repeat_log.write(raw_json(result))
            for stream in (base_log, repeat_log):
                stream.flush()
                os.fsync(stream.fileno())

        first = frozen[0]
        source = bytes.fromhex(first["source_hex"])
        before = bytes.fromhex(first["output_before_hex"])
        expected = bytes.fromhex(first["output_after_hex"])
        specials = []
        for family, status in (("extent", 1), ("null", 2), ("address_overflow", 3)):
            for which in range(3):
                values = [source, before, b""]
                if family == "extent":
                    values[which] = (values[which] + bytes(114))[:114]
                buffers = [ctypes.create_string_buffer(v, max(1, len(v))) for v in values]
                args = [x for b, v in zip(buffers, values)
                        for x in (ctypes.addressof(b), len(v))]
                if family == "null":
                    args[2 * which:2 * which + 2] = [0, 1]
                elif family == "address_overflow":
                    args[2 * which:2 * which + 2] = [(1 << 64) - 8, 16]
                value = invoke(args, {"kind": family, "range": which},
                               list(zip(buffers, values)))
                unchanged = [b.raw[:len(v)] == v for b, v in zip(buffers, values)]
                need(value == status << 32 and all(unchanged), family + " refusal")
                specials.append({"family": family, "range": which, "return_code": value,
                                 "owned_before_hex": [v.hex() for v in values],
                                 "owned_after_hex": [b.raw[:len(v)].hex() for b, v in zip(buffers, values)],
                                 "pointer_mode": family, "range_lengths": args[1::2]})
        for family in ("source_output", "source_workspace", "output_workspace"):
            combined = source + before[40:]
            shared = ctypes.create_string_buffer(combined, len(combined))
            source_buf = ctypes.create_string_buffer(source, len(source))
            output_buf = ctypes.create_string_buffer(before, len(before))
            if family == "source_output":
                args = [ctypes.addressof(shared), 48, ctypes.addressof(shared) + 8, 112, 0, 0]
                owned = [(shared, combined), (source_buf, source), (output_buf, before)]
            elif family == "source_workspace":
                args = [ctypes.addressof(source_buf), 48, ctypes.addressof(output_buf), 112,
                        ctypes.addressof(source_buf) + 8, 1]
                owned = [(source_buf, source), (output_buf, before)]
            else:
                args = [ctypes.addressof(source_buf), 48, ctypes.addressof(output_buf), 112,
                        ctypes.addressof(output_buf) + 8, 1]
                owned = [(source_buf, source), (output_buf, before)]
            value = invoke(args, {"kind": "alias_" + family}, owned)
            need(value == 4 << 32 and all(b.raw[:len(v)] == v for b, v in owned), "alias refusal")
            specials.append({"family": "alias_" + family, "return_code": value,
                             "owned_before_hex": [v.hex() for _, v in owned],
                             "owned_after_hex": [b.raw[:len(v)].hex() for b, v in owned],
                             "range_lengths": args[1::2]})
        for order in ("source_then_output", "output_then_source"):
            combined = source + before if order == "source_then_output" else before + source
            shared = ctypes.create_string_buffer(combined, len(combined))
            sp, op = (0, 48) if order == "source_then_output" else (112, 0)
            value = invoke([ctypes.addressof(shared) + sp, 48,
                            ctypes.addressof(shared) + op, 112,
                            ctypes.addressof(shared), 0],
                           {"kind": order}, [(shared, combined)])
            after = shared.raw[:len(combined)]
            wanted = source + expected if order == "source_then_output" else expected + source
            need(value == 112 and after == wanted, "adjacent live ranges")
            COUNTS["adjacency"] += 1
            specials.append({"family": order, "return_code": value,
                             "owned_before_hex": [combined.hex()], "owned_after_hex": [after.hex()],
                             "range_offsets": [sp, op, 0], "range_lengths": [48, 112, 0]})
        save("ABI_RECORDS.json", specials)
    need(COUNTS == {"entered": 4095, "completed": 4095, "success": 4052,
                    "core_refusal": 31, "abi_refusal": 12,
                    "idempotence": 2025, "adjacency": 2}, "exact native call inventory")
    for path, expected_pin in request["inputs"].items():
        need(identity(Path(path)) == expected_pin, "child input changed after execution")
    need(identity(OUT / "BASE_RECORDS.jsonl") == request["inputs"][request["expected"]],
         "original expected raw bytes exactly reproduced")
    result = {"schema": "hepta.net-return-closed.native-result.r0", "status": "passed",
              "calls": COUNTS, "artifact_sha256": request["artifact_sha256"],
              "base_records": identity(OUT / "BASE_RECORDS.jsonl"),
              "idempotence_records": identity(OUT / "IDEMPOTENCE_RECORDS.jsonl"),
              "abi_records": identity(OUT / "ABI_RECORDS.json"),
              "wall_seconds": time.monotonic() - START, "cpu_seconds": time.process_time() - CPU,
              "maximum_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "model_calls": 0, "owner_calls": 0, "new_task_samples": 0,
              "whole_reply_idempotence_claimed": False}
    for stream in (LEDGER, OBSERVATIONS):
        os.fsync(stream.fileno())
        stream.close()
    result["call_intents"] = identity(OUT / "CALL_INTENTS.jsonl")
    result["call_returns"] = identity(OUT / "CALL_RETURNS.jsonl")
    save("RESULT.json", result)
    print(raw_json(result).decode(), end="", flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        import traceback
        if OUT is not None:
            try:
                save("FAILURE.json", {"type": type(error).__name__, "error": str(error),
                                     "calls": COUNTS, "last_observation": LAST_OBSERVATION,
                                     "traceback": traceback.format_exc()})
            except BaseException:
                pass
        for stream in (LEDGER, OBSERVATIONS):
            if stream is not None and not stream.closed:
                os.fsync(stream.fileno())
                stream.close()
        traceback.print_exc()
        raise SystemExit(1)
