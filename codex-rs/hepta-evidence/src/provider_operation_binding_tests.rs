use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn uncertainty_preserves_operation_identity_and_same_operation_completion() {
    let temp = TempDir::new().expect("temp dir");
    let sqlite = sqlite_config(&temp);
    let store = HeptaEvidenceStore::open(&sqlite)
        .await
        .expect("open evidence");
    let intent = effect_intent(b"stable operation identity");
    store
        .append_provider_effect_intent(&intent)
        .await
        .expect("intent");
    let accepted = ProviderEffectAck::new(
        intent.key.clone(),
        intent.payload_sha256.clone(),
        Sha256Digest::for_bytes(b"original operation"),
        ProviderEffectAckStatus::Accepted,
    );
    store
        .append_provider_effect_ack(&accepted)
        .await
        .expect("accepted");
    store
        .mark_provider_effect_indeterminate(&intent.key, "status_pending")
        .await
        .expect("uncertainty");
    let before = store
        .get_provider_effect(&intent.key)
        .await
        .expect("read before")
        .expect("effect");
    assert_eq!(before.state(), ProviderEffectState::Indeterminate);
    assert_eq!(before.acknowledgements.len(), 1);
    assert_eq!(before.uncertainties.len(), 1);

    let substituted = ProviderEffectStatusObservation::new(
        intent.key.clone(),
        intent.payload_sha256.clone(),
        Sha256Digest::for_bytes(b"another operation"),
        ProviderEffectAckStatus::Completed,
    );
    assert!(matches!(
        store.append_provider_effect_status_observation(&substituted).await,
        Err(EvidenceError::IdempotencyConflict { record_id })
            if record_id == intent.key.as_str()
    ));
    let after = store
        .get_provider_effect(&intent.key)
        .await
        .expect("read after")
        .expect("effect");
    assert_eq!(after.state(), ProviderEffectState::Indeterminate);
    assert_eq!(after.acknowledgements.len(), before.acknowledgements.len());
    assert_eq!(after.acknowledgements[0].ack, accepted);
    assert_eq!(
        after.acknowledgements[0].recorded_at_ms,
        before.acknowledgements[0].recorded_at_ms
    );
    assert_eq!(after.uncertainties.len(), before.uncertainties.len());
    assert_eq!(
        after.uncertainties[0].uncertainty,
        before.uncertainties[0].uncertainty
    );
    assert_eq!(
        after.uncertainties[0].recorded_at_ms,
        before.uncertainties[0].recorded_at_ms
    );

    let completed = ProviderEffectStatusObservation::new(
        intent.key.clone(),
        intent.payload_sha256.clone(),
        accepted.provider_operation_id_sha256.clone(),
        ProviderEffectAckStatus::Completed,
    );
    assert_eq!(
        store
            .reconcile_provider_effect_status_observation(&completed)
            .await
            .expect("same operation may complete"),
        ProviderEffectState::Completed
    );
    assert_eq!(
        store
            .append_provider_effect_status_observation(&completed)
            .await
            .expect("exact status replay"),
        AppendDisposition::AlreadyPresent
    );
    store.pool.close().await;
    let reopened = HeptaEvidenceStore::open(&sqlite)
        .await
        .expect("cold reopen");
    let persisted = reopened
        .get_provider_effect(&intent.key)
        .await
        .expect("read persisted")
        .expect("effect");
    assert_eq!(persisted.state(), ProviderEffectState::Completed);
    assert_eq!(persisted.acknowledgements.len(), 2);
    assert_eq!(persisted.uncertainties.len(), 1);
    assert!(
        persisted.acknowledgements.iter().all(
            |row| row.ack.provider_operation_id_sha256 == accepted.provider_operation_id_sha256
        )
    );
    assert_eq!(
        persisted.acknowledgements[1].source,
        ProviderEffectAckSource::StatusLookup
    );
}

#[tokio::test]
async fn cold_reopen_rejects_operation_rebinding_after_real_uncertainty() {
    let temp = TempDir::new().expect("temp dir");
    let sqlite = sqlite_config(&temp);
    let store = HeptaEvidenceStore::open(&sqlite)
        .await
        .expect("open evidence");
    let intent = effect_intent(b"cold operation identity");
    store
        .append_provider_effect_intent(&intent)
        .await
        .expect("intent");
    let accepted = ProviderEffectAck::new(
        intent.key.clone(),
        intent.payload_sha256.clone(),
        Sha256Digest::for_bytes(b"original operation"),
        ProviderEffectAckStatus::Accepted,
    );
    store
        .append_provider_effect_ack(&accepted)
        .await
        .expect("accepted");
    store
        .mark_provider_effect_indeterminate(&intent.key, "status_pending")
        .await
        .expect("uncertainty");
    let before = store
        .get_provider_effect(&intent.key)
        .await
        .expect("read before")
        .expect("effect");
    assert_eq!(before.acknowledgements.len(), 1);
    assert_eq!(before.uncertainties.len(), 1);
    let after_uncertainty = before.uncertainties[0]
        .recorded_at_ms
        .checked_add(1)
        .expect("fixture timestamp");
    let illegal = completed_ack(&intent, b"another operation");
    let bytes = crate::canonical::canonical_json(&illegal).expect("canonical ACK");
    let record_sha256 = Sha256Digest::for_bytes(&bytes);
    let json = String::from_utf8(bytes).expect("ACK JSON");
    // Model a validly encoded imported row that bypassed the public guard.
    // Its source and timestamp are valid; only the operation identity changed.
    sqlx::query(
        "INSERT INTO provider_effect_acknowledgements (
            effect_key, payload_sha256, provider_operation_id_sha256,
            status, source, schema_version, payload_json, record_sha256, recorded_at_ms
         ) VALUES (?, ?, ?, 'completed', 'status_lookup', ?, ?, ?, ?)",
    )
    .bind(intent.key.as_str())
    .bind(illegal.payload_sha256.as_str())
    .bind(illegal.provider_operation_id_sha256.as_str())
    .bind(i64::from(illegal.schema_version))
    .bind(json)
    .bind(record_sha256.as_str())
    .bind(after_uncertainty)
    .execute(&store.pool)
    .await
    .expect("insert isolated corrupt transition");
    store.pool.close().await;
    assert!(matches!(
        HeptaEvidenceStore::open(&sqlite).await,
        Err(EvidenceError::Corrupt(reason))
            if reason == "provider effect ACK transition is not monotonic"
    ));
}
