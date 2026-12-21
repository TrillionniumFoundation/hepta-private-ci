"""Three distinct identities: original norm center, retained filter, proposal origin."""
from fractions import Fraction as F

ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
PROPOSAL = "acac681858970a22da8d23e1b706f783a628e9c4dc1eb32f150f41bed1d9dab6"
FILTER = "129e5fc1c5f1f4ac826e8fc4c42512902f59814a2d95afcb1d566dbfcb6d2f38"
FUNCTIONAL_SEED = "d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b"
LAWS = ("continuous_q","fine64_q","legacy_hamilton16")
LABELS = ("lambda_1","lambda_1_2","lambda_1_4")
MODALITY_NAMES = ("text","image","audio","video")
ROLES = ("root_acceptance","producer_result","producer_manifest","training_decision",
         "cold_result","cold_manifest","cold_terminal","exact_receiver_result",
         "proposal_endpoint","filter_endpoint")


def identity(pin):
    return pin["bytes"],pin["sha256"]


def pair(value):
    value = F(value)
    return [str(value.numerator),str(value.denominator)]


def fraction(value):
    if type(value) is not list or len(value) != 2:
        raise ValueError("exact rational pair")
    n,d = map(int,value)
    if d <= 0 or max(abs(n).bit_length(),d.bit_length()) > 4096:
        raise ValueError("bounded rational")
    return F(n,d)


def file_table(manifest, need):
    entries = manifest["files"]
    need(type(entries) is list and len(entries) == len({v["name"] for v in entries}),
         "complete unique manifest")
    return {entry["name"]:entry for entry in entries}


def normal_terminal(record, job, need):
    need(record["job_id"] == job and record["exit_code"] == 0
         and record["cancelled"] is False and record["timed_out"] is False
         and record["output_complete"] is True and record["output_durable"] is True
         and record["terminal_publication_protocol"] == 1,"native cold normal terminal")
    for stream in ("stdout","stderr"):
        need(record["log_bytes"][stream]["seen"] == record["log_bytes"][stream]["stored"]
             and record["log_truncated"][stream] is False and record["log_synced"][stream] is True
             and record["log_errors"][stream] is None,"complete original cold log status")


def admit(spec, read_pin, parse, need):
    context = parse(read_pin(spec["round_context"]))
    need(context["schema"] == "video-null-three-origin-RoundContext.v1"
         and context["task_root"] == spec["task_root"]
         and context["original_theta0_sha256"] == ORIGIN
         and context["proposal_origin_sha256"] == PROPOSAL
         and context["filter_reference_sha256"] == FILTER
         and context["functional_validation_seed_sha256"] == FUNCTIONAL_SEED
         and spec["anchor_checkpoint"]["sha256"] == PROPOSAL
         and context["thetaF"] is None and context["automatic_followup"] is False
         and context["old_unknown_request_replayed"] is False,
         "one new explicit three-origin task")
    need(set(spec["previous_partial"]) == set(context["evidence"]) == set(ROLES)
         and spec["previous_partial"] == context["evidence"],"exact explicit evidence table")
    docs = {name:parse(read_pin(context["evidence"][name])) for name in ROLES}
    root = docs["root_acceptance"]
    need(root["schema"] == "ROOT-NDU-cell-reserve-partial-restoration-acceptance-v1"
         and root["producer_job_id"] == context["parent_job"] == "1a2995f83a1-d253-45bb"
         and root["cold_job_id"] == context["cold_job"] == "1a2996c6388-d253-46e7"
         and root["all_three_complete_cold_reconstructions_received"] is True
         and root["complete_original_96_kappa_and_original_filter_recomputed"] is True
         and root["decision"] == "RETAIN_PARTIAL_RESTORATION_REFERENCE"
         and root["selected_label"] == "lambda_1_4"
         and root["new_partial_reference_checkpoint"]["sha256"] == FILTER
         and root["original_theta0_sha256"] == ORIGIN and root["thetaF_label"] is None
         and root["all96_common_feasible"] is False and root["objective_arms_started"] == 0
         and root["deployment_accepted"] is False
         and root["proposal_origin_may_differ_only_under_explicit_new_source_contract"] is True,
         "ROOT retained quarter only; full93 is not an accepted reference")
    for role,field in (("producer_result","producer_result_git_blob"),
                       ("cold_result","cold_result_git_blob"),("training_decision","frozen_decision_git_blob"),
                       ("exact_receiver_result","independent_exact_receiver_result")):
        need(context["evidence"][role]["git_blob"] == root[field],"ROOT exact original object binding")
    normal_terminal(docs["cold_terminal"],context["cold_job"],need)
    producer,cold = docs["producer_result"],docs["cold_result"]
    pm,cm = docs["producer_manifest"],docs["cold_manifest"]
    for record in (producer,cold,pm,cm):
        need(record["publication_complete"] is True and record["fixed_menu_completed"] is True,
             "complete original producer and cold publications")
    need(producer["schema"] == "neural-media-full-theta-phase1-cell-reserve.v1"
         and producer["status"] == "COMPLETE_FIXED_CELL_RESERVE_ONE_LP_THREE_ENDPOINTS"
         and producer["all_quality_gate_positions"] == 288
         and producer["new_VJP_calls"] == 48 and producer["new_Gram_contractions"] == 2304
         and producer["new_solver_calls"] == 1 and producer["thetaF_label"] is None,
         "complete old R3 is distinct from this new family")
    need(cold["schema"] == "joint-F64-phase-I-three-endpoint-cell-reserve-cold.v1"
         and cold["status"] == "COMPLETE_THREE_JOINT_F64_ENDPOINT_COLD_RECONSTRUCTIONS"
         and cold["all24_complete_archives_byte_identical"] is True
         and cold["all3_entire_endpoint_records_byte_identical"] is True
         and cold["all3_entire_rational_assessments_byte_identical"] is True
         and cold["all3_actual_F32_cell_reports_byte_identical"] is True
         and cold["entire_original_training_decision_byte_identical"] is True
         and cold["available_quality_positions"] == 288
         and cold["counters"]["candidate_parameter_words_checked"] == 3*827123
         and cold["new_VJP_calls"] == cold["new_Gram_contractions"] == cold["new_solver_calls"] == 0,
         "all three cold complete data, not a derivative theorem")

    pfiles,cfiles = file_table(pm,need),file_table(cm,need)
    need(identity(context["evidence"]["producer_result"]) == identity(pfiles["RESULT.json"])
         and identity(context["evidence"]["training_decision"]) == identity(pfiles["TRAIN_DECISION_FROZEN.json"])
         and identity(context["evidence"]["cold_result"]) == identity(cfiles["RESULT.json"])
         and identity(spec["retained_manifest"]) == identity(context["evidence"]["producer_manifest"]),
         "all complete reports belong to the same original manifests")
    entries = cold["cold_comparisons"]
    need(len(entries) == 3 and [e["label"] for e in entries] == list(LABELS),"all three original cold positions")
    for entry in entries:
        label = entry["label"]
        need(entry["all_complete_producer_bytes_equal"] is True and len(entry["all8_complete_archives"]) == 8,
             "whole cold data equality")
        for field,name in (("checkpoint","checkpoints/"+label+".f32le"),
                           ("layout","checkpoints/"+label+".layout.json"),
                           ("full_assessment","assessments/"+label+"-train.json"),
                           ("full_structure","structures/"+label+".json"),
                           ("full_endpoint","endpoints/"+label+".json"),
                           ("full_actual_F32_cells","cells/"+label+".json")):
            need(entry[field] == pfiles[name],"original full cold artifact identity")
            if field.startswith("full_"):
                need(identity(entry[field]) == identity(cfiles[name]),"cold complete artifact identity")
        for i,item in enumerate(entry["all8_complete_archives"]):
            name = "trees/"+label+"/train/%02d.zip" % i
            need(item["context"] == i and item["whole_bytes_equal"] is True
                 and item["archive"] == pfiles[name] == cfiles[name],"all24 whole original media archives")
    origin,reference = entries[0],entries[2]
    op,fp = docs["proposal_endpoint"],docs["filter_endpoint"]
    need(origin["checkpoint"]["sha256"] == PROPOSAL and reference["checkpoint"]["sha256"] == FILTER
         and origin["label"] == "lambda_1" and reference["label"] == "lambda_1_4",
         "full proposal and quarter reference resolved by index and identity")
    for role,endpoint,entry in (("proposal_endpoint",op,origin),("filter_endpoint",fp,reference)):
        need(identity(context["evidence"][role]) == identity(entry["full_endpoint"])
             and endpoint["checkpoint"] == entry["checkpoint"] and endpoint["layout"] == entry["layout"]
             and endpoint["edit"] == entry["independent_actual_edit"],"complete endpoint and cold norm")
        norm = endpoint["edit"]
        need(norm["actual_L2_at_most_one_eighth"] is True and norm["actual_post_F32_edit_checked"] is True
             and norm["protected_parameter_blocks_byte_identical"] is True
             and norm["protected_parameter_words"] == 291920 and len(norm["blocks"]) == 16
             and sum(b["parameter_words"] for b in norm["blocks"]) == 827123,
             "complete original-center parameter receipt")
    need(identity(spec["anchor_checkpoint"]) == identity(origin["checkpoint"])
         and identity(spec["anchor_layout"]) == identity(origin["layout"])
         and identity(spec["anchor_assessment"]) == identity(origin["full_assessment"])
         and len(spec["anchor_trees"]) == 8,"full93 is the sole fresh graph origin")
    for pin,item in zip(spec["anchor_trees"],origin["all8_complete_archives"]):
        need(identity(pin) == identity(item["archive"]),"all8 full93 origin archives")
    decision = docs["training_decision"]
    need(decision["selected_restoration_label"] == producer["selected_restoration_label"]
         == cold["selected_restoration_label"] == "lambda_1_4"
         and decision["norm_reference_checkpoint_sha256"] == ORIGIN
         and decision["thetaF_label"] is None and len(decision["candidates"]) == 3,
         "original selection and radius not relabelled")
    od,fd = decision["candidates"][0],decision["candidates"][2]
    need(od["label"] == "lambda_1" and od["checkpoint"] == origin["checkpoint"]
         and od["eligible_actual_restoration_point"] is False and od["fixed_exact_filter_pass"] is False
         and fd["label"] == "lambda_1_4" and fd["checkpoint"] == reference["checkpoint"]
         and fd["eligible_actual_restoration_point"] is True and fd["fixed_exact_filter_pass"] is True,
         "rejected full93 and accepted quarter remain different roles")
    for row in (od,fd):
        need(all(row[k] is True for k in ("actual_F32_edit_L2_pass","actual_domain_and_complete",
             "all_actual_text_equalities","all_five_actions","protected_four_blocks_byte_identical")),
             "hard nonquality gates in both saved origins")
    exact = docs["exact_receiver_result"]
    need(exact["schema"] == "ROOT-R3-independent-exact-quality-and-F32-cell-receiver-v1"
         and exact["quality_positions"] == 288 and exact["cell_node_positions"] == 216
         and exact["selected_restoration_label"] == "lambda_1_4" and exact["thetaF_label"] is None
         and exact["all96_common_feasible"] is False
         and [v["label"] for v in exact["summaries"]] == list(LABELS),
         "ROOT complete exact data summary, not a new computation")
    receipt = {"schema":"cold-verified-proposal-origin-norm.v1",
        "proposal_origin_is_retained_reference":False,"original_theta0_sha256":ORIGIN,
        "anchor_checkpoint_sha256":PROPOSAL,"source_index":0,"source_label":"lambda_1",
        "actual_L2_squared":op["edit"]["actual_L2_squared"],"actual_L2_at_most_one_eighth":True,
        "verified_parameter_words":827123,"protected_words_checked":291920,
        "protected_parameter_blocks_byte_identical":True,"candidate_generation_RNE_independently_recomputed":False,
        "cold_result_source":context["evidence"]["cold_result"],
        "ROOT_acceptance_source":context["evidence"]["root_acceptance"]}
    ids = {"round_context_sha256":spec["round_context"]["sha256"],
        "original_theta0_sha256":ORIGIN,"functional_validation_seed_sha256":FUNCTIONAL_SEED,
        "parent_generation_anchor_sha256":root["previous_partial_reference_sha256"],
        "anchor_checkpoint_sha256":PROPOSAL,"filter_reference_checkpoint_sha256":FILTER,
        "source_index":0,"source_label":"lambda_1","filter_source_index":2,"filter_source_label":"lambda_1_4"}
    return {"context":context,"identity":ids,"documents":docs,"entry":origin,"endpoint":op,
        "filter_entry":reference,"filter_endpoint":fp,"selected_decision":fd,
        "proposal_decision":od,"norm_receipt":receipt}


def quality_receipt(saved, baseline, need):
    need(saved["all_laws_available"] is True and len(saved["rows"]) == len(baseline["rows"]) == 96,
         "all original complete quality coordinates")
    deficits,passes,failed = [],0,[]
    for i,(row,before) in enumerate(zip(saved["rows"],baseline["rows"])):
        coordinate = (LAWS[i//32],(i%32)//4,i%4)
        need((row["law"],row["context"],row["modality"]) == coordinate
             == (before["law"],before["context"],before["modality"])
             and row["available"] is True and before["available"] is True,"complete original order")
        q,k,q0 = fraction(row["quality"]),fraction(row["kappa"]),fraction(row["q0"])
        need(k == fraction(before["kappa"]) and q0 == fraction(before["quality"])
             and row["target"] == row["kappa"],"original kappa and theta0 diagnostics")
        margin,deficit = q-k,max(F(0),k-q)
        need(row["kappa_margin"] == row["target_margin"] == pair(margin)
             and row["deficit"] == pair(deficit) and row["original_kappa_pass"] == (q >= k),
             "exact original margin and deficit")
        deficits.append(deficit); passes += int(q >= k)
        if q < k:
            failed.append(coordinate)
    residual = [pair(max(deficits)),pair(sum(deficits,F(0)))]
    need(residual == [saved["max_deficit"],saved["sum_deficit"]]
         and saved["all96_original_kappa_pass"] == (passes == 96),"complete exact quality aggregate")
    return residual,passes,failed


def reference(state, baseline_status, need):
    origin_residual,origin_passes,failures = quality_receipt(state["endpoint"]["quality"],baseline_status,need)
    residual,passes,_ = quality_receipt(state["filter_endpoint"]["quality"],baseline_status,need)
    root = state["documents"]["root_acceptance"]
    summaries = state["documents"]["exact_receiver_result"]["summaries"]
    need(origin_residual == state["proposal_decision"]["quality_residual"]
         == [summaries[0]["H"],summaries[0]["S"]]
         and origin_passes == summaries[0]["passed"] == 93
         and failures == [(law,2,3) for law in LAWS],"only three original video deficits at fixed full93")
    need(residual == state["selected_decision"]["quality_residual"]
         == [summaries[2]["H"],summaries[2]["S"]] == [root["new_H"],root["new_S"]]
         and passes == summaries[2]["passed"] == root["passed_quality"] == 79,
         "exact retained-quarter filter quantities")
    return {"schema":"ROOT-retained-quarter-distinct-proposal-reference.v1",
        "source_records":state["context"]["evidence"],"checkpoint":state["filter_entry"]["checkpoint"],
        "layout":state["filter_entry"]["layout"],"received_index":2,"received_label":"lambda_1_4",
        "prior_filter_reference_checkpoint_sha256":root["previous_partial_reference_sha256"],
        "new_filter_reference_checkpoint_sha256":FILTER,"quality_residual":residual,
        "original_kappa_pass_count":passes,"thetaF":None,"actual_reference_gates_received":True,
        "proposal_origin_checkpoint_sha256":PROPOSAL,"proposal_origin_is_reference":False,
        "proposal_origin_residual":origin_residual,"proposal_origin_kappa_pass_count":origin_passes,
        "old_models_or_media_reexecuted":False,"new_baseline_or_new_radius_origin":False,
        "modality_names":list(MODALITY_NAMES)}


def leaf_record(state, assessment, archive, reference, context, video_id, need):
    observed = state["entry"]["all8_complete_archives"][context]
    need(observed["context"] == context and observed["whole_bytes_equal"] is True
         and identity(archive) == identity(observed["archive"])
         and len(reference["leaves"]) == 73 and len(reference["payloads"]) == 76,
         "leaf adapter uses complete cold-verified proposal origin")
    values = [[reference["payloads"][i]["quality_pair"] for i in leaf["payload_ids"]]
              for leaf in reference["leaves"]]
    need(all(len(row) == 4 for row in values),"all four actual qualities per physical leaf")
    return {"archive_name":archive["name"],"archive_bytes":archive["bytes"],
        "archive_sha256":archive["sha256"],"checkpoint_sha256":PROPOSAL,"video_id":video_id,
        "media_quality_independently_redecoded":True,
        "quality_evidence_kind":"separate_full_cold_reexecution_byte_equal_plus_ROOT_complete_data_acceptance",
        "new_independent_codec_reexecution_here":False,"independent_algorithm_claimed":False,
        "leaf_probabilities":{law:assessment["laws"][law]["leaf_probabilities"][context]
                              for law in ("continuous_q","legacy_hamilton16")},
        "leaf_quality":values}
