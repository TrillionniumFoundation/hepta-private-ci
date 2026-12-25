"""Consume the new fixed synthetic qualification; never repeat its arithmetic."""
from pathlib import Path
from e96_qual_owner_io import need, strict
from ray_entry_io import public_H, publication
from ray_oracles import LIMIT_PLAN, EXTRA_PLAN


def consume(packet, base, own_pin, source_before, runtime_before, book, checkpoint, observation):
    need(type(observation) is dict and not observation, "fresh_ray_qualification_admission")
    observation.update(complete=False, book_pins={})
    need(type(packet) is dict and set(packet) == {"schema","root","H","manifest","result"}
         and packet["schema"] == "hepta.e96.nominal-PSD-ray.qualification-receipt.v1"
         and packet["root"] == str(base/"qualification_v1"), "fixed_new_ray_qualification_packet")
    public_H(packet["H"])
    root = Path(packet["root"])
    manifest, pin = book.json(root/"MANIFEST.json", packet["manifest"], 65536)
    observation["book_pins"][str(root/"MANIFEST.json")] = pin
    expected = {"AUTHORIZATION_COPY.json","SOURCE_BEFORE.json","SOURCE_AFTER.json",
                "RUNTIME_BEFORE.json","RUNTIME_AFTER.json","ORACLES.json","RESULT.json"}
    need(manifest["schema"] == "hepta.e96.nominal-PSD-ray.files.v1"
         and set(manifest["files"]) == expected and manifest["files"]["RESULT.json"] == packet["result"]
         and sum(v["bytes"] for v in manifest["files"].values())+pin["bytes"] <= 8 << 20,
         "all_eight_bounded_new_qualification_originals")
    documents, raw = {}, {}
    for name in sorted(expected):
        checkpoint()
        body, pin = book.read(root/name, manifest["files"][name], 8 << 20, True)
        observation["book_pins"][str(root/name)] = pin
        raw[name], documents[name] = body, strict(body)
    for first, last in (("SOURCE_BEFORE.json","SOURCE_AFTER.json"),
                        ("RUNTIME_BEFORE.json","RUNTIME_AFTER.json")):
        need(raw[first] == raw[last], "complete_qualification_first_final_bytes")
    need(documents["SOURCE_BEFORE.json"] == source_before
         and documents["RUNTIME_BEFORE.json"] == runtime_before,
         "same_complete_ray_source_and_runtime_used_in_qualification")
    actual, auth, oracles = (documents[k] for k in
        ("RESULT.json","AUTHORIZATION_COPY.json","ORACLES.json"))
    need(auth["schema"] == "hepta.e96.nominal-PSD-ray.authorization.v1"
         and auth["stage"] == "qualify" and auth["run_root"] == str(root)
         and auth["idempotency_key"] == "ndu-e96-pixel-PSD-ray-qualify-282018167c22-v1"
         and auth["source_manifest"] == own_pin and auth["source_reviewed"] is True
         and auth["qualification"] is None and auth["model_or_AD_authorized"] is False,
         "original_new_ray_qualification_authorization")
    publication(auth["publication"], own_pin)
    need(actual["schema"] == "hepta.e96.nominal-PSD-ray.result.v1" and actual["stage"] == "qualify"
         and actual["coefficient_profile"] is None and actual["passed"] is True
         and actual["primary_failure"] is None and actual["source_manifest"] == own_pin
         and actual["source_before_after_equal"] is actual["runtime_before_after_equal"] is True
         and actual["progress"]["cleanup_failures"] == [] and actual["output"]["errors"] == []
         and actual["inputs"] is None and actual["study"]["complete"] is actual["study"]["passed"] is True
         and actual["study"]["outcomes"] == 26
         and actual["study"]["returned"] == 15 and actual["study"]["expected_rejections"] == 11
         and actual["progress"]["oracles"] == oracles and oracles["complete"] is oracles["passed"] is True
         and all(actual[k] == 0 for k in ("new_model_calls","new_AD_calls","new_LP_calls","new_exp_log_calls")),
         "new_ray_26_synthetic_outcomes_not_actual_feasibility")
    core, profile = oracles["core"], oracles["profile"]
    plan = [(item[0],item[-1]) for item in LIMIT_PLAN]+list(EXTRA_PLAN)
    need(core["complete"] is core["passed"] is True and core["returned"] == 14
         and core["expected_rejections"] == 10 and core["actual_data_read"] is False
         and len(core["cases"]) == 24 and len(core["new_work"]["works"]) == 28
         and core["new_work"]["first_account_cap_failure"] is None,
         "all_original_24_ray_oracles_and_failed_work_saved")
    for case, (name, error) in zip(core["cases"], plan, strict=True):
        need(case["name"] == name and case["expected_error"] == error
             and case["status"] == ("returned" if error is None else "expected_rejection")
             and (error is None or case["rejection"]["message"] == error),
             "every_unchanged_core_oracle_identity")
    need(profile["complete"] is profile["passed"] is True and profile["returned"] == 1
         and profile["expected_rejections"] == 1 and profile["actual_data_read"] is False
         and profile["full_sharp_512_by_96_loop_executed"] is False
         and len(profile["cases"]) == 2 and len(profile["new_work"]["works"]) == 2
         and profile["new_work"]["first_account_cap_failure"] is None
         and profile["cases"][0]["name"] == "Q01_paper_ceil_quarter"
         and profile["cases"][0]["status"] == "returned"
         and profile["cases"][0]["returned_values"] == [0,1,1,1,1,2,2,4]
         and profile["cases"][0]["old_table_preserved_by_identity"] is True
         and profile["cases"][1]["name"] == "Q02_2221bit_input"
         and profile["cases"][1]["status"] == "expected_rejection"
         and profile["cases"][1]["rejection"]["message"] == "quarter_input_nonnegative_2220_bits",
         "two_explicit_profile_kernel_oracles")
    checkpoint()
    observation.update(complete=True, actual_H=packet["H"], original_files=8,
        qualification_scope="24 core and 2 profile synthetic oracles; no actual provenance/endpoint qualification.",
        repeated_oracle_calls=0, prior_registered_work=actual["registered_work"],
        prior_work_is_historical_not_new=True)
