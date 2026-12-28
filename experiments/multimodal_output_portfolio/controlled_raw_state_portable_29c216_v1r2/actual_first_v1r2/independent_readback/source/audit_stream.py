"""Full original-frame audit and lossless selected-return extraction only."""
from collections import Counter
import hashlib
import os
import struct
import zipfile
from audit_io import OUTPUT_CAP, PROFILE, pin
from saved_words import (F64Vector, FractionWord, ReceiptWord, decode, exact_view,
                         json_bytes, project, require, same_json_words, sha, strict_json)

LABELS = {
    "public.make_reachable_row": 96, "actor.row_forward": 2016,
    "actor.row_reverse": 1536, "actor.hard_path_metrics": 384,
    "actor.context": 42, "actor.context_hard_metrics": 8,
    "actor.fixed_initial_FD": 2, "actor.single_block_normalized_update": 32,
    "baseline.preentry_stop": 96, "baseline.stop_context": 2,
    "baseline.schedule_train_row": 1008, "baseline.schedule_train_context": 21,
    "baseline.freeze_schedule": 1, "baseline.selected_schedule_row": 96,
    "baseline.selected_schedule_context": 2, "reference.exact_row_DP": 96,
    "reference.check_original_brackets": 96, "reference.reachable_alias": 1,
    "reference.exact_rows_context_diagnostic": 2,
}
SELECTED = {11077, 11078, 11079, 11080, 11081, 11082, 11083}
ADD_LABELS = {"public.make_reachable_row", "actor.row_forward", "actor.row_reverse",
              "actor.fixed_initial_FD", "actor.single_block_normalized_update", "reference.exact_row_DP"}


def rid(value):
    require(type(value) is ReceiptWord, "A preserved original receipt is required")
    return value.record_id


def vector(value, length):
    return type(value) is F64Vector and value.length == length


def save_record(a, folder, record_id, frame, header_bytes, raw, value):
    stem = folder + "/record_%05d" % record_id
    return {"frame": a.write(stem + ".frame.original.bin", frame),
            "header": a.write(stem + ".header.original.json", header_bytes),
            "raw": a.write(stem + ".raw.original.f64le", raw),
            "typed": a.json(stem + ".inert.json", exact_view(value)),
            "projection": a.json(stem + ".projection.json", project(value))}


def read_stream(a, archive_path, small, receipt):
    index = strict_json(small["records/INDEX.json"])
    a.check(index["schema"] == "ndu.portable.original-return-stream.v1"
            and len(index["entries"]) == 11084 and index["calls"] == 5537
            and index["open_calls"] == {} and index["failures"] == [], "Original success frontier")
    entries = index["entries"]
    for item in entries:
        a.check(type(item) is list and len(item) == 3 and type(item[0]) is int
                and type(item[1]) is int and item[0] >= 0 and 16 <= item[1] <= 262144
                and type(item[2]) is str and len(item[2]) == 64, "Complete index layout", "frames")
    events, labels, types, snapshots, work = Counter(), Counter(), Counter(), Counter(), Counter()
    pending, metadata, selected, rows, row_refs, short_forwards = {}, [], {}, {}, {}, {}
    fd_owner_ids, updates, update_projection, fd_reports = set(), {"coarse": [], "raw_aware": []}, [], []
    final_owners = {}
    raw_hash, raw_size, offset, next_call = hashlib.sha256(), 0, 0, 0
    final_result = None
    trace_path = a.out / "ALL_FRAME_READBACK.jsonl"
    trace, trace_bytes = trace_path.open("xb"), 0
    try:
        with zipfile.ZipFile(archive_path) as z, z.open("records/RETURNS.bin") as stream:
            for record_id, (at, size, digest) in enumerate(entries):
                frame = stream.read(size)
                a.check(len(frame) == size and at == offset and sha(frame) == digest,
                        "Complete frame identity " + str(record_id), "frames")
                hn, rn = struct.unpack("<QQ", frame[:16])
                a.check(16 + hn + rn == size and hn <= 262144, "Original frame lengths", "frames")
                hb, raw = frame[16:16 + hn], frame[16 + hn:]
                header = strict_json(hb)
                a.check(type(header) is list and len(header) == 5 and json_bytes(header) == hb,
                        "Original canonical header", "frames")
                event, label, call_id, refs, encoded = header
                a.check(type(event) is str and type(label) is str and type(refs) is list
                        and all(type(x) is int and 0 <= x < record_id for x in refs),
                        "Header earlier-reference identity", "frames")
                value, stats, inner_refs = decode(encoded, raw, record_id, entries)
                depth = max(types["max_depth"], stats["max_depth"])
                types.update(stats)
                types["max_depth"] = depth
                raw_hash.update(raw)
                raw_size += len(raw)
                cap = (10240 if event == "return" and label == "actor.row_forward" else
                       12288 if event == "return" and label == "actor.row_reverse" else
                       262144 if label in ("complete_experiment_result", "actor.complete_arm") else 65536)
                a.check(size <= cap, "Frozen frame-size bound", "frames")
                if event == "request":
                    a.check(type(call_id) is int and call_id == next_call and call_id not in pending,
                            "Sequential original request", "calls")
                    pending[call_id] = (record_id, label, value)
                    next_call += 1
                elif event in ("return", "failed"):
                    a.check(type(call_id) is int and call_id in pending, "Matching request exists", "calls")
                    req_id, req_label, request = pending.pop(call_id)
                    a.check(req_label == label and refs == [req_id], "Outcome to exact request", "calls")
                    a.check(event == "return", "Known successful archive has no failed outcome", "calls")
                    labels[label] += 1
                    a.check(type(value) is dict, "Declared dictionary return", "abi")
                    if label in ADD_LABELS:
                        for key, count in value.get("counts", {}).items():
                            a.check(type(count) is int and count >= 0, "Original integer work count", "counts")
                            work[key] += count
                    if label == "public.make_reachable_row":
                        row = value["row_id"]
                        a.check(row not in rows and value["split"] in ("train", "evaluation"),
                                "Unique original public row", "abi")
                        rows[row], row_refs[row] = value["split"], record_id
                    elif label == "actor.row_forward":
                        a.check(vector(value["words"], 576) and len(value["nodes"]) == 21,
                                "Complete 576-word forward and 21 nodes", "abi")
                        a.check(value["row_id"] == request["row_id"] and value["arm"] == request["arm"]
                                and rid(request["row_original"]) == row_refs[value["row_id"]],
                                "Forward row/arm binding", "abi")
                        owner = rid(request["parameter_original"])
                        owner_event, owner_label = metadata[owner]["event"], metadata[owner]["label"]
                        a.check((owner_event == "snapshot" and owner_label in ("actor.initial_owner", "actor.fixed_FD_owner"))
                                or (owner_event == "return" and owner_label == "actor.single_block_normalized_update"),
                                "Forward consumes actual owner record", "abi")
                        a.check(request["parameter_field"] == ("initial" if request["phase"] == "initial" else "after"),
                                "Original parameter-field binding", "abi")
                        if owner in fd_owner_ids:
                            work["fd_endpoint_row_forward"] += 1
                        short_forwards[record_id] = (value["row_id"], value["arm"])
                    elif label == "actor.row_reverse":
                        old = short_forwards[rid(request["forward_original"])]
                        a.check(vector(value["gradient"], 115) and (value["row_id"], value["arm"]) == old,
                                "Complete reverse gradient and forward identity", "abi")
                    elif label == "actor.single_block_normalized_update":
                        arm = request["arm"]
                        a.check(arm in updates and request["step_index"] == len(updates[arm])
                                and all(vector(value[k], 115) for k in ("before", "gradient", "direction", "unprojected", "after"))
                                and vector(value["norms"], 2) and type(value["clipped_indices"]) is tuple,
                                "Complete original update ABI", "abi")
                        if updates[arm]:
                            a.check(rid(request["parameter_original"]) == updates[arm][-1], "Update owner lineage", "abi")
                        updates[arm].append(record_id)
                        files = save_record(a, "updates", record_id, frame, hb, raw, value)
                        update_projection.append({"arm": arm, "step_index": request["step_index"],
                            "record_id": record_id, "norms": project(value["norms"]),
                            "norms_original_words": exact_view(value["norms"]),
                            "clipped_indices": list(value["clipped_indices"]), "complete_return": files})
                        if request["step_index"] == 15:
                            words = [x for (x,) in struct.iter_unpack("<d", value["after"].raw)]
                            original = a.write("updates/" + arm + ".final_after.original.f64le", value["after"].raw)
                            final_owners[arm] = {"record_id": record_id, "words": 115, "file": original,
                                "max_absolute_saved_word": max(abs(x) for x in words),
                                "operation": "ordinary absolute-value comparison of saved F64 words only"}
                    elif label == "actor.fixed_initial_FD":
                        a.check(vector(value["gradient"], 115) and vector(value["direction"], 115),
                                "Complete saved FD input words", "abi")
                        fd_reports.append({"arm": request["arm"], "record_id": record_id,
                            "files": save_record(a, "fd", record_id, frame, hb, raw, value)})
                    elif label == "actor.hard_path_metrics":
                        a.check(len(value["paths"]) == 21, "All actual saved hard paths", "abi")
                    elif label == "baseline.schedule_train_row":
                        work["schedule_train_rows"] += 1
                        a.check(rows[value["row_id"]] == "train", "Schedule training uses training split", "abi")
                    elif label == "baseline.selected_schedule_row":
                        work["schedule_evaluation_rows"] += 1
                    elif label == "baseline.freeze_schedule":
                        a.check(value["selection_uses_evaluation"] is False and len(value["candidate_train_metrics"]) == 21,
                                "Original fixed schedule selection scope", "abi")
                    elif label == "reference.exact_row_DP":
                        a.check(len(value["root_interval"]) == 2 and all(type(x) is FractionWord for x in value["root_interval"]),
                                "Saved exact rational root endpoints", "abi")
                    elif label == "reference.exact_rows_context_diagnostic":
                        a.check(value["context_CE_is_a_strict_enclosure"] is False and value["not_an_IEEE_regret_bound"] is True,
                                "Original diagnostic-only context limitation", "abi")
                else:
                    a.check(event == "snapshot" and call_id is None, "Declared snapshot event", "calls")
                    snapshots[label] += 1
                    if label == "frozen_protocol":
                        a.check(record_id == 0 and same_json_words(project(value), strict_json(small["PROTOCOL.original.json"])),
                                "Initial typed protocol identity", "abi")
                    elif label == "actor.fixed_FD_owner":
                        fd_owner_ids.add(record_id)
                    elif label == "actor.complete_arm":
                        arm = value["arm"]
                        a.check([rid(x) for x in value["all_update_originals"]] == updates[arm]
                                and len(updates[arm]) == 16 and rid(value["final_owner_original"]) == updates[arm][-1]
                                and vector(value["training_objective_history"], 17), "Complete arm owner/history joins", "abi")
                    elif label == "complete_experiment_result":
                        a.check(record_id == 11083, "Final typed result identity", "abi")
                        final_result = value
                    else:
                        a.check(label == "actor.initial_owner", "Successful snapshot allowlist", "abi")
                events[event] += 1
                metadata.append({"record_id": record_id, "event": event, "label": label, "call_id": call_id})
                row = {**metadata[-1], "offset": at, "bytes": size, "sha256": digest,
                       "header_bytes": hn, "header_sha256": sha(hb), "raw_bytes": rn, "raw_sha256": sha(raw),
                       "header_references": refs, "embedded_receipts": inner_refs, "decoded_types": stats}
                line = json_bytes(row)
                trace_bytes += len(line)
                a.check(a.written + trace_bytes <= OUTPUT_CAP, "Full audit trace cap", "resources")
                require(trace.write(line) == len(line), "Short frame index write")
                if record_id in SELECTED:
                    selected[str(record_id)] = {**row,
                        "files": save_record(a, "selected", record_id, frame, hb, raw, value)}
                offset += size
            a.check(not stream.read(1) and offset == index["bytes"] == 22294597, "Whole return stream EOF")
    finally:
        trace.flush()
        os.fsync(trace.fileno())
        trace.close()
        a.written += trace_bytes
    return finish(a, small, receipt, entries, events, labels, types, snapshots, work,
                  pending, rows, next_call, raw_hash, raw_size, offset, final_result,
                  selected, trace_path, update_projection, final_owners, fd_reports)


def finish(a, small, receipt, entries, events, labels, types, snapshots, work,
           pending, rows, next_call, raw_hash, raw_size, offset, final_result,
           selected, trace_path, update_projection, final_owners, fd_reports):
    a.check(next_call == 5537 and not pending and dict(labels) == LABELS
            and events == {"request": 5537, "return": 5537, "snapshot": 10}, "Full actual call/event matrix")
    a.check(snapshots == {"frozen_protocol": 1, "actor.initial_owner": 2,
                         "actor.fixed_FD_owner": 4, "actor.complete_arm": 2,
                         "complete_experiment_result": 1}, "Full ten-snapshot matrix")
    actual = {"schema": "ndu.portable.original-return-readback.v1", "frames": len(entries),
              "calls": next_call, "events": dict(events), "bytes": offset,
              "full_word_readback": True, "return_labels": dict(labels),
              "concatenated_raw_sha256": raw_hash.hexdigest(), "raw_word_bytes": raw_size,
              "eof": True, "all_calls_closed": True, "passed": True}
    a.check(same_json_words(actual, strict_json(small["FULL_TYPED_READBACK.json"]))
            and same_json_words(actual, receipt["typed_readback"]), "Independent full-frame readback matches both originals")
    a.check(types["nonfinite_words"] == 0, "No nonfinite saved F64 word in successful stream")
    projected = project(final_result)
    a.check(same_json_words(projected, strict_json(small["RESULT.json"]))
            and json_bytes(projected) == small["RESULT.json"], "Complete typed result equals complete original JSON projection")
    a.check(receipt["result_original_record"] == ReceiptWord(11083, entries[11083]).original(),
            "Receipt final original record byte binding")
    work["rows"] = len(rows)
    work["train_rows"] = sum(v == "train" for v in rows.values())
    work["evaluation_rows"] = sum(v == "evaluation" for v in rows.values())
    declaration = strict_json(small["PROTOCOL.original.json"])
    a.check(dict(work) == declaration["expected"] == projected["counts"],
            "Original returned integer counters and classified requests match complete frozen work matrix")
    a.check(projected["schema"] == PROFILE and projected["passed"] is True
            and projected["mathematical_matrix_executions_in_this_process"] == 1
            and projected["global_unique_launch_verified_here"] is False
            and projected["new_private_target_model_native_calls"] == 0, "Saved execution scope")
    a.check(all(type(v["passed"]) is int and v["passed"] >= 0 and v["failed"] == 0
                for v in projected["checks"].values()), "Saved checks, without recomputing scientific assertions")
    a.check(selected["11078"]["label"] == "reference.reachable_alias"
            and selected["11080"]["label"] == selected["11082"]["label"] == "reference.exact_rows_context_diagnostic"
            and all(selected[str(i)]["event"] == "return" for i in (11078, 11080, 11082)),
            "Three requested original returns identified by actual headers")
    a.check(len(update_projection) == 32 and set(final_owners) == {"coarse", "raw_aware"}
            and len(fd_reports) == 2, "Requested owner/update/FD projections complete")
    a.json("SELECTED_RETURNS.json", selected)
    a.json("SAVED_UPDATES_AND_FD.json", {"updates": update_projection, "final_owners": final_owners,
        "fd_reports": fd_reports, "scope": "Original fields/words; only final-owner maxabs uses ordinary comparison",
        "no_gradient_update_FD_or_norm_recomputation": True})
    a.json("COMPLETE_STREAM_READBACK.json", {"original_readback_projection": actual,
        "inert_type_counts": dict(types), "snapshots": dict(snapshots),
        "work_counter_join": dict(work), "frame_index": pin(trace_path),
        "requested_return_ids": [11078, 11080, 11082], "new_scientific_function_calls": 0,
        "candidate_imports": 0, "Fraction_arithmetic_performed": False,
        "exp_log_DP_gradient_recomputed": False})
    return projected, actual, selected
