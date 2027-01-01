"""One bounded native child, immutable inputs, wait4 receipt; no acquisition."""
import argparse
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import subprocess
import sys
import time

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
import gated_native_inputs as I
from wire_process_cleanup_v2 import cleanup_child, finalize_cost, observe_terminal

TOTAL = 48 << 20
META = 12 << 20
RECEIPT_CAP = 131072
LIMITS = {
    "INTENT.json": 16384, "native.stdout": 262144, "native.stderr": 1048576,
    "science/PROCESS_LIMITS.json": 16384, "science/LOAD_SCHEMA.private.json": 262144,
    "science/EXCEPTION.private.json": 262144, "science/MATCHED_NATIVE_RESULTS.json": 2 << 20,
    "science/ROBUST_CONSTRUCTION.json": 4 << 20,
    "science/ROBUST_CONSTRUCTION.partial.json": 4 << 20,
    "science/FORWARD_EVENTS.jsonl": 1048576,
    "science/ROUTE_EVENTS.jsonl": 1 << 20, "science/GATE_TRACE.json": 1 << 20,
    "science/KL_TEACHER.npz": 12 * 201736 + 698,
    "science/KL_PROTECT.npz": 32 * 201736 + 698,
    "science/KL_NEW32.npz": 32 * 201736 + 698,
    "science/KL_FREE.npz": 12 * 201736 + 698,
    "science/PARENT_KL_TEACHER.npz": 12 * 201736 + 698,
    "science/PARENT_KL_PROTECT.npz": 32 * 201736 + 698,
    "science/PARENT_KL_NEW32.npz": 32 * 201736 + 698,
    "science/PARENT_KL_FREE.npz": 12 * 201736 + 698,
}


def fail(result, stage, error):
    result["errors"].append({"stage": stage, "type": type(error).__name__,
                             "message": str(error)[:1024]})


def constrain():
    def bound(kind, soft, hard):
        a, b = resource.getrlimit(kind)
        hard = hard if b == resource.RLIM_INFINITY else min(hard, b)
        soft = soft if a == resource.RLIM_INFINITY else min(soft, a)
        resource.setrlimit(kind, (min(soft, hard), hard))
        return list(resource.getrlimit(kind))
    out = {"CPU": bound(resource.RLIMIT_CPU, 500, 510),
           "AS": bound(resource.RLIMIT_AS, 8 << 30, 8 << 30),
           "FSIZE": bound(resource.RLIMIT_FSIZE, 32 << 20, 32 << 20),
           "CORE": bound(resource.RLIMIT_CORE, 0, 0),
           "NOFILE": bound(resource.RLIMIT_NOFILE, 128, 128)}
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    I.require(len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15, "PARENT_AFFINITY_NICE")
    return {"rlimits": out, "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.nice(0), "AS_is_not_RSS_limit": True}


def snapshot(path, cap, result):
    counts = result["io"]
    I.bump(counts, "artifact_opens_attempted")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    I.bump(counts, "artifact_opens_returned")
    try:
        a = os.fstat(fd)
        I.require(stat.S_ISREG(a.st_mode) and 0 <= a.st_size <= cap, "ARTIFACT_TYPE_SIZE")
        I.bump(counts, "artifact_reads_attempted")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(cap + 1)
            I.bump(counts, "artifact_reads_returned")
            I.bump(counts, "artifact_bytes_returned", len(raw))
        b = os.fstat(fd)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        I.require(fields(a) == fields(b) and len(raw) == b.st_size, "ARTIFACT_STABLE_READ")
        I.bump(counts, "artifact_hashes_attempted")
        pin = I.identity(raw)
        I.bump(counts, "artifact_hashes_returned")
        return pin, raw
    finally:
        I.bump(counts, "artifact_closes_attempted")
        os.close(fd)
        I.bump(counts, "artifact_closes_returned")


def scan(out, result, hash_files):
    """Finite owned-output scan. Never follows symlinks or deletes partial files."""
    records, pending, entries, total, metadata = {}, [("", out)], 0, 0, 0
    if hash_files:
        result["inventory_complete"] = False
        result["artifacts"] = records
    complete = True
    while pending:
        rel, parent = pending.pop()
        I.bump(result["io"], "output_scans_attempted")
        with os.scandir(parent) as iterator:
            for entry in iterator:
                entries += 1
                I.bump(result["io"], "output_entries_examined")
                I.require(entries <= 48, "OUTPUT_ENTRY_CAP")
                name = str(Path(rel) / entry.name)
                s = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(s.st_mode):
                    I.require(name in {"science", "science/empty_hf_cache",
                                      "science/empty_hf_cache/hub"}, "UNEXPECTED_OUTPUT_DIRECTORY")
                    pending.append((name, Path(entry.path)))
                    continue
                I.require(stat.S_ISREG(s.st_mode) and name in LIMITS, "UNEXPECTED_OUTPUT_FILE")
                total += s.st_size
                if not name.endswith(".npz") and name not in ("native.stdout", "native.stderr"):
                    metadata += s.st_size
                I.require(s.st_size <= LIMITS[name], "OUTPUT_FILE_CAP")
                I.require(total + RECEIPT_CAP <= TOTAL and metadata + RECEIPT_CAP <= META,
                          "OUTPUT_AGGREGATE_CAP")
                I.require(len(records) < 32, "OUTPUT_FILE_COUNT_CAP")
                records[name] = {"bytes": s.st_size}
                if hash_files:
                    try:
                        records[name], _ = snapshot(Path(entry.path), LIMITS[name], result)
                    except BaseException as error:
                        fail(result, "artifact:" + name, error)
                        records[name]["identity_unavailable"] = True
                        complete = False
        I.bump(result["io"], "output_scans_completed")
    result["last_output_size_observation"] = {"file_count": len(records),
        "bytes": total, "metadata_bytes": metadata, "receipt_bytes_reserved": RECEIPT_CAP}
    if hash_files:
        result["inventory_complete"] = complete
    return records



def check_child(result, raw, out):
    """Verify retained completion metadata, never repeat a forward or construction."""
    import base64
    child = I.parse(raw)
    result["child_reported"] = {key: child.get(key) for key in
        ("status", "completed", "all_stages_completed", "matched_scientific_gates_passed",
         "historical_gates_passed", "combined_gates_passed", "matched_scientific_gates",
         "historical_gates", "stage", "forward_counts", "load_counts", "gate_work",
         "candidate_rows_identity", "construction_work", "exact_metric_work",
         "parent_restored_bitwise", "failure", "cleanup_errors")}
    I.require(child.get("schema") == "pft.cell.matched-robust-rankone176.result.v1" and
              child.get("completed") is True and child.get("all_stages_completed") is True and
              child.get("cleanup_errors") == [] and child.get("parent_restored_bitwise") is True,
              "CHILD_COMPLETION_AND_RESTORE")
    I.require(child["source_before"] == child["source_after"] == result["source_before"] and
              child["source_freeze_sha256"] == result["source_freeze_sha256"] and
              child["input_manifest_identity"] == result["input_manifest_identity"], "CHILD_SOURCE_CHAIN")
    protocol = result["protocol"]
    I.require(child["input_before"] == child["input_after"] == protocol["inputs"] and
              child["all_input_assets_present_and_hashed_before_numeric_imports"] is True and
              child["gate_body_identity"] == protocol["inputs"]["gate_body"] and
              child["historical_rankone_patch_identity"] == protocol["inputs"]["patch_bundle"] and
              child["historical_shared_patch_identity"] == protocol["historical_shared_patch"],
              "CHILD_INPUT_CHAIN")
    f = child["forward_counts"]
    I.require(160 <= f["attempted"] <= 176 and
              f["attempted"] == f["invoked"] == f["returned"] == f["native_schema_validated"] and
              f["reserved_input_positions"] == f["invoked_input_positions"] ==
              f["returned_input_positions"] == f["validated_input_positions"] <= 2272,
              "CHILD_CALL_COUNTS")
    stages = child["evaluator_counts"]["by_stage"]
    free_calls = sum(row["forward_calls"] for row in child["free"])
    n = 76 + free_calls
    I.require(len(child["teacher"]) == 12 and len(child["exposed64_protection"]) == 64 and
              [row["index"] for row in child["exposed64_protection"]] == list(range(64)) and
              len(child["free"]) == 4 and 4 <= free_calls <= 12 and f["attempted"] == 2*n and
              set(stages) == set(I.STAGES), "EIGHT_STAGE_COMPLETE_COVERAGE")
    for name, cap in I.CANDIDATE_STAGES.items():
        count = free_calls if name == "kl_free" else cap
        for stage in (name, "parent_" + name):
            I.require(all(stages[stage][key] == count for key in
                          ("attempted", "returned", "invocations", "validated")), "CHILD_STAGE_COUNTS")
    I.require(all(child[key] == 1 for key in
                  ("gate_constructor_attempted", "gate_constructor_returned",
                   "gate_install_attempted", "gate_install_returned",
                   "gate_remove_attempted", "gate_remove_returned",
                   "capture_constructor_attempted", "capture_constructor_returned",
                   "capture_close_attempted", "capture_close_returned",
                   "parent_restore_attempted", "parent_restore_completed")) and
              all(value == 1 for value in child["load_counts"].values()) and
              child["setup_counts"]["prior_npz_decodes_completed"] == 6 and
              child["setup_counts"]["prior_npz_arrays_validated"] == 18 and
              child["setup_counts"]["prior_rows_validated"] == 152 and
              child["setup_counts"]["factor_prototypes_bound"] == 12 and
              child["router_setup"] == {
                  "anchor_words_inspected": 1536, "anchor_quantizations_returned": 1536,
                  "centers_completed": 12, "radii_read": 12, "patch_words_finite_checked": 4608,
                  "weight_constructions": 0, "weight_roundings": 0}, "CHILD_SETUP_COUNTS")
    I.require(all(child[key] == 0 for key in ("tokenizer_operations", "solver_calls",
              "optimizer_or_backprop_calls", "radius_changes", "HIA_calls")) and
              child["baseline_model_forward_calls"] == n and child["candidate_constructions"] == 1 and
              child["candidate_weight_RNE"] == 1536 and
              child["candidate_frozen_before_first_candidate_forward"] is True,
              "ONE_CONSTRUCTION_NO_UNDECLARED_WORK")
    I.require(len(child["parameter_state_observations"]) == 7 and
              all(row["completed"] == 1 and row["fields"] == 76 for row in child["parameter_state_observations"]) and
              len(child["stage_parameter_states"]) == 4 and
              all(row["matches_bound_selected_state"] is True for row in child["stage_parameter_states"]) and
              child["restored_parent_state"] == child["parent_parameter_state"], "CHILD_PARAMETER_STATES")
    hash_work = child["expected_selected_head_hash_work"]
    I.require(0 <= hash_work["attempted"] == hash_work["returned"] <= 4 and
              hash_work["bytes_submitted"] == 25755648 * hash_work["returned"],
              "SELECTED_EXPECTED_HEAD_HASH_COUNTS")
    I.require(set(child["stage_artifacts"]) == set(I.STAGES), "EIGHT_NATIVE_ARTIFACTS")
    for stage, artifact in child["stage_artifacts"].items():
        name = "science/" + stage.upper() + ".npz"
        I.require(result["artifacts"][name] == I.artifact_pin(artifact), "CHILD_ARTIFACT_BINDING")
    cpin, craw = snapshot(out / "science/ROBUST_CONSTRUCTION.json", 4 << 20, result)
    I.require(cpin == child["construction_record"] == result["artifacts"]["science/ROBUST_CONSTRUCTION.json"],
              "CONSTRUCTION_IDENTITY")
    construction = I.parse(craw)
    I.require(construction["schema"] == "pft.cell.same-device-robust-rankone.construction.v1" and
              construction["completed"] is True and construction["parent_rows"] == protocol["parent_rows"] and
              construction["candidate"] == child["candidate_rows_identity"] and
              construction["candidate"]["bytes"] == 18432 and
              construction["trace"] == child["construction_work"] and
              construction["reserve_parameter"] == {"numerator": "1", "denominator": "64"} and
              construction["candidate_frozen_before_first_candidate_forward"] is True and
              construction["protection_data_used_in_construction"] is False and
              construction["geometry_changed"] is False and
              construction["native_arithmetic_contract_verified"] is False,
              "CONSTRUCTION_SCOPE")
    candidate = base64.b64decode(construction["candidate_base64"], validate=True)
    I.require(I.identity(candidate) == construction["candidate"] and len(construction["cells"]) == 12,
              "COMPLETE_CANDIDATE_BYTES")
    cw = child["construction_work"]
    I.require(cw["cells_attempted"] == cw["cells_completed"] == cw["conditional_certificates_passed"] == 12 and
              cw["input_words_decoded"] == 605568 and cw["rne_attempted"] == cw["rne_returned"] == 1536 and
              cw["copied_parent_words"] == 3072 and cw["max_fraction_bits"] <= 4096 and
              cw["fraction_operations"] <= 50000, "CONSTRUCTION_WORK_COUNTS")
    records = child["forward_records"]
    I.require(len(records) == f["attempted"] and
              [r["call_id"] for r in records] == list(range(1, f["attempted"]+1)),
              "FORWARD_RECORD_ROSTER")
    for cell, rec in enumerate(construction["cells"]):
        I.require(rec["cell"] == cell and rec["parent_call_id"] == cell+1 and rec["completed"] is True and
                  rec["target"] == child["teacher"][cell]["target"] and
                  rec["conditional_certificate_passed"] is True and
                  rec["anchor_hidden"]["sha256"] == records[cell]["hidden_sha256"] and
                  rec["parent_native_logits"]["sha256"] == records[cell]["logits_sha256"] and
                  I.identity(candidate[cell*1536:(cell+1)*1536]) == rec["absolute_patch"] and
                  len(rec["rounding_records"]) == 128 and
                  all(x["coordinate"] == k and x["rounding_status"] == "finite"
                      for k, x in enumerate(rec["rounding_records"])), "CELL_ANCHOR_AND_RNE_METADATA")
    trace_pin, trace_raw = snapshot(out / "science/GATE_TRACE.json", 1 << 20, result)
    I.require(trace_pin == child["gate_trace"] == result["artifacts"]["science/GATE_TRACE.json"],
              "GATE_TRACE_IDENTITY")
    trace = I.parse(trace_raw)
    work = child["gate_work"]
    I.require(trace["schema"] == "pft.cell.matched-robust-rankone176.gate-trace.v1" and
              trace["body"] == protocol["inputs"]["gate_body"] and
              trace["candidate"] == child["candidate_rows_identity"] and
              trace["setup"] == child["router_setup"] and trace["geometry"] == protocol["geometry"] and
              trace["installed"] is True and trace["removed"] is True and trace["work"] == work and
              len(trace["queries"]) == len(child["matched_pairs"]) == len(child["historical_comparisons"]) == n and
              len(trace["hooks"]) == len(child["routing_call_links"]) == 2*n-12,
              "REFERENCE_AND_FIELD_TRACE_COVERAGE")
    I.require(all(work[key] == n for key in ("queries_attempted", "queries_returned", "field_hooks")) and
              all(work[key] == 2*n-12 for key in
                  ("hook_attempts", "hook_returns", "row_copy_attempts", "row_copy_returns")) and
              work["parent_reference_hooks"] == n-12 and
              work["logical_copy_bytes_returned"] == 1536*(2*n-12) and
              work["domain_word_inspections"] <= 128*n and
              work["quantizations_returned"] <= 128*n and
              work["distance_coordinates"] <= 1536*n, "GATE_WORK_SCOPE")
    qindex = 0
    for index, (hook, link, forward) in enumerate(zip(
            trace["hooks"], child["routing_call_links"], records[12:]), 13):
        role = "parent" if forward["stage"].startswith("parent_") else "candidate"
        I.require(link["call_id"] == forward["call_id"] == index and hook["returned"] is True and
                  hook["copy_returned"] is True and hook["role"] == link["role"] == role and
                  hook["hidden_sha256"] == link["hidden_sha256"] == forward["hidden_sha256"] and
                  hook["route"] == link["route"] in range(13) and
                  hook["cell_index"] == link["cell_index"] ==
                  (None if hook["route"] == 0 else hook["route"]-1) and
                  hook["selected_rows_sha256"] == link["selected_rows_sha256"] and
                  hook["input_shape"] == [1, forward["input_length"], I.D], "HOOK_FORWARD_METADATA_LINK")
        if role == "candidate":
            query = trace["queries"][qindex]
            qindex += 1
            I.require(query["query"] == hook["query"] == link["query"] == qindex and
                      query["returned"] is True and query["hidden_sha256"] == hook["hidden_sha256"] and
                      query["route"] == hook["route"] and query["cell_index"] == hook["cell_index"] and
                      query["hits"] == ([] if query["route"] == 0 else [query["cell_index"]]),
                      "CANDIDATE_QUERY_LINK")
        else:
            I.require(hook["query"] is None and link["query"] is None and hook["route"] == 0,
                      "PARENT_REFERENCE_NO_FIELD_QUERY")
    I.require(qindex == n, "COMPLETE_FIELD_QUERY_LINKS")
    for pair in child["matched_pairs"]:
        parent, candidate_record = records[pair["parent_call_id"]-1], records[pair["candidate_call_id"]-1]
        I.require(parent["stage"] == "parent_" + candidate_record["stage"] and
                  parent["input_ids"] == candidate_record["input_ids"] and
                  pair["logits"]["before_sha256"] == parent["logits_sha256"] and
                  pair["logits"]["after_sha256"] == candidate_record["logits_sha256"] and
                  pair["hidden"]["before_sha256"] == parent["hidden_sha256"] and
                  pair["hidden"]["after_sha256"] == candidate_record["hidden_sha256"] and
                  pair["logits"]["exact_max_was_computed"] is True, "MATCHED_RAW_METADATA")
    I.require(child["exact_metric_work"]["coordinate_differences"] <= 8876032 and
              child["native_arithmetic_contract_verified"] is False,
              "BOUNDED_METRICS_NOT_KERNEL_PROOF")
    gates, history = child["matched_scientific_gates"], child["historical_gates"]
    I.require(set(gates) == {"teacher12_margin_at_least_one", "teacher12_select_corresponding_cell",
              "all_matched_raw_hidden_equal", "all_matched_unmodified_logits_equal",
              "exposed64_select_parent", "exposed64_full_vocab_parent_bitwise",
              "exposed64_threshold_and_argmax", "four_recursive_sequences_including_eos_and_margin"} and
              set(history) == {"historical_actual_hidden_and_unedited_logits_bitwise"} and
              all(type(x) is bool for x in list(gates.values())+list(history.values())) and
              child["matched_scientific_gates_passed"] is all(gates.values()) and
              child["historical_gates_passed"] is all(history.values()) and
              child["combined_gates_passed"] is (all(gates.values()) and all(history.values())),
              "INDEPENDENT_MATCHED_AND_HISTORICAL_GATES")
    expected = ("completed_all_gates_passed" if child["combined_gates_passed"] else
        "completed_matched_pass_historical_drift" if child["matched_scientific_gates_passed"] else
        "completed_with_failed_matched_gates")
    I.require(child["status"] == expected, "SCIENTIFIC_STATUS")
    if child["matched_scientific_gates_passed"]:
        I.require(f["attempted"] == 176 and f["validated_input_positions"] == 2272,
                  "POSITIVE_FULL_176_2272")
    result.update(scientific_completed=True,
        matched_scientific_gates_passed=child["matched_scientific_gates_passed"],
        historical_gates_passed=child["historical_gates_passed"],
        combined_gates_passed=child["combined_gates_passed"])
    return child

def main():
    parser = argparse.ArgumentParser()
    for name in ("inputs", "inputs-sha256", "freeze-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    result = {"schema": "pft.cell.matched-robust-rankone176.outer.v1", "status": "preparing", "completed": False,
        "scientific_completed": False, "matched_scientific_gates_passed": False,
        "historical_gates_passed": False, "combined_gates_passed": False,
        "errors": [], "io": {}, "artifacts": {}, "automatic_retry": False,
        "inventory_complete": False, "retention_incomplete": False,
        "source_freeze_sha256": args.freeze_sha256, "owned_output_created": False, "child_start_attempted": 0,
        "child_handle_returned": 0, "child_terminal_received": False,
        "terminal_unknown": False, "complete_child_cost_available": False,
        "observed_wait4_usage": None, "normal_provider_or_monetary_cost": None,
        "runtime": {"python": platform.python_version(), "executable": sys.executable,
                    "platform": sys.platform, "isolated": sys.flags.isolated,
                    "dont_write_bytecode": sys.dont_write_bytecode},
        "scope": "one bounded matched-parent/current-anchor construction native experiment; no provider allocation or installation"}
    process = freeze = manifest_pin = None
    stdout = stderr = None
    out, manifest = Path(args.out).resolve(), Path(args.inputs).resolve()
    children_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_started = None
    os.umask(0o077)

    def alarm(_signal, _frame):
        raise TimeoutError("PARENT_550_SECOND_ALARM")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(550)
    try:
        I.require(sys.platform.startswith("linux") and sys.flags.isolated == 1 and
                  sys.dont_write_bytecode, "PARENT_RUNTIME_FLAGS")
        I.require(out != SOURCE and SOURCE not in out.parents and
                  out != manifest and out not in manifest.parents, "OUTPUT_SOURCE_INPUT_OVERLAP")
        result["parent_limits"] = constrain()
        out.mkdir(mode=0o700, parents=False, exist_ok=False)
        result["owned_output_created"] = True
        freeze = I.read_freeze(SOURCE, args.freeze_sha256, result["io"])
        result["source_before"] = I.verify_sources(SOURCE, freeze, result["io"])
        result["protocol"] = I.parse(I.read_bound(SOURCE / "PROTOCOL_V1.json",
                                    freeze["files"]["PROTOCOL_V1.json"], result["io"], 65536))
        manifest_raw = I.read_bound(manifest, {"bytes": manifest.stat().st_size,
                    "sha256": args.inputs_sha256}, result["io"], 65536)
        manifest_pin = I.identity(manifest_raw)
        result["input_manifest_identity"] = manifest_pin
        result["argv"] = [sys.executable, "-I", "-B", str(SOURCE / "matched_native_driver.py"),
                         "--inputs", str(manifest), "--inputs-sha256", args.inputs_sha256,
                         "--freeze-sha256", args.freeze_sha256, "--out", str(out / "science")]
        I.write_bound(out / "INTENT.json", {"schema": "pft.cell.matched-robust-rankone176.intent.v1",
            "argv": result["argv"], "source_freeze_sha256": args.freeze_sha256,
            "source_before": result["source_before"], "input_manifest": manifest_pin,
            "stage_caps": I.STAGES, "max_forward_calls": 176, "max_reserved_positions": 2272,
            "resource_limits": result["protocol"]["resources"],
            "automatic_retry": False, "created_before_child_start": True}, result["io"], 16384)
        stdout = (out / "native.stdout").open("xb")
        stderr = (out / "native.stderr").open("xb")
        child_started = time.monotonic()
        result["child_start_attempted"] = 1
        process = subprocess.Popen(result["argv"], cwd=SOURCE, stdin=subprocess.DEVNULL,
            stdout=stdout, stderr=stderr, start_new_session=True, close_fds=True)
        result["child_handle_returned"] = 1
        result["owned_child_pid"] = process.pid
        result["wait4_attempted"] = result["wait4_returned"] = 0
        deadline = child_started + 480
        while True:
            I.require(result["wait4_attempted"] < 12000, "PARENT_WAIT_POLL_CAP")
            if time.monotonic() >= deadline:
                raise TimeoutError("CHILD_480_SECOND_WALL_CAP")
            result["wait4_attempted"] += 1
            waited = os.wait4(process.pid, os.WNOHANG)
            result["wait4_returned"] += 1
            terminal = observe_terminal(process, result, waited, "normal_poll")
            if time.monotonic() >= deadline:
                raise TimeoutError("CHILD_TERMINAL_OBSERVED_AFTER_WALL_CAP")
            scan(out, result, False)
            if terminal:
                break
            time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
        I.require(result["child_exit_code"] == 0, "NATIVE_CHILD_EXIT")
    except BaseException as error:
        fail(result, "run", error)
    finally:
        try:
            cleanup_child(process, result)
        except BaseException as error:
            fail(result, "cleanup", error)
            result["terminal_unknown"] = process is not None and not result["child_terminal_received"]
        result["cleanup_errors"] = result.get("cleanup_errors", [])
        for name, stream in (("stdout", stdout), ("stderr", stderr)):
            if stream is not None:
                try:
                    stream.close()
                except BaseException as error:
                    fail(result, "close_" + name, error)
        child_wall = 0.0 if child_started is None else time.monotonic() - child_started
        try:
            finalize_cost(process, result, children_before,
                          resource.getrusage(resource.RUSAGE_CHILDREN), child_wall)
        except BaseException as error:
            fail(result, "finalize_cost", error)
            result.update(complete_child_cost_available=False,
                          whole_child_tree_cpu_seconds=None, waited_process_peak_rss_kib=None)
        if result["child_start_attempted"] and not result["child_handle_returned"]:
            result.update(terminal_unknown=True, complete_child_cost_available=False,
                          whole_child_tree_cpu_seconds=None, waited_process_peak_rss_kib=None,
                          partial_child_work_may_be_unknown=True,
                          no_handle_scope="Popen attempted without returned handle; no assumed zero child work")
        if freeze is not None:
            try:
                result["source_after"] = I.verify_sources(SOURCE, freeze, result["io"])
                I.read_freeze(SOURCE, args.freeze_sha256, result["io"])
                I.require(result["source_after"] == result["source_before"], "PARENT_SOURCE_AFTER")
            except BaseException as error:
                fail(result, "source_after", error)
        if manifest_pin is not None:
            try:
                result["input_manifest_after"] = I.identity(
                    I.read_bound(manifest, manifest_pin, result["io"], 65536))
            except BaseException as error:
                fail(result, "manifest_after", error)
        if result["owned_output_created"]:
            try:
                result["artifacts"] = scan(out, result, True)
            except BaseException as error:
                fail(result, "artifact_inventory", error)
            child_pin = result["artifacts"].get("science/MATCHED_NATIVE_RESULTS.json", {})
            if "sha256" in child_pin:
                try:
                    _, raw = snapshot(out / "science/MATCHED_NATIVE_RESULTS.json", 2 << 20, result)
                    I.require(I.identity(raw) == child_pin, "CHILD_RESULT_SECOND_READ")
                    result["child_result_identity"] = child_pin
                    check_child(result, raw, out)
                except BaseException as error:
                    fail(result, "child_receipt", error)
        result["completed"] = (not result["errors"] and not result["cleanup_errors"] and
            result["child_terminal_received"] and result.get("child_exit_code") == 0 and
            result["scientific_completed"] and result["complete_child_cost_available"] and
            not result["terminal_unknown"] and result["inventory_complete"])
        result["status"] = ("accepted_scientific_terminal" if result["completed"] else
                            "terminal_unknown" if result["terminal_unknown"] else "failed")
        result["artifact_scope"] = ("complete owned inventory except the self-referential outer receipt"
            if result["inventory_complete"] else "partial owned inventory; missing identities not inferred")
        result["retention_incomplete"] = not result["inventory_complete"]
        result["artifact_size_enforcement"] = (
            "32MiB kernel per-file limit; smaller per-output/48MiB aggregate admission polled at <=50ms; "
            "an overshoot is retained and rejected, never reported as a budget-success")
        u = resource.getrusage(resource.RUSAGE_SELF)
        result["parent_cost_before_final_receipt"] = {
            "wall_seconds": time.monotonic() - started,
            "cpu_user_seconds": u.ru_utime, "cpu_system_seconds": u.ru_stime,
            "peak_rss_kib": u.ru_maxrss,
            "scope": "parent wall starts at main; self CPU includes startup; excludes final serialization/output"}
        result["receipt_cost_scope"] = "all counters precede this receipt serialization/write/flush"
        try:
            raw = I.encoded(result)
            I.require(len(raw) <= RECEIPT_CAP, "OUTER_RECEIPT_CAP")
            if not result["owned_output_created"]:
                raise FileNotFoundError("OWNED_OUTPUT_DIRECTORY_UNAVAILABLE")
            # One serialization is the artifact and stdout; its own I/O is outside this cutoff.
            with (out / "OUTER_RECEIPT.json").open("xb") as stream:
                I.require(stream.write(raw) == len(raw), "SHORT_OUTER_RECEIPT_WRITE")
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException as error:
            fail(result, "receipt_write", error)
            result["completed"] = False
            result["status"] = "failed_receipt_publication"
            result["retention_incomplete"] = True
            raw = I.encoded(result)
        if len(raw) > RECEIPT_CAP:
            result["completed"] = False
            raw = I.encoded({"schema": result["schema"], "completed": False,
                "status": "receipt_cap_failed", "retention_incomplete": True,
                "full_in_memory_receipt_identity": I.identity(raw),
                "full_in_memory_receipt_preserved": False,
                "terminal_unknown": result["terminal_unknown"],
                "child_terminal_received": result["child_terminal_received"]})
        I.require(len(raw) <= RECEIPT_CAP, "FINAL_STDOUT_CAP")
        try:
            sys.stdout.write(raw.decode())
            sys.stdout.flush()
        except BaseException:
            result["completed"] = False
            raise
        finally:
            signal.alarm(0)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
