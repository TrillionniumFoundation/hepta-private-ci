"""Read-only prerequisite for a later, separately frozen primary gate runner."""

from pathlib import Path

from manifest_validation import read, require, sha, verify_manifest, verify_records


def admit_completed_qualification(output, source, *, expected_source_manifest_sha256,
                                  expected_result_sha256, expected_inventory_sha256,
                                  expected_bindings, expected_environment):
    """Expected hashes/bindings come from the new gate's prior frozen protocol.

This function does not reserve alpha, produce a random issue, or run a model.
The later runner must call it before any primary family/candidate reservation.
It reuses the qualified generation binding; a changed numerical law needs a new
qualification instead of changing these expected identities to bypass refusal.
"""
    output, source = Path(output), Path(source)
    verify_manifest(source, "SOURCE_MANIFEST.json", expected_source_manifest_sha256, schema="hash_map")
    require(sha(output / "RESULTS.json") == expected_result_sha256, "The pinned original qualification result changed")
    result = read(output / "RESULTS.json")
    require(not (output / "FAILED.json").exists()
            and result["status"] == "complete_actual_noncapital_eight_root_full_QQ_qualification"
            and result["source_pins"]["source_manifest_sha256"] == expected_source_manifest_sha256
            and result["proposal"]["bindings"] == expected_bindings,
            "The full successful qualification does not bind the proposed model/law")
    require(result["alpha_reserved"] is False and result["primary_gate_inputs"] == result["capital_updates"] == 0
            and result["optimizer_updates"] == result["new_autograd_calls"] == 0
            and result["qualifying_fresh_OS_input_blocks"] == 1
            and result["actual_roots"] == {"parity": 6, "callback": 8}
            and result["candidate_chosen_or_replaced_using_qualification"] is False
            and result["candidate_accepted_or_deployed"] is False
            and result["original_grad_enabled_forward_kept"] is True,
            "Qualification consumed a different population or changed its statistical role")
    pins = result["source_pins"]["study_source_pins"]
    environment = {**pins["environment"], "pillow": pins["pillow"]}
    require(environment == expected_environment, "The admitted numerical environment changed")
    for field, relative in (("actual_restore_sha256", "ACTUAL_RESTORE.json"),
                            ("original_path_parity_sha256", "seed-map-parity/RESULTS.json"),
                            ("readback_sha256", "READBACK.json"),
                            ("actual_block_sha256", "actual-eight-root-block/ACTUAL_BLOCK.json"),
                            ("qualification_freeze_sha256", "QUALIFICATION_FREEZE.json"),
                            ("issued_file_sha256", "actual-eight-root-block/ISSUED.json")):
        require(sha(output / relative) == result[field], "A complete qualification artifact changed: " + relative)
    readback = read(output / "READBACK.json")
    native = readback["native"]
    require(native == result["readback"] and native["complete_actual_roots"] == 8
            and native["full_native_RR_and_QQ_arithmetic_exactly_reproduced"] is True
            and native["full_QQ_pairs_each_evaluation"] == native["full_target_support"] ** 2
            and readback["original_target_order"]["all_eight_complete_roots_precede_targets"] is True
            and len(readback["negative_controls"]) == 8 and len(readback["source_negative_controls"]) == 3,
            "The full original/native readback and negative controls are incomplete")
    require(sha(output / "ALL_FILES.json") == expected_inventory_sha256,
            "The independently pinned original raw inventory changed")
    files = read(output / "ALL_FILES.json")
    count = verify_records(output, files["files"], excluded=("ALL_FILES.json",))
    require(count == files["file_count"], "The qualification raw inventory changed")
    return {"status": "complete_noncapital_qualification_readmitted", "result_sha256": expected_result_sha256,
            "source_manifest_sha256": expected_source_manifest_sha256, "bindings": expected_bindings,
            "original_inventory_sha256": expected_inventory_sha256,
            "original_raw_files_rechecked": count, "alpha_reserved": False, "new_neural_calls": 0,
            "primary_gate_inputs": 0, "new_primary_freeze_and_issue_still_required": True}
