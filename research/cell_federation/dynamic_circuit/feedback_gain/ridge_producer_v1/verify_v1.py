"""Independent binding of actual calls, prelabel order and returned candidate bytes."""
from ..online_head_owner.records_v1 import Model
from .bindings_v1 import prelabel_source_binding, snapshots
from .codec_v1 import (
    EXPECTED_CANDIDATE_WORDS, PROFILE, Q, QUERY_WORDS, S, SOURCE_WORDS,
    artifact_value, decoded, digest, equal, limits, require, words)
from .verify_receipt_v1 import verify_receipt


def call(readback, number, api, expected_input, expected_output):
    actual = readback.calls[number]
    equal(actual["request"], dict(call_id=number, api=api, input=expected_input),
          "ridge_actual_public_call_input")
    equal(actual["response"]["returned"], dict(ok=True, output=expected_output),
          "ridge_actual_public_call_output")


def verify(readback, plan, request):
    source = plan.model
    outcome, attachments = readback.result["outcome"], readback.attachments
    status = outcome["status"]
    require(status != "fatal", "ridge_native_fatal_original_retained")
    expected_events = ["begin"]+["attachment"]*3+["api_request", "api_return"]*3
    expected_events += ["attachment", "prediction_retained", "synthetic_label_presented",
        "api_request", "api_return", "state_snapshot", "api_request", "api_return",
        "state_snapshot", "api_request", "api_return"]
    if status == "candidate_ready":
        expected_events += ["attachment", "api_request", "api_return", "attachment", "attachment"]
    expected_events += ["outcome"]
    equal([event["event"] for event in readback.events], expected_events,
          "ridge_exact_native_prelabel_lifecycle")
    original = {"source.artifact.bin": source.artifact, "source.manifest.json": source.manifest,
                "source.selected.json": source.selected_json}
    for name, raw in original.items():
        require(attachments[name][1] == raw, "ridge_source_original_bytes")
    require(words(source.artifact) == SOURCE_WORDS, "ridge_complete_original_source")
    selected, manifest = decoded(source.selected_json), decoded(source.manifest)
    meta = artifact_value(source.artifact)
    source_attachment = attachments["source.artifact.bin"][0]
    call(readback, 0, "artifact_from_bytes", dict(role="source", attachment=source_attachment), meta)
    call(readback, 1, "port_from_bytes", dict(artifact=source_attachment,
        manifest=attachments["source.manifest.json"][0], selected=selected),
        dict(source_set_digest=manifest["source_set_sha256"]))
    prior = dict(value=5, logits_q24=[4090*S, -Q, Q//2, -Q//2])
    call(readback, 2, "raw_predict_q12", dict(role="prelabel", model_identity=source.identity,
        weights_digest=digest(source.artifact), input_q12=QUERY_WORDS), prior)
    prediction = dict(schema="hepta.memory-ridge.prelabel-prediction.v1",
        model_identity=source.identity, expected_frontier=plan.snapshot.frontier,
        raw_predict_call_id=2, input_q12=QUERY_WORDS, weights_digest=digest(source.artifact),
        generation=selected["generation"], **prior)
    prelabel_attachment, prelabel_raw = attachments["PRELABEL.json"]
    equal(decoded(prelabel_raw), prediction, "ridge_actual_prelabel_original")
    equal(readback.events[11]["data"], dict(call_id=2, attachment=prelabel_attachment,
        before_synthetic_label=True), "ridge_prediction_fsynced_before_label")
    targets = [Q, *prior["logits_q24"][1:]]
    equal(readback.events[12]["data"], dict(
        profile="public-synthetic-head0-and-actual-other-prior-logits",
        prelabel_attachment=prelabel_attachment, target_logits_q24=targets, weight=1,
        blind_evaluation=False, independent_user_outcome=False), "ridge_explicit_synthetic_label")
    binding = prelabel_source_binding(request, prelabel_raw, targets)
    before, after = snapshots(request, source.artifact, binding, targets)
    call(readback, 3, "ridge_new", dict(anchor_digest=digest(source.artifact),
        epoch=plan.epoch_id, encoder=selected["encoder_digest"],
        preprocessor=selected["preprocessor_digest"], target_projection=plan.target_projection_digest,
        objective=plan.objective_digest, source_scope=request["candidate_source_recipe"],
        lambda_raw=Q, identity_capacity=1), dict(state_created=True))
    equal(readback.events[15]["data"], dict(phase="before_observation", snapshot=before),
          "ridge_actual_initial_snapshot")
    call(readback, 4, "ridge_observe", dict(expected_epoch=before["epoch_binding"],
        expected_revision=0, identity=plan.observation_id, source_binding=binding,
        input_q12=QUERY_WORDS, target_logits_q24=targets, weight=1), dict(mutation="Applied"))
    equal(readback.events[18]["data"], dict(phase="after_observation", snapshot=after),
          "ridge_actual_single_observation_snapshot")
    proposal_input = dict(expected_epoch=after["epoch_binding"], expected_revision=1,
        expected_active_digest=digest(source.artifact), active_generation=selected["generation"],
        input_q12=QUERY_WORDS, goal="replace_logits_q24", target_logits_q24=targets, limits=limits())
    equal(readback.calls[5]["request"], dict(call_id=5, api="ridge_propose", input=proposal_input),
          "ridge_only_actual_proposal_input")
    common = dict(prelabel_prediction=prediction, source_binding=binding,
        state_after_observation=after, limits=limits(), profile_sha256=digest(PROFILE),
        ordinary_execute_runtime_receipt=None,
        owner_adoption_authorized=False, source_use_authority_granted=False)
    for key, value in common.items():
        equal(outcome.get(key), value, "ridge_outcome_original_"+key)
    returned = readback.calls[5]["response"]["returned"]
    if status == "refused":
        equal(outcome, dict(status="refused", phase="ridge_propose",
            reason=returned["error"], **common), "ridge_original_native_refusal")
        return None, dict(status=status, reason=returned["error"], source_binding=binding)
    receipt = outcome["proposal_receipt"]
    if status == "no_update":
        call(readback, 5, "ridge_propose", proposal_input, dict(kind="no_update", receipt=receipt))
        equal(outcome, dict(status="no_update", proposal_receipt=receipt, **common),
              "ridge_original_native_no_update")
        checked = verify_receipt(receipt, request, source.artifact, source.artifact, after, targets)
        return None, dict(status=status, source_binding=binding, receipt_checks=checked)
    require(status == "candidate_ready", "ridge_known_candidate_branch")
    candidate = Model(*(attachments[name][1] for name in
        ("candidate.artifact.bin", "candidate.manifest.json", "candidate.selected.json")))
    # Only a refusal oracle: the returned Model uses the actual retained bytes.
    require(words(candidate.artifact) == EXPECTED_CANDIDATE_WORDS, "ridge_actual_candidate_words")
    call(readback, 5, "ridge_propose", proposal_input, dict(kind="candidate",
        artifact_bytes=len(candidate.artifact), artifact_sha256=digest(candidate.artifact),
        receipt=receipt))
    candidate_meta = artifact_value(candidate.artifact)
    call(readback, 6, "artifact_from_bytes", dict(role="returned_candidate",
        attachment=attachments["candidate.artifact.bin"][0]), candidate_meta)
    generation = selected["generation"]+1
    expected_manifest = dict(schema="hepta.memory.native-model.v1", model_id=selected["model_id"],
        generation=generation, weights_sha256=digest(candidate.artifact),
        encoder_sha256=selected["encoder_digest"], preprocessor_sha256=selected["preprocessor_digest"],
        source_set_sha256=request["candidate_source_recipe"], input_dimension=8,
        hidden_width=1, output_bits=4)
    equal(decoded(candidate.manifest), expected_manifest, "ridge_actual_new_manifest")
    expected_selected = dict(selected, generation=generation,
        weights_digest=digest(candidate.artifact), head_digest=candidate_meta["head_digest"],
        model_manifest_digest=digest(candidate.manifest))
    equal(decoded(candidate.selected_json), expected_selected, "ridge_immutable_selection_handoff")
    equal(outcome, dict(status="candidate_ready", candidate_model_identity=candidate.identity,
        artifact=attachments["candidate.artifact.bin"][0],
        manifest=attachments["candidate.manifest.json"][0],
        selected=attachments["candidate.selected.json"][0], candidate=candidate_meta,
        proposal_receipt=receipt, source_model_identity=source.identity,
        expected_frontier=plan.snapshot.frontier, producer_build_identity=request["producer_build_identity"],
        candidate_source_recipe=request["candidate_source_recipe"], generation=generation,
        original_serving_generation=selected["generation"],
        inherited_calibration_is_not_a_new_measurement=True,
        independent_user_utility_proven=False, **common), "ridge_entire_candidate_outcome")
    checked = verify_receipt(receipt, request, source.artifact, candidate.artifact, after, targets)
    return candidate, dict(status=status, source_binding=binding, receipt_checks=checked)
