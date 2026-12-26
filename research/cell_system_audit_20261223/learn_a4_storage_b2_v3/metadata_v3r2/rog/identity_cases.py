"""The fixed eight cases, split across the two original evidence hosts."""
import copy
import pathlib
from metadata_runtime import require, checked, decode, write

BINDING_ERROR = "same original invocation and full current capacity context"
ARTIFICIAL_ERROR = "actual scientific shared profile"

def finish_case(rec, folder, case, facts):
    result = {"case": case, "status": "PASS", "facts": facts, "new_Reader_calls": 0,
              "new_native_calls": 0, "official_feature_label_payload_reads": 0}
    result_pin = write(folder / "CASE_RESULT.json", result)
    rec.check()
    rec.completed.append({"case": case, "result": result_pin})
    return result

def profile_cases(inputs, rec):
    import profile_artifacts
    source_root = pathlib.Path(inputs["source_root"]) / "source"
    require(pathlib.Path(profile_artifacts.__file__) == source_root / "profile_artifacts.py",
            "actual frozen profile implementation")
    results = []
    for case in inputs["case_ids"]:
        rec.current_case = case
        folder = rec.output / case
        folder.mkdir()
        parameters = copy.deepcopy(inputs["profile_parameters"])
        expected = None
        if case == "profile_parent_v9_rejected":
            parameters["a2_source_manifest_pin"] = copy.deepcopy(inputs["old_source_manifest"])
            expected = "fixed A2 B2 candidate source; actual PASS remains separately required by science_gate"
        elif case == "profile_adapter_mismatch_rejected":
            parameters["encoding_files"]["adapter"] = copy.deepcopy(inputs["wrong_adapter"])
            expected = "actual frozen FeatureBatch constructor source"
        else:
            require(case == "profile_current_b2", "fixed profile roster")
        destination = folder / "PROFILE.json"
        write(folder / "CASE_INPUT.json", {"case": case, "parameters": parameters,
              "output": str(destination), "expected_error": expected,
              "actual_original_metadata_only": True, "head_generation_or_fitting": False})
        result = rec.call(folder, "profile_create", {"destination": str(destination), **parameters},
                          lambda: profile_artifacts.create(destination, **parameters), expected)
        if expected is None:
            profile = decode(checked(result, 65536))
            curator = decode(checked(parameters["curator_result_pin"], 1048576))
            expected_profile = {
                "schema": "hepta.research.har.shared-profile.v1",
                "study_id": parameters["study_id"], "source_kind": "har_science",
                "logical_cell_id": parameters["logical_cell_id"],
                "protocol_sha256": profile_artifacts.PROTOCOL,
                "source_archive_sha256": curator["archive_sha256"],
                "normalizer_fit_receipt": parameters["curator_result_pin"],
                "parameter_producer_source": parameters["parameter_producer_pin"],
                "normalizer_fit_split": "T1", "shared_across_all_arms_and_seeds": True,
                "seeds": list(profile_artifacts.SEEDS),
                "owner_valid_from_unix_ms": parameters["valid_from_ms"],
                "owner_expires_unix_ms": parameters["expires_ms"],
                "encodings": parameters["encoding_files"],
            }
            require(profile == expected_profile, "complete original metadata projection, no changed lease/seed")
            facts = {"returned_profile": result, "source_manifest": parameters["a2_source_manifest_pin"],
                     "all_profile_fields_equal_original_metadata": True,
                     "model_or_data_preprocessing_execution": False}
        else:
            require(not destination.exists(), "expected profile refusal wrote no profile")
            facts = {"expected_error": expected, "profile_created": False}
        results.append(finish_case(rec, folder, case, facts))
    return results

def capacity_cases(inputs, rec):
    import partial_projection
    import raw_projection
    for module in (partial_projection, raw_projection):
        require(pathlib.Path(module.__file__) == pathlib.Path(inputs["source_root"]) / "source" / (module.__name__ + ".py"),
                "actual frozen projection implementation")
    config = inputs["capacity_config"]
    results = []
    for case in inputs["case_ids"]:
        rec.current_case = case
        folder = rec.output / case
        folder.mkdir()
        name = "actual_owned" if case == "capacity_context_actual_owned" else "actual_train"
        original_input = inputs["actual_inputs"][name]
        invocation = decode(checked(original_input))
        args = {"qualification_pin": copy.deepcopy(config["a2_qualification"]),
                "binary_sha": invocation["executable_sha256"],
                "source_sha": invocation["frozen_source_manifest_sha256"],
                "capacity_config": copy.deepcopy(config)}
        negative = case not in ("capacity_context_actual_train", "capacity_context_actual_owned")
        if case == "capacity_context_wrong_q_pin":
            args["qualification_pin"] = copy.deepcopy(config["a2_parent_qualification"])
        elif case == "capacity_context_wrong_binary":
            args["binary_sha"] = "f447a5078ee05e42913efdf10d8a500a5528b035a84e3c5ab8953106eb34bf3e"
        elif case == "capacity_context_wrong_source":
            args["source_sha"] = "460ca447d95612183d20856a9cc3cdbf535243f692a26c6ceb354ac149b6925d"
        else:
            require(not negative, "fixed capacity roster")
        write(folder / "CASE_INPUT.json", {"case": case, "actual_input": original_input,
              "arguments": args, "negative_argument_only": negative,
              "original_input_bytes_unchanged": True,
              "full_scientific_projection_expected": "REFUSE_ARTIFICIAL_PROFILE"})
        q = rec.call(folder, "current_capacity_context", args,
                     lambda: raw_projection.qualified_a2(**args), BINDING_ERROR if negative else None)
        if negative:
            facts = {"expected_error": BINDING_ERROR, "original_input": original_input,
                     "qualified_originals_consumed_after_binding_refusal": False}
        else:
            require(q == decode(checked(config["a2_qualification"])), "same actual current qualification")
            require(q["original_result"]["actual_reader_calls"] == 17
                    and q["original_result"]["actual_a2_child_attempts"] == 6,
                    "current finite result remains six/seventeen")
            original_profile = decode(checked(invocation["profile"], 65536))
            require(original_profile["source_kind"] == "artificial_qualification",
                    "actual original artificial profile is never relabelled")
            count = rec.call(folder, "partial_originals", {"input": original_input},
                             lambda: partial_projection.observe(original_input))
            n = 16 if name == "actual_train" else 1
            require(count["verified_result"] is True and count["errors"] == []
                    and count["lower"] == count["upper"] == count["exact"] == n
                    and count["result"]["status"] == "SUCCEEDED",
                    "complete actual retained partial originals")
            rec.call(folder, "full_HAR_projection", {
                "input": original_input, "qualification": config["a2_qualification"],
                "capacity_config": config, "checker": None,
                "required_stop": "artificial profile before complete HAR checker"},
                lambda: raw_projection.original_invocation(original_input, config["a2_qualification"],
                    None, capacity_config=config), ARTIFICIAL_ERROR)
            facts = {"original_input": original_input, "partial_confirmed_original_Reader_receipts": n,
                     "current_qualification_original_CLI": 6, "current_qualification_original_Reader": 17,
                     "parent_qualification_preserved": config["a2_parent_qualification"],
                     "full_HAR_projection": "REFUSED_ARTIFICIAL_PROFILE",
                     "new_model_calls": 0}
        results.append(finish_case(rec, folder, case, facts))
    return results

def run(stage, inputs, recorder):
    if stage == "rog_profile3":
        return profile_cases(inputs, recorder)
    require(stage == "pocket_capacity5", "fixed two stages only")
    return capacity_cases(inputs, recorder)
