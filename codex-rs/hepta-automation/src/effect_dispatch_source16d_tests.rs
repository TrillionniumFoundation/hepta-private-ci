//! Original exact-packet recovery under current owner/projection barriers.
use super::*;

#[tokio::test]
async fn indeterminate_provider_evidence_reconciles_after_reopen_without_redispatch() {
    let intent = Sha256Digest::for_bytes(b"effect-intent");
    let wire_payload = b"effect-payload";
    let payload = Sha256Digest::for_bytes(wire_payload);
    let (_temp, layout, store, fence) = super::tests::prepared_store(&intent, &payload).await;
    let provider_effect_key =
        ProviderEffectKey::for_operation("provider:test", "effect-run", "work")
            .expect("provider effect key");
    let binding = Sha256Digest::for_bytes(b"effect-binding");
    let nonce = Sha256Digest::for_bytes(b"effect-nonce");
    let started = store
        .begin_effect_dispatch_attempt_with_retained_wire(
            "effect-run",
            "work",
            1,
            &intent,
            &payload,
            Some(&provider_effect_key),
            &binding,
            "provider:test",
            7,
            "grant-1",
            &nonce,
            "record-effect",
            &fence,
            21,
            Some(wire_payload),
        )
        .await
        .expect("begin attempt");
    assert!(matches!(started, EffectDispatchStart::Inserted(_)));

    let unknown = Sha256Digest::for_bytes(b"provider-unknown");
    let first = store
        .record_effect_dispatch_observation(
            "effect-run",
            "work",
            1,
            EffectDispatchObservationKind::Indeterminate,
            &unknown,
            22,
        )
        .await
        .expect("record indeterminate");
    assert_eq!(
        first.observation.as_ref().map(|value| value.kind),
        Some(EffectDispatchObservationKind::Indeterminate)
    );
    assert_eq!(
        store
            .pending_effect_dispatch_attempts(10)
            .await
            .expect("pending")
            .len(),
        1
    );

    store.close().await;
    let reopened = AutomationStore::open(&layout).await.expect("reopen store");
    let pending = reopened
        .pending_effect_dispatch_attempts(10)
        .await
        .expect("pending after reopen");
    assert_eq!(pending.len(), 1);
    assert_eq!(pending[0].grant_id, "grant-1");
    assert_eq!(
        pending[0].provider_effect_key.as_ref(),
        Some(&provider_effect_key)
    );
    assert_eq!(
        reopened
            .authorized_taskflow_effect_wire_payload(&pending[0].clone().into())
            .await
            .expect("original packet")
            .as_deref(),
        Some(wire_payload.as_slice())
    );

    let terminal = Sha256Digest::for_bytes(b"provider-terminal");
    let settled = reopened
        .record_effect_dispatch_observation(
            "effect-run",
            "work",
            1,
            EffectDispatchObservationKind::Succeeded,
            &terminal,
            30,
        )
        .await
        .expect("terminal reconciliation");
    assert_eq!(
        settled.observation.as_ref().map(|value| value.kind),
        Some(EffectDispatchObservationKind::Succeeded)
    );
    assert_eq!(
        settled
            .observation
            .as_ref()
            .map(|value| value.evidence_digest.clone()),
        Some(terminal.clone())
    );
    assert_eq!(
        reopened
            .pending_effect_dispatch_attempts(10)
            .await
            .expect("terminal still needs both projections")
            .len(),
        1,
    );
    reopened
        .settle_authorized_taskflow_effect_observation("effect-run", "work", 1, &fence)
        .await
        .expect("settle exact durable evidence")
        .expect("settled provider observation");
    assert!(
        reopened
            .pending_effect_dispatch_attempts(10)
            .await
            .expect("no pending after terminal")
            .is_empty()
    );

    let replay = reopened
        .record_effect_dispatch_observation(
            "effect-run",
            "work",
            1,
            EffectDispatchObservationKind::Succeeded,
            &terminal,
            31,
        )
        .await
        .expect("terminal replay");
    assert_eq!(replay.observation, settled.observation);
    assert!(matches!(
        reopened
            .record_effect_dispatch_observation(
                "effect-run",
                "work",
                1,
                EffectDispatchObservationKind::Failed,
                &Sha256Digest::for_bytes(b"different-terminal"),
                32,
            )
            .await,
        Err(TaskFlowError::Conflict(_))
    ));
    reopened.close().await;
}
