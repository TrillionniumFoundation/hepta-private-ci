#![allow(
    clippy::expect_used,
    reason = "effect identity fixtures should fail loudly"
)]

use super::*;
use std::sync::Mutex;

use codex_hepta_contracts::ProviderEffectFuture;
use pretty_assertions::assert_eq;

fn effect(run_id: &str, step_id: &str) -> AuthorizedEffectIntent {
    AuthorizedEffectIntent {
        run_id: run_id.to_string(),
        step_id: step_id.to_string(),
        attempt: 1,
        operation_id: "operation.send".to_string(),
        subject_id: "agent.1".to_string(),
        destination_id: "provider.1".to_string(),
        payload_digest: Sha256Digest::for_bytes(b"payload"),
        final_use_scope_digest: Sha256Digest::for_bytes(b"scope"),
        policy_generation: 1,
        expected_predecessor_digest: None,
        dependencies: Vec::new(),
        compensation_for: None,
    }
}

#[test]
fn provider_identity_separates_colons_in_run_and_step_ids() {
    let first = effect("a:b", "c");
    let second = effect("a", "b:c");
    first.digest().expect("valid first intent");
    second.digest().expect("valid second intent");

    let first_provider = provider_effect_intent(&first, b"payload").expect("first provider intent");
    let second_provider =
        provider_effect_intent(&second, b"payload").expect("second provider intent");
    assert_ne!(first_provider.key, second_provider.key);

    let legacy =
        ProviderEffectKey::for_logical_effect("provider.1", "taskflow:a:b:c").expect("legacy key");
    assert_ne!(first_provider.key, legacy);
    assert_ne!(second_provider.key, legacy);
}

#[test]
fn provider_identity_binds_scope_and_stays_stable_across_attempts_and_payloads() {
    let first = effect("run.1", "step.1");
    let first_provider = provider_effect_intent(&first, b"payload").expect("first provider intent");
    let mut retry = first;
    retry.attempt += 1;
    retry.payload_digest = Sha256Digest::for_bytes(b"changed payload");
    let retry_provider =
        provider_effect_intent(&retry, b"changed payload").expect("retry provider intent");
    assert_eq!(first_provider.key, retry_provider.key);
    assert_ne!(first_provider.payload_sha256, retry_provider.payload_sha256);

    retry.destination_id = "provider.2".to_string();
    let other_provider =
        provider_effect_intent(&retry, b"changed payload").expect("other provider intent");
    assert_ne!(retry_provider.key, other_provider.key);
}

#[derive(Default)]
struct LookupAdapter {
    lookups: Mutex<Vec<ProviderEffectIntent>>,
}

impl ProviderEffectAdapter for LookupAdapter {
    fn capability(&self) -> ProviderEffectIdempotencyCapability {
        ProviderEffectIdempotencyCapability::KeyAndStatusLookup
    }

    fn dispatch<'a>(
        &'a self,
        _intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectDispatch> {
        panic!("recovery must never dispatch");
    }

    fn lookup<'a>(
        &'a self,
        _key: &'a ProviderEffectKey,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        panic!("recovery must bind the durable payload");
    }

    fn lookup_for_intent<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        self.lookups.lock().expect("lookups").push(intent.clone());
        Box::pin(std::future::ready(ProviderEffectLookup::Ack(
            ProviderEffectAck::new(
                intent.key.clone(),
                intent.payload_sha256.clone(),
                Sha256Digest::for_bytes(b"provider-operation"),
                ProviderEffectAckStatus::Completed,
            ),
        )))
    }
}

#[tokio::test]
async fn recovery_uses_the_persisted_key_version_and_preserves_keyless_legacy_rows() {
    let intent = effect("a:b", "c");
    // Literal persisted identities also guard the wire format across upgrades.
    let legacy = ProviderEffectKey::parse(
        "provider-effect:v1:8b39127883e09c672b034446e2c8df69adae6179e09360a3d310a50cc0d53107",
    )
    .expect("persisted legacy key");
    let current = ProviderEffectKey::parse(
        "provider-effect:v1:37a82beba14c907b659812449690c12656265bc72307b391ec0146562dfe5f61",
    )
    .expect("persisted current key");
    assert_eq!(
        provider_effect_intent(&intent, b"payload")
            .expect("current provider intent")
            .key,
        current,
    );
    for (persisted, expected) in [
        (Some(legacy.clone()), legacy.clone()),
        (None, legacy),
        (Some(current.clone()), current),
    ] {
        let pending = AuthorizedEffectPending {
            owner_agent_id: observation_fixture_owner(),
            exact_recovery: false,
            wire_payload: None,
            provider_ack: None,
            provider_effect_key: persisted,
            run_id: intent.run_id.clone(),
            step_id: intent.step_id.clone(),
            attempt: 1,
            intent_digest: intent.digest().expect("intent digest"),
            payload_digest: intent.payload_digest.clone(),
            binding_digest: Sha256Digest::for_bytes(b"binding"),
            destination_id: intent.destination_id.clone(),
            authority_epoch: 1,
            grant_id: "grant.1".to_string(),
            started_at_ms: 10,
        };
        let driver = ProviderEffectTaskFlowDriver::new(
            intent.destination_id.clone(),
            LookupAdapter::default(),
        )
        .expect("driver");
        let ack = ProviderEffectAck::new(
            expected.clone(),
            intent.payload_digest.clone(),
            Sha256Digest::for_bytes(b"provider-operation"),
            ProviderEffectAckStatus::Completed,
        );
        assert_eq!(
            driver.lookup(&pending).await,
            AuthorizedProviderEffectLookup::Observed(AuthorizedEffectProviderReceipt {
                provider_ack: None,
                outcome: AuthorizedEffectOutcome::Succeeded,
                receipt_digest: provider_ack_digest(&ack),
            })
        );
        assert_eq!(
            *driver.adapter().lookups.lock().expect("lookups"),
            vec![ProviderEffectIntent::new(
                expected,
                intent.payload_digest.clone(),
            )]
        );

        let mut wrong = pending;
        wrong.provider_effect_key = Some(
            ProviderEffectKey::for_taskflow_step("provider.1", "different-run", "c")
                .expect("unrelated key"),
        );
        assert_eq!(
            driver.lookup(&wrong).await,
            AuthorizedProviderEffectLookup::Unresolved,
        );
        assert_eq!(driver.adapter().lookups.lock().expect("lookups").len(), 1);
    }
}

// Driver-only observations carry an explicit fixture identity, not authority.
fn observation_fixture_owner() -> codex_hepta_contracts::AgentId {
    codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")
        .expect("observation fixture owner")
}
