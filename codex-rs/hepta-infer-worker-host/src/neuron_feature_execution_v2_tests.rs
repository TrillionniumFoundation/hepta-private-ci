use super::*;

use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;
use codex_hepta_neuron::NeuronRecordedExecutionV1;

fn feature_plan(deadline_unix_ms: u64) -> NeuronFeaturePlanV2 {
    let source = snapshot();
    let request = NeuronFeatureRequestV1 {
        request_id: id("feature.request"),
        generation: generation(),
        model_id: id("feature.model"),
        encoder_digest: source.identity().encoder_digest,
        head_digest: Digest32::of_bytes(b"feature-head"),
        weights_digest: Digest32::of_bytes(b"feature-weights"),
        input_digest: Digest32::of_bytes(b"feature-input"),
        feature_vector_q24: source.features_q24().to_vec(),
        expected_output_width: 3,
    };
    let runtime = NeuronModelRuntimeTupleV1 {
        model_id: request.model_id.clone(),
        model_manifest_digest: Digest32::of_bytes(b"feature-manifest"),
        weights_digest: request.weights_digest,
        tokenizer_digest: Digest32::of_bytes(b"model-tokenizer"),
        preprocessor_digest: Digest32::of_bytes(b"model-preprocessor"),
        quantization_digest: Digest32::of_bytes(b"model-quantization"),
        runtime_digest: Digest32::of_bytes(b"model-runtime"),
        device_digest: Digest32::of_bytes(b"model-device"),
    };
    NeuronFeaturePlanV2::freeze(
        id("worker.1"),
        source,
        deadline_unix_ms,
        id("feature.reservation"),
        request,
        runtime,
    )
    .expect("complete feature plan")
}

fn feature_receipt(
    plan: &NeuronFeaturePlanV2,
    status: NeuronFeatureTerminalStatusV1,
) -> NeuronFeatureReceiptV1 {
    let request = plan.request();
    let (drive_q24, prediction_q24) = if status == NeuronFeatureTerminalStatusV1::Succeeded {
        (
            request
                .feature_vector_q24
                .iter()
                .map(|value| value * 2)
                .collect(),
            vec![0; request.expected_output_width],
        )
    } else {
        (Vec::new(), Vec::new())
    };
    build_neuron_feature_receipt_v1(
        request,
        plan.runtime().clone(),
        NeuronFeatureObservationV1 {
            encoder_digest: request.encoder_digest,
            head_digest: request.head_digest,
            drive_q24,
            prediction_q24,
            observed_memory_bytes: 4096,
            transient_allocation_bytes: 64,
            queue_age_micros: 3,
            latency_micros: 17,
            status,
        },
    )
    .expect("bounded Q24 fixture receipt")
}

fn feature_authority() -> (tempfile::TempDir, FinalUseAuthority) {
    let root = tempfile::tempdir().expect("authority directory");
    let signing = SigningKey::from_bytes(&[41_u8; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        &root.path().join("authority"),
        "neuron.feature.issuer".to_owned(),
        signing.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .expect("feature verifier");
    (root, authority)
}

fn feature_grant(binding: FinalUseBinding, now: u64) -> SignedFinalUseGrant {
    let signing = SigningKey::from_bytes(&[41_u8; 32]);
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "neuron.feature.issuer".into(),
        authority_epoch: 1,
        grant_id: "neuron.feature.once".into(),
        nonce: [42; 32],
        binding,
        not_before_unix_ms: now.saturating_sub(1_000),
        expires_at_unix_ms: now + 30_000,
    };
    SignedFinalUseGrant {
        signature: signing
            .sign(&grant.signing_bytes().expect("bytes"))
            .to_bytes()
            .to_vec(),
        grant,
    }
}

struct FeatureBackend {
    response: Result<NeuronFeatureReceiptV1, NeuronMicrobatchErrorV1>,
    seen: Vec<(NeuronFeatureRequestV1, NeuronModelRuntimeTupleV1)>,
}

impl NeuronFeatureBackendV2 for FeatureBackend {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        runtime: &NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronMicrobatchErrorV1> {
        self.seen.push((request.clone(), runtime.clone()));
        self.response.clone()
    }
}

#[test]
fn typed_feature_execution_retains_complete_receipt_and_never_replays_after_reopen() {
    let (_root, authority) = feature_authority();
    let fixture = Fixture::new();
    let now = system_unix_ms().expect("clock");
    let plan = feature_plan(now + 60_000);
    let receipt = feature_receipt(&plan, NeuronFeatureTerminalStatusV1::Succeeded);
    let signed = feature_grant(plan.final_use_binding(), now);
    let mut backend = FeatureBackend {
        response: Ok(receipt.clone()),
        seen: Vec::new(),
    };
    let mut worker = make_authorized_worker(&fixture, &authority);
    let result = worker
        .run_feature_authorized(
            now,
            &plan,
            &signed,
            &mut backend,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("authorized V2 feature");
    assert_eq!(
        backend.seen,
        vec![(plan.request().clone(), plan.runtime().clone())]
    );
    assert_eq!(result.feature_receipt, receipt);
    assert_eq!(
        result.execution.results,
        vec![NeuronBatchHeadResultV1 {
            request_id: plan.request().request_id.clone(),
            head_digest: plan.request().head_digest,
            drive_q24: vec![22, 44, 66],
            prediction_q24: vec![0; 3],
            elapsed_micros: 17,
        }]
    );
    assert_eq!(result.execution.plan_digest, plan.digest());
    assert_eq!(result.execution.metric_sequence, 2);
    assert!(!result.execution.authority.grants_any());
    assert_eq!(
        worker
            .metrics
            .recorded_execution(plan.digest())
            .expect("completion"),
        Some(NeuronRecordedExecutionV1 {
            execution_digest: result.execution.execution_digest,
            after_dispatch_intent: true,
        })
    );
    assert_eq!(
        worker.run_feature_authorized(
            now,
            &plan,
            &signed,
            &mut backend,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    );
    drop(worker);
    let mut reopened = make_authorized_worker(&fixture, &authority);
    assert_eq!(
        reopened.run_feature_authorized(
            now,
            &plan,
            &signed,
            &mut backend,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    );
    assert_eq!(backend.seen.len(), 1);
    assert_eq!(reopened.metrics.recorded_sequence(), 2);
}

#[test]
fn typed_feature_execution_rejects_v1_and_changed_v2_grants_before_backend() {
    let (_root, authority) = feature_authority();
    let fixture = Fixture::new();
    let now = system_unix_ms().expect("clock");
    let plan = feature_plan(now + 60_000);
    let legacy = NeuronMicrobatchPlanV1::freeze(
        id("worker.1"),
        snapshot(),
        now + 60_000,
        vec![NeuronBatchHeadV1 {
            request_id: plan.request().request_id.clone(),
            reservation_id: id("feature.reservation"),
            head_digest: plan.request().head_digest,
            expected_width: plan.request().expected_output_width,
        }],
    )
    .expect("same-shaped legacy plan");
    let mut changed = plan.runtime().clone();
    changed.device_digest = Digest32::of_bytes(b"other-device");
    let changed = NeuronFeaturePlanV2::freeze(
        id("worker.1"),
        snapshot(),
        now + 60_000,
        id("feature.reservation"),
        plan.request().clone(),
        changed,
    )
    .expect("another complete runtime");
    let mut backend = FeatureBackend {
        response: Ok(feature_receipt(&plan, NeuronFeatureTerminalStatusV1::Succeeded)),
        seen: Vec::new(),
    };
    let mut worker = make_authorized_worker(&fixture, &authority);
    for binding in [legacy.final_use_binding(), changed.final_use_binding()] {
        assert!(matches!(
            worker.run_feature_authorized(
                now,
                &plan,
                &feature_grant(binding, now),
                &mut backend,
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::FinalUse(_))
        ));
    }
    assert!(backend.seen.is_empty());
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    assert!(worker.attempted.is_empty());
    assert!(!worker.poisoned);
    worker
        .run_feature_authorized(
            now,
            &plan,
            &feature_grant(plan.final_use_binding(), now),
            &mut backend,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("rejected bindings did not consume the valid claim");
    assert_eq!(backend.seen.len(), 1);
}

#[test]
fn typed_feature_invalid_runtime_or_output_leaves_only_intent() {
    let now = system_unix_ms().expect("clock");
    let plan = feature_plan(now + 60_000);
    let mut changed = plan.runtime().clone();
    changed.preprocessor_digest = Digest32::of_bytes(b"other-preprocessor");
    let changed = NeuronFeaturePlanV2::freeze(
        id("worker.1"),
        snapshot(),
        now + 60_000,
        id("feature.reservation"),
        plan.request().clone(),
        changed,
    )
    .expect("well-formed other runtime");
    let drift = feature_receipt(&changed, NeuronFeatureTerminalStatusV1::Succeeded);
    // It is a valid V1 receipt for this request, but not for its selected V2 runtime.
    verify_neuron_feature_receipt_v1(plan.request(), &drift).expect("valid other runtime");
    let mut corrupt = feature_receipt(&plan, NeuronFeatureTerminalStatusV1::Succeeded);
    corrupt.drive_q24[0] += 1;
    let mut oversized = feature_receipt(&plan, NeuronFeatureTerminalStatusV1::Succeeded);
    oversized.prediction_q24.push(0);
    for receipt in [drift, corrupt, oversized] {
        let (_root, authority) = feature_authority();
        let fixture = Fixture::new();
        let signed = feature_grant(plan.final_use_binding(), now);
        let mut backend = FeatureBackend {
            response: Ok(receipt),
            seen: Vec::new(),
        };
        let mut worker = make_authorized_worker(&fixture, &authority);
        assert_eq!(
            worker.run_feature_authorized(
                now,
                &plan,
                &signed,
                &mut backend,
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::BackendOutputMismatch)
        );
        assert_eq!(backend.seen.len(), 1);
        assert!(worker.poisoned);
        assert_eq!(worker.metrics.recorded_sequence(), 1);
        assert_eq!(worker.metrics.completed_execution_count(), 0);
        drop(worker);
        let mut reopened = make_authorized_worker(&fixture, &authority);
        assert!(reopened.metrics.contains_recorded_plan(plan.digest()));
        assert_eq!(
            reopened
                .metrics
                .recorded_execution(plan.digest())
                .expect("intent"),
            None
        );
        assert_eq!(
            reopened.run_feature_authorized(
                now,
                &plan,
                &signed,
                &mut backend,
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::PlanReplayed)
        );
        assert_eq!(backend.seen.len(), 1);
    }
}

#[test]
fn typed_feature_non_success_or_unknown_backend_never_acknowledges_or_replays() {
    let now = system_unix_ms().expect("clock");
    let plan = feature_plan(now + 60_000);
    let replies = [
        Ok(feature_receipt(&plan, NeuronFeatureTerminalStatusV1::Failed)),
        Ok(feature_receipt(
            &plan,
            NeuronFeatureTerminalStatusV1::Cancelled,
        )),
        Ok(feature_receipt(
            &plan,
            NeuronFeatureTerminalStatusV1::Indeterminate,
        )),
        Err(NeuronMicrobatchErrorV1::BackendRejected),
    ];
    for response in replies {
        let (_root, authority) = feature_authority();
        let fixture = Fixture::new();
        let signed = feature_grant(plan.final_use_binding(), now);
        let mut backend = FeatureBackend {
            response,
            seen: Vec::new(),
        };
        let mut worker = make_authorized_worker(&fixture, &authority);
        assert_eq!(
            worker.run_feature_authorized(
                now,
                &plan,
                &signed,
                &mut backend,
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::BackendRejected)
        );
        assert!(worker.poisoned);
        assert_eq!(worker.metrics.recorded_sequence(), 1);
        assert_eq!(worker.metrics.completed_execution_count(), 0);
        drop(worker);
        let mut reopened = make_authorized_worker(&fixture, &authority);
        assert_eq!(
            reopened.run_feature_authorized(
                now,
                &plan,
                &signed,
                &mut backend,
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::PlanReplayed)
        );
        assert_eq!(backend.seen.len(), 1);
    }
}

#[test]
fn typed_feature_missing_authority_and_expired_plan_do_not_dispatch_or_record() {
    let (_root, authority) = feature_authority();
    let fixture = Fixture::new();
    let now = system_unix_ms().expect("clock");
    let plan = feature_plan(now + 60_000);
    let signed = feature_grant(plan.final_use_binding(), now);
    let mut backend = FeatureBackend {
        response: Ok(feature_receipt(&plan, NeuronFeatureTerminalStatusV1::Succeeded)),
        seen: Vec::new(),
    };
    let mut worker = make_worker(&fixture);
    assert_eq!(
        worker.run_feature_authorized(
            now,
            &plan,
            &signed,
            &mut backend,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::MissingAuthority)
    );
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    drop(worker);
    let mut worker = make_authorized_worker(&fixture, &authority);
    let expired = feature_plan(now);
    assert_eq!(
        worker.run_feature_authorized(
            now,
            &expired,
            &signed,
            &mut backend,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::DeadlineExpired)
    );
    assert!(backend.seen.is_empty());
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    assert!(worker.attempted.is_empty());
    assert!(!worker.poisoned);
}
