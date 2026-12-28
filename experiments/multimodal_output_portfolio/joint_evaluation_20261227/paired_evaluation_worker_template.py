"""Fixed same-runtime R2/R3 pairs with complete artifacts bounded before launch."""

import base64
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import sys
import time
import traceback
import zlib
import zipfile

CONFIG = None
HELPER_SHA256 = "6260aebe82f5183e6e4a3052b4faecafed0787552c68ff77e6124371f472fc6c"
HELPER_COMPRESSED = "@HELPER@"
LOG_TRIGGER = 65536
LOG_COLLECTED_BOUND = 163840
PIPE_BOUND = 65536
RAW_BYTES_PER_ROW = 6778
NAMES_PER_PAIR = 2320
ARRAYS_PER_PAIR = 54
PAIR_FIELDS = ("moment", "conditional_ce", "quality", "utility", "macs", "route_mass")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def artifact_budget(pair_count):
    if not 1 <= pair_count <= 4:
        raise ValueError("Only the fixed at-most-four paired shards are allowed")
    terms = {"raw_array_bytes": pair_count * (1000 * RAW_BYTES_PER_ROW + NAMES_PER_PAIR),
             "npy_npz_headers_and_deflate_expansion": pair_count * ARRAYS_PER_PAIR * 3072,
             "all_scientific_diagnostic_and_provenance_json_allowance": 2097152,
             "all_child_logs_allowance": pair_count * 2 * 2 * LOG_COLLECTED_BOUND,
             "outer_zip_headers_and_terminal_receipt_reserve": 131072}
    terms["total_bound_bytes"] = sum(terms.values())
    terms["artifact_limit_bytes"] = 32 * 1024 * 1024
    if terms["total_bound_bytes"] >= terms["artifact_limit_bytes"]:
        raise ValueError("Registered complete-artifact bound exceeds profile")
    return terms


def load_helper(work):
    source = zlib.decompress(base64.b85decode(HELPER_COMPRESSED))
    if digest(source) != HELPER_SHA256:
        raise ValueError("Published operation-helper identity changed")
    path = work / "operation_helper.py"
    path.write_bytes(source)
    spec = importlib.util.spec_from_file_location("published_operation_helper", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.CONFIG = {**CONFIG, "phase": "evaluate", "study": "r2"}
    return module


def checkpoint(work, state, started):
    artifact = Path(CONFIG["artifact_name"])
    temporary = artifact.with_suffix(".pending.zip")
    paths = [path for prefix in ("evidence", "outputs", "logs", "diagnostics")
             for path in sorted((work / prefix).rglob("*")) if path.is_file()]
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_STORED, allowZip64=True) as archive:
        for path in paths:
            archive.write(path, str(path.relative_to(work)))
    if temporary.stat().st_size > CONFIG["budget"]["total_bound_bytes"] - 65536:
        raise AssertionError("Frozen schema/resource bound violated; do not claim collection or completion")
    temporary.replace(artifact)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    state.update({"wall_seconds": time.monotonic() - started,
                  "worker_process_cpu_seconds": time.process_time(),
                  "worker_peak_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "child_cpu_seconds": child.ru_utime + child.ru_stime,
                  "child_peak_rss_platform_units": child.ru_maxrss,
                  "artifact": {"name": artifact.name, "bytes": artifact.stat().st_size,
                               "sha256": digest(artifact.read_bytes())}})
    receipt = Path(CONFIG["receipt_name"])
    pending = receipt.with_suffix(".pending.json")
    payload = json.dumps(state, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if len(payload.encode()) > 65536:
        raise AssertionError("Terminal receipt reserve exceeded")
    pending.write_text(payload)
    pending.replace(receipt)
    print(json.dumps({"phase": state["phase"], "status": state["status"],
                      "completed_pairs": state["completed_pairs"], "artifact_bytes": artifact.stat().st_size}), flush=True)


def run_child(command, log_base, remaining):
    """Preserve all emitted logs; stop the owned process before its pipe budget can grow."""
    log_base.parent.mkdir(parents=True, exist_ok=True)
    pipes = {name: os.pipe() for name in ("stdout", "stderr")}
    for read_fd, _ in pipes.values():
        if fcntl.fcntl(read_fd, fcntl.F_GETPIPE_SZ) > PIPE_BOUND:
            fcntl.fcntl(read_fd, fcntl.F_SETPIPE_SZ, PIPE_BOUND)
        if fcntl.fcntl(read_fd, fcntl.F_GETPIPE_SZ) > PIPE_BOUND:
            raise RuntimeError("Cannot establish predeclared log-pipe bound")
        os.set_blocking(read_fd, False)
    started = time.monotonic()
    process = subprocess.Popen(command, stdout=pipes["stdout"][1], stderr=pipes["stderr"][1],
                               close_fds=True, start_new_session=True)
    for _, write_fd in pipes.values():
        os.close(write_fd)
    selector = selectors.DefaultSelector()
    streams, counts = {}, {"stdout": 0, "stderr": 0}
    reason = None
    for name, (read_fd, _) in pipes.items():
        selector.register(read_fd, selectors.EVENT_READ, name)
        streams[name] = log_base.with_suffix("." + name + ".log").open("xb")
    try:
        while selector.get_map():
            if reason is None and time.monotonic() - started >= remaining:
                reason = "wall_timeout"
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            for key, _ in selector.select(timeout=0.05):
                try:
                    block = os.read(key.fd, 4096)
                except BlockingIOError:
                    continue
                if not block:
                    selector.unregister(key.fd)
                    os.close(key.fd)
                    continue
                name = key.data
                streams[name].write(block)
                counts[name] += len(block)
                if reason is None and counts[name] > LOG_TRIGGER:
                    reason = "log_budget_stop"
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
        status = process.wait()
    finally:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        for key in list(selector.get_map().values()):
            os.close(key.fd)
        selector.close()
        for stream in streams.values():
            stream.close()
    if max(counts.values()) > LOG_COLLECTED_BOUND:
        raise AssertionError("Owned process exceeded proved pipe/log allowance")
    return {"exit_code": 124 if reason == "wall_timeout" else 137 if reason else status,
            "termination_reason": reason, "wall_seconds": time.monotonic() - started,
            "log_bytes": counts, "logs_truncated": False,
            "stdout": str(log_base.with_suffix(".stdout.log")),
            "stderr": str(log_base.with_suffix(".stderr.log"))}


def check_pair(pair_root, expected_identity):
    import numpy as np
    rows = []
    for study, filename, name in (("r2", "EVALUATION_LAW.npz", "original_RN_dynamic"),
                                   ("r3", "JOINT_LAW.npz", "original_RN_dynamic_F32")):
        directory = pair_root / study
        identity = json.loads((directory / "DATA_IDENTITY.json").read_text())
        if identity["arrays"] != expected_identity["arrays"]:
            raise ValueError("Paired scientific input identity differs")
        with np.load(directory / filename, allow_pickle=False) as archive:
            index = archive["names"].tolist().index(name)
            rows.append({key: archive[key][index].copy() for key in PAIR_FIELDS})
    errors = {key: float(np.max(np.abs(rows[0][key] - rows[1][key]))) for key in PAIR_FIELDS}
    if any(not np.isfinite(value) or value > 2e-12 for value in errors.values()):
        raise AssertionError("Same-runtime shared baseline parity failed: " + json.dumps(errors))
    return {"passed": True, "absolute_tolerance": 2e-12, "maximum_absolute_errors": errors,
            "actual_rollouts_compared": False}


def main():
    if CONFIG is None:
        raise ValueError("An unbound paired worker cannot execute")
    if (CONFIG["seed"] not in (1103, 2207, 3301) or CONFIG["group_starts"] not in
            ([0, 1000, 2000, 3000], [4000, 5000, 6000, 7000], [8000, 9000])
            or len(CONFIG["shard_starts"]) != len(set(CONFIG["shard_starts"]))
            or not set(CONFIG["shard_starts"]).issubset(CONFIG["group_starts"])):
        raise ValueError("Unregistered same-runtime pair group")
    budget = artifact_budget(len(CONFIG["shard_starts"]))
    if CONFIG["budget"] != budget:
        raise ValueError("Registered artifact bound changed")
    started = time.monotonic()
    work = Path(CONFIG["work_name"])
    work.mkdir(exist_ok=False)
    state = {"schema": "hepta.ndu.same-runtime-paired-evaluation.v1", "phase": "materializing",
             "seed": CONFIG["seed"], "group_starts": CONFIG["group_starts"],
             "task_pairs": CONFIG["shard_starts"], "previously_completed_pairs": CONFIG.get("previously_completed_pairs", []),
             "completed_pairs": [], "pair_receipts": [], "status": "running", "exit_code": None,
             "publication_record_sha256": CONFIG["files"]["PUBLICATION.json"]["sha256"],
             "expected_data_identity_sha256": CONFIG["files"]["EXPECTED_DATA_IDENTITY.json"]["sha256"],
             "worker_sha256": digest(Path(__file__).read_bytes()), "helper_sha256": HELPER_SHA256,
             "configuration_sha256": digest(json.dumps(CONFIG, sort_keys=True).encode()),
             "budget": budget, "same_runtime_per_pair": True, "scientific_sources_modified": False,
             "raw_mnist_redistributed": False, "mnist_download_attempted": False, "mnist_parse_success": False,
             "resume_receipt_sha256": CONFIG.get("resume_receipt_sha256")}
    write_json(work / "evidence/RUN_CONFIG.json", CONFIG)
    checkpoint(work, state, started)
    try:
        helper = load_helper(work)
        helper.materialize(work)
        context = helper.frozen_context(work)
        state["environment"] = context.r2.environment()
        state["input_preparation_wall_seconds"] = time.monotonic() - started
        write_json(work / "evidence/PRE_DATA_GATE.json", {"passed": True, "both_scientific_gates_passed": True,
                   "publication_record_sha256": state["publication_record_sha256"], "mnist_accessed": False})
        state["phase"] = "published_gate_passed"
        checkpoint(work, state, started)
        state["mnist_download_attempted"] = True
        downloads = context.adapter.fetch_mnist_files(work / "mnist", context.protocol)
        data, identity = context.adapter.mnist_test_from_verified_files(work / "mnist", context.protocol)
        expected = json.loads((work / "EXPECTED_DATA_IDENTITY.json").read_text())
        expected = expected.get("identity", expected)
        if identity["arrays"] != expected["arrays"]:
            raise ValueError("Published shared five-array identity differs")
        observed_check, sigma = context.adapter.corrupt_mnist(data["target"], data["id"])
        if (context.adapter.array_identity(observed_check) != identity["arrays"]["x"]
                or context.adapter.array_identity(sigma) != identity["arrays"]["noise_sigma"]):
            raise ValueError("Diagnostic noise reconstruction differs from shared identity")
        data["noise_sigma"] = sigma
        diagnostic_path = work / "diagnostics_source/output_diagnostics.py"
        diagnostic_spec = importlib.util.spec_from_file_location("frozen_output_diagnostics", diagnostic_path)
        diagnostics = importlib.util.module_from_spec(diagnostic_spec)
        diagnostic_spec.loader.exec_module(diagnostics)
        state["mnist_parse_success"] = True
        write_json(work / "evidence/DATA_ACQUISITION.json", {"downloads": downloads, "identity": identity,
                   "expected_identity_file_sha256": state["expected_data_identity_sha256"]})
        state["phase"] = "evaluating_pairs"
        checkpoint(work, state, started)
        for first in CONFIG["shard_starts"]:
            name = "pair_" + str(first).zfill(5) + "_" + str(first + 1000).zfill(5)
            pair_root = work / "outputs" / name
            pair_record = {"row_start": first, "row_stop": first + 1000, "scientific_runs": {}}
            state["pair_receipts"].append(pair_record)
            for study in ("r2", "r3"):
                remaining = CONFIG["internal_wall_seconds"] - (time.monotonic() - started)
                if remaining < 5:
                    raise TimeoutError("Internal wall budget before next same-runtime scientific run")
                helper.CONFIG["study"] = study
                output = pair_root / study
                result = run_child(helper.scientific_command(work, output, first), work / "logs" / (name + "_" + study), remaining)
                pair_record["scientific_runs"][study] = result
                if result["exit_code"]:
                    raise RuntimeError("Scientific " + name + "/" + study + " exited " + str(result["exit_code"]))
                result["manifest_check"] = helper.checked_result(output, 1000, first)
                diagnostic_started = time.monotonic()
                actual_path = output / "ACTUAL_OUTPUTS.npz"
                descriptive = diagnostics.collect([context.adapter.read_npz(actual_path)],
                    {key: value[first:first + 1000] for key, value in data.items()}, expected_rows=1000)
                descriptive.update({"study": study, "seed": CONFIG["seed"], "row_start": first,
                    "row_stop": first + 1000, "actual_outputs_sha256": digest(actual_path.read_bytes()),
                    "diagnostic_source_sha256": digest(diagnostic_path.read_bytes()),
                    "diagnostic_protocol_sha256": digest((work / "diagnostics_source/DIAGNOSTICS_PROTOCOL.json").read_bytes()),
                    "shared_data_identity_sha256": state["expected_data_identity_sha256"]})
                write_json(work / "diagnostics" / (name + "_" + study + ".json"), descriptive)
                result["diagnostic_wall_seconds"] = time.monotonic() - diagnostic_started
            pair_record["shared_baseline_parity"] = check_pair(pair_root, identity)
            state["completed_pairs"].append(first)
            checkpoint(work, state, started)
        state.update({"phase": "finished", "status": "complete", "exit_code": 0})
    except BaseException as error:
        state.update({"phase": "failed", "status": "partial" if state["completed_pairs"] else "failed",
                      "exit_code": 1, "failure_type": type(error).__name__, "failure_message": str(error)})
        write_json(work / "evidence/FAILED_RUN.json", {"type": type(error).__name__, "message": str(error),
                   "traceback": traceback.format_exc(), "completed_pairs": state["completed_pairs"],
                   "partial_pairs_retained_as_provisional": True, "logs_truncated": False,
                   "resume_rule": "Repeat both studies for each unfinished pair on one later runtime; preserve this attempt."})
    checkpoint(work, state, started)
    return state["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
