"""One finite native qualification; never regenerates, rebuilds or retries a kernel."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback
sys.dont_write_bytecode = True

WALL_SECONDS = 120


def source_guard(manifest_path, expected_sha):
    raw = manifest_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("frozen source manifest differs")
    manifest = json.loads(raw)
    source = Path(__file__).resolve().parent
    checked = []
    for row in manifest["source_files"]:
        name = row["path"]
        if Path(name).name != name:
            raise ValueError("source filename is not local")
        content = (source / name).read_bytes()
        if len(content) != row["bytes"] or hashlib.sha256(content).hexdigest() != row["sha256"]:
            raise ValueError("source bytes differ: " + name)
        checked.append(row)
    return checked


def run(args, output, start, progress):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from wire import Q, READ, FRAME_BYTES, genesis, encode, words, signed, decode
    from wire import verify_binding, reject_overlap
    from cases import EXPECTED, chain_plan, arithmetic_plan, rejection_plan
    from native import Native, save, save_json
    from reference_integer import evaluate
    from reference_fraction import one_step, ContinuousHistory
    deadline = start + WALL_SECONDS * 1000000000

    def current():
        if time.perf_counter_ns() >= deadline:
            raise TimeoutError("the original qualification deadline elapsed")

    native = Native(args.library, args.library_sha256, output / "calls")
    progress["native"] = native
    counts = {key: 0 for key in ("history", "arithmetic", "long_output", "native_rejections")}
    records = []
    progress["counts"], progress["records"] = counts, records
    snapshots = {"genesis": genesis()}
    snapshot_index = {"genesis": {"source": "declared_zero_genesis", "sha256": hashlib.sha256(snapshots["genesis"]).hexdigest()}}
    save(output / "GENESIS.bin", snapshots["genesis"])

    def checked(case_id, raw_input, category, *, output_capacity=FRAME_BYTES,
                workspace_length=0, literal_status=None):
        current()
        verify_binding(raw_input)
        expected_status, expected_output = evaluate(
            raw_input, output_capacity=output_capacity, workspace_length=workspace_length
        )
        if literal_status is not None and expected_status != literal_status:
            raise ValueError("literal refusal and independent specification disagree before dispatch")
        status, raw_output, receipt = native.invoke(
            case_id, raw_input, output_capacity=output_capacity, workspace_length=workspace_length
        )
        if status != expected_status:
            raise ValueError("actual native return differs from integer specification")
        check = {"case_id": case_id, "category": category, "return_u32": status,
                 "native_calls": 1, "zero_birth_history": category == "history",
                 "integer_full_frame_equal": False, "fraction_arithmetic_equal": False}
        result = None
        if status == FRAME_BYTES:
            if raw_output != expected_output:
                raise ValueError("complete native output differs from integer specification")
            state, credits = decode(raw_input, raw_output)
            w = words(raw_input)
            input_state = raw_input[32 * 8:]
            expected_e, expected_c = one_step(input_state, w[24], signed(w[28]), signed(w[29]))
            actual_e = tuple(signed(words(state)[13 + 8 * j]) for j in range(8))
            if actual_e != expected_e or credits != expected_c:
                raise ValueError("independent Fraction single-step arithmetic differs")
            check.update(integer_full_frame_equal=True, fraction_arithmetic_equal=True,
                         output_sha256=hashlib.sha256(raw_output).hexdigest())
            result = state, credits
        elif not all(receipt["guards"].values()):
            raise ValueError("native refusal changed a buffer")
        check["normal_rejection_zero_write"] = status != FRAME_BYTES
        save_json(output / "calls" / case_id / "CHECK.json", check)
        records.append(check)
        counts[category] += 1
        current()
        return result

    state = snapshots["genesis"]
    history = ContinuousHistory()
    max_trace_error = "0"
    for step in chain_plan():
        raw = encode(state, step["op"], case_id=step["id"], b=step["b"], g=step["g"])
        state, credits = checked(step["id"], raw, "history")
        exact_credit = history.advance(step["op"], step["b"], step["g"])
        error = history.compare(state, credits, step["op"], exact_credit)
        save_json(output / "calls" / step["id"] / "HISTORY.json",
                  {"tick": history.ticks, "version": history.current,
                   "max_trace_error_at_call": str(error), "trace_limit": f"2/{Q}",
                   "credit_limit": f"5/{2 * Q}", "history_origin": "actual chained zero genesis"})
        from fractions import Fraction
        max_trace_error = str(max(Fraction(max_trace_error), error))
        if "snapshot" in step:
            snapshots[step["snapshot"]] = state
            snapshot_index[step["snapshot"]] = {
                "call_id": step["id"], "sha256": hashlib.sha256(state).hexdigest()
            }
    save_json(output / "SNAPSHOTS.json", snapshot_index)
    for case in arithmetic_plan(snapshots["v1_1"]):
        raw = encode(case["state"], case["op"], case_id=case["id"], b=case["b"], g=case["g"])
        checked(case["id"], raw, "arithmetic")
    for index, (capacity, g) in enumerate(((833, 0), (840, Q), (848, -Q), (864, Q // 3))):
        name = f"long-output-{index:02}"
        raw = encode(snapshots["v8_16"], READ, case_id=name, g=g)
        checked(name, raw, "long_output", output_capacity=capacity)
    for case in rejection_plan(snapshots):
        checked(case["id"], case["input"], "native_rejections",
                output_capacity=case["output_capacity"], workspace_length=case["workspace_length"],
                literal_status=case["expected_status"])
    raw = encode(snapshots["v1_1"], READ, case_id="host-binding-base")
    flip = lambda offset: raw[:offset] + bytes([raw[offset] ^ 1]) + raw[offset + 1:]
    host_cases = [
        ("frame_binding", lambda: verify_binding(flip(64))),
        ("state_binding", lambda: verify_binding(flip(128))),
        ("exact_overlap", lambda: reject_overlap(4096, 64, 4096, 64)),
        ("contained_overlap", lambda: reject_overlap(4096, 64, 4100, 1)),
        ("negative_address", lambda: reject_overlap(-1, 8, 4096, 8)),
        ("endpoint_overflow", lambda: reject_overlap((1 << 64) - 4, 8, 4096, 8)),
    ]
    host = []
    before_host = native.attempted
    for name, action in host_cases:
        current()
        try:
            action()
        except ValueError as exc:
            host.append({"id": name, "status": "REJECTED_BEFORE_DISPATCH", "reason": str(exc), "native_calls": 0})
        else:
            raise ValueError("host negative case unexpectedly accepted")
    if native.attempted != before_host:
        raise ValueError("host-only checks performed native calls")
    save_json(output / "HOST_REJECTIONS.json", host)
    for key, value in counts.items():
        if value != EXPECTED[key]:
            raise ValueError("frozen case count differs: " + key)
    if native.attempted != 220 or native.returned != 220 or len(host) != EXPECTED["host_rejections"]:
        raise ValueError("exact native/host call count differs")
    current()
    return {"counts": counts, "native_calls": native.returned, "unknown_native_calls": 0,
            "host_rejections": len(host), "max_trace_error": max_trace_error,
            "final_state_sha256": hashlib.sha256(state).hexdigest(),
            "integer_trace_geometric_decay_claim": False, "training_or_model_calls": 0,
            "logical_trace_bytes": 64, "state_bytes": 576, "input_output_bytes_each": 832,
            "workspace_bytes": 0, "retention_policy": "reject full slots; no truncation"}


def main():
    import os
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", required=True, type=Path)
    parser.add_argument("--library-sha256", required=True)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("optimized Python execution is not admitted")
    if sys.platform != "linux" or platform.machine() not in ("x86_64", "AMD64"):
        raise RuntimeError("this native qualification profile is Linux x86_64 only")
    import resource
    import ctypes
    inherited = {name: list(resource.getrlimit(getattr(resource, "RLIMIT_" + name)))
                 for name in ("CPU", "AS", "STACK", "FSIZE", "NOFILE", "CORE")}
    if any(x != resource.RLIM_INFINITY and x < 65536 for x in inherited["FSIZE"]):
        raise RuntimeError("inherited file limit cannot retain the declared receipts")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    libc.prctl.restype = ctypes.c_int
    if libc.prctl(4, 0, 0, 0, 0) or libc.prctl(3, 0, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "disable qualification core dumps")
    start, cpu_start = time.perf_counter_ns(), time.process_time_ns()
    args.output.mkdir()
    progress = {"native": None, "counts": {}, "records": []}

    def emit(name, value):
        raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
        with (args.output / name).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return hashlib.sha256(raw).hexdigest()

    emit("START.json", {"argv": sys.argv, "python": sys.version, "platform": platform.platform(),
                       "start_monotonic_ns": start, "wall_seconds": WALL_SECONDS,
                       "source_manifest_sha256": args.source_manifest_sha256,
                       "library_sha256": args.library_sha256, "python_optimize": sys.flags.optimize,
                       "inherited_rlimits": inherited, "core_dumpable": False})
    try:
        before = source_guard(args.source_manifest, args.source_manifest_sha256)
        emit("SOURCE_BEFORE.json", before)
        summary = run(args, args.output, start, progress)
        after = source_guard(args.source_manifest, args.source_manifest_sha256)
        if after != before:
            raise ValueError("source identity changed")
        emit("SOURCE_AFTER.json", after)
        if time.perf_counter_ns() - start >= WALL_SECONDS * 1000000000:
            raise TimeoutError("final original deadline gate failed")
        result = {"status": "PASS", "summary": summary}
    except Exception as exc:
        result = {"status": "FAIL", "error": repr(exc), "traceback": traceback.format_exc()}
    native = progress["native"]
    result["observed_cost"] = {
        "native_intents": native.attempted if native is not None else 0,
        "native_returns": native.returned if native is not None else 0,
        "validated_case_counts": progress["counts"],
        "python_process_cpu_ns_through_result": time.process_time_ns() - cpu_start,
        "wall_ns_through_result": time.perf_counter_ns() - start,
        "scientific_models": 0, "training_runs": 0,
        "meaning": "process-local observation; outer receipt must include final termination and any unknown",
    }
    result_sha = emit("RESULT.json", result)
    end = time.perf_counter_ns()
    timely = end - start < WALL_SECONDS * 1000000000
    status = "PASS" if result["status"] == "PASS" and timely else "FAIL"
    emit("TERMINAL_GATE.json", {
        "status": status, "result_sha256": result_sha, "observed_monotonic_ns": end,
        "original_deadline_ns": start + WALL_SECONDS * 1000000000,
        "scope": "post-result sample; outer process receipt must also prove timely termination",
    })
    print(json.dumps({"status": status, "result_sha256": result_sha,
                      "native_returns": result["observed_cost"]["native_returns"]}))
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
