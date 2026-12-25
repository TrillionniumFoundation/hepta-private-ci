"""Saved bytes/schema/counter audit only; no numerical or producer imports."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import time
import zipfile


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def audit(actual, prepared, output):
    checks = []
    reads = {}
    started = time.process_time()

    def need(value, name, detail=None):
        if not value:
            raise ValueError(name)
        checks.append({"check": name, "passed": True, "detail": detail})

    def raw(path):
        if path.is_symlink() or not path.is_file():
            raise ValueError("ordinary saved file: " + str(path))
        b = path.read_bytes()
        reads[str(path)] = pin(b)
        return b

    def obj(path):
        return json.loads(raw(path))

    def samepin(path, expected):
        b = raw(path)
        if pin(b) != {k: expected[k] for k in ("bytes", "sha256")}:
            raise ValueError("saved pin: " + str(path))
        return b

    def ordinary(name):
        p = PurePosixPath(name)
        return bool(name) and not p.is_absolute() and str(p) == name and ".." not in p.parts and "\\" not in name

    def unwrap(value):
        if value.get("structuredContent") is not None:
            return value["structuredContent"]
        texts = [x["text"] for x in value["content"] if x.get("type") == "text"]
        if len(texts) != 1:
            raise ValueError("one original tool JSON text")
        return json.loads(texts[0])

    result = {"scope": "after-only raw bytes, schemas and saved counter consistency; no scientific recomputation", "new_target_imports": 0, "new_rank_projection_RN_forward_training_calls": 0}
    try:
        ready = obj(prepared / "READY_FOR_ROOT_REVIEW.json")
        protocol = obj(prepared / "PROTOCOL_FROZEN.json")
        key = protocol["objective_key"]
        need(key == ready["objective_key"], "same frozen objective")
        for name, expected in ready["closure"].items():
            need(ordinary(name), "canonical preparation member", name)
            samepin(prepared / name, expected)
        need(len(ready["closure"]) == ready["closure_files"] == 57, "all frozen closure files", 57)
        need(sum(x["bytes"] for x in ready["closure"].values()) == ready["closure_bytes"], "frozen closure total")

        tools = obj(actual / "ROOT_TOOL_ORIGINALS.json")
        entries = tools["entries"]
        plan = entries["v67_cloud_plan_parsed"]
        collected = entries["v67_cloud_collect_parsed"]
        need(plan["state"] == "PLANNED" and collected["state"] == "COLLECTED", "normal plan and collected terminal")
        need(plan["request_id"] == collected["request_id"] == key, "normal request identity")
        need(plan["intent"] == collected["intent"] and plan["digest"] == collected["digest"], "frozen actual plan intent unchanged")
        need(collected["provider"] == "colab" and collected["outcome"]["compute_succeeded"] is True and collected["outcome"]["provider_terminal_state"] == "succeeded", "provider success")
        need(collected["receipts"]["release"]["phase"] == "released" and collected["receipts"]["release"]["release_submit_attempts"] == 1, "normal release recorded once")
        need(collected["receipts"]["run"]["state"] == "succeeded" and collected["receipts"]["run"]["submit_attempts"] == 1 and collected["receipts"]["run"]["cloud_execution_stopped"] is True, "one scientific submit terminal")
        for name in ("v67_cloud_plan_final_status_original", "v67_cloud_execute_status_original", "v67_cloud_collect_final_status_original"):
            t = unwrap(entries[name])
            need(t["state"] == "succeeded" and t["exit_code"] == 0 and t["output_complete"] is True and t["output_durable"] is True and t["timed_out"] is False, "original controller terminal", name)
        need(len(tools["retrieval_failures"]) == 6, "six original retrieval failures retained")

        downloads = obj(actual / "WHOLE_DOWNLOADED_FILE_VERIFICATION.json")
        need(downloads["all_whole_pins_verified"] is True and len(downloads["files"]) == 10, "root download record complete")
        downloaded = {}
        for row in downloads["files"]:
            need(ordinary(row["name"]), "canonical collected member", row["name"])
            samepin(actual / "collected" / row["name"], row)
            downloaded[row["name"]] = {k: row[k] for k in ("bytes", "sha256")}
        need(len(downloaded) == 10, "unique ten downloads")
        expected_names = set(ready["artifacts"] + ready["provider_additional_artifacts"])
        need({x["name"] for x in collected["outputs"]["files"]} == expected_names and len(expected_names) == 8, "exact eight normal artifacts")
        for row in collected["outputs"]["files"]:
            need(downloaded[row["name"]] == {k: row[k] for k in ("bytes", "sha256")}, "normal collect whole pin", row["name"])
        for name, row in collected["outputs"]["logs"].items():
            need(row["complete"] is True and downloaded["logs/" + name + ".log"] == {k: row[k] for k in ("bytes", "sha256")}, "normal complete log", name)
        need(collected["outputs"]["missing_expected_artifacts"] == [], "no missing artifacts")

        c = actual / "collected" / key
        index = obj(c / "OUTPUT_PART_INDEX.json")
        source_result = obj(c / "CLOUD_SOURCE_RESULT.json")
        archive_raw = samepin(actual / "ROWSPACE_ORIGINALS.zip", index["archive"])
        need(index["key"] == key and source_result["archive"] == index, "part index and source archive receipt same")
        pieces = []
        offset = 0
        need(len(index["parts"]) == 3, "three archive parts")
        for i, part in enumerate(index["parts"]):
            need(part["name"] == "OUTPUT_PART_%02d.bin" % i and part["offset"] == offset and 0 < part["bytes"] <= protocol["evidence_limits"]["each_part_bytes"], "part offset and bound", i)
            pieces.append(samepin(c / part["name"], part))
            offset += part["bytes"]
        need(b"".join(pieces) == archive_raw and offset == len(archive_raw), "complete original archive reassembly")
        original = actual / "originals"
        manifest = obj(original / "RETAINED_OUTPUTS.json")
        need(pin(raw(original / "RETAINED_OUTPUTS.json")) == index["manifest"], "retained manifest identity")
        names = [r["path"] for r in manifest["files"]]
        need(len(names) == len(set(names)) == index["original_files"] == 32, "all retained originals")
        for row in manifest["files"]:
            need(ordinary(row["path"]), "canonical original member", row["path"])
            samepin(original / row["path"], row)
        need(sum(x["bytes"] for x in manifest["files"]) == manifest["total_original_bytes"] == index["original_bytes"], "original byte total")
        with zipfile.ZipFile(actual / "ROWSPACE_ORIGINALS.zip") as z:
            need(len(z.namelist()) == len(set(z.namelist())) == 33 and set(z.namelist()) == set(names) | {"RETAINED_OUTPUTS.json"}, "exact archive membership")
            for info in z.infolist():
                need(not info.is_dir() and not (info.flag_bits & 1) and info.compress_type == zipfile.ZIP_STORED, "ordinary stored original", info.filename)
                need(z.read(info.filename) == raw(original / info.filename), "zip member CRC and byte equality", info.filename)
        need({p.relative_to(original).as_posix() for p in original.rglob('*') if p.is_file()} == set(names) | {"RETAINED_OUTPUTS.json"}, "unpacked originals have no extras")
        need(raw(original / "CLOUD_ENTRY.json") == raw(c / "CLOUD_ENTRY.json"), "standalone entry original identical")

        science = original / "scientific"
        output_index = obj(science / "OUTPUT_INDEX.json")
        for name, expected in output_index["files"].items():
            need(ordinary(name), "canonical indexed science", name)
            samepin(science / name, expected)
        need(output_index["self_excluded"] is True and {p.name for p in science.iterdir() if p.is_file()} == set(output_index["files"]) | {"OUTPUT_INDEX.json"}, "complete scientific file set")
        need(sum(x["bytes"] for x in output_index["files"].values()) == output_index["raw_bytes"], "science index byte total")
        need(obj(science / "FILE_SET_CHECK.json") == {"extra": [], "missing": [], "passed": True}, "original ending file set passed")

        before = obj(original / "CLOUD_BEFORE.json")
        claim = obj(original / "CLAIM.json")
        att = obj(actual / "collected/hepta-input-attestation.json")
        resources = obj(actual / "collected/hepta-process-resources.json")
        need(att["all_file_bytes_verified_before_child"] is True and att["all_file_bytes_unchanged_after_child"] is True, "normal input guards")
        need(att["manifest_sha256"] == pin(raw(prepared / "PRIVATE_INPUT_MANIFEST.json"))["sha256"], "normal manifest identity")
        need(resources["code_sha256"] == ready["source"]["sha256"] == plan["intent"]["source_sha256"], "actual code equals frozen program")
        need(att["files"] == plan["intent"]["private_input_files"] and att["total_bytes"] == ready["private_total_bytes"], "actual two input ZIP identities")
        for f in att["files"]:
            samepin(prepared / f["name"], f)
        need(resources["profile"] == plan["intent"]["colab_private_input_protocol"]["process_profile"], "normal process profile unchanged")
        need(resources["actual_rlimits"] == {"AS":[1073741824,1073741824],"CORE":[0,0],"CPU":[45,46],"FSIZE":[4194304,4194304],"NOFILE":[64,64]}, "actual process limits")
        need(resources["source_imports_before_limits"] is False and len(resources["affinity"]) == 1 and resources["nice"] >= 15 and resources["cgroup_enforced"] is False, "process scope and affinity")
        need(all(att[k] == v for k, v in resources["identity"].items()) and att["router_binding"]["task_id"] == key, "normal identity cross-binding")
        need(before["process"]["provider_resource_receipt"] == resources and before["protocol"] == ready["protocol"], "before original resources and protocol")
        att_before = dict(att)
        att_before["all_file_bytes_unchanged_after_child"] = None
        need(before["process"]["provider_input_receipt_before"] == att_before, "input before/after only terminal update")
        config = obj(prepared / "BOOTSTRAP_CONFIGURATION.json")
        canonical = (json.dumps({k:v for k,v in config.items() if k != 'config_sha256'},sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        need(claim["config_sha256"] == config["config_sha256"] == hashlib.sha256(canonical).hexdigest() and claim["key"] == key and claim["pid"] == resources["pid"] and claim["single_attempt"] is True and claim["automatic_retry"] is False, "original claim binding")

        binding = obj(science / "INPUT_BINDING.json")
        expected_roles = {role: {k: v[k] for k in ("bytes", "sha256")} for role, v in protocol["data"].items()}
        need(binding["roles"] == expected_roles and len(expected_roles) == 33, "all actual input role identities")
        need(binding["projection_inputs_only"] == ["old_H", "D_incoming19"] and binding["test_selection"] is False, "frozen projection inputs only")
        need(binding["old_three_arm_qualification"] == "FAILED_EXIT2_UNCHANGED" and binding["old_D_negative_LP_reserve_rows"] == [5], "old failures not reclassified")

        runtime_before = obj(science / "RUNTIME_BEFORE.json")
        runtime_after = obj(science / "RUNTIME_AFTER.json")
        for field in ("origin_manifest", "module_origins", "executable_mappings", "declared_absent_import_probes", "python_version", "numpy_version", "threadpoolctl_version", "python_executable", "threadpools", "floating_point"):
            need(runtime_before[field] == runtime_after[field], "complete saved runtime field unchanged", field)
        need(runtime_after["ending_passed"] is True and runtime_after["Torch_or_SciPy_imported"] is False, "runtime ending passed without Torch/SciPy")
        for field in ("audit_denials", "ending_origin_changes", "declared_absent_paths_became_present", "absent_import_read_diagnostics"):
            need(runtime_after[field] == [], "runtime empty diagnostics", field)
        origins = runtime_before["origin_manifest"]
        origin_by_path = {x["path"]: x for x in origins}
        need(len(origin_by_path) == len(origins) == 2299, "unique complete saved runtime manifest")
        for row in origins:
            need(type(row["bytes"]) is int and row["bytes"] >= 0 and re.fullmatch('[0-9a-f]{64}', row["sha256"]) is not None and not(row["mode"] & 0o022), "well-formed immutable runtime pin", row["path"])
        remote_dir = collected["private_input_execution"]["remote_dir"]
        expected_task_modules = {"__main__": remote_dir + "/code.py"}
        expected_task_modules.update({name: remote_dir + "/work/" + key + "/preparation/" + item["name"] for name,item in protocol["sources"].items()})
        seen_task_modules = set()
        for row in runtime_before["module_origins"]:
            if row.get("identity_scope") == "separate frozen task source":
                need(row["module"] in expected_task_modules and row["path"] == expected_task_modules[row["module"]], "separately frozen task module origin", row["module"])
                seen_task_modules.add(row["module"])
            else:
                need(row["path"] in origin_by_path and row["sha256"] == origin_by_path[row["path"]]["sha256"], "saved runtime module origin bound", row["module"])
        need(seen_task_modules == set(expected_task_modules), "complete separately bound program and seven sources")
        need(all(p in origin_by_path for p in runtime_before["executable_mappings"]), "all saved executable mappings bound")
        need(runtime_before["python_executable"] in origin_by_path and runtime_before["python_version"] == resources["python"], "actual Python identity")
        need(runtime_before["current_PID_maps"] == "/proc/%d/maps" % claim["pid"], "exact current PID maps alias")
        need(all(x["num_threads"] == 1 for x in runtime_before["threadpools"]), "one-thread actual BLAS")
        fp = runtime_before["floating_point"]
        need(fp["rounding"] == 0 and fp["control_bits"] == 0x1f80 and fp["floating_control_modified"] is False, "actual RNE and exception/FTZ/DAZ profile")
        need(runtime_before["same_as_old_ROG_or_local_runtime_claimed"] is False and runtime_before["all_transitive_system_files_claimed"] is False, "runtime scope not overstated")

        scientific_result = obj(science / "RESULT.json")
        entry = obj(original / "CLOUD_ENTRY.json")
        exact = obj(science / "EXACT_ROWSPACE_RESULT.json")
        rank = obj(science / "EXACT_20_EXACT_RANK.json")
        integer_inputs = obj(science / "EXACT_00_INTEGER_INPUTS.json")
        status = "FULL_COLUMN_RANK_REPRESENTATIVE_IS_D"
        need(scientific_result["result"]["status"] == exact["status"] == entry["scientific_status"] == source_result["scientific_status"] == status, "same actual full-rank terminal at all layers")
        need(scientific_result["computational_branch_attempted"] is True and scientific_result["computational_branch_returned"] is True, "one completed numerical branch")
        need(scientific_result["runtime_ending_passed"] is True and scientific_result["source_input_ending_passed"] is True and entry["evidence_closed"] is True and entry["scientific_completed"] is True and source_result["overall_passed"] is True, "source/runtime/evidence/outer ending closure")
        for label, value in (("science", scientific_result), ("entry", entry), ("outer", source_result)):
            need(value["errors"] == [], "no saved errors", label)
        need(scientific_result["file_denials"] == scientific_result["network_process_denials"] == [], "zero source denials")
        need(scientific_result["evidence_close_pending_at_this_snapshot"] is True and entry["evidence_closed"] is True, "pre-close snapshot followed by actual close")
        need(scientific_result["result"]["rank"] == exact["rank"] == rank["rank"] == 19, "saved rank nineteen agrees")
        need(integer_inputs["shape"] == [32,19] and len(integer_inputs["A"]) == 32 and all(len(row) == 19 for row in integer_inputs["A"]) and len(integer_inputs["W"]) == 19, "complete saved integer input shape")
        need(integer_inputs["mathematical_inputs_exclude_labels"] is True, "rank inputs exclude labels")
        need(integer_inputs["H_denominator_power"] == exact["H_denominator_power"] == 56 and integer_inputs["D_denominator_power"] == exact["D_denominator_power"] == 30, "saved exact grid metadata agrees")
        need(len(rank["echelon"]) == 32 and all(len(row) == 19 for row in rank["echelon"]) and rank["pivot_columns"] == list(range(19)) and sorted(rank["final_row_order"]) == list(range(32)), "saved final echelon schema and order")
        need(rank["selected_original_rows"] == exact["selected_original_rows"] and len(set(rank["selected_original_rows"])) == 19 and len(rank["pivots"]) == 19, "complete nineteen pivot identities")

        def word_schema(w):
            h = w["magnitude_hex"]
            return type(w["negative"]) is bool and type(h) is str and re.fullmatch('[0-9a-f]+', h) is not None and (h == '0' or not h.startswith('0')) and (h != '0' or not w["negative"])

        all_words = [w for row in integer_inputs["A"] for w in row] + integer_inputs["W"] + [w for row in rank["echelon"] for w in row]
        need(all(word_schema(w) for w in all_words), "canonical saved integer word encodings without arithmetic")
        cumulative_updates = 0
        for i in range(19):
            progress = obj(science / ("EXACT_%02d_RANK_PROGRESS.json" % (i+1)))
            p = rank["pivots"][i]
            need(progress["completed_pivots"] == i+1 and progress["last"] == p and p["column"] == i and p["step"] == i and p["original_row"] == rank["selected_original_rows"][i], "saved progress equals final pivot record", i)
            need(word_schema(p["pivot"]) and p["pivot"]["magnitude_hex"] != '0' and rank["echelon"][i][i] == p["pivot"], "saved nonzero pivot identity", i)
            cumulative_updates += p["element_updates"]
            need(progress["counts"]["rank_element_updates"] == cumulative_updates and progress["counts"]["integer_multiplies"] == 2*cumulative_updates and progress["counts"]["integer_subtracts"] == cumulative_updates and progress["counts"]["integer_exact_divmods"] == cumulative_updates, "cumulative saved operation counts", i)

        counts = entry["counts"]
        need(counts == source_result["counts_after_evidence_close"], "same final complete counters")
        for k, v in scientific_result["counts"].items():
            if k not in ("evidence_original_bytes_written", "evidence_original_files_written"):
                need(counts[k] == v, "non-evidence counters unchanged during close", k)
        zero_names = ("Actor_calls", "DAG_DP_calls", "LP_calls", "Torch_imports", "automatic_retries", "backward_calls", "candidate_serializations", "candidate_whole_readbacks", "direct_RN32_value_intents", "direct_RN32_values_returned", "exact_projected_parameter_hypotheses", "forward_intents", "forward_returns", "independent_RN32_verifier_intents", "independent_RN32_verifier_returns", "logical_forward_rows", "new_child_processes", "new_environment_installations", "optimizer_steps", "scalar_Fraction_actual_gcd_calls", "scalar_Fraction_construction_intents", "scalar_Fraction_constructions_returned", "scalar_Fraction_total_constructor_calls", "scalar_RN32_actual_divmod_calls")
        need(all(counts[n] == 0 for n in zero_names), "full-rank early-stop zero work counters")
        need(counts["exact_rowspace_call_intents"] == counts["exact_rowspace_call_returns"] == 1, "one exact rank call")
        need(counts["rank_element_updates"] == cumulative_updates == 4332 and counts["integer_multiplies"] == 8664 and counts["integer_exact_divmods"] == counts["integer_subtracts"] == 4332, "full saved Bareiss operation ledger")
        need(counts["rank_pivot_element_checks"] == 437 <= protocol["operation_bounds"]["rank_pivot_element_checks"] and counts["rank_element_updates"] <= protocol["operation_bounds"]["rank_element_updates"], "rank operation budget respected")
        need(exact["arithmetic"]["maximum_integer_bits_seen"] == counts["maximum_integer_bits_seen"] == 1997 <= exact["arithmetic"]["integer_bit_cap"] == 32768, "saved integer bit bound")
        need(counts["runtime_file_hash_checks"] == 2*len(origins) and counts["runtime_file_bytes_hashed"] == 2*sum(r["bytes"] for r in origins), "runtime two-pass hash ledger")
        need(counts["data_original_identity_checks"] == counts["ending_input_byte_checks"] == 33 and counts["ending_source_byte_checks"] == 7, "actual source/input readback counts")
        need(counts["evidence_original_files_written"] == len(output_index["files"])+1 and counts["evidence_original_bytes_written"] == output_index["raw_bytes"]+len(raw(science / "OUTPUT_INDEX.json")), "final evidence counters versus complete index")
        need(scientific_result["result"]["candidate_created"] is False and scientific_result["result"]["test_performed"] is False and scientific_result["result"]["train_gate_passed"] is False and scientific_result["result"]["original_negative_LP_reserve_rows"] == [5], "no new candidate/test/gate claim")

        event_rows = [json.loads(line) for line in raw(science / "EVENTS.jsonl").splitlines()]
        need(len(event_rows) == output_index["events"] == counts["events_durable"] == 26 and [r["sequence"] for r in event_rows] == list(range(26)), "complete ordered original events")
        need([r["stage"] for r in event_rows].count("RANK_PROGRESS") == 19 and event_rows[-1]["stage"] == "ENDING_GUARDS_PASSED", "nineteen stages and ending event")
        for event in event_rows:
            if "snapshot" in event:
                need(event["snapshot"] in output_index["files"], "event snapshot retained", event["snapshot"])
        need(obj(actual / "collected/logs/stdout.log")["overall_passed"] is True and raw(actual / "collected/logs/stderr.log") == b'', "complete source stdout/stderr")
        limits = protocol["evidence_limits"]
        need(counts["evidence_original_bytes_written"] <= limits["science_bytes"] and counts["evidence_original_files_written"] <= limits["science_files"] and all(r["bytes"] <= limits["single_file_bytes"] for r in manifest["files"]) and len(raw(science / "EVENTS.jsonl")) <= limits["event_bytes"] and len(event_rows) <= limits["events"], "all actual evidence bounds")

        summary = {
            "status": status,
            "scope": "Exact rank of saved 32x19 augmented training features; no new cloud hidden-feature forward",
            "normal_provider_terminal": "succeeded",
            "normal_job_state": "COLLECTED",
            "normal_release": "released",
            "scientific_source_result_passed": True,
            "rank": 19,
            "saved_matrix_shape": [32,19],
            "unique_same_training_preactivation_representative": "original_D",
            "new_candidate_created": False,
            "new_train_gate_executed": False,
            "new_test_executed": False,
            "old_three_arm_qualification": "FAILED_EXIT2_UNCHANGED",
            "old_D_negative_LP_reserve_rows": [5],
            "operations": counts,
            "costs": {
                "integer_stage_CPU_seconds": counts["integer_phase_cpu_elapsed"],
                "source_CPU_increment_seconds": source_result["source_CPU_increment"],
                "process_CPU_snapshot_seconds": source_result["process_CPU_snapshot"],
                "source_wall_seconds": source_result["source_wall_seconds"],
                "measurements_are_process_time_not_wait4": True,
                "nested_CPU_scopes_must_not_be_summed": True,
                "provider_setup_and_transport_not_in_source_wall": True
            },
            "runtime": {
                "python": runtime_before["python_version"],
                "numpy": runtime_before["numpy_version"],
                "threadpoolctl": runtime_before["threadpoolctl_version"],
                "BLAS": [{k:v for k,v in x.items() if k != 'filepath'} for x in runtime_before["threadpools"]],
                "saved_origin_files_per_pass": len(origins),
                "saved_origin_bytes_per_pass": sum(r["bytes"] for r in origins),
                "saved_module_origins": len(runtime_before["module_origins"]),
                "saved_executable_mappings": len(runtime_before["executable_mappings"]),
                "complete_before_after_manifest_equal": True,
                "runtime_ending_passed": True,
                "fenv": fp,
                "audit_denials": [],
                "all_transitive_system_files_claimed": False
            },
            "evidence": {
                "collected_artifacts": 8, "complete_logs": 2,
                "archive": pin(archive_raw), "archive_members": 33,
                "retained_original_files_excluding_manifest": 32,
                "retained_original_bytes_excluding_manifest": manifest["total_original_bytes"],
                "scientific_files_including_index": len(output_index["files"])+1,
                "events": len(event_rows),
                "retrieval_failure_history_preserved": len(tools["retrieval_failures"]),
                "failed_retrievals_did_not_redispatch_science": True
            },
            "source_pins": {
                "program": ready["source"], "protocol": ready["protocol"],
                "scientific_RESULT": pin(raw(science / "RESULT.json")),
                "exact_rank_record": pin(raw(science / "EXACT_20_EXACT_RANK.json")),
                "exact_rowspace_result": pin(raw(science / "EXACT_ROWSPACE_RESULT.json")),
                "CLOUD_ENTRY": pin(raw(original / "CLOUD_ENTRY.json")),
                "CLOUD_SOURCE_RESULT": pin(raw(c / "CLOUD_SOURCE_RESULT.json")),
                "ROOT_TOOL_ORIGINALS": pin(raw(actual / "ROOT_TOOL_ORIGINALS.json"))
            },
            "not_a_global_action_or_representation_impossibility_result": True,
            "production_adoption": False
        }
        result.update({"status":"AFTER_ONLY_SAVED_BYTES_AND_COUNTERS_PASSED", "summary": summary})
    except BaseException as error:
        result.update({"status":"AFTER_ONLY_REVIEW_FAILED", "error":{"type":type(error).__name__,"message":str(error)}})
        raise
    finally:
        result.update({"checks":checks,"saved_file_identities":reads,"review_process_CPU_seconds":time.process_time()-started,"this_review_does_not_recompute_any_pivot_or_forward":True})
        with output.open('x') as f:
            json.dump(result,f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
            f.write('\n')
    print(json.dumps({"status":result["status"],"checks":len(checks),"saved_files":len(reads),"rank":result["summary"]["rank"],"archive":result["summary"]["evidence"]["archive"]},sort_keys=True))


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--actual',required=True,type=Path)
    parser.add_argument('--prepared',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    audit(args.actual,args.prepared,args.output)
