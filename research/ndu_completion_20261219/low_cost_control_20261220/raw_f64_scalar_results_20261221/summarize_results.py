"""Public projection of sealed scalar results; no cases, oracle, build or FFI."""
import argparse
import hashlib
import json
from pathlib import Path

RAW_SHA = "fd5c5b2918b6fffab0d8f9378274bbd2192c3e26e4db99d6db5d0d4c5204e1c9"
EXECUTION_SHA = "e2ae1181840ab9ada0636d90cf601683339a00c3d9d636341a0da1fbfebaa501"
PUBLICATION = "74ad6d11a87c9f0413030a9649e75d0a4af67aab"
FREEZE_SHA = "10ab8b28fceff5783f98ede10bd3dfd901023343f435cc3875dcdb51579215ac"


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(root, name):
    return json.loads((root / name).read_bytes())


def dump(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def members(root):
    result = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "Symlink in sealed artifact")
        if path.is_file() and path != root / "MANIFEST.json":
            result[str(path.relative_to(root))] = identity(path)
    return result


def closed(root, sha, nested):
    require(identity(root / "MANIFEST.json")["sha256"] == sha, "Manifest identity changed")
    manifest = read(root, "MANIFEST.json")
    files = manifest["files"] if nested else manifest
    require(files == members(root), "Sealed file inventory or bytes changed")
    if nested:
        require(manifest["output_complete"] is True, "Incomplete original output")
    return files


def main():
    options = argparse.ArgumentParser(description=__doc__)
    for name in ("raw", "execution", "output"):
        options.add_argument("--" + name, type=Path, required=True)
    args = options.parse_args()
    raw, execution, output = (getattr(args, name).resolve() for name in ("raw", "execution", "output"))
    require(not output.is_relative_to(raw) and not output.is_relative_to(execution), "Projection must be separate")
    require({p.name for p in output.iterdir()} == {"summarize_results.py"}, "Fresh public projection required")
    source_before = identity(Path(__file__))
    raw_files, execution_files = closed(raw, RAW_SHA, True), closed(execution, EXECUTION_SHA, False)
    outer, driver = read(raw, "RESULT.json"), read(raw, "qualification/RESULT.json")
    build, worker = read(raw, "qualification/build/RESULT.json"), read(raw, "qualification/worker/RESULT.json")
    build_exit, worker_exit = (read(raw, "qualification/" + name + "_EXIT.json") for name in ("BUILD", "WORKER"))
    collector, wait = read(execution, "COLLECTOR_TERMINAL.json"), read(execution, "OUTER_WAIT.json")
    tool, tool_index = read(execution, "TOOL_WAIT_02.json"), read(execution, "TOOL_RECEIPT_INDEX.json")
    readback, freeze = read(execution, "TRACE_READBACK.json"), read(raw, "SOURCE_FREEZE.json")
    require(all(row["passed"] is True and row["exit_code"] == 0 for row in (outer, driver, build, worker)), "An original stage failed")
    require(all(row["actual_exit_code"] == 0 and row["validated"] is True for row in (build_exit, worker_exit)), "A child wait failed")
    require(collector["passed"] is True and collector["collector_exit_code"] == collector["outer_actual_exit_code"]
            == wait["actual_exit_code"] == tool["exit_code"] == 0 and collector["scientific_execution_attempts"] == 1,
            "Actual outer/tool collection did not close")
    require(tool_index["final_raw_file"] == "TOOL_WAIT_02.json" and tool_index["final_actual_tool_exit_code"] == 0
            and "session_id" not in tool and json.loads(tool["output"])["passed"] is True, "Tool completion mismatch")
    require(outer["driver_exit_code"] == 0 and outer["timed_out"] is False and outer["output_complete"] is True
            and outer["descendant_cleanup"]["complete"] is True and outer["descendant_cleanup"]["final_waitid"] == "ECHILD"
            and outer["descendant_cleanup"]["observed"] == [] and driver["completed"] == ["build", "worker"], "Lifecycle incomplete")
    require(identity(raw / "SOURCE_FREEZE.json")["sha256"] == FREEZE_SHA and len(freeze["identity"]) == 89
            and all(row["identity_before"] == row["identity_after"] == freeze["identity"] for row in (outer, driver, build, worker)),
            "Frozen identities differ")
    require(worker["calls_attempted"] == worker["calls_returned"] == worker["calls_verified"] == 84035
            and worker["status_counts"] == freeze["plan"]["statuses"] and worker["group_counts"] == freeze["plan"]["groups"]
            and worker["per_scale_calls"] == freeze["plan"]["per_scale_calls"]
            and worker["per_scale_success"] == freeze["plan"]["per_scale_success"], "Saved inventory mismatch")
    require(readback["passed"] is True and readback["records"] == 168070 and readback["gzip_crc_and_eof_valid"] is True,
            "Original trace readback did not pass")
    require(not any(worker[name] for name in ("model_executed", "weights_read", "data_read")), "Unexpected scientific scope")
    for name, source in (("RAW_RUN_MANIFEST.json", raw / "MANIFEST.json"), ("RAW_EXECUTION_MANIFEST.json", execution / "MANIFEST.json")):
        with (output / name).open("xb") as stream:
            stream.write(source.read_bytes())
        require(identity(output / name) == identity(source), "Original manifest copy differs")
    timings = dict(collector_internal_seconds=collector["elapsed_seconds"], outer_actual_parent_wait_seconds=wait["elapsed_seconds"],
        outer_internal_seconds=outer["elapsed_seconds"], driver_internal_seconds=driver["elapsed_seconds"],
        build_actual_parent_wait_seconds=build_exit["elapsed_seconds"], build_internal_seconds=build["elapsed_seconds"],
        worker_actual_parent_wait_seconds=worker_exit["elapsed_seconds"], worker_internal_seconds=worker["elapsed_seconds"],
        worker_process_cpu_seconds=worker["process_cpu_seconds"], worker_peak_rss_kib=worker["peak_rss_kib"],
        native_ffi_ns_by_status=worker["native_call_ns_by_status"], native_ffi_ns_total=sum(worker["native_call_ns_by_status"].values()))
    receipts = {"raw_result": identity(raw / "RESULT.json"), "collector_terminal": identity(execution / "COLLECTOR_TERMINAL.json"),
                "actual_parent_wait": identity(execution / "OUTER_WAIT.json"), "actual_final_tool_return": identity(execution / "TOOL_WAIT_02.json"),
                "tool_receipt_index": identity(execution / "TOOL_RECEIPT_INDEX.json"), "trace_readback": identity(execution / "TRACE_READBACK.json")}
    summary = dict(schema="hepta.raw-f64-scalar.public-results.v1", publication=PUBLICATION, passed=True,
        source_freeze_sha256=FREEZE_SHA, source_identity_count=89, source_identities_unchanged=True, scientific_execution_attempts=1,
        actual_exit_codes=dict(tool=0, collector=0, outer=0, driver=0, build=0, worker=0),
        tool_return_saved=True, final_tool_chunk=tool["chunk_id"], lifecycle=outer["descendant_cleanup"], timed_out=False,
        calls={key: worker[key] for key in ("calls_attempted", "calls_returned", "calls_verified", "group_counts", "status_counts", "per_scale_calls", "per_scale_success")},
        successful_calls=worker["status_counts"]["0"], predeclared_refusals=worker["calls_verified"] - worker["status_counts"]["0"],
        trace_records=readback["records"], artifacts=build["artifacts"], timings=timings, receipts=receipts,
        raw_manifest=identity(raw / "MANIFEST.json"), execution_manifest=identity(execution / "MANIFEST.json"),
        raw_member_count=len(raw_files), raw_member_bytes=sum(v["bytes"] for v in raw_files.values()),
        execution_member_count=len(execution_files), execution_member_bytes=sum(v["bytes"] for v in execution_files.values()),
        compressed_trace=identity(raw / "qualification/worker/cases.jsonl.gz"), manifest_self_included=False,
        independent_arithmetic_audit_included=False, projection_source=source_before, scientific_functions_executed_for_projection=False,
        scope="Five scalar binary64-bit/RNE conversions only; no 96-field integration, real model, quality or speed comparison")
    dump(output / "RESULTS.json", summary)
    index = dict(schema="hepta.raw-f64-scalar.public-schema-index.v1",
        raw_roots=dict(run="raw_f64_scalar_run_20261221", execution="raw_f64_scalar_run_20261221_execution"),
        original_manifests=dict(run="RAW_RUN_MANIFEST.json: {output_complete,files}", execution="RAW_EXECUTION_MANIFEST.json: flat files"),
        run_records={"RESULT.json": "Outer identities, counts and lifecycle; full 89 identities before/after",
            "qualification/RESULT.json": "Serial driver result; flat child manifests include every saved member",
            "qualification/BUILD_EXIT.json": "Actual build parent wait, complete artifact identity and stdout/stderr identities",
            "qualification/WORKER_EXIT.json": "Actual worker parent wait, result/manifest and stdout/stderr identities",
            "qualification/build/": "Core, object, shared, both build receipts, commands and input identities",
            "qualification/worker/RESULT.json": "All returned/verified counts and measured clock scopes",
            "qualification/worker/cases.jsonl.gz": "168070 original lines: before_call/returned pairs indexed 1..84035"},
        case_fields=dict(before_call="case raw u64 bits/scale, exact/Python reference, full owned before_hex and layout",
                         returned="complete u64, ABI/Core status, all after_hex, eight-byte output and ctypes-call nanoseconds"),
        execution_records={"OUTER_WAIT.json": "Actual Popen.wait outcome", "TOOL_WAIT_02.json": "Complete final write_stdin tool return object",
            "TOOL_RECEIPT_INDEX.json": "All raw tool-return identities and collection relationship",
            "COLLECTOR_TERMINAL.json": "Actual outer exit, one attempt, source identities and closed original inventory",
            "TRACE_READBACK.json": "Original gzip CRC/EOF and exact pair-index check; no reference recomputation"},
        private_scope="Absolute commands, process identifiers and original receipts remain in the complete private evidence bundle")
    dump(output / "SCHEMA_INDEX.json", index)
    require(raw_files == closed(raw, RAW_SHA, True) and execution_files == closed(execution, EXECUTION_SHA, False)
            and identity(Path(__file__)) == source_before, "Source/raw inputs changed during projection")
    print(json.dumps(dict(passed=True, scientific_functions_executed=False, results=identity(output / "RESULTS.json"))), flush=True)


if __name__ == "__main__":
    main()
