//! Every scored window consumes an actual R1 owner/Reader/Cell completion.
use super::canonical;
use super::cell;
use super::contract::Invocation;
use super::contract::Q;
use super::contract::SharedProfile;
use super::features;
use super::files;
use super::head::Head;
use super::issuer;
use super::ledger::Ledger;
use super::ordinary;
use super::publication::Published;
use super::receipts;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_agentd::AgentdCellStageV1;
use codex_hepta_agentd::AgentdIntelligenceProductOutcomeV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_worker_host::SequenceReaderRuntimeV1;
use codex_hepta_intelligence::AdvisoryDecisionV1;
use serde_json::Value;
use serde_json::json;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;

pub async fn run(
    input: &Invocation,
    profile: &SharedProfile,
    head: &Head,
    encoding_bytes: &[Vec<u8>; 6],
    runtime: &SequenceReaderRuntimeV1,
    ledger: &mut Ledger,
) -> Result<Value> {
    ensure!(
        (1..=64).contains(&input.windows.len()),
        "original block cap"
    );
    let clock = ledger.clock().clone();
    let transport = input
        .transport_directory
        .as_ref()
        .ok_or_else(|| anyhow::anyhow!("private transport root"))?;
    std::fs::create_dir(transport)?;
    std::fs::set_permissions(transport, std::fs::Permissions::from_mode(0o700))?;
    let first = &input.windows[0];
    let first_canonical = canonical::build(input, profile, first, 0, &clock)?;
    let first_sequence = features::build(input, profile, first, clock.expiry_ms())?;
    let first_provider = ordinary::provider(head, Arc::clone(&first_sequence), runtime, ledger)?;
    let definition = cell::definition(input, profile, &first_canonical.value, &first_provider)?;
    let scope = cell::scope(input, profile, &first_canonical.value)?;
    let published = Published::create(
        input,
        profile,
        [&encoding_bytes[0], &encoding_bytes[5], &head.bytes],
        runtime,
        first_canonical.value.request.snapshot.objective_digest(),
        &clock,
        ledger,
    )?;
    let parameters = cell::Parameters::bind(
        &published,
        scope,
        definition,
        profile,
        clock.sample()?.unix_ms,
    )?;
    files::json(
        &ledger.root().join("PARAMETER_OWNER.json"),
        &json!({
            "receipt_debug":format!("{:?}",parameters.receipt),
            "bundle_debug":format!("{:?}",parameters.owner.lock().map_err(|_|anyhow::anyhow!("parameter owner lock"))?.current()),
            "definition_debug":format!("{:?}",parameters.definition),
            "compatibility_debug":format!("{:?}",parameters.compatibility),
            "runtime_generation":1,"learning_generation":input.learning_generation,
            "scope_digest":parameters.scope.digest().to_string(),
            "journal_profile":"HPTACJ03 single Sparse; no unqualified shared-owner bridge",
            "frame_budget":192,"witness_budget":192,"ordinary_control_records":64,
            "cell_calibration_expires_after_sequence":64,"scorer_profile_expires_after_sequence":64,
        }),
        65_536,
    )?;
    let current_before =
        published.observe_current("BEFORE", input, &parameters.scope, head, &clock, ledger)?;
    let mut first = Some((first_canonical, first_sequence, first_provider));
    let mut observed_scores = Vec::new();
    for (index, row) in input.windows.iter().enumerate() {
        let (prepared, sequence, provider) = if let Some(value) = first.take() {
            value
        } else {
            let value = canonical::build(input, profile, row, index, &clock)?;
            let sequence = features::build(input, profile, row, clock.expiry_ms())?;
            let provider = ordinary::provider(head, Arc::clone(&sequence), runtime, ledger)?;
            (value, sequence, provider)
        };
        let (listener, socket) = issuer::listen(transport, index)?;
        let coordinate_record: Vec<_> = sequence
            .coordinates()
            .iter()
            .map(|point| {
                json!({
                    "x":point.x,"y":point.y,"time_micros":point.time_micros,
                })
            })
            .collect();
        let actual_feature_identity = sequence.identity().digest()?;
        let actual_feature_content = sequence.content_digest();
        let ordinary = ordinary::prepare(
            input,
            profile,
            &prepared.value,
            index,
            head,
            sequence,
            provider,
            runtime,
            &published,
            &parameters,
            &socket,
            &clock,
            ledger,
        )?;
        let context = ordinary.context.clone();
        let window_deadline = ordinary.window_deadline.clone();
        let request = ordinary.request.clone();
        let capture = Arc::clone(&ordinary.captured);
        let evaluator_capture = Arc::clone(&prepared.observed);
        let input_snapshot = prepared.value.request.snapshot.digest();
        let ndu = prepared.value.inputs.neural_tick.ndu_digest;
        let authority_file = ledger.root().join(format!("AUTHORITY_{index:03}.json"));
        let runner = canonical::runner(&authority_file, &prepared.value, prepared.trust)?;
        let call=ledger.begin(json!({
            "mode":"original_three_component_current_reader_cell_agentd",
            "window_id":row.window_id,"input_binding":row.binding()?.to_string(),"head":head.identity,
            "canonical_snapshot":input_snapshot.to_string(),"ndu":ndu.to_string(),
            "actual_coordinates":coordinate_record,
            "feature_identity":actual_feature_identity.to_string(),
            "feature_content":actual_feature_content.to_string(),
            "plan_digest":ordinary.plan_digest.to_string(),"feature_request_debug":format!("{request:?}"),
            "scope_digest":parameters.scope.digest().to_string(),
            "request_id":context.request_id.to_string(),"reservation_id":context.reservation_id.to_string(),
            "original_attempt":format!("cell-owner/attempt-{index:03}"),
            "original_clock":clock.input(),"window_deadline":window_deadline,
        }))?;
        let server = tokio::spawn(issuer::serve(
            listener,
            ledger.root().to_path_buf(),
            index,
            ordinary.plan_digest,
            clock.clone(),
        ));
        let result = runner
            .prepare_cell_for_run_start(
                &prepared.record,
                prepared.value.request,
                prepared.value.inputs,
                ordinary.stage.scope().clone(),
                Box::new(ordinary.stage),
                Some(prepared.evaluation),
            )
            .await;
        // Any failed/unknown stage ends this invocation. No second operation or
        // fresh owner is created to replace it. An in-flight blocking worker
        // retains its original permit; the Tokio runtime is not force-shut down.
        let server_result = server.await;
        let captured = capture
            .lock()
            .map_err(|_| anyhow::anyhow!("capture poisoned"))?
            .clone();
        files::json(
            &ledger
                .root()
                .join(format!("CONSUMER_{index:03}_OBSERVATION.json")),
            &json!({
                "prepare_error":result.as_ref().err().map(|e|format!("{e:?}")),
                "issuer_task":format!("{server_result:?}"),
                "actual_checkpoint_captures":captured.iter().map(receipts::checkpoint).collect::<Vec<_>>(),
                "actual_evaluator_bindings_debug":format!("{:?}",evaluator_capture.lock().map_err(|_|anyhow::anyhow!("evaluator capture"))?),
            }),
            32_768,
        )?;
        server_result??;
        let completed = result?;
        ensure!(captured.len() == 1, "one committed-only score consumption");
        let checkpoint = &captured[0];
        let raw = ordinary::readback(ledger.root(), &context, &request, index)?;
        ensure!(
            raw.status == NeuronFeatureTerminalStatusV1::Succeeded
                && raw.drive_q24.len() == 5
                && raw.prediction_q24 == vec![0; 5]
                && raw.drive_q24[1..] == [0, 0, 0, 0],
            "original successful scalar readout"
        );
        let scalar = raw.drive_q24[0];
        ensure!(
            (0..=Q).contains(&scalar)
                && checkpoint.activation_q24() == Some(raw.drive_q24.as_slice())
                && checkpoint.receipt.representation.drive_q24 == raw.drive_q24
                && checkpoint.receipt.representation.prediction_q24 == raw.prediction_q24,
            "actual Reader readout equals actual committed activation; no surrogate"
        );
        let policy = &completed.policy().request;
        ensure!(
            policy.state_digest == checkpoint.receipt.checkpoint_after,
            "actual committed policy state"
        );
        let confidence = policy
            .candidates
            .iter()
            .find(|x| x.candidate_id.as_str() == "action.read")
            .ok_or_else(|| anyhow::anyhow!("fixed read action missing"))?
            .calibrated_confidence
            .raw();
        ensure!(
            confidence == (scalar as u64) << 8,
            "actual independent fixed scorer"
        );
        let AgentdIntelligenceProductOutcomeV1::Ready(ready) = completed.outcome() else {
            anyhow::bail!("canonical preparation did not return Ready");
        };
        let AdvisoryDecisionV1::Selected { candidate_id, .. } = &ready.envelope.decision.decision
        else {
            anyhow::bail!("bounded legal policy did not select a candidate");
        };
        let expected = if scalar >= Q / 2 {
            "action.read"
        } else {
            "abstain"
        };
        ensure!(
            candidate_id.as_str() == expected,
            "observed policy agrees with fixed label-free half threshold"
        );
        window_deadline.require_current(&clock)?;
        ledger.complete(call,json!({
            "status":"COMPLETE","window_id":row.window_id,"score_q24":scalar,
            "window_deadline":window_deadline,
            "reader_score_source":"original durable control successful fixed scalar readout drive[0]",
            "reader_raw_sequence_observation_digest":null,
            "control_receipt_debug":format!("{raw:?}"),"checkpoint":receipts::checkpoint(checkpoint),
            "head":head.identity,"context_request_id":context.request_id.to_string(),
            "scorer_confidence_q32":confidence,"actual_selected_candidate":candidate_id.to_string(),
            "binary_prediction_from_actual_selected_candidate":u8::from(candidate_id.as_str()=="action.read"),
            "post_selection_evaluator_bindings_debug":format!("{:?}",evaluator_capture.lock().map_err(|_|anyhow::anyhow!("evaluation capture"))?),
            "ordinary_reservation_released":false,
            "scope":"checked canonical preparation only; no production V3/default deployment",
        }),1)?;
        observed_scores.push(scalar);
        // This socket has no owner state. Removal follows both original futures.
        std::fs::remove_file(socket)?;
    }
    let current_after =
        published.observe_current("AFTER", input, &parameters.scope, head, &clock, ledger)?;
    ensure!(
        current_before == current_after,
        "original owner CURRENT changed across the completed chunk"
    );
    let selection = published.selection(input, &head.identity, &parameters.receipt);
    let selection_pin = files::json(
        &ledger.root().join("OWNER_HEAD_SELECTION.json"),
        &selection,
        65_536,
    )?;
    Ok(
        json!({"scores_q24":observed_scores,"owner_head_selection":selection_pin,
        "ordinary_reader_calls":input.windows.len(),"native_calls":0,
        "raw_original_owner_directories":["artifact-owner","cell-owner"],
        "actual_normal_path_frames":3*input.windows.len(),
        "frame_count_status":"normal path count implied by all completed original steps; independent checker must parse raw journal",
        "runtime_generation":1,"learning_generation":input.learning_generation,
        "original_current_view_samples":2,"original_current_payload_reads":2}),
    )
}
