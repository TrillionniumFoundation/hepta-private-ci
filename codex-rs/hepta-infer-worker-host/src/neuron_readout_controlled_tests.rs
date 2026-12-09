use std::sync::Arc;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::FinalUseError;
use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;

use super::*;

#[path = "neuron_readout_controlled_test_support.rs"]
mod controlled_support;
#[path = "neuron_readout_test_support.rs"]
mod support;
use controlled_support::ControlledFixture;
use support::Fixture;
use support::Observation;
use support::Q;
use support::digest;
use support::id;

#[test]
fn controlled_reconstruction_uses_actual_kernel_and_original_cold_metrics() {
    let f = ControlledFixture::new();
    let envelope = f.envelope();
    let mut worker = f.base.worker();
    let (mut model, calls) = f.base.model(Observation::Success);
    let output = model
        .execute_controlled(
            &mut worker,
            f.base.now,
            &f.base.plan,
            &envelope,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("real controlled numerical result");
    verify_neuron_feature_receipt_v1(&f.base.request(), &output.feature_receipt)
        .expect("actual feature binding");
    assert_eq!(
        output.feature_receipt.drive_q24,
        vec![Q, -Q, Q / 2, 2 * Q, -Q]
    );
    assert_eq!(
        output.feature_receipt.prediction_q24,
        vec![Q / 2, Q / 2, Q / 2, 0, -Q / 4]
    );
    assert_eq!(
        output.execution.results[0].prediction_q24,
        output.feature_receipt.prediction_q24
    );
    assert_eq!(output.execution.metric_sequence, 2);
    assert_eq!(worker.metrics.recorded_sequence(), 2);
    assert_eq!(f.base.authority.capacity().unwrap().used_nonces, 1);
    assert_eq!(calls.get(), (1, 1));
    assert!(!output.feature_receipt.authority.grants_any());
    assert!(!output.execution.authority.grants_any());
    drop(worker);
    drop(model);
    // Fresh metrics file handle/model in the same process; the contracts suite
    // independently reopens all authority/frontier files, not this shared Arc.
    let mut reopened = f.base.worker();
    let (mut cold_model, cold_calls) = f.base.model(Observation::Success);
    assert_eq!(
        cold_model.execute_controlled(
            &mut reopened,
            f.base.now,
            &f.base.plan,
            &envelope,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    );
    assert_eq!(cold_calls.get(), (0, 0));
    assert_eq!(reopened.metrics.recorded_sequence(), 2);
}

#[test]
fn forged_stale_and_revoked_controls_have_no_intent_or_model_call() {
    for case in 0..5 {
        let f = ControlledFixture::new();
        let mut envelope = f.envelope();
        match case {
            0 => envelope.approval.signature[0] ^= 1,
            1 => envelope.revocation_feed.signature[0] ^= 1,
            2 => f
                .clock
                .set(envelope.revocation_feed.update.expires_at_unix_ms),
            3 => {
                let mut head = envelope.revocation_feed.update.head.clone();
                head.revision += 1;
                head.revoked_grant_ids
                    .insert(envelope.grant.grant.grant_id.clone());
                let feed = f.feed(head, f.base.now + 20_000);
                f.base
                    .authority
                    .refresh_controlled_revocations(&feed)
                    .unwrap();
                envelope.revocation_feed = feed;
            }
            4 => envelope.approval.approval.grant_id = "unrelated-grant".into(),
            _ => unreachable!(),
        }
        let mut worker = f.base.worker();
        let (mut model, calls) = f.base.model(Observation::Success);
        assert!(
            matches!(
                model.execute_controlled(
                    &mut worker,
                    f.base.now,
                    &f.base.plan,
                    &envelope,
                    NeuronHostResourceSampleV1::default(),
                ),
                Err(NeuronMicrobatchErrorV1::FinalUse(_))
            ),
            "case {case}"
        );
        assert_eq!(calls.get(), (0, 0));
        assert_eq!(worker.metrics.recorded_sequence(), 0);
        assert_eq!(f.base.authority.capacity().unwrap().used_nonces, 0);
    }
}

#[test]
fn worker_modes_do_not_downgrade_or_upgrade_owner_trust() {
    let f = ControlledFixture::new();
    let envelope = f.envelope();
    let mut worker = f.base.worker();
    let (mut model, calls) = f.base.model(Observation::Success);
    assert_eq!(
        model.execute_authorized(
            &mut worker,
            f.base.now,
            &f.base.plan,
            &envelope.grant,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::FinalUse(
            FinalUseError::ControlRequired
        ))
    );
    assert_eq!(calls.get(), (0, 0));
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    assert_eq!(f.base.authority.capacity().unwrap().used_nonces, 0);

    let legacy = Fixture::new();
    let mut legacy_worker = legacy.worker();
    let (mut legacy_model, legacy_calls) = legacy.model(Observation::Success);
    let mut rebound = envelope.clone();
    rebound.grant = legacy.signed(&legacy.plan);
    assert_eq!(
        legacy_model.execute_controlled(
            &mut legacy_worker,
            legacy.now,
            &legacy.plan,
            &rebound,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::FinalUse(
            FinalUseError::ControlProfileMismatch
        ))
    );
    assert_eq!(legacy_calls.get(), (0, 0));
    assert_eq!(legacy_worker.metrics.recorded_sequence(), 0);
    assert_eq!(legacy.authority.capacity().unwrap().used_nonces, 0);

    model
        .execute_controlled(
            &mut worker,
            f.base.now,
            &f.base.plan,
            &envelope,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("explicit correct mode can still use an unclaimed grant");
    assert_eq!(calls.get(), (1, 1));
}

#[test]
fn feed_expiry_during_owner_cas_burns_nonce_without_worker_intent() {
    let f = ControlledFixture::new();
    let envelope = f.envelope();
    f.frontier.expire_after_cas.store(
        envelope.revocation_feed.update.expires_at_unix_ms,
        Ordering::SeqCst,
    );
    let mut worker = f.base.worker();
    let (mut model, calls) = f.base.model(Observation::Success);
    assert_eq!(
        model.execute_controlled(
            &mut worker,
            f.base.now,
            &f.base.plan,
            &envelope,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::FinalUse(
            FinalUseError::StaleControlEvidence
        ))
    );
    assert_eq!(f.base.authority.capacity().unwrap().used_nonces, 1);
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    assert_eq!(calls.get(), (0, 0));
    let mut refreshed = envelope.clone();
    refreshed.revocation_feed = f.feed(envelope.revocation_feed.update.head, f.base.now + 25_000);
    assert_eq!(
        model.execute_controlled(
            &mut worker,
            f.base.now,
            &f.base.plan,
            &refreshed,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::FinalUse(
            FinalUseError::AlreadyClaimed
        ))
    );
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    assert_eq!(calls.get(), (0, 0));
}

#[test]
fn controlled_observer_failure_retains_original_uncertain_intent_and_replay_fence() {
    for observation in [Observation::Unavailable, Observation::WrongRuntime] {
        let f = ControlledFixture::new();
        let envelope = f.envelope();
        let mut worker = f.base.worker();
        let (mut model, calls) = f.base.model(observation);
        assert_eq!(
            model.execute_controlled(
                &mut worker,
                f.base.now,
                &f.base.plan,
                &envelope,
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::BackendRejected)
        );
        assert_eq!(calls.get(), (1, 1));
        assert_eq!(worker.metrics.recorded_sequence(), 1);
        assert_eq!(f.base.authority.capacity().unwrap().used_nonces, 1);
        assert!(worker.poisoned);
        drop(worker);
        drop(model);
        let mut reopened = f.base.worker();
        let (mut cold_model, cold_calls) = f.base.model(Observation::Success);
        assert_eq!(
            cold_model.execute_controlled(
                &mut reopened,
                f.base.now,
                &f.base.plan,
                &envelope,
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::PlanReplayed)
        );
        assert_eq!(cold_calls.get(), (0, 0));
        assert_eq!(reopened.metrics.recorded_sequence(), 1);
    }
}

#[test]
fn controlled_envelope_cannot_authorize_a_different_source_subject_or_vector() {
    let f = ControlledFixture::new();
    let envelope = f.envelope();
    let mut worker = f.base.worker();
    let (mut model, calls) = f.base.model(Observation::Success);
    for case in 0..3 {
        let mut identity = f.base.plan.snapshot.identity().clone();
        let mut features = f.base.plan.snapshot.features_q24().to_vec();
        match case {
            0 => identity.source_digest = digest("unapproved-source"),
            1 => identity.subject_id = id("unapproved-subject"),
            2 => features[0] += 1,
            _ => unreachable!(),
        }
        let plan = NeuronMicrobatchPlanV1::freeze(
            f.base.plan.worker_id.clone(),
            Arc::new(NeuronFrozenFeatureV1::freeze(identity, features).unwrap()),
            f.base.plan.deadline_unix_ms,
            f.base.plan.heads.clone(),
        )
        .unwrap();
        assert_eq!(
            model.execute_controlled(
                &mut worker,
                f.base.now,
                &plan,
                &envelope,
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::FinalUse(
                FinalUseError::BindingMismatch
            ))
        );
    }
    assert_eq!(calls.get(), (0, 0));
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    assert_eq!(f.base.authority.capacity().unwrap().used_nonces, 0);
}

#[cfg(target_os = "linux")]
#[path = "neuron_envelope_delivery_tests.rs"]
mod envelope_delivery_tests;

#[cfg(target_os = "linux")]
#[path = "neuron_direct_process_tests.rs"]
mod direct_process_tests;

/// Holds the original controlled fixture and its external frontier for the
/// lifetime of a registered reconstruction qualification. Both plans use the
/// same authority and the same independently pinned synthetic role keys.
pub(in crate::neuron_microbatch) struct ControlledPlanFixture(ControlledFixture);

impl ControlledPlanFixture {
    pub(in crate::neuron_microbatch) fn new() -> Self {
        Self(ControlledFixture::with_system_clock())
    }

    pub(in crate::neuron_microbatch) fn authority(
        &self,
    ) -> codex_hepta_contracts::FinalUseAuthority {
        self.0.base.authority.clone()
    }

    pub(in crate::neuron_microbatch) fn into_cold(self) -> Self {
        Self(self.0.into_cold())
    }

    pub(in crate::neuron_microbatch) fn now(&self) -> u64 {
        codex_hepta_contracts::AuthorityClock::now_unix_ms(self.0.clock.as_ref())
            .expect("current trusted fixture wall time")
    }

    pub(in crate::neuron_microbatch) fn approve_plan(
        &self,
        plan: &NeuronMicrobatchPlanV1,
        grant_id: &str,
        nonce: [u8; 32],
    ) -> codex_hepta_contracts::FinalUseControlEnvelopeV1 {
        let issued_now = self.now();
        self.0.approve_at(
            self.0.base.signed_for(plan, grant_id, nonce, issued_now),
            issued_now,
        )
    }
}
