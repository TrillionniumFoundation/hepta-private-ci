//! Normal typed-port composition with the existing signed fixture owners.
//! Source only: this file does not qualify a physical model, meter or issuer.
//! Parent helpers and the original direct-dispatch test remain unchanged.

use codex_hepta_neuron::InferenceControlModelPort;
use codex_hepta_neuron::LocalModelRuntimeReceiptV1;
use codex_hepta_neuron::NeuronModelOutputV1;
use codex_hepta_neuron::NeuronModelPort;
use codex_hepta_neuron::NeuronModelRequestV1;
use codex_hepta_neuron::canonical_model_output_digest_v1;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;

use super::*;
use crate::neuron_worker_control::NeuronWorkerMeteredResultV1;
use crate::neuron_worker_control::WorkerNeuronControlPort;

#[test]
fn current_owner_typed_port_retains_exact_receipt_usage_and_witness_on_reopen() -> FixtureResult<()>
{
    let root = tempfile::tempdir().expect("private fixture root");
    let signer = SigningKey::from_bytes(&[51; 32]);
    let authority = FinalUseAuthority::open_state_dir_with_clock(
        &root.path().join("authority"),
        "feature.fixture.issuer".into(),
        signer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 7,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
        Arc::new(FixedClock),
    )
    .expect("qualification-only local authority");
    let ndu_root = private_ndu_directory().expect("private NDU fixture directory");
    let (ndu, projection) = current_ndu(ndu_root.path(), &authority, &signer)?;
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let mut worker = InferenceWorker::new(
        NOW,
        "feature.worker".into(),
        /*generation*/ 9,
        ResourceGrant {
            grant_id: "fixture.worker.grant".into(),
            authority_epoch: 7,
            generation: 9,
            expires_at_ms: 4_000,
            revoked: false,
            maximum_models: 1,
            maximum_active_requests: 1,
            maximum_memory_bytes: 8_192,
            semantic_digest: digest("fixture worker grant").to_string(),
        },
        ObservedDriver {
            calls: Arc::clone(&calls),
        },
    )
    .expect("actual Worker owner");
    let request = NeuronFeatureRequestV1 {
        request_id: id("feature.request")?,
        generation: Generation::new(/*value*/ 2).expect("logical generation"),
        model_id: id("feature.model")?,
        encoder_digest: digest("encoder"),
        head_digest: digest("head"),
        weights_digest: digest("weights"),
        input_digest: digest("full input"),
        feature_vector_q24: vec![1 << 24, 2 << 24],
        expected_output_width: 2,
    };
    let runtime = NeuronModelRuntimeTupleV1 {
        model_id: request.model_id.clone(),
        model_manifest_digest: digest("manifest"),
        weights_digest: request.weights_digest,
        tokenizer_digest: digest("tokenizer"),
        preprocessor_digest: digest("preprocessor"),
        quantization_digest: digest("quantization"),
        runtime_digest: digest("runtime"),
        device_digest: digest("device"),
    };
    worker
        .load_model(
            NOW,
            ModelManifest {
                model_id: request.model_id.to_string(),
                model_digest: runtime.model_manifest_digest.to_string(),
                weights_digest: runtime.weights_digest.to_string(),
                tokenizer_digest: runtime.tokenizer_digest.to_string(),
                preprocessor_digest: runtime.preprocessor_digest.to_string(),
                quantization_digest: runtime.quantization_digest.to_string(),
                runtime_digest: runtime.runtime_digest.to_string(),
                device_digest: runtime.device_digest.to_string(),
                maximum_tokens: 16,
            },
        )
        .expect("actual loaded model handle");
    let binding = NeuronFeatureBindingV1::new(
        &request,
        &runtime,
        NeuronFeatureOwnerContextV1 {
            reservation_id: "feature.reservation".into(),
            principal_id: ndu.context().principal_id.to_string(),
            owner_revision: 4,
            worker_id: worker.worker_id().into(),
            worker_generation: 9,
            scope_digest: ndu.context().principal_scope_digest.to_string(),
            ndu_snapshot_digest: projection.digest().to_string(),
            authority_epoch: 7,
            maximum_tokens: 8,
            quota_units: 10,
            deadline_ms: 3_000,
            reservation_valid_until_ms: 3_500,
        },
    )
    .expect("complete NDU/Worker/request binding");
    let journal_path = root.path().join("control.wal");
    let mut owner =
        DurableInferenceControl::open(&journal_path, /*capacity*/ 8).expect("actual durable owner");
    owner
        .reserve_neuron_feature(NOW, binding.clone())
        .expect("exact retained assignment");
    let assignment = CurrentNeuronFeatureAssignmentV1::read(
        &owner,
        &worker,
        &ndu,
        &projection,
        &authority,
        request.request_id.as_str(),
    )
    .expect("actual current owner checks");
    let grant = signed(
        &signer,
        assignment.final_use_binding().clone(),
        "feature.effect.grant",
        /*nonce*/ 4,
    )?;
    let token = authority
        .claim(&grant, assignment.final_use_binding())
        .expect("one actual final-use claim");
    let capacity_after_claim = authority.capacity().expect("nonce capacity");
    let mut port = WorkerNeuronControlPort::from_current_assignment(
        &mut owner,
        &mut worker,
        &ndu,
        &projection,
        &authority,
        assignment,
        token,
    )
    .expect("one opaque token and the actual current owners");
    assert!(port.reservation_unconsumed());
    let model_request = NeuronModelRequestV1 {
        request_id: request.request_id.clone(),
        config_id: id("feature.fixture.config")?,
        generation: request.generation,
        model_id: request.model_id.clone(),
        encoder_digest: request.encoder_digest,
        head_digest: request.head_digest,
        weights_digest: request.weights_digest,
        input_digest: request.input_digest,
        feature_vector_q24: request.feature_vector_q24.clone(),
        expected_output_width: request.expected_output_width,
    };
    let output = InferenceControlModelPort::new(&mut port)
        .execute(&model_request)
        .expect("existing public typed model port");
    assert!(!port.reservation_unconsumed());

    let quantization_digest = runtime.quantization_digest;
    let runtime_digest = runtime.runtime_digest;
    let expected_runtime = LocalModelRuntimeReceiptV1 {
        model_id: runtime.model_id.clone(),
        model_manifest_digest: runtime.model_manifest_digest,
        weights_digest: runtime.weights_digest,
        tokenizer_digest: runtime.tokenizer_digest,
        preprocessor_digest: runtime.preprocessor_digest,
        quantization_id: id(&format!("quantization:{quantization_digest}"))?,
        quantization_digest,
        backend_id: id(&format!("runtime:{runtime_digest}"))?,
        runtime_digest,
        device_identity_digest: runtime.device_digest,
        latency_micros: 2,
        resident_bytes: 4_096,
    };
    let expected_output = NeuronModelOutputV1 {
        encoder_digest: request.encoder_digest,
        head_digest: request.head_digest,
        output_digest: canonical_model_output_digest_v1(&[1 << 24; 2], &[0; 2], &expected_runtime)
            .expect("existing complete output digest"),
        drive_q24: vec![1 << 24; 2],
        prediction_q24: vec![0; 2],
        queue_age_micros: 1,
        transient_allocation_bytes: 2_048,
        runtime_receipt: expected_runtime,
    };
    assert_eq!(output, expected_output);
    let expected_receipt = build_neuron_feature_receipt_v1(
        &request,
        runtime,
        NeuronFeatureObservationV1 {
            encoder_digest: request.encoder_digest,
            head_digest: request.head_digest,
            drive_q24: vec![1 << 24; 2],
            prediction_q24: vec![0; 2],
            observed_memory_bytes: 4_096,
            transient_allocation_bytes: 2_048,
            queue_age_micros: 1,
            latency_micros: 2,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        },
    )
    .expect("exact retained logical-generation receipt");
    let mut expected_meter = NeuronWorkerMeteredResultV1 {
        request_id: request.request_id.to_string(),
        reservation_id: binding.context().reservation_id.clone(),
        worker_id: binding.context().worker_id.clone(),
        worker_generation: 9,
        neuron_generation: request.generation,
        receipt_digest: expected_receipt.receipt_digest,
        status: NeuronFeatureTerminalStatusV1::Succeeded,
        consumed_tokens: 4,
        diagnostic_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    expected_meter.diagnostic_digest = expected_meter.computed_digest();
    assert_eq!(port.metered_result_v1(), Some(&expected_meter));
    assert!(
        port.metered_result_v1()
            .expect("genuine meter")
            .validate_integrity()
    );
    let retained = port
        .consumed_dispatch_outcome_v1()
        .expect("one retained attempt")
        .as_ref()
        .expect("actual terminal outcome");
    assert_eq!(retained.observation.receipt, expected_receipt);
    assert_eq!(
        (
            retained.observation.observed_tokens,
            retained.observation.observed_usage_units
        ),
        (Some(4), None)
    );
    let result = port
        .take_consumed_dispatch_outcome_v1()
        .expect("move genuine evidence")
        .expect("observed terminal");
    drop(port);
    assert_eq!(result.record.binding(), &binding);
    assert_eq!(result.record.state(), NeuronFeatureStateV1::Completed);
    assert_eq!(
        result
            .record
            .terminal_receipt()
            .expect("actual retained receipt"),
        Some(expected_receipt)
    );
    assert_eq!(
        (
            result.record.observed_tokens(),
            result.record.observed_usage_units()
        ),
        (Some(4), None)
    );
    assert_eq!(
        result.witness.boundary,
        VerifiedUseBoundaryV1::DispatchEntry
    );
    result
        .witness
        .validate()
        .expect("genuine original effect witness");
    assert_eq!(
        authority.capacity().expect("no extra claim"),
        capacity_after_claim
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    let bytes = std::fs::read(&journal_path).expect("real retained WAL");
    drop(owner);
    let reopened = DurableInferenceControl::open(&journal_path, /*capacity*/ 8)
        .expect("real owner reopen, no Driver dispatch");
    assert_eq!(
        reopened
            .neuron_feature_record(request.request_id.as_str())
            .expect("retained exact record"),
        Some(&result.record)
    );
    assert_eq!(
        std::fs::read(&journal_path).expect("reopen does not rewrite WAL"),
        bytes
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        authority.capacity().expect("same original consumed nonce"),
        capacity_after_claim
    );
    Ok(())
}
