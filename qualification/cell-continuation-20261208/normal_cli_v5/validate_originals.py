"""Read-only joins of native originals; no signing, replay, model or tool calls."""
import json
import math
from pathlib import Path
import struct

from native_io import digest, parse, read_pinned, read_regular, require

ACTIONS = ["program.left", "program.right", "abstain"]
MASS = 1 << 32
QUARTER = 1 << 30
SEMANTIC = b"hepta.agentd.learned-software-research-semantic-source.v1\0"
SEMANTIC_NAMES = ["frozen-plan", "pre-feature-entry", "complete-features",
                  "complete-ModelUse-source", "original-scores", "original-selection"]


def nulls(value, fields):
    for field in fields:
        require(field in value and value[field] is None, "original error: " + field)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def frames(raw, prefix, count, names=None, tail_bytes=0):
    require(raw.startswith(prefix), "exact original byte domain")
    tail = memoryview(raw)[len(prefix):]
    if names is not None:
        require(len(tail) >= 8 and struct.unpack("<Q", tail[:8])[0] == count, "exact named frame count")
        tail = tail[8:]
    parts = []
    for index in range(count):
        values = []
        for _ in range(2 if names is not None else 1):
            require(len(tail) >= 8, "complete frame length")
            size = struct.unpack("<Q", tail[:8])[0]
            tail = tail[8:]
            require(size <= len(tail), "complete original frame")
            values.append(bytes(tail[:size]))
            tail = tail[size:]
        if names is not None:
            require(values[0] == names[index].encode(), "exact original frame name/order")
        parts.append(values[-1])
    require(len(tail) == tail_bytes, "exact original trailing byte domain")
    return parts, bytes(tail)


def training(trained, task):
    require(trained["fit"]["completion"] == {"Ok": None}, "complete actual fit")
    fit = trained["fit"]["fit"]
    returned = fit["original_return"]
    require(fit["actual_training_rows"] == 1, "one actual selected training row")
    nulls(returned, ["numerical_error", "model_postcheck_error", "dataset_postcheck_error", "source_postcheck_error"])
    require(returned["numerical_progress"]["completed_parameter_steps"] == task["steps"], "actual planned parameter steps")
    publication = fit["publication"]
    require(publication["complete"] is True and fit["publication_error"] is None, "complete publication")
    for original in [publication["root"], publication["descendant"]["original_publication"]]:
        require(original["dispatched"] is True and isinstance(original["original_receipt"]["registry_head_digest"], str), "actual publication ACK")
        nulls(original, ["publication_error", "floor_error", "archive_error", "artifact_postcheck_error", "source_postcheck_error"])
    nulls(publication["descendant"], ["pre_dispatch_error", "dataset_postcheck_error", "memory_postcheck_error"])
    return fit


def cold_return(cold, fit):
    original = cold["original"]
    require(original["readout_sha256"] == fit["returned_readout_sha256"], "full cold readout")
    require(original["original_numerical_progress"] == fit["original_return"]["numerical_progress"], "cold original numerical costs")
    require(original["training_steps_executed_by_recovery"] == 0, "recovery executes no fitting")
    measurements = original["exact_metadata"]["measurements"]
    require(measurements["final_bce"] < measurements["initial_bce"], "actual within-training BCE decrease")
    require(measurements["maximum_training_probability_change"] > 0, "actual training numerical change")
    return measurements


def source_grants(stages, original_uses):
    nulls(stages["SOURCE-SIGNATURE"], ["archive_error", "admission_error"])
    nulls(stages["SOURCE-GRANTS"], ["archive_error", "admission_error"])
    batch = stages["SOURCE-GRANTS"]["original_return"]
    old = parse(original_uses)["sources"]
    require(batch["batch_error"] is None and batch["completed_grants"] == len(old)
            and len(batch["grant_returns"]) == len(old), "full strict successor roster")
    for captured, prior in zip(batch["grant_returns"], old):
        require(captured["archive_error"] is None, "complete original successor archive")
        returned = captured["returned"]
        nulls(returned, ["return_error", "cut_completion_error", "authority_postcheck_error"])
        require(returned["dispatch"] == "SUBMITTED", "actual successor dispatch")
        current = returned["original_return"]
        require(all(current[key] == prior[key] for key in ["policy_id", "owner", "consumer", "workspace", "memory"]), "same original policy/source identity")
        require(prior["policy_revision"] == 1 and current["policy_revision"] == 2, "initial exact rev1 to rev2")


def score_and_sample(stages, plan, fit):
    scores = stages["SCORES"]
    nulls(scores, ["numerical_entry_error", "proposal_error", "archive_error"])
    numeric = scores["actual_numerical_return"]
    require(numeric["status"] == "CURRENT_RESEARCH_DECISION_SCORES" and numeric["completed_dot_products"] == 2, "two actual research ModelUse dots")
    nulls(numeric, ["numerical_error", "numerical_postcheck_error", "dataset_postcheck_error", "memory_postcheck_error", "artifact_postcheck_error"])
    expected = {"artifact_payload_sha256": fit["publication"]["payload_sha256"], "readout_sha256": fit["returned_readout_sha256"],
                "full_manifest_sha256": fit["publication"]["descendant"]["original_publication"]["manifest_sha256"],
                "native_dataset_sha256": fit["native_dataset_sha256"], "next_task_run_id": plan["run_id"]}
    require(all(numeric[key] == value for key, value in expected.items()), "actual exact gen2 source pins")
    proposal_raw = bytes(scores["proposal_original_bytes"])
    require(digest(proposal_raw) == scores["proposal_sha256"], "complete original proposal bytes")
    proposal = parse(proposal_raw)
    require(proposal["schema"] == "hepta.descriptive-readout-behavior-proposal.v2"
            and proposal["complete_public_request"] == plan["public_request"]
            and proposal["complete_actions"] == ACTIONS, "full frozen public information")
    values = numeric["returned_values"]
    require(values == proposal["program_scores"] and len(values) == 2, "actual score roster")
    for value, candidate in zip(values, plan["public_request"]["candidates"]):
        probability = value["new_uncalibrated_goal_error"]
        require(type(probability) in [int, float] and math.isfinite(probability) and 0 <= probability <= 1, "finite raw probability")
        require(value["candidate_id"] == candidate["candidate_id"]
                and value["evidence_sha256"] == digest(canonical(candidate["view"]))
                and value["authored_baseline"] == 0.5 and value["qualified_upper_risk"] is None, "same cached public score basis")
    preferred = min(values, key=lambda value: (value["new_uncalibrated_goal_error"], value["evidence_sha256"], value["candidate_id"]))["candidate_id"]
    authored = min(values, key=lambda value: (value["evidence_sha256"], value["candidate_id"]))["candidate_id"]
    def masses(candidate):
        return [3 * QUARTER, QUARTER, 0] if candidate == ACTIONS[0] else [QUARTER, 3 * QUARTER, 0]
    actual, baseline = masses(preferred), masses(authored)
    tv = sum(abs(left - right) for left, right in zip(actual, baseline)) // 2
    require(proposal["preferred_program"] == preferred and proposal["authored_preferred_program"] == authored
            and proposal["behavior_q32_masses"] == actual and proposal["authored_behavior_q32_masses"] == baseline
            and proposal["total_variation_q32"] == tv and proposal["total_variation_denominator"] == MASS, "predeclared exact .75/.25 rule and tie")
    draw = stages["ORIGINAL-DRAW"]
    nulls(draw, ["same_word_comparison_error", "raw_archive_error", "live_entry_error", "dataset_postcheck_error",
                 "memory_postcheck_error", "artifact_postcheck_error", "selection_admission_error", "completion_archive_error"])
    entropy = draw["original_entropy_return"]
    require(entropy["actual_returned_bytes_count"] == 4 and entropy["complete_words"] == 1
            and 1 <= entropy["actual_read_calls"] <= 8 and entropy["original_read_error"] is None, "one complete actual OS word")
    word = bytes(entropy["actual_returned_bytes"])
    sample = parse(bytes(draw["same_word_comparison_original_bytes"]))
    u32 = int.from_bytes(word, "little")
    chosen, other = int(u32 >= actual[0]), int(u32 >= baseline[0])
    require(len(word) == 4 and sample["supplied_bytes"] == list(word) and sample["u32_le"] == u32
            and sample["behavior_q32_masses"] == actual and sample["authored_behavior_q32_masses"] == baseline
            and sample["chosen_candidate"] == ACTIONS[chosen] and sample["behavior_probability_q32"] == actual[chosen]
            and sample["same_word_authored_counterfactual_candidate"] == ACTIONS[other]
            and sample["same_word_counterfactual_action_changed"] == (chosen != other)
            and sample["behavior_distribution_changed"] == (actual != baseline)
            and sample["total_variation_q32"] == tv, "same original word, exact CDF and comparison")
    require(sample["counterfactual_executed"] is False and sample["comparison_additional_entropy_draws"] == 0
            and sample["comparison_additional_forwards"] == 0 and sample["comparison_additional_programs"] == 0
            and sample["task_utility_improvement"] is None, "counterfactual is descriptive only")
    return numeric, proposal, sample


def witness(value, family):
    require(value["schema_version"] == 1 and value["boundary"] == "dispatch_entry"
            and value["authority_ref"]["authority_family"] == family
            and value["authority_epoch"] > 0, "original actual dispatch witness")
    return value["authority_ref"]["authority"]


def execution(stages, sample, root, plan):
    model = stages["MODEL-USE"]
    nulls(model, ["original_error", "archive_error", "admission_error", "completion_archive_error"])
    require(model["original_return"]["lease"] == model["original_lease"], "full original actual ModelUse lease")
    nulls(model["original_dispatch"], ["callback_error", "dispatch_error"])
    model_ref = witness(model["original_dispatch"]["actual_witness"], "authority_lease")
    append = stages["DECISION-ACK"]
    nulls(append, ["live_entry_error", "artifact_entry_error", "append_admission_error", "artifact_postcheck_error",
                   "dataset_session_postcheck_error", "memory_postcheck_error", "model_postcheck_error", "full_parent_postcheck_error",
                   "original_archive_error", "observed_source_admission_error", "completion_archive_error"])
    ack = append["actual_append"]
    nulls(ack, ["append_error", "history_error", "active_readback_error"])
    require(ack["selected_candidate"] == sample["chosen_candidate"] and ack["actual_selected_mu_q32"] == sample["behavior_probability_q32"]
            and ack["original_append"]["disposition"] == "Appended"
            and ack["history"]["state"] == "WitnessAcknowledged" and ack["history"]["append"] == ack["original_append"], "exact actual learned Decision ACK")
    program = stages["PROGRAM"]
    nulls(program, ["preparation_error", "pair_admission_error", "source_entry_error", "artifact_entry_error", "program_entry_error",
                    "artifact_postcheck_error", "dataset_session_postcheck_error", "memory_postcheck_error", "model_postcheck_error",
                    "ancestor_postcheck_error", "original_archive_error"])
    require(program["request"]["candidate_id"] == sample["chosen_candidate"]
            and program["actual_selected_mu_q32"] == sample["behavior_probability_q32"], "actual selected action and original mu")
    pair = program["original_pair_witnesses"]
    require(len(pair) == 2, "exact joint Memory/Model registry pair")
    first, second = [witness(item, "authority_lease") for item in pair]
    require(first["lease_id"] != second["lease_id"] and first["owner_id"] == second["owner_id"], "distinct leases in same Registry")
    require(all(second[key] == model_ref[key] for key in ["owner_id", "lease_id", "lease_revision", "binding_sha256"]), "same original ModelUse at release")
    enrollment = program["original_effect_enrollment"]
    body_raw = bytes(enrollment["original_body_bytes"])
    body = parse(body_raw)
    require(enrollment["schema"] == "hepta.original-research-learned-effect-enrollment-signature.v1"
            and enrollment["authority"] is False and len(enrollment["root_signature"]) == 64
            and enrollment["original_body_sha256"] == digest(body_raw), "complete original root enrollment signature")
    require(body["namespace"] == plan["namespace"] and body["original_decision_event_sha256"] == ack["original_append"]["event_sha256"]
            and body["qualification"] is False and body["adoption"] == "NO_ADOPTION", "exact independent namespace and original Decision enrollment")
    for component, key in [("owners-data", "data_root"), ("owners-custody", "custody_root")]:
        directory = root / component / ("learned-program-effect-" + ack["original_append"]["event_sha256"])
        require(body[key] == str(directory), "actual original effect owner directory")
        archived = parse(read_regular(directory / "ROOT-ENROLLMENT.json", 128 * 1024))
        require(archived == {"original_body_utf8": body_raw.decode(), "original_body_sha256": digest(body_raw),
                             "root_signature": enrollment["root_signature"]}, "same complete root signature in both original owner archives")
    effect = program["original_effect"]
    nulls(effect, ["claim_error", "claim_preparation_error", "claim_archive_error", "dispatch_error", "original_release_error"])
    require(effect["claim_returned"] is True and effect["actual_dispatch_returned"] is True, "actual single claim and dispatch")
    nulls(effect["original_issue"], ["original_grant_archive_error", "original_issue_error", "namespace_decision_effect_postcheck_error", "completion_archive_error"])
    final = effect["original_dispatch_witness"]
    final_ref = witness(final, "final_use")
    grant = effect["original_signed_grant"]["grant"]
    require(grant["binding"] == body["exact_binding"] and grant["signer_id"] == body["signer_id"]
            and grant["expires_at_unix_ms"] <= body["maximum_original_expiry_unix_ms"], "actual grant uses original enrolled scope and deadline")
    require(final_ref["grant_id"] == grant["grant_id"] and final_ref["signer_id"] == grant["signer_id"]
            and all(item["verified_at_unix_ms"] <= final["verified_at_unix_ms"] for item in pair)
            and grant["not_before_unix_ms"] <= final["verified_at_unix_ms"] < grant["expires_at_unix_ms"], "original FinalUse window at final fence")
    lease = model["original_lease"]
    require(lease["issued_at_unix_ms"] <= final["verified_at_unix_ms"] < lease["expires_at_unix_ms"], "original ModelUse deadline after FinalUse wait")
    process = program["original_process"]
    nulls(process, ["original_refusal", "stdout_error", "stderr_error", "terminal_error", "observation_error", "completion_archive_error"])
    require(process["original_exit_code"] == 0 and process["original_signal"] is None
            and process["cleanup"]["group_absence_observed"] is True and process["cleanup"]["group_signal"] == {"Ok": None}
            and "Ok" in process["cleanup"]["original_wait"] and all(v is None for v in process["archive_errors"].values()), "same original actor terminal and acknowledged group cleanup")
    release = process["preparation"]["original_header_release"]
    require(release["actual_bytes_written"] == 65 and release["write_calls"] == 1 and release["original_write_error"] is None
            and release["actual_dispatch_witness"] == final, "one exact original 65-byte release")
    return program, ack, process


def reception(root, task, stages, sample, ack, process, observer_principal):
    nulls(stages["OBSERVED-OUTCOME"], ["error", "acknowledged_before_error"])
    nulls(stages["NATIVE-RECEPTION"], ["error"])
    receipt = stages["NATIVE-RECEPTION"]["original_return"]
    require(receipt["status"] == "original_received" and receipt["source_postcheck_error"] is None, "actual native source reception")
    raw = read_pinned(Path(task["directory"]) / "native-reception/ORIGINAL.bundle", receipt["bundle_sha256"], 4 * 1024 * 1024)
    parts, _ = frames(raw, b"hepta.agentd.native-program-feedback-reception.v1\0", 9)
    request, memory, authentication = [parse(part) for part in parts[:3]]
    require(request == stages["PROGRAM"]["request"] and receipt["request_sha256"] == digest(parts[0]), "exact actual request")
    index = parse(memory["content"])
    contents = [parts[4], parts[6], parts[8]]
    metadata = [parse(parts[i]) for i in [3, 5, 7]]
    require(memory["citations"] == [item["id"] for item in metadata], "all original citation revisions")
    for item, content, key in zip(metadata, contents, ["semantic_source_sha256", "outcome_source_sha256", "signed_source_sha256"]):
        require(item["content_sha256"] == digest(content) == index[key], "complete original source bytes")
    semantic, _ = frames(contents[0], SEMANTIC, 6, SEMANTIC_NAMES)
    frozen, selection = parse(semantic[0]), parse(semantic[5])
    require(semantic[0] == stages["FROZEN-PLAN"]["original_utf8"].encode()
            and digest(semantic[2]) == stages["FEATURES"]["original_source_sha256"]
            and parse(semantic[4]) == stages["SCORES"]
            and parse(selection["sample_interpretation_utf8"]) == sample
            and selection["actual_OS_returned_word"] == sample["supplied_bytes"]
            and selection["actual_entropy_words"] == 1, "complete pre-feature/score/draw originals in native source")
    bound, _ = frames(semantic[3], b"hepta.research-decision.complete-ModelUse-source.v1\0", 3)
    scope, lease = parse(bound[0]), parse(bound[2])
    require(lease == stages["MODEL-USE"]["original_lease"]
            and bytes(lease["binding"]["scope_sha256"]).hex() == digest(bound[0])
            and scope["source_session_originals_sha256"] == digest(bound[1])
            and scope["complete_plan_sha256"] == digest(semantic[0])
            and scope["feature_source_sha256"] == digest(semantic[2])
            and lease["binding"]["operation_class"] == "cell.fresh-readout.single-head.research-decision-ModelUse.v1"
            and lease["binding"]["destination_id"] == "hepta.agentd.registered-software.research-learned-decision.v1", "exact distinct research ModelUse and full source frames")
    pair = stages["PROGRAM"]["original_pair_witnesses"]
    require(witness(pair[0], "authority_lease")["lease_id"] == frozen["namespace"]["namespace"] + ":memory-source"
            and witness(pair[1], "authority_lease")["lease_id"] == frozen["model_use_lease_id"], "same actual Memory owner and intended ModelUse")
    journal = root / "owners-custody" / ("learned-decision-" + digest(task["run_id"].encode()))
    decision_bundle = read_pinned(journal / "DECISION-APPEND-ORIGINAL.bin", stages["DECISION-ACK"]["complete_original_bundle_sha256"], 2 * 1024 * 1024)
    decision, _ = frames(decision_bundle, b"hepta.research-readout.original-Decision-append-bundle.v1\0", 5,
                         ["complete-semantic-source", "native-Decision-payload", "original-signed-evidence-bytes",
                          "original-signature", "actual-append-return-and-history"])
    require(decision[0] == contents[0] and parse(decision[4]) == ack
            and decision[2] == bytes(stages["DECISION-GENERATOR"]["original_signing_bytes"])
            and decision[3] == bytes(stages["DECISION-GENERATOR"]["original_signature"]), "actual original Generator/Decision bundle")
    observed, tail = frames(contents[1], b"hepta.agentd.learned-research-registered-program-observation.v1", 6, tail_bytes=64)
    terminal, actual, final, grant = [parse(observed[i]) for i in [1, 2, 4, 5]]
    require(observed[0] == parts[0] and observed[1] == bytes(process["original_terminal_bytes"])
            and digest(contents[1]) == process["original_observation_sha256"]
            and tail[32:].hex() == task["workload_sha256"], "actual raw program observation and workload")
    for key, body in [("request_digest", observed[0]), ("stdout_digest", observed[2]), ("stderr_digest", observed[3]),
                      ("witness_digest", observed[4]), ("grant_digest", observed[5])]:
        require(terminal[key] == digest(body), "actual terminal original digest: " + key)
    effect = stages["PROGRAM"]["original_effect"]
    require(final == effect["original_dispatch_witness"] and grant == effect["original_signed_grant"]
            and bytes(grant["grant"]["binding"]["request_sha256"]).hex() == digest(parts[0])
            and terminal["exit_code"] == 0 and terminal["interrupted"] is False, "original FinalUse-to-terminal join")
    require(actual["status"] == "COMPLETED" and actual["child_attempts"] == 1 and actual["completed_observations"] == 1
            and actual["request_sha256"] == digest(parts[0]) and actual["workload_sha256"] == task["workload_sha256"], "one actually executed selected program")
    for key in ["run_id", "action_id", "candidate_id", "public_evidence_sha256", "policy_receipt_sha256"]:
        require(actual[key] == request[key], "actual selected program identity: " + key)
    outcome = actual["outcome"]
    require(type(outcome["goal_error"]) is bool and 1 <= outcome["checked_cases"] <= 128
            and actual["verdict"] == ("FAIL" if outcome["goal_error"] else "PASS"), "original selected binary observation")
    envelope = parse(contents[2])
    relation, signed = envelope["relation"], envelope["signed"]
    require(envelope["schema"] == "hepta.registered-program.original-signed-outcome.v1"
            and relation["controller_source"] == "explicit-uncalibrated-learned-research-program"
            and relation["canonical_observation_sha256"] is None and relation["counterfactual"] is False
            and relation["learning_target_recipe"] == "learned research selected-only actual software outcome; no fitting or qualification authority", "separate learned research Observer origin")
    require(relation["goal_error"] == outcome["goal_error"] and relation["operation_id"] == outcome["operation_id"]
            and digest(canonical(relation)) == receipt["relation_sha256"]
            and relation["decision_event_sha256"] == ack["original_append"]["event_sha256"]
            and relation["ledger_binding_sha256"] == ack["history"]["ledger_binding_sha256"], "actual Decision and independent Outcome relation")
    feedback = stages["OBSERVED-OUTCOME"]["original_return"]["original_append"]
    require(feedback["sequence"] > ack["original_append"]["sequence"]
            and feedback["event_sha256"] == receipt["original_outcome_event_sha256"] == authentication["historical_outcome_event_sha256"]
            and feedback["chain_sha256"] == receipt["original_outcome_chain_sha256"]
            and authentication["source_count"] == 3 and authentication["dataset_eligibility_checked"] is False, "native actual ACK and descriptive reception")
    for evidence in [signed["outcome_evidence"], signed["relation_evidence"]]:
        require(evidence["principal_id"] == observer_principal and evidence["role"] == "observer"
                and len(evidence["signature"]) == 64
                and evidence["issued_at"] <= authentication["received_at_unix_ms"] < evidence["expires_at"], "actual enrolled Observer's original current signatures")
    require(signed["outcome"]["value_q32_raw"] == (0 if outcome["goal_error"] else MASS)
            and frozen["run_id"] == task["run_id"] and relation["run_id"] == task["run_id"], "actual selected reference-success target")
    return {"bundle_sha256": receipt["bundle_sha256"], "goal_error": outcome["goal_error"],
            "checked_cases": outcome["checked_cases"], "actor_wall_ns": actual["wall_ns"],
            "selected_program_wall_ns": outcome["wall_ns"], "terminal_elapsed_nanos": terminal["elapsed_nanos"],
            "native_signature_and_owner_validation": "performed by original native receiver; this audit joins exact bytes",
            "python_issued_authority": False}


def learned(returned, root, config, fit, original_uses, observer_principal):
    require(returned["schema"] == "hepta.learned-research-program-command-receipt.v1", "ordinary learned command receipt")
    value = returned["program"]
    require(value["completion"] == {"Ok": None} and value["namespace_postcheck"] == {"Ok": None}
            and value["memory_close"] == {"Ok": None}, "all normal source/namespace completion gates")
    nulls(value, ["error", "final_archive_error", "qualified_risk"])
    require(value["new_training_updates"] == 0 and value["independent_science_n"] == 0 and value["adoption"] == "NO_ADOPTION", "bounded gen2 consumption scope")
    stages = value["actual_stages"]
    task = config["learned_program"]
    for name, original in stages.items():
        require(parse(read_regular(Path(task["directory"]) / ("NORMAL-" + name + ".json"), 16 * 1024 * 1024)) == original, "complete stage original: " + name)
    plan = parse(stages["FROZEN-PLAN"]["original_utf8"])
    require(digest(stages["FROZEN-PLAN"]["original_utf8"].encode()) == stages["FROZEN-PLAN"]["digest"], "original frozen plan")
    require(plan["run_id"] == task["run_id"] and plan["episode_id"] == task["episode_id"]
            and plan["workload_sha256"] == task["workload_sha256"], "preselected learned task")
    nulls(stages["PRE-FEATURE-GENERATOR"], ["archive_error", "admission_error"])
    nulls(stages["FEATURES"], ["original_error", "archive_error", "current_error"])
    nulls(stages["DECISION-GENERATOR"], ["archive_error", "current_error"])
    require(stages["FEATURES"]["actual_forwards"] == 2, "one actual two-candidate frozen encoder request")
    source_grants(stages, original_uses)
    numeric, proposal, sample = score_and_sample(stages, plan, fit)
    _, ack, process = execution(stages, sample, root, plan)
    observed = reception(root, task, stages, sample, ack, process, observer_principal)
    require((root / "gradient/REPLAY-USES.json").read_bytes() == original_uses, "old Replay original bytes unchanged")
    # Neither changed scores, changed masses nor a different sampled action is
    # an engineering-success condition. Never redraw for a favorable result.
    return {"actual_model_used_for_decision": True, "actual_selected_candidate": sample["chosen_candidate"],
            "actual_selected_mu_q32": sample["behavior_probability_q32"], "actual_original_u32": sample["u32_le"],
            "learned_behavior_q32_masses": sample["behavior_q32_masses"], "authored_behavior_q32_masses": sample["authored_behavior_q32_masses"],
            "behavior_distribution_changed": sample["behavior_distribution_changed"], "total_variation_q32": sample["total_variation_q32"],
            "same_word_counterfactual_action_changed": sample["same_word_counterfactual_action_changed"],
            "same_word_authored_counterfactual_candidate": sample["same_word_authored_counterfactual_candidate"],
            "counterfactual_executed": False, "actual_observation": observed, "actual_scores": numeric["returned_values"],
            "actual_completed_dots": numeric["completed_dot_products"], "task_utility_improvement": None,
            "system_benefit_established": False, "gen3_training_performed": False, "independent_science_n": 0,
            "qualified_risk": None, "adoption": "NO_ADOPTION"}
