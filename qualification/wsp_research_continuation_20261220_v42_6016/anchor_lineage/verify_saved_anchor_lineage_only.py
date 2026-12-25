"""Read-only lineage/word validation for an already-existing 939b anchor.
No model evaluation, exact gate replay, rounding, optimization, or new candidate.
Restores recorded F32/F64 bytes; never infers membership in a tightened inner set.
"""
from pathlib import Path
from io import BytesIO
import ast
import base64
import copy
import gzip
import hashlib
import json
import os
import struct
import time
import zipfile

ROOT = Path("/home/agent/wsp601614-wsp-continuation-20261220")
AR = ROOT / "anchor_recovery_v1"
OUT = ROOT / "anchor_segment_static_review_v1"
COMMON = AR / "common_preparation_recovery/restored"
VALIDATED = AR / "validated_original"
PREPARED = AR / "prepared_original"

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def save(name, raw):
    target = OUT / name
    with target.open("xb") as handle:
        handle.write(raw)
    os.chmod(target, 0o600)
    return dict(path=str(target), **pin(raw))

def npy_payload(raw, expected_shape):
    need(raw[:8] == b"\x93NUMPY\x01\x00", "original NPY v1")
    header_size = struct.unpack_from("<H", raw, 8)[0]
    offset = 10 + header_size
    header = ast.literal_eval(raw[10:offset].decode("latin1").strip())
    need(header == {"descr": "<f8", "fortran_order": False, "shape": expected_shape},
         "exact finite-word array layout")
    count = 1
    for dim in expected_shape:
        count *= dim
    need(len(raw) - offset == 8 * count, "complete NPY payload")
    return raw[offset:], header

def non_q_model(model):
    value = copy.deepcopy(model)
    value["network"]["w2"][:3] = [["REMOVED_Q_BLOCK"]] * 3
    value["network"]["b2"][:3] = ["REMOVED_Q_BIAS"] * 3
    return canonical(value)

def metadata_main():
    started, cpu = time.monotonic(), time.process_time()
    need(OUT.is_dir(), "review directory prepared")
    cp_raw = (COMMON / "preparation/PROTOCOL_FROZEN.json").read_bytes()
    cp = json.loads(cp_raw)
    need(pin(cp_raw) == {"bytes": 8260, "sha256": "aec32c81a007527c84c1f239de873da597aa5032d743207ecadbbfca3aaa0cab"},
         "original common protocol identity")
    saved_current = json.loads((ROOT / "q147_cumulative8_endpoint_preparation_v2/PROTOCOL_FROZEN.json").read_bytes())
    need(base64.b64decode(saved_current["admitted_common_protocol"]["base64"], validate=True) == cp_raw,
         "current endpoint uses this exact common protocol")
    current_result_raw = base64.b64decode(saved_current["admitted_common_result"]["base64"], validate=True)
    need(pin(current_result_raw) == {k: saved_current["admitted_common_result"][k] for k in ("bytes", "sha256")},
         "same actual common result bytes")
    current_result = json.loads(current_result_raw)
    need(current_result["scientific_completed"] is True and current_result["exit_code"] == 0
         and current_result["status"] == "COMMON_PROBLEM_AND_LOSSLESS_CODEC_VERIFIED",
         "actual completed common compiler, not source-only")
    data_pins = {item["name"]: item for item in cp["data_inputs"]}
    for item in cp["data_inputs"]:
        need(pin((COMMON / "inputs13" / item["name"]).read_bytes()) == {k: item[k] for k in ("bytes", "sha256")},
             "common original input identity " + item["name"])

    # All mappings below are whole-byte comparisons, not matrix arithmetic.
    extra_map = {
        "EXACT_COEFFICIENTS.json.gz": "old_saved_coefficients/EXACT_COEFFICIENTS.json.gz",
        "OLD_SELECTED_TARGET.json": "old_selected_target/UNIQUE_SELECTED_TARGET.private.json",
        "NEW_WITNESSES_BEFORE_LP.private.json.gz": "saved_witnesses/NEW_WITNESSES_BEFORE_LP.private.json.gz",
        "NEW_COMPARISONS_BEFORE_LP.private.json.gz": "saved_comparisons/NEW_COMPARISONS_BEFORE_LP.private.json.gz",
        "COMPILE_REPORT.private.json": "saved_compile_report/COMPILE_REPORT.private.json",
    }
    extra = PREPARED / "extra_saved_inputs"
    matched = []
    for name, rel in extra_map.items():
        left, right = (COMMON / "inputs13" / name).read_bytes(), (extra / rel).read_bytes()
        need(left == right, "same old/new row and target source " + name)
        matched.append({"common_name": name, "historical_role": rel, **pin(left)})

    lp_path = PREPARED / "dependencies/Hepta_WSP_Fresh5_Q147_Fixed_Target_LP_Attempt_R1_20261220.private.zip"
    lp_raw = lp_path.read_bytes()
    need(pin(lp_raw) == {"bytes": 31981672, "sha256": "a856e5b04a242e380f8ec5170a3d8d88edb1289f20212759475f38933cd1eba0"},
         "original failed Actor attempt still contains passed exact receipts")
    with zipfile.ZipFile(BytesIO(lp_raw)) as lp:
        prelaunch_raw = lp.read("prelaunch/Hepta_WSP_Fresh5_Q147_Fixed_Target_LP_Frozen_Prelaunch_R1_20261220.private.zip")
        need(pin(prelaunch_raw) == {"bytes": 30584716, "sha256": "36d93e099db4146847f788b1890ca167d16d9a68ae513c4f6da172f52ff71bed"},
             "original LP prelaunch identity")
        bounds_raw = lp.read("event/run/private/ORIGINAL_QUANTIZATION_BOUNDS.private.json")
        need(gzip.decompress((COMMON / "inputs13/ORIGINAL_QUANTIZATION_BOUNDS.json.gz").read_bytes()) == bounds_raw,
             "saved old quantization bounds lossless; not recomputed")
        with zipfile.ZipFile(BytesIO(prelaunch_raw)) as original:
            p_raw = original.read("inherited/r3/precheck_recompiled/PROBLEM_NUMERIC.npz")
            need(hashlib.sha256(p_raw).hexdigest() == "8a32a4ebda6377bfbbc19049bd2e8a302f0a72387ca48f65df407c6f311f4053",
                 "actual original numeric source")
            original_matches = {
                "FRESH5_H49.npz": "inherited/alias/recovered/tail_capture/run/FRESH5_R3_H49.private.npz",
                "NEW_FIXED_TARGET.private.json": "inherited/alias/run/SELECTED_TARGET.private.json",
                "R3_MODEL.json.gz": "inherited/r3/candidate/CANDIDATE_FROZEN_PRIVATE.json.gz",
            }
            for name, member in original_matches.items():
                b = original.read(member)
                need(b == (COMMON / "inputs13" / name).read_bytes(), "same historical complete input " + name)
                matched.append({"common_name": name, "original_member": member, **pin(b)})
            array_records = []
            with zipfile.ZipFile(BytesIO(p_raw)) as old_arrays, zipfile.ZipFile(COMMON / "inputs13/ORIGINAL_H_AND_HEAD_WORDS.npz") as new_arrays:
                for name in ("H.npy", "parent.npy", "reference.npy"):
                    old = old_arrays.read(name)
                    need(old == new_arrays.read(name), "entire NPY retained " + name)
                    array_records.append(dict(member=name, **pin(old)))

        historical_files = {
            "candidate": ("candidate/CANDIDATE_FROZEN.private.json.gz", "CANDIDATE_FROZEN.private.json.gz"),
            "freeze": ("candidate_freeze/CANDIDATE_FREEZE.private.json", "CANDIDATE_FREEZE.private.json"),
            "head": ("candidate_head_receipt_only/CANDIDATE_HEAD.private.npz", "CANDIDATE_HEAD.private.npz"),
            "rounding": ("rounding_words_receipt_only/ROUNDING_WORDS.private.json", "ROUNDING_WORDS.private.json"),
            "old_gate": ("old_exact_receipt/ORIGINAL_EXACT_CHECK.private.json", "ORIGINAL_EXACT_CHECK.private.json"),
            "new_gate": ("new_exact_receipt/NEW_STORED_POINT_EXACT_CHECK.private.json.gz", "NEW_STORED_POINT_EXACT_CHECK.private.json.gz"),
        }
        hbytes = {}
        for role, (rel, member) in historical_files.items():
            b = (extra / rel).read_bytes()
            need(b == lp.read("event/run/private/" + member), "same original candidate/receipt " + role)
            hbytes[role] = b

    need(pin(hbytes["candidate"]) == {"bytes": 162027, "sha256": "939b31f355c84f9ec7ab25ab64572f0f62a2737e6295526b6e59968f9ef00aff"},
         "unique historical anchor model")
    candidate = json.loads(gzip.decompress(hbytes["candidate"]))
    r3 = json.loads(gzip.decompress((COMMON / "inputs13/R3_MODEL.json.gz").read_bytes()))
    need(non_q_model(candidate) == non_q_model(r3), "all non-Q fields, B, core and representations unchanged")
    with zipfile.ZipFile(BytesIO(hbytes["head"])) as z:
        need(z.namelist() == ["theta.npy"], "one historical full head")
        head_raw, header = npy_payload(z.read("theta.npy"), (196,))
    network = candidate["network"]
    need(len(network["w2"]) == len(network["b2"]) == 4
         and all(len(row) == 48 for row in network["w2"]), "candidate head shape")
    recorded_model_words = b"".join(struct.pack("<d", value)
                                   for row, bias in zip(network["w2"], network["b2"])
                                   for value in row + [bias])
    need(recorded_model_words == head_raw, "all196 original model words equal saved full head")
    rows = json.loads(hbytes["rounding"])["rows"]
    need(len(rows) == 147 and [r["head_index"] for r in rows] == list(range(147)), "all recorded rounding identities")
    f32 = b"".join(bytes.fromhex(r["F32_hex"])[::-1] for r in rows)
    f64 = b"".join(bytes.fromhex(r["lifted_F64_hex"])[::-1] for r in rows)
    need(len(f32) == 588 and len(f64) == 1176 and f64 == head_raw[:1176],
         "lossless recorded F32/LIFT words; no new rounding or lift computation")
    parameters = (ROOT / "q147_cumulative8_endpoint_preparation_v2/inputs11/SHARED_PARAMETERS.f64le").read_bytes()
    need(head_raw[1176:] == parameters[441 * 8:490 * 8], "all49 B words equal current common fixed B")
    freeze = json.loads(hbytes["freeze"])
    old, new = json.loads(hbytes["old_gate"]), json.loads(gzip.decompress(hbytes["new_gate"]))
    need(freeze["model"] == pin(hbytes["candidate"]) and freeze["head"] == pin(hbytes["head"])
         and freeze["all_49_Belief_words_identical_R3"] is True
         and freeze["all_non_Q_literal_fields_identical_R3"] is True
         and freeze["rounded_Q_inside_original_parent_box"] is True, "historical stored-domain receipt")
    need(old["primal_pass"] is True and old["comparison_count"] == 19959
         and old["trust_count"] == 16404 and old["constraint_count"] == 36364
         and old["negative_constraint_indices"] == []
         and old["head_radius_exact"] is True, "complete original old passed receipt")
    need(new["passed"] is True and new["comparisons"] == 10322 and new["failed_row_indices"] == []
         and len(new["details"]) == 10322
         and [r["row_index"] for r in new["details"]] == list(range(10322))
         and all(r["pass"] is True for r in new["details"]), "complete new passed receipt and details")
    need(old["minimum_trust_slack_exact"] == current_result["common_report"]["minimum_fixed_B_trust_slack_exact"],
         "same fixed-B trust summary")
    recovered = {
        "anchor_q147_recorded_f32": save("ANCHOR_RECORDED_Q147.f32le", f32),
        "anchor_q147_recorded_f64": save("ANCHOR_RECORDED_Q147_LIFTED.f64le", f64),
        "anchor_full196_recorded_f64": save("ANCHOR_RECORDED_HEAD196.f64le", head_raw),
    }
    result = {
        "schema": "hepta.q147.anchor-byte-lineage-static-review.v1",
        "mode": "whole-byte lineage plus saved metadata; no scientific numerical replay",
        "candidate": pin(hbytes["candidate"]), "original_candidate_complete_path": str(extra / historical_files["candidate"][0]),
        "common_protocol": pin(cp_raw), "actual_common_result": pin(current_result_raw),
        "same_original_gate_source_relation": "independently read original compiler, fresh checker, common compiler, lossless codec and current final checker",
        "same_gate_count_partition": {"old_active": 8865, "old_constant": 11094, "new_active": 4300, "new_constant": 6022,
                                     "fixed_B_trust": 16404, "full196_radius": 1, "original_total": 46686},
        "all_non_Q_canonical_bytes_unchanged": True, "all49_B_words_equal_current_common": True,
        "all196_saved_model_and_head_words_equal": True, "recorded147_rounding_word_identities_complete": True,
        "same_original_array_full_npy_bytes": array_records, "same_original_input_bytes": matched,
        "historical_receipts": {role: pin(raw) for role, raw in hbytes.items()},
        "old_saved_original_gate_passed": True, "new_saved_original_gate_passed": True,
        "historical_outer_box_receipt_passed": True,
        "historical_reference_objective_not_exceeded_exact": old["reference_objective_not_exceeded_exact"],
        "reference_objective_cap_is_not_original46686_acceptance": True,
        "tightened_numeric_inner_membership": "UNKNOWN; no saved exact pass and no new evaluation",
        "strict_slater_for_tightened_domain": "NOT_ESTABLISHED",
        "historical_continuous_all_robust_slacks_verified": freeze["continuous_point_all_robust_slacks_exactly_verified"],
        "recovered_original_words": recovered,
        "new_model_forward_calls": 0, "new_DP_calls": 0, "new_solver_calls": 0, "new_rounding_calls": 0,
        "new_exact_constraint_evaluations": 0, "new_candidate_checkpoints": 0,
        "cost": {"metadata_process_CPU_seconds": time.process_time() - cpu,
                 "metadata_wall_seconds_before_receipt": time.monotonic() - started},
        "earlier_metadata_parser_errors_preserved": [
            {"tool_chunk": "775df5", "error": "outer LP manifest files was a list; dict.items assumption failed", "science": 0},
            {"tool_chunk": "9aeaba", "error": "prelaunch list field is archive_path, not path/name", "science": 0}],
    }
    rec = save("ANCHOR_BYTE_LINEAGE_RESULT.json", canonical(result))
    print(json.dumps({"passed": True, "result": rec, "recovered_original_words": recovered,
                      "tightened_numeric_inner_membership": result["tightened_numeric_inner_membership"]}, sort_keys=True))

if __name__ == "__main__":
    metadata_main()
