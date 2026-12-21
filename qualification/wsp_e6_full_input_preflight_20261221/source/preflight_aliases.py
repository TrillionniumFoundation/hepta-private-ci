"""Phase B: consume original same-call H48, never synthesize or rerun it."""
import gzip
import io
import json
import time
import zipfile
from collections import Counter
from pathlib import Path
from decision_groups import decision_key, group_closure, require
from preflight_coverage import checked, digest, save


def run(protocol, output):
    wall, cpu = time.monotonic(), time.process_time()
    counts = Counter()
    phase_a = Path(protocol["phase_a_output"])
    receipt = json.loads((phase_a / "PARENT_RECEIPT.json").read_bytes())
    require(receipt["exit_code"] == 0 and receipt["phase"] == "coverage", "independent completed coverage parent")
    coverage_raw = checked(phase_a / "RESULT_PUBLIC.json", receipt["result"])
    earlier = json.loads(coverage_raw)
    require(earlier["coverage_completed"] and earlier["unsafe_states"] == 227, "complete original target coverage")
    target_pin = next(p for p in earlier["completed_artifacts"] if p["name"] == "TARGET_ROWS.private.json.gz")
    records = json.loads(gzip.decompress(checked(phase_a / target_pin["name"], target_pin)))
    pin = protocol["e6_actual_archive"]
    raw = checked(pin["path"], pin)
    archive = zipfile.ZipFile(io.BytesIO(raw))
    result_raw = archive.read("scientific/RESULT.json")
    require(digest(result_raw) == protocol["e6_actual_result_sha256"], "same original completed e6 result")
    result = json.loads(result_raw)
    require(result["scientific_completed"] and result["finalization_complete"]
            and result["candidate"]["sha256"] == protocol["e6_model_sha256"]
            and result["counts"]["fixed_nonQ_output_word_mismatches"] == 0
            and result["same_call_H48_observed_without_extra_body"], "original full actual capture identity")
    require(result["support_states"] == 76984 and result["support_cases"] == 177
            and result["counts"]["observed_H48_bytes"] == 29561856, "full same-call H48 extent")
    pins = {p["path"]: p for p in result["fully_completed_artifacts"]}
    reads = []
    def member(name):
        b = archive.read("scientific/" + name)
        p = pins[name]
        require(len(b) == p["bytes"] and digest(b) == p["sha256"], "complete original actual member")
        reads.append(p)
        return b
    rows_by_case = {}
    for row in records:
        rows_by_case.setdefault((row["ordinal"], row["case_id"]), []).append(row)
    keys, hidden_only = [], {}
    input_index = {}
    for (ordinal, cid), rows in rows_by_case.items():
        prefix = "cases/%03d_%s/" % (ordinal, cid)
        hidden = member(prefix + "candidate_H48.f64le")
        forward = member(prefix + "candidate_FORWARD.f64le")
        actions = member(prefix + "candidate_ACTIONS.u8")
        identity = json.loads(member(prefix + "H48_IDENTITY.json"))
        require(identity["case_id"] == cid and identity["ordinal"] == ordinal
                and identity["same_tanh_return_object"] and identity["additional_body_or_forward_calls"] == 0,
                "same actual tanh return object and state identity")
        require(len(hidden) == 384 * len(rows) and len(forward) == 400 * len(rows)
                and len(actions) == len(rows), "complete shared row axis")
        for state, row in enumerate(rows):
            require(row["state"] == state and row["e6_action"] == actions[state], "same frozen current actions")
            require(forward[400*state:400*state+8] == bytes(8), "constant STOP is positive zero")
            h = hidden[384*state:384*(state+1)]
            key = decision_key(h, row["legal_mask"], forward[400*state+32:400*state+48])
            keys.append(key)
            hidden_only.setdefault(h, set()).add(key)
            index = input_index.setdefault(key, {"old49": False, "unsafe": 0, "members": 0})
            index["old49"] |= row["original49"]
            index["unsafe"] += row["unsafe"]
            index["members"] += 1
            counts["samecall_H48_rows_byte_bound"] += 1
            counts["saved_action_identity_checks"] += 1
            counts["fixed_terminal_words_byte_bound"] += 2
        counts["H48_bytes_read"] += len(hidden)
        counts["saved_forward_bytes_read"] += len(forward)
    require(len(keys) == len(records) == 76984, "full support grouping, never a prefix")
    closure = group_closure(records, keys)
    counts["full_decision_input_groups"] = len(input_index)
    counts["H48_only_groups"] = len(hidden_only)
    counts["H48_only_groups_split_by_mask_or_terminal"] = sum(len(v) > 1 for v in hidden_only.values())
    counts["unsafe_full_input_groups_with_old49_member"] = sum(x["old49"] and x["unsafe"] > 0 for x in input_index.values())
    counts["unsafe_states_aliasing_original49_inputs"] = sum(x["unsafe"] for x in input_index.values() if x["old49"])
    input_pins = save(output, "ACTUAL_CAPTURE_READS.private.json", reads)
    detail = save(output, "ALIAS_CONFLICTS_AND_MINIMUM_CLOSURE.private.json.gz", closure)
    checked(pin["path"], pin)
    no_provenance_conflicts = not (closure["baseline_same_input_action_conflicts"] or closure["e6_same_input_action_conflicts"])
    no_target_conflicts = not closure["same_input_target_conflicts"]
    public = dict(schema="wsp.e6.227-full-input-alias-preflight.v1", scientific_key=protocol["phase_b_key"],
                  status="NECESSARY_ALIAS_PREFLIGHT_PASSED" if no_provenance_conflicts and no_target_conflicts else "ALIAS_CONFLICT_OR_PROVENANCE_FAILURE",
                  complete_support_checked=True, full_decision_input_consistency_checked=True,
                  necessary_target_consistency_passed=no_provenance_conflicts and no_target_conflicts,
                  target_conflicting_groups=len(closure["same_input_target_conflicts"]),
                  baseline_conflicting_groups=len(closure["baseline_same_input_action_conflicts"]),
                  e6_conflicting_groups=len(closure["e6_same_input_action_conflicts"]),
                  minimum_binary_group_closure_action_reversions=closure["closure_action_reversions"] if no_provenance_conflicts else None,
                  minimum_closure_extra_reversions=closure["extra_action_reversions"] if no_provenance_conflicts else None,
                  closure_original_structural_contract_conflicts=len(closure["original_contract_conflicts"]),
                  closure_structurally_valid=closure["closure_is_valid"],
                  actual_F32_parameter_feasibility_proved=False, original46686_replaced_or_relaxed=False,
                  new_Actor_calls=0, new_argmax_calls=0, new_value_DP_calls=0, new_occupancy_passes=0,
                  new_training_steps=0, new_solver_calls=0, new_weight_candidates=0,
                  Fresh6_read=False, blind_data_read=False, new_quality_validation_claimed=False,
                  counts=dict(counts), completed_artifacts=[input_pins, detail],
                  input_archive=pin, phase_a_result_sha256=digest(coverage_raw),
                  cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall)
    save(output, "RESULT_PUBLIC.json", public)
    return public
