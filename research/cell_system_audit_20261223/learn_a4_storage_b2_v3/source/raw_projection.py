"""Actual A2 originals -> fixed offline chain projections; no model execution."""
import pathlib
from bindings import Q, HEAD, require, read, pinned, pin, decode, sha, digest
from head_artifacts import project_actual_head
from partial_projection import observe
from storage_contract import qualified_a2 as qualified_capacity_a2

def qualified_a2(qualification_pin, binary_sha, source_sha, *, capacity_config):
    # Re-read the complete existing capacity/parent/external-gate evidence.
    # This is retained-data validation, never study or production authority.
    require(type(capacity_config) is dict
            and capacity_config["a2_qualification"] == qualification_pin
            and capacity_config["a2_binary"]["sha256"] == binary_sha
            and capacity_config["a2_source_manifest"]["sha256"] == source_sha,
            "same original invocation and full current capacity context")
    return qualified_capacity_a2(capacity_config)

def original_invocation(input_pin, qualification_pin, checker, *, capacity_config):
    invocation = decode(pinned(input_pin, 1048576))
    root = pathlib.Path(invocation["output_directory"])
    require(decode(read(root / "INVOCATION.json", 1048576)) == invocation, "actual original admitted invocation")
    qualified_a2(qualification_pin, invocation["executable_sha256"],
                 invocation["frozen_source_manifest_sha256"], capacity_config=capacity_config)
    profile_raw = pinned(invocation["profile"], 65536)
    profile = decode(profile_raw)
    require(profile["source_kind"] == "har_science"
            and read(root / "SHARED_PROFILE.bytes", 65536) == profile_raw, "actual scientific shared profile")
    runtime = decode(read(root / "RUNTIME_AND_SOURCE.json", 65536))
    require(runtime["product_source_head"] == HEAD
            and runtime["actual_executable_sha256"] == invocation["executable_sha256"]
            and runtime["selected_a2_source_manifest_sha256"] == invocation["frozen_source_manifest_sha256"]
            and runtime["shared_profile_pin"] == invocation["profile"]
            and runtime["source_kind"] == "har_science"
            and runtime["raw_dataset_files_or_labels_opened_here"] is False, "original binary/source/profile")
    raw = read(root / "SELECTED_HEAD.bytes", 65536)
    identity = decode(read(root / "HEAD_IDENTITIES.json", 65536))
    head = project_actual_head(raw, identity, invocation["profile"])
    result = decode(read(root / "RESULT.json", 1048576))
    n = len(invocation["windows"])
    require(result["status"] == "SUCCEEDED" and result["native_calls"] == 0
            and result["reader_exact_count"] == result["reader_confirmed_from_complete_receipts"] == n
            and result["reader_unknown_upper_bound"] == result["unattempted"] == 0
            and result["outstanding_index"] is None
            and result["new_retry_or_replacement_invocations"] == 0, "actual complete original invocation")
    partial = observe(input_pin)
    require(partial["verified_result"] and partial["exact"] == n
            and partial["result"] == result and partial["lower"] == partial["upper"] == n,
            "same-directory complete original BEGIN/RESULT/rows, independently bound")
    timing = partial["timing"]
    require(timing["end"]["monotonic_ns"] < invocation["clock"]["deadline_monotonic_ns"]
            and timing["end"]["unix_ms"] < invocation["clock"]["original_expires_unix_ms"],
            "original complete invocation terminal is within both original cutoffs")
    calls, plans, scopes, predictions, deadlines = [], [], [], [], []
    require(len(result["completed_rows"]) == n, "all original results present")

    for i, (entry, window) in enumerate(zip(result["completed_rows"], invocation["windows"], strict=True)):
        require(entry["index"] == i, "original completed order")
        call = decode(checker.pinned(entry["original_record"], root))
        begin = decode(read(root / f"CALL_{i:03}_BEGIN.json", 65536))
        require(begin["index"] == i and begin["binding"]["window_id"] == window["window_id"]
                and call["window_id"] == window["window_id"] and call["head"] == identity
                and call["status"] == "COMPLETE", "same actual window, head and original call")
        require(begin["binding"]["actual_coordinates"] == [
            {"x": 0, "y": 0, "time_micros": j * 160000} for j in range(16)], "actual HAR coordinates")
        score = call["score_q24"]
        require(type(score) is int and 4 <= score <= Q - 4, "original proven scientific score domain")
        require(invocation["clock"]["caller_monotonic_ns"] <= begin["clock"]["monotonic_ns"]
                <= call["actual_terminal_clock"]["monotonic_ns"]
                < invocation["clock"]["deadline_monotonic_ns"], "one original deadline")
        if invocation["mode"] == "owned_chunk":
            deadlines.append(checker.window_deadline(root, invocation, begin, call, i))
            cp = call["checkpoint"]
            require(cp["scope"]["run"] == invocation["run_id"]
                    and cp["scope"]["cell"] == profile["logical_cell_id"]
                    and cp["drive_q24"] == cp["activation_q24"] == [score, 0, 0, 0, 0]
                    and call["scorer_confidence_q32"] == score << 8
                    and call["actual_selected_candidate"] == ("action.read" if score >= Q // 2 else "abstain"),
                    "actual readout, committed axis0 and independent fixed scorer")
            observed = decode(read(root / f"CONSUMER_{i:03}_OBSERVATION.json", 65536))
            require(observed["prepare_error"] is None and observed["actual_checkpoint_captures"] == [cp],
                    "actual ordinary consumer captured exactly this checkpoint")
            plans.append(begin["binding"]["plan_digest"])
            scopes.append(begin["binding"]["scope_digest"])
            predictions.append({"id": window["window_id"], "reader_score_q24": score,
                                "committed_score_q24": cp["activation_q24"][0]})
        else:
            require(call["attention_pairs"] == 136, "actual training Reader pair count")
        calls.append(call)
    facts = {"invocation": invocation, "raw_result": pin(root / "RESULT.json"),
             "head": head, "head_identity": identity, "calls": calls,
             "original_reader_count": n, "bound_partial_originals": partial,
             "projector_reader_or_native_calls": 0}
    if invocation["mode"] == "owned_chunk":
        require(len(set(scopes)) == 1 and len(set(plans)) == n, "one scope, distinct original plans")
        selection = decode(read(root / "OWNER_HEAD_SELECTION.json", 65536))
        require(selection["unit_id"] == invocation["unit_id"]
                and selection["profile_sha256"] == invocation["profile"]["sha256"]
                and selection["original_scope_id"] == invocation["scope_id"]
                and selection["head"] == identity, "actual original published parameter data")
        manifest = selection["manifests"][2]
        payload = read(pathlib.Path(selection["owner_root"]) / "payloads"
                       / f'{manifest["artifact_id"]}-{manifest["bytes_digest"]}.bin', 65536)
        require(payload == raw and sha(payload) == manifest["bytes_digest"], "actual full published payload")
        objective = manifest["objective_class_digest"]
        require(all(m["objective_class_digest"] == objective for m in selection["manifests"]),
                "same original objective")
        frames = checker.journal(root, calls, invocation["windows"],
                                 deadlines, plans, scopes[0], objective)
        current = checker.current_pair(root, invocation, identity, selection, calls, scopes[0])
        facts.update(frames=frames, current=current, selection=selection)
        facts["chain_batch"] = {
            "invocation_id": invocation["invocation_id"], "raw_receipt_sha256": facts["raw_result"]["sha256"],
            "scope_id": invocation["scope_id"], "completion": "CONFIRMED_COMMITTED",
            "head_json_sha256": head["json_sha256"],
            "current_before_sha256": current["current_before_sha256"],
            "current_after_sha256": current["current_after_sha256"], "predictions": predictions}
    elif invocation["mode"] == "owner_head_readback":
        require(not calls and invocation["head"]["kind"] == "owner", "actual zero-forward original reload")
        original = decode(read(root / "ORIGINAL_OWNER_READBACK.json", 65536))
        require(original["source_selection"] == invocation["head"]["selection"]
                and original["head_json_sha256"] == head["json_sha256"]
                and original["bytes"] == len(raw) and original["before"] == original["after"]
                and original["reader_calls"] == original["native_calls"] == 0, "actual original CURRENT read")
        # The original readback already contains both returned receipt debug
        # projections. Its exact bytes remain in raw; no new CURRENT is invented.
        current = sha(original["before"].encode())
        facts["chain_parent_load"] = {
            "invocation_id": invocation["invocation_id"], "raw_receipt_sha256": facts["raw_result"]["sha256"],
            "scope_id": invocation["scope_id"], "completion": "CONFIRMED_READ",
            "head_json_sha256": head["json_sha256"], "current_sha256": current}
    else:
        require(invocation["mode"] == "train_batch" and n == 16, "actual original train batch")
        facts["training_scores"] = [{"window_id": c["window_id"], "score_q24": c["score_q24"]} for c in calls]
    return facts
