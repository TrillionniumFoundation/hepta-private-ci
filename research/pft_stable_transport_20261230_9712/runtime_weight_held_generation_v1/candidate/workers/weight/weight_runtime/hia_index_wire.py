"""Source-only wire and response adapters for a real existing HIA runner.

This module does not load an ELF, start a process, call a model, own a lease, or
authorize execution. It prepares the exact run_native_batch arguments and checks
its complete returned record. The Runtime owner must retain raw results before
calling accept_result and must never retry a started or UNKNOWN invocation.
"""
import hashlib
import re

ENTRY = "q16_cell_index_bounded_v2"
ABI = "hepta.hia.agent.borrowed-byte-snapshots.v1"
ELF_PIN = {"bytes": 22224, "sha256": "4366a3b64b8e74c62dc56f44be9b6c319154fc72d81d79e5c9fdaaf92603cae2"}
BODY_BYTES, QUERY_BYTES, CELLS = 6272, 512, 12
MEMORY_BYTES, MAX_CALL_WALL_MS = 268435456, 10000


class WireRejected(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise WireRejected(code)


def _uint(value, upper):
    return type(value) is int and 0 <= value <= upper


def _pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _generation(text):
    need(type(text) is str and re.fullmatch(r"0|[1-9][0-9]{0,19}", text) is not None,
         "GENERATION_CANONICAL")
    value = int(text)
    need(value <= (1 << 64) - 1, "GENERATION_RANGE")
    return value


def _check_pin(pin, expected_bytes):
    need(type(pin) is dict and set(pin) == {"bytes", "sha256"} and
         type(pin["bytes"]) is int and pin["bytes"] == expected_bytes and
         type(pin["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]) is not None,
         "PIN_SCHEMA")


def make_call(elf, query, body, generation, frozen_body_pin, timeout_ms):
    """Pure preparation, not execution. The supplied timeout is remaining budget."""
    need(type(elf) is bytes and _pin(elf) == ELF_PIN, "QUALIFIED_ELF_IDENTITY")
    need(type(query) is bytes and len(query) == QUERY_BYTES, "QUERY_EXTENT")
    need(type(body) is bytes and len(body) == BODY_BYTES, "BODY_EXTENT")
    _check_pin(frozen_body_pin, BODY_BYTES)
    need(_pin(body) == frozen_body_pin, "FROZEN_PACKED_BODY_IDENTITY")
    gen = _generation(generation)
    need(body[:8] == b"PFTGIV2\0" and int.from_bytes(body[8:12], "little") == 2 and
         int.from_bytes(body[12:16], "little") == CELLS and
         int.from_bytes(body[16:24], "little") == gen and
         int.from_bytes(body[24:28], "little") == 128 and body[28:32] == bytes(4),
         "PACKED_HEADER_BINDING")
    need(type(timeout_ms) is int and 1 <= timeout_ms <= MAX_CALL_WALL_MS,
         "REMAINING_NATIVE_TIME")
    signature = {"abi": ABI, "max_buffer_bytes": 33312,
                 "params": ["readbuf", "readbuf", "u32", "u32"], "returns": ["u32"]}
    cases = [{"function": ENTRY, "arguments": [
        {"bytes_hex": query.hex()}, {"bytes_hex": body.hex()},
        gen & 0xffffffff, gen >> 32]}]
    snapshots = [{"argument": 0, "kind": "readbuf", "byte_length": QUERY_BYTES,
                  "sha256": hashlib.sha256(query).hexdigest()},
                 {"argument": 1, "kind": "readbuf", "byte_length": BODY_BYTES,
                  "sha256": frozen_body_pin["sha256"]}]
    return {"signatures": {ENTRY: signature}, "cases": cases,
            "kwargs": {"warmup": 0, "repetitions": 1, "timeout_ms": timeout_ms,
                       "memory_bytes": MEMORY_BYTES,
                       "foreign_buffer_exports": ((ENTRY, 33312),),
                       "capture_buffers": False},
            "expected_buffers": snapshots, "generation": generation,
            "elf_identity": dict(ELF_PIN), "body_identity": dict(frozen_body_pin),
            "query_identity": _pin(query)}


def accept_result(result, call, trace):
    """Return a provider-shaped route only after full terminal/byte checks.

    The actual caller must persist the complete result separately, including
    rejected, late, faulted, or UNKNOWN results. This function never retries.
    No elapsed time from this record is CPU or a speedup measurement.
    """
    need(type(trace) is dict and not trace, "FRESH_TRACE_REQUIRED")
    trace.update(status="checking", raw_result=result, route=None, returned=False,
                 retry_allowed=False, actual_model_execution=False)
    try:
        need(type(result) is dict, "RUNNER_RESULT_TYPE")
        need(result.get("termination_confirmed") is True, "TERMINATION_UNKNOWN")
        need(result.get("started") is True and result.get("status") == "returned" and
             type(result.get("returncode")) is int and result["returncode"] == 0,
             "NATIVE_NOT_RETURNED")
        report = result.get("report")
        need(type(report) is dict and report.get("schema") == "hepta.hia.agent.native-observation.v1" and
             report.get("artifact_sha256") == ELF_PIN["sha256"] and report.get("complete") is True,
             "NATIVE_REPORT_IDENTITY")
        for field, expected in (("planned_cases", 1), ("completed_cases", 1),
                                ("warmup", 0), ("repetitions", 1), ("measured_calls", 1)):
            need(type(report.get(field)) is int and report[field] == expected, "NATIVE_CALL_COUNT")
        observations = report.get("observations")
        need(type(observations) is list and len(observations) == 1, "OBSERVATION_ROSTER")
        row = observations[0]
        need(type(row) is dict and row.get("status") == "returned" and
             row.get("mismatch") is False and ("abi_status" not in row or
             type(row["abi_status"]) is int and row["abi_status"] == 0),
             "ABI_OR_NATIVE_OBSERVATION_REJECTED")
        need(row.get("buffers") == call["expected_buffers"] and
             result.get("buffer_snapshots") == [{"case": 0, "buffers": call["expected_buffers"]}],
             "READBUF_POSTEXIT_IDENTITY")
        values = row.get("values")
        need(type(values) is list and len(values) == 1 and _uint(values[0], 0xffffffff),
             "CORE_U32_RETURN")
        code = values[0]
        trace.update(core_u32=code, generation=call["generation"],
                     query_identity=call["query_identity"], body_identity=call["body_identity"],
                     elf_identity=call["elf_identity"])
        if 0 <= code <= CELLS:
            route, reason = code, "miss" if code == 0 else "cell_hit"
        elif code == 0x80000000:
            # Query length was already exact. Only the Core's domain rejection
            # maps to parent. A later nonfinite full-head output still rejects.
            route, reason = 0, "invalid_query_domain_parent"
        else:
            names = {0x80000001: "INVALID_BODY", 0x80000002: "ALLOCATION_FAILURE",
                     0x80000003: "GENERATION_MISMATCH"}
            raise WireRejected(names.get(code, "UNDECLARED_CORE_RESULT"))
        trace.update(status="accepted_route_only", route=route, cell_index=route - 1 if route else None,
                     reason=reason, returned=True,
                     same_model_full_head_completed=False, parent_restored=False)
        return trace
    except BaseException as error:
        trace["status"] = "rejected_or_interrupted"
        trace["error_type"] = type(error).__name__
        if isinstance(error, WireRejected):
            trace["error_code"] = str(error)
        raise
