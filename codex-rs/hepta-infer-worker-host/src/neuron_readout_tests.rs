use std::collections::BTreeSet;
use std::sync::Arc;

use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;
use codex_hepta_types::Generation;

use super::*;

#[path = "neuron_readout_test_support.rs"]
mod support;
use support::Fixture;
use support::Observation;
use support::Q;
use support::digest;
use support::id;

#[test]
fn actual_signed_reconstruction_receipt_and_cold_replay() {
    let fixture = Fixture::new();
    let signed = fixture.signed(&fixture.plan);
    let mut worker = fixture.worker();
    let (mut model, calls) = fixture.model(Observation::Success);
    let result = model
        .execute_authorized(
            &mut worker,
            fixture.now,
            &fixture.plan,
            &signed,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("real numerical execution and durable terminal");
    let request = fixture.request();
    verify_neuron_feature_receipt_v1(&request, &result.feature_receipt)
        .expect("exact input/runtime/output receipt");
    assert_eq!(
        result.feature_receipt.status,
        NeuronFeatureTerminalStatusV1::Succeeded
    );
    assert_eq!(
        result.feature_receipt.drive_q24,
        vec![Q, -Q, Q / 2, 2 * Q, -Q]
    );
    assert_eq!(
        result.feature_receipt.prediction_q24,
        vec![Q / 2, Q / 2, Q / 2, 0, -Q / 4]
    );
    assert_eq!(
        result.execution.results,
        vec![NeuronBatchHeadResultV1 {
            request_id: request.request_id,
            head_digest: request.head_digest,
            drive_q24: result.feature_receipt.drive_q24.clone(),
            prediction_q24: result.feature_receipt.prediction_q24.clone(),
            elapsed_micros: result.feature_receipt.latency_micros,
        }]
    );
    assert_eq!(calls.get(), (1, 1));
    assert_eq!(result.execution.metric_sequence, 2);
    assert_eq!(worker.metrics.recorded_sequence(), 2);
    assert!(!result.feature_receipt.authority.grants_any());
    assert!(!result.execution.authority.grants_any());
    drop(worker);
    drop(model);
    let mut reopened = fixture.worker();
    let (mut cold_model, cold_calls) = fixture.model(Observation::Success);
    assert_eq!(
        cold_model.execute_authorized(
            &mut reopened,
            fixture.now,
            &fixture.plan,
            &signed,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    );
    assert_eq!(cold_calls.get(), (0, 0));
    assert_eq!(reopened.metrics.recorded_sequence(), 2);
}

#[test]
fn invalid_model_or_snapshot_binding_rejects_before_intent() {
    let fixture = Fixture::new();
    let mut worker = fixture.worker();
    let (mut model, calls) = fixture.model(Observation::Success);
    for case in 0..8 {
        let mut identity = fixture.plan.snapshot.identity().clone();
        let mut features = fixture.plan.snapshot.features_q24().to_vec();
        let mut heads = fixture.plan.heads.clone();
        match case {
            0 => identity.generation = Generation::new(2).expect("generation"),
            1 => identity.encoder_digest = digest("different-encoder"),
            2 => identity.tokenizer_digest = digest("different-tokenizer"),
            3 => identity.normalizer_digest = digest("different-normalizer"),
            4 => heads[0].head_digest = digest("different-weights"),
            5 => heads[0].expected_width = 6,
            6 => {
                features.pop();
            }
            7 => {
                let mut second = heads[0].clone();
                second.request_id = id("second-request");
                second.reservation_id = id("second-reservation");
                heads.push(second);
            }
            _ => unreachable!(),
        }
        let plan = NeuronMicrobatchPlanV1::freeze(
            fixture.plan.worker_id.clone(),
            Arc::new(
                NeuronFrozenFeatureV1::freeze(identity, features).expect("well-formed snapshot"),
            ),
            fixture.plan.deadline_unix_ms,
            heads,
        )
        .expect("well-formed but incompatible plan");
        assert_eq!(
            model.execute_authorized(
                &mut worker,
                fixture.now,
                &plan,
                &fixture.signed(&plan),
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::InvalidPlan),
            "case {case}"
        );
    }
    assert_eq!(calls.get(), (0, 0));
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    model
        .execute_authorized(
            &mut worker,
            fixture.now,
            &fixture.plan,
            &fixture.signed(&fixture.plan),
            NeuronHostResourceSampleV1::default(),
        )
        .expect("invalid plans consumed neither claim nor journal capacity");
    assert_eq!(calls.get(), (1, 1));
}

#[test]
fn mismatched_final_use_does_not_invoke_model() {
    let fixture = Fixture::new();
    let signed = fixture.signed(&fixture.plan);
    let mut worker = fixture.worker();
    let (mut model, calls) = fixture.model(Observation::Success);
    for case in 0..3 {
        let mut identity = fixture.plan.snapshot.identity().clone();
        let mut features = fixture.plan.snapshot.features_q24().to_vec();
        match case {
            0 => identity.source_digest = digest("other-complete-input"),
            1 => identity.subject_id = id("other-subject"),
            2 => features[0] += 1,
            _ => unreachable!(),
        }
        let plan = NeuronMicrobatchPlanV1::freeze(
            fixture.plan.worker_id.clone(),
            Arc::new(NeuronFrozenFeatureV1::freeze(identity, features).expect("snapshot")),
            fixture.plan.deadline_unix_ms,
            fixture.plan.heads.clone(),
        )
        .expect("changed plan");
        assert!(matches!(
            model.execute_authorized(
                &mut worker,
                fixture.now,
                &plan,
                &signed,
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::FinalUse(_))
        ));
    }
    assert_eq!(calls.get(), (0, 0));
    assert_eq!(worker.metrics.recorded_sequence(), 0);
}

#[test]
fn revoked_final_use_does_not_invoke_model() {
    let fixture = Fixture::new();
    let signed = fixture.signed(&fixture.plan);
    fixture
        .authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 1,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
        })
        .expect("actual revocation frontier");
    let mut worker = fixture.worker();
    let (mut model, calls) = fixture.model(Observation::Success);
    assert!(matches!(
        model.execute_authorized(
            &mut worker,
            fixture.now,
            &fixture.plan,
            &signed,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::FinalUse(_))
    ));
    assert_eq!(calls.get(), (0, 0));
    assert_eq!(worker.metrics.recorded_sequence(), 0);
}

#[test]
fn observer_failure_retains_original_intent_and_cold_replay_fence() {
    let fixture = Fixture::new();
    let signed = fixture.signed(&fixture.plan);
    let mut worker = fixture.worker();
    let (mut model, calls) = fixture.model(Observation::Unavailable);
    assert_eq!(
        model.execute_authorized(
            &mut worker,
            fixture.now,
            &fixture.plan,
            &signed,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::BackendRejected)
    );
    assert_eq!(calls.get(), (1, 1));
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    assert!(worker.poisoned);
    drop(worker);
    drop(model);
    let mut reopened = fixture.worker();
    let (mut cold_model, cold_calls) = fixture.model(Observation::Success);
    assert_eq!(
        cold_model.execute_authorized(
            &mut reopened,
            fixture.now,
            &fixture.plan,
            &signed,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    );
    assert_eq!(cold_calls.get(), (0, 0));
    assert_eq!(reopened.metrics.recorded_sequence(), 1);
}

#[test]
fn observed_runtime_mismatch_never_returns_success_receipt() {
    let fixture = Fixture::new();
    let mut worker = fixture.worker();
    let (mut model, calls) = fixture.model(Observation::WrongRuntime);
    assert_eq!(
        model.execute_authorized(
            &mut worker,
            fixture.now,
            &fixture.plan,
            &fixture.signed(&fixture.plan),
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::BackendRejected)
    );
    assert_eq!(calls.get(), (1, 1));
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    assert!(worker.poisoned);
}

#[path = "neuron_readout_registered_tests.rs"]
mod registered;
