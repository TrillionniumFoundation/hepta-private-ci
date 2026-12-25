"""Completed T originals, old checkpoint/W and all prior source/input identities."""
from vertex_lp_work import need
from vertex_lp_fields import ORDER
from vertex_lp_check import same
from vertex_matrix_io import strict_json
from vertex_saved_calls import failure
from ray_entry_io import public_H, publication


def consume(plan, reader, public, checkpoint, observation):
    need(type(observation) is dict and not observation, "fresh_closed_T_lineage")
    observation.update(complete=False, files_read=[], new_T_productions=0, new_T_oracles=0)
    try:
        need(same(public_H(public), plan["T_H"]), "fixed_actual_successful_T_H")
        documents, raw_documents, vertices = {}, {}, {}
        names = ["MANIFEST.json"]+sorted(plan["T_manifest_files"])
        for name in names:
            checkpoint()
            raw = reader.read("T/"+name)
            observation["files_read"].append(name)
            if name.endswith("_T_VERTICES.jsonl.gz"):
                vertices[int(name[1:5])] = raw
            elif name.endswith(".json"):
                documents[name] = strict_json(raw)
                raw_documents[name] = raw
        manifest, actual, auth = (documents[k] for k in
            ("MANIFEST.json", "RESULT.json", "AUTHORIZATION_COPY.json"))
        need(manifest["schema"] == "hepta.e96.pixel-T.files.v1"
             and same(manifest["files"], plan["T_manifest_files"])
             and set(vertices) == {7103, 8207, 9301}, "all_seventeen_closed_T_originals")
        for before, after in (("SOURCE_BEFORE.json", "SOURCE_AFTER.json"),
                              ("RUNTIME_BEFORE.json", "RUNTIME_AFTER.json")):
            need(raw_documents[before] == raw_documents[after], "prior_T_complete_first_final_bytes")
        source, fixed = documents["SOURCE_BEFORE.json"], plan["T_source"]
        need(same(source[fixed["root"]+"/SOURCE_MANIFEST.json"], fixed["manifest"])
             and same(source[fixed["core_root"]+"/SOURCE_MANIFEST.json"], fixed["core_manifest"]),
             "T_actual_fixed_source_and_core")
        need(auth["schema"] == "hepta.e96.pixel-T.authorization.v1" and auth["stage"] == "produce"
             and auth["run_root"] == plan["T_root"]
             and auth["idempotency_key"] == "ndu-e96-pixel-T-producer-282018167c22-v1"
             and auth["source_reviewed"] is True and auth["model_or_AD_authorized"] is False
             and same(auth["source_manifest"], fixed["manifest"]), "original_T_authorization")
        publication(auth["publication"], fixed["manifest"])
        physical = public_H(auth["original_H"])
        need(actual["schema"] == "hepta.e96.pixel-T.result.v1" and actual["stage"] == "produce"
             and actual["passed"] is True and actual["primary_failure"] is None
             and same(actual["source_manifest"], fixed["manifest"])
             and same(actual["core_manifest"], fixed["core_manifest"])
             and actual["source_before_after_equal"] is actual["runtime_before_after_equal"] is True
             and same(actual["inputs"]["before"], plan["T_input_pins"])
             and same(actual["inputs"]["after"], plan["T_input_pins"])
             and actual["inputs"]["not_read"] == []
             and actual["progress"]["cleanup_failures"] == []
             and actual["progress"]["primary_failure"] is None and actual["output"]["errors"] == []
             and all(actual[k] == 0 for k in
                     ("new_model_calls", "new_AD_calls", "new_LP_calls", "new_exp_log_calls"))
             and all(actual[k] is None for k in
                     ("delta", "machine_difference_bound", "actual_endpoint_feasibility")),
             "closed_T_production_not_an_actual_endpoint_claim")
        oracles, study = documents["ORACLES.json"], actual["study"]
        need(same(oracles, actual["progress"]["oracles"]) and oracles["complete"] is True
             and oracles["expected_returns"] == 10 and oracles["expected_rejections"] == 6
             and len(oracles["outcomes"]) == 16
             and sum(v["state"] == "returned" for v in oracles["outcomes"]) == 10
             and sum(v["state"] == "expected_rejection" for v in oracles["outcomes"]) == 6,
             "consume_prior_T_sixteen_oracles_without_rerun")
        artifacts = ["S"+str(s)+"_T_"+suffix for s in (7103, 8207, 9301)
                     for suffix in ("ROWS.jsonl.gz", "VERTICES.jsonl.gz", "SUMMARY.json")]
        need(study["passed"] is study["complete"] is True and study["seeds"] == [7103,8207,9301]
             and study["rows"] == study["vertices"] == 1536
             and study["pointwise_coefficients"] == study["vertex_coefficients"] == 147456
             and same(study["artifacts"], artifacts), "complete_three_T_tables")
        summaries = {}
        for seed in (7103, 8207, 9301):
            key = str(seed)
            summary = documents["S"+key+"_T_SUMMARY.json"]
            bound, progress = plan["T_seed_bindings"][key], actual["progress"]["seeds"][key]
            need(summary["schema"] == "hepta.e96.pixel-T.summary.v1" and summary["seed"] == seed
                 and summary["complete"] is True and summary["rows"] == summary["vertices"] == 512
                 and summary["coordinate_order"] == list(ORDER) and summary["grid_bits"] == 160
                 and summary["epsilon"] == [1,512] and summary["eta"] == 5 and summary["radius"] == [1,16]
                 and all(summary[k] is None for k in
                     ("delta","machine_difference_bound","actual_endpoint_feasibility","new_direction"))
                 and same(summary["original_H"], physical) and same(physical, bound["original_H"])
                 and same(summary["original_checkpoint"], bound["original_checkpoint"])
                 and same(summary["original_checkpoint"],
                          plan["original_word_plan"]["original_checkpoint_pins"][key])
                 and same(summary["original_baseline_trial"], bound["original_baseline_trial"])
                 and same(summary["W"]["payload"], bound["W_payload"])
                 and summary["W"]["member"] == bound["W_member"]
                 and summary["W"]["dtype"] == bound["W_dtype"]
                 and summary["W"]["shape"] == bound["W_shape"]
                 and same(summary["W"], progress["checkpoint_W"])
                 and progress["complete"] is True and progress["rows"] == progress["vertices"] == 512,
                 "same_STEP600_W_target_domain_and_original_bias_checkpoint")
            for suffix in ("ROWS", "VERTICES"):
                name = "S"+key+"_T_"+suffix+".jsonl.gz"
                need(actual["output"]["records_written"][name] == 512
                     and name in actual["output"]["streams_closed"], "complete_prior_T_gzip_volume")
            summaries[seed] = summary
        observation.update(complete=True, actual_H=public, prior_registered_work=actual["registered_work"],
            prior_work_is_historical_not_new=True, full_originals=17,
            original_T_rows_gzip_hashed_not_decoded=True, T_vertices_to_decode_per_prepare=512)
        return vertices, summaries
    except BaseException as error:
        observation["failure"] = failure(error)
        raise
