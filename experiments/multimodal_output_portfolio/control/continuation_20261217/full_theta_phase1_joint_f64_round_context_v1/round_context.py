"""Pinned single-round evidence adapter; no model, codec, LP, or hidden retry.

This adapter consumes the original ROOT acceptance, complete three-checkpoint
cold report, and their manifests. Its derived rows are explicitly adapters over
cold-reexecuted archives, not invented independent-receiver JSON originals.
"""
from fractions import Fraction as F

ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FUNCTIONAL_SEED = "d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b"
LABELS = ("lambda_1", "lambda_1_2", "lambda_1_4")
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
ROLES = ("root_acceptance", "producer_result", "producer_manifest", "producer_terminal",
         "training_decision", "parent_anchor_status", "anchor_endpoint",
         "cold_result", "cold_manifest", "cold_comparisons", "cold_terminal")


def identity(pin):
    return pin["bytes"], pin["sha256"]


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def fraction(value):
    if (type(value) is not list or len(value) != 2
            or any(type(v) is not str or not 1 <= len(v) <= 4096 for v in value)):
        raise ValueError("complete bounded rational pair")
    a, b = (int(v) for v in value)
    if b <= 0:
        raise ValueError("positive rational denominator")
    return F(a, b)


def normal_terminal(record, job, need):
    need(record["job_id"] == job and record["exit_code"] == 0
         and record["cancelled"] is False and record["timed_out"] is False
         and record["output_complete"] is True and record["output_durable"] is True
         and record["terminal_publication_protocol"] == 1,
         "original native normal terminal, no fabricated wrapper")
    for stream in ("stdout", "stderr"):
        size = record["log_bytes"][stream]
        need(record["log_errors"][stream] is None
             and record["log_synced"][stream] is True
             and record["log_truncated"][stream] is False
             and size["seen"] == size["stored"],
             "complete original native terminal log accounting")


def file_table(manifest, need):
    rows = manifest["files"]
    need(type(rows) is list and len(rows) <= 512, "bounded complete original manifest")
    table = {}
    for row in rows:
        name = row["name"]
        need(type(name) is str and name and not name.startswith("/")
             and all(part not in ("", ".", "..") for part in name.split("/"))
             and name not in table and type(row["bytes"]) is int and 0 <= row["bytes"] <= 8 << 20
             and type(row["sha256"]) is str and len(row["sha256"]) == 64,
             "unique bounded full original file identity")
        table[name] = row
    need(sum(row["bytes"] for row in rows) == manifest["payload_bytes"],
         "complete original manifest byte total")
    return table


def admit(spec, read_pin, parse, need):
    context = parse(read_pin(spec["round_context"]))
    need(context["schema"] == "fresh-joint-f64-RoundContext.v1"
         and context["task_root"] == spec["task_root"]
         and context["original_theta0_sha256"] == ORIGIN
         and context["functional_validation_seed_sha256"] == FUNCTIONAL_SEED
         and context["next_proposal_anchor_sha256"] == spec["anchor_checkpoint"]["sha256"]
         and context["thetaF"] is None and context["automatic_followup"] is False
         and context["old_unknown_request_replayed"] is False,
         "one frozen RoundContext with distinct origin and validation seed")
    need(context["primal_binding"] == "CURRENT_COLD_ARCHIVE_HEAD_STATE_POLICY"
         and context["historical_full_forward_container_used_as_new_primal_gate"] is False,
         "new anchor primal commitments are not the historical seed container")
    need(set(spec["previous_partial"]) == set(context["evidence"]) == set(ROLES)
         and spec["previous_partial"] == context["evidence"],
         "complete exact original evidence table")
    documents = {name: parse(read_pin(context["evidence"][name])) for name in ROLES}
    accepted = documents["root_acceptance"]
    need(accepted["schema"] == "ROOT-accepted-joint-F64-restoration-partial-anchor-v1"
         and accepted["producer_job"] == context["parent_job"]
         and accepted["cold_job"] == context["cold_job"]
         and accepted["all_three_endpoints_accepted_as_actual_complete_data"] is True
         and accepted["root_recomputed_all288_margins_H_S_filter_and_ranking"] is True
         and accepted["full_checkpoint_words_and_all24_media_trees_reexecuted_by_separate_cold_process"] is True
         and accepted["next_restoration_may_use_this_partial_anchor_with_new_frozen_contract"] is True
         and accepted["thetaF"] is None and accepted["paired_objective_training_admitted"] is False
         and accepted["old_unknown_or_failures_reclassified"] is False,
         "ROOT accepted complete cold data and a partial anchor only")
    root_roles = {"producer_result": "producer_result", "producer_manifest": "producer_manifest",
                  "producer_terminal": "producer_native_terminal", "cold_result": "cold_result",
                  "cold_manifest": "cold_manifest", "cold_terminal": "cold_native_terminal"}
    for role, field in root_roles.items():
        need(identity(accepted[field]) == identity(context["evidence"][role]),
             "ROOT acceptance binds the same full original evidence bytes")
    normal_terminal(documents["producer_terminal"], context["parent_job"], need)
    normal_terminal(documents["cold_terminal"], context["cold_job"], need)
    producer, cold = documents["producer_result"], documents["cold_result"]
    pm, cm = documents["producer_manifest"], documents["cold_manifest"]
    for record in (producer, cold, pm, cm):
        need(record["publication_complete"] is True and record["fixed_menu_completed"] is True,
             "both complete producer and independent cold publications")
    need(producer["schema"] == context["parent_producer_schema"]
         and producer["status"] == "COMPLETE_FIXED_FRESH_JOINT_F64_ONE_LP_THREE_ENDPOINTS"
         and producer["all_quality_gate_positions"] == 288
         and producer["new_VJP_calls"] == 48 and producer["new_Gram_contractions"] == 2304
         and producer["new_solver_calls"] == 1 and producer["objective_arms_started"] == 0
         and producer["thetaF_label"] is None, "complete parent scope is not all96 feasibility")
    need(cold["schema"] == context["parent_cold_schema"]
         and cold["status"] == "COMPLETE_THREE_JOINT_F64_ENDPOINT_COLD_RECONSTRUCTIONS"
         and cold["all24_complete_archives_byte_identical"] is True
         and cold["all3_entire_endpoint_records_byte_identical"] is True
         and cold["all3_entire_rational_assessments_byte_identical"] is True
         and cold["all_three_complete_checkpoints_reloaded"] is True
         and cold["entire_original_training_decision_byte_identical"] is True
         and cold["available_quality_positions"] == cold["quality_gate_positions"] == 288
         and cold["counters"]["actual_trees_returned"] == 24
         and cold["counters"]["candidate_parameter_words_checked"] == 3 * 827123
         and cold["new_VJP_calls"] == cold["new_Gram_contractions"] == cold["new_solver_calls"] == 0
         and cold["thetaF_label"] is None,
         "all three complete cold reloads and original qualities, not a derivative proof")
    pfiles, cfiles = file_table(pm, need), file_table(cm, need)
    for role, name in (("producer_result", "RESULT.json"), ("training_decision", "TRAIN_DECISION_FROZEN.json"),
                       ("parent_anchor_status", "CURRENT_ANCHOR_STATUS.json")):
        need(identity(context["evidence"][role]) == identity(pfiles[name]), "parent complete source identity")
    for role, name in (("cold_result", "RESULT.json"), ("cold_comparisons", "COLD_COMPARISONS.json")):
        need(identity(context["evidence"][role]) == identity(cfiles[name]), "cold complete source identity")
    need(identity(spec["retained_manifest"]) == identity(context["evidence"]["producer_manifest"]),
         "current anchor files belong to the accepted parent manifest")
    comparisons = documents["cold_comparisons"]
    entries = comparisons["all_three"]
    need(comparisons["schema"] == cold["schema"]
         and comparisons["original_theta0_sha256"] == ORIGIN
         and comparisons["generation_anchor_sha256"] == context["parent_generation_anchor_sha256"]
         and entries == cold["cold_comparisons"] and len(entries) == 3
         and [entry["label"] for entry in entries] == list(LABELS),
         "all three original cold comparisons in fixed order")
    for entry in entries:
        label = entry["label"]
        need(entry["all_complete_producer_bytes_equal"] is True
             and len(entry["all8_complete_archives"]) == 8,
             "whole cold comparison, not a selected-score summary")
        for field, name in (("checkpoint", "checkpoints/" + label + ".f32le"),
                            ("layout", "checkpoints/" + label + ".layout.json"),
                            ("full_assessment", "assessments/" + label + "-train.json"),
                            ("full_structure", "structures/" + label + ".json"),
                            ("full_endpoint", "endpoints/" + label + ".json")):
            need(entry[field] == pfiles[name], "all three producer/cold artifact identities")
            if field.startswith("full_"):
                need(identity(entry[field]) == identity(cfiles[name]), "whole cold re-created artifact")
        for i, archive in enumerate(entry["all8_complete_archives"]):
            name = "trees/" + label + "/train/%02d.zip" % i
            need(archive["context"] == i and archive["whole_bytes_equal"] is True
                 and archive["archive"] == pfiles[name] == cfiles[name],
                 "all twenty-four complete cold archive identities")
    selected = context["selected"]
    anchor_sha = context["next_proposal_anchor_sha256"]
    matches = [(i, entry) for i, entry in enumerate(entries)
               if entry["label"] == selected["label"] and entry["checkpoint"]["sha256"] == anchor_sha]
    need(len(matches) == 1 and matches[0][0] == selected["source_index"],
         "resolve unique label plus SHA before checking the reported source index")
    index, entry = matches[0]
    label = entry["label"]
    endpoint = documents["anchor_endpoint"]
    accepted_anchor = accepted["new_partial_anchor"]
    need(accepted["selected_restoration_label"] == cold["selected_restoration_label"]
         == producer["selected_restoration_label"] == label
         and accepted_anchor["partial_only"] is True
         and accepted_anchor["original_theta0_sha256"] == ORIGIN
         and accepted_anchor["previous_anchor_sha256"] == context["parent_generation_anchor_sha256"]
         and identity(accepted_anchor["checkpoint"]) == identity(spec["anchor_checkpoint"])
         == identity(entry["checkpoint"]) == identity(endpoint["checkpoint"])
         and identity(accepted_anchor["layout"]) == identity(spec["anchor_layout"])
         == identity(entry["layout"]) == identity(endpoint["layout"]),
         "one accepted partial checkpoint, layout, origin, and previous generation anchor")
    need(identity(context["evidence"]["anchor_endpoint"]) == identity(entry["full_endpoint"])
         and identity(spec["anchor_assessment"]) == identity(entry["full_assessment"])
         and len(spec["anchor_trees"]) == 8,
         "complete current endpoint and assessment from accepted cold data")
    for pin, observed in zip(spec["anchor_trees"], entry["all8_complete_archives"]):
        need(identity(pin) == identity(observed["archive"]), "all new anchor archives are the accepted bytes")
    decision = documents["training_decision"]
    parent_status = documents["parent_anchor_status"]
    need(decision["selected_restoration_label"] == label and decision["thetaF_label"] is None
         and decision["norm_reference_checkpoint_sha256"] == ORIGIN
         and decision["filter_reference_checkpoint_sha256"] == context["parent_generation_anchor_sha256"]
         and parent_status["checkpoint"]["sha256"] == context["parent_generation_anchor_sha256"]
         and parent_status["original_theta0"]["sha256"] == ORIGIN
         and decision["anchor_residual"] == [parent_status["actual_quality"]["max_deficit"],
                                             parent_status["actual_quality"]["sum_deficit"]],
         "previous filter residual and generation identity, never the new radius origin")
    need(len(decision["candidates"]) == 3 and decision["candidates"][index]["label"] == label,
         "complete original decision with resolved selected index")
    selected_decision = decision["candidates"][index]
    need(selected_decision["checkpoint"] == entry["checkpoint"]
         and selected_decision["layout"] == entry["layout"], "selected original decision identities")
    for field in ("actual_F32_edit_L2_pass", "actual_domain_and_complete", "all_actual_text_equalities",
                  "all_five_actions", "protected_four_blocks_byte_identical",
                  "eligible_actual_restoration_point", "fixed_exact_filter_pass"):
        need(selected_decision[field] is True, "accepted selected point retains all hard non-quality gates")
    norm = entry["independent_actual_edit"]
    need(norm == accepted_anchor["exact_original_theta0_edit"] == endpoint["edit"]
         and norm["actual_post_F32_edit_checked"] is True
         and norm["actual_L2_at_most_one_eighth"] is True
         and norm["protected_parameter_blocks_byte_identical"] is True
         and norm["protected_parameter_words"] == 291920 and norm["free_parameter_words"] == 535203
         and len(norm["blocks"]) == 16 and sum(b["parameter_words"] for b in norm["blocks"]) == 827123,
         "complete independently cold-recomputed original-origin norm and protected words")
    receipt = {"schema": "cold-accepted-round-anchor-norm.v1", "original_theta0_sha256": ORIGIN,
               "anchor_checkpoint_sha256": anchor_sha, "source_index": index, "source_label": label,
               "actual_L2_squared": norm["actual_L2_squared"], "actual_L2_at_most_one_eighth": True,
               "verified_parameter_words": 827123, "protected_words_checked": 291920,
               "protected_parameter_blocks_byte_identical": True,
               "candidate_generation_RNE_independently_recomputed": False,
               "cold_comparisons_source": context["evidence"]["cold_comparisons"],
               "ROOT_acceptance_source": context["evidence"]["root_acceptance"]}
    identity_record = {"round_context_sha256": spec["round_context"]["sha256"],
                       "original_theta0_sha256": ORIGIN,
                       "functional_validation_seed_sha256": FUNCTIONAL_SEED,
                       "parent_generation_anchor_sha256": context["parent_generation_anchor_sha256"],
                       "anchor_checkpoint_sha256": anchor_sha, "source_index": index, "source_label": label}
    return {"context": context, "identity": identity_record, "documents": documents,
            "entry": entry, "endpoint": endpoint, "selected_decision": selected_decision,
            "norm_receipt": receipt}


def reference(state, baseline_status, need):
    saved = state["endpoint"]["quality"]
    before_rows = baseline_status["rows"]
    rows = saved["rows"]
    need(len(rows) == len(before_rows) == 96 and saved["all_laws_available"] is True,
         "all original actual quality coordinates available")
    deficits, passes = [], 0
    for i, (row, before) in enumerate(zip(rows, before_rows)):
        coordinate = (LAWS[i // 32], (i % 32) // 4, i % 4)
        need((row["law"], row["context"], row["modality"]) == coordinate
             == (before["law"], before["context"], before["modality"])
             and row["available"] is True and before["available"] is True,
             "full fixed original coordinate order")
        q, k, q0 = fraction(row["quality"]), fraction(row["kappa"]), fraction(row["q0"])
        need(k == fraction(before["kappa"]) and q0 == fraction(before["quality"])
             and row["target"] == row["kappa"], "same original kappa and theta0 diagnostics")
        margin, deficit = q-k, max(F(0), k-q)
        need(row["kappa_margin"] == row["target_margin"] == pair(margin)
             and row["deficit"] == pair(deficit) and row["original_kappa_pass"] == (q >= k),
             "every accepted signed margin and positive deficit")
        deficits.append(deficit)
        passes += int(q >= k)
    residual = [pair(max(deficits)), pair(sum(deficits, F(0)))]
    root_quality = state["documents"]["root_acceptance"]["new_partial_anchor"]["root_quality_arithmetic"]
    need(residual == [saved["max_deficit"], saved["sum_deficit"]]
         == state["selected_decision"]["quality_residual"] == [root_quality["H"], root_quality["S"]]
         and passes == root_quality["original_kappa_passes"]
         and saved["all96_original_kappa_pass"] == (passes == 96) and passes < 96,
         "derived current pass count and residual, not a literal historical 79 or a thetaF")
    return {"schema": "ROOT-cold-accepted-round-partial-reference.v1",
            "source_records": state["context"]["evidence"], "checkpoint": state["entry"]["checkpoint"],
            "layout": state["entry"]["layout"], "received_index": state["identity"]["source_index"],
            "received_label": state["identity"]["source_label"],
            "prior_filter_reference_checkpoint_sha256": state["identity"]["parent_generation_anchor_sha256"],
            "new_filter_reference_checkpoint_sha256": state["identity"]["anchor_checkpoint_sha256"],
            "quality_residual": residual, "original_kappa_pass_count": passes,
            "thetaF": None, "actual_reference_gates_received": True,
            "old_models_or_media_reexecuted": False, "new_baseline_or_new_radius_origin": False}


def leaf_record(state, assessment, archive, reference, context, video_id, need):
    observed = state["entry"]["all8_complete_archives"][context]
    need(observed["context"] == context and observed["whole_bytes_equal"] is True
         and identity(archive) == identity(observed["archive"])
         and len(reference["leaves"]) == 73 and len(reference["payloads"]) == 76,
         "derived leaf adapter uses exactly the accepted cold archive")
    values = [[reference["payloads"][i]["quality_pair"] for i in leaf["payload_ids"]]
              for leaf in reference["leaves"]]
    need(all(len(row) == 4 for row in values), "all four actual quality coordinates per physical leaf")
    return {"archive_name": archive["name"], "archive_bytes": archive["bytes"],
            "archive_sha256": archive["sha256"],
            "checkpoint_sha256": state["identity"]["anchor_checkpoint_sha256"], "video_id": video_id,
            "media_quality_independently_redecoded": True,
            "quality_evidence_kind": "separate_full_cold_reexecution_byte_equal_plus_ROOT_acceptance",
            "new_independent_codec_reexecution_here": False,
            "independent_algorithm_claimed": False,
            "leaf_probabilities": {law: assessment["laws"][law]["leaf_probabilities"][context]
                                   for law in ("continuous_q", "legacy_hamilton16")},
            "leaf_quality": values}
