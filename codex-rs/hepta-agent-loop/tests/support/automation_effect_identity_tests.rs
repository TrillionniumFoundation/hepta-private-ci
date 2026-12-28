//! Existing provider-key versions stay owned by the original AutomationStore.
use super::*;
use codex_hepta_contracts::ProviderEffectIntent;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;

struct LegacyStatusDriver {
    provider: FileProvider,
    key: ProviderEffectKey,
}

impl AuthorizedEffectDriver for LegacyStatusDriver {
    fn provider_effect_key(
        &self,
        _: &AuthorizedEffectIntent,
    ) -> std::result::Result<Option<ProviderEffectKey>, AuthorizedEffectDriverError> {
        Ok(Some(self.key.clone()))
    }

    fn dispatch(
        &mut self,
        request: &AuthorizedEffectRequest<'_>,
    ) -> std::result::Result<AuthorizedEffectProviderReceipt, AuthorizedEffectDriverError> {
        assert_eq!(request.provider_effect_key, Some(&self.key));
        let intent =
            ProviderEffectIntent::new(self.key.clone(), request.intent.payload_digest.clone());
        self.provider
            .dispatches
            .fetch_add(/*val*/ 1, Ordering::SeqCst);
        self.provider
            .persist(&intent, request.wire_payload)
            .expect("actual legacy fixture effect and acknowledgement");
        Ok(AuthorizedEffectProviderReceipt {
            provider_ack: None,
            outcome: AuthorizedEffectOutcome::Indeterminate,
            receipt_digest: Sha256Digest::for_bytes(b"legacy dispatch reply unavailable"),
        })
    }
}

#[tokio::test]
async fn current_key_is_retained_across_status_recovery_and_readonly_retry_mapping() {
    let fixture = Fixture::new();
    let (store, fence, frame) = fixture.native().await;
    let intent = prepare_effect(&store, &fence, &frame).await;
    let (authority, grant) = fixture.authority(&intent);
    let current = ProviderEffectKey::for_taskflow_step(
        &intent.destination_id,
        &intent.run_id,
        &intent.step_id,
    )
    .expect("current typed key");
    let legacy = ProviderEffectKey::for_logical_effect(
        &intent.destination_id,
        &format!("taskflow:{}:{}", intent.run_id, intent.step_id),
    )
    .expect("legacy occurrence key");
    assert_ne!(current, legacy);
    let provider = FileProvider::new(fixture.temp.path());
    provider.dispatch_mode.store(UNKNOWN, Ordering::SeqCst);
    let original = admitted(&frame, &intent, &fence, &grant);
    let operation = original.operation_key();
    let mut effects =
        AutomationStatusEffectOwner::new(&store, &authority, driver(&intent, &provider), original);
    assert_eq!(
        effects
            .execute_or_observe(&frame.binding, operation, call(&frame))
            .await
            .expect("new dispatch has unresolved response"),
        EffectObservation::Unresolved
    );
    let pending = store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await
        .expect("retained current attempt")
        .expect("attempt exists");
    assert_eq!(pending.provider_effect_key, Some(current.clone()));
    let mut retry = intent.clone();
    retry.attempt += 1;
    assert_eq!(
        store
            .taskflow_provider_effect_intent(&retry, call(&frame).arguments.as_bytes())
            .await
            .expect("readonly next attempt identity")
            .key,
        current
    );
    assert!(
        store
            .taskflow_provider_effect_intent(&intent, b"changed payload")
            .await
            .is_err()
    );
    assert!(
        store
            .authorized_taskflow_effect_attempt(&retry.run_id, &retry.step_id, retry.attempt)
            .await
            .expect("readonly mapping creates no attempt")
            .is_none()
    );
    drop(effects);
    store.close().await;
    let reopened = AutomationStore::open(&fixture.layout)
        .await
        .expect("same store cold reopen");
    let mut recovery = AutomationStatusEffectOwner::new(
        &reopened,
        &authority,
        driver(&intent, &provider),
        admitted(&frame, &intent, &fence, &grant),
    );
    let EffectObservation::Completed(status) = recovery
        .execute_or_observe(&frame.binding, operation, call(&frame))
        .await
        .expect("original current occurrence recovery")
    else {
        panic!("retained terminal status");
    };
    let status: serde_json::Value = serde_json::from_str(&status).expect("status JSON");
    assert_eq!(status["provider_occurrence_key"], current.as_str());
    assert_eq!(provider.dispatches.load(Ordering::SeqCst), 1);
    assert_eq!(provider.lookups.load(Ordering::SeqCst), 1);
    assert_eq!(provider.payload(), call(&frame).arguments.as_bytes());
    drop(recovery);
    reopened.close().await;
}

#[tokio::test]
async fn original_v1_key_survives_cold_reopen_and_is_not_replaced_by_v2() {
    let fixture = Fixture::new();
    let (store, fence, frame) = fixture.native().await;
    let intent = prepare_effect(&store, &fence, &frame).await;
    let (authority, grant) = fixture.authority(&intent);
    let legacy = ProviderEffectKey::for_logical_effect(
        &intent.destination_id,
        &format!("taskflow:{}:{}", intent.run_id, intent.step_id),
    )
    .expect("original legacy key");
    let provider = FileProvider::new(fixture.temp.path());
    let mut original_driver = LegacyStatusDriver {
        provider: provider.clone(),
        key: legacy.clone(),
    };
    store
        .execute_authorized_taskflow_effect(
            &authority,
            &mut original_driver,
            AuthorizedEffectExecutionRequest {
                intent: &intent,
                wire_payload: call(&frame).arguments.as_bytes(),
                fence: &fence,
                command_id: "fixture-effect-dispatch",
                now_ms: clock(),
            },
            &grant,
            &intent.final_use_binding().expect("same signed binding"),
        )
        .await
        .expect("original public synchronous legacy provider entry");
    let original = store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await
        .expect("original durable row")
        .expect("retained attempt");
    assert_eq!(original.provider_effect_key, Some(legacy.clone()));
    assert_eq!(provider.dispatches.load(Ordering::SeqCst), 1);
    drop(original_driver);
    store.close().await;
    let reopened = AutomationStore::open(&fixture.layout)
        .await
        .expect("legacy owner cold reopen");
    let mut retry = intent.clone();
    retry.attempt += 1;
    assert_eq!(
        reopened
            .taskflow_provider_effect_intent(&retry, call(&frame).arguments.as_bytes())
            .await
            .expect("first attempt pins legacy key")
            .key,
        legacy
    );
    assert!(
        reopened
            .authorized_taskflow_effect_attempt(&retry.run_id, &retry.step_id, retry.attempt)
            .await
            .expect("no retry admitted")
            .is_none()
    );
    let prebound = admitted(&frame, &intent, &fence, &grant);
    let operation = prebound.operation_key();
    let mut recovery = AutomationStatusEffectOwner::new(
        &reopened,
        &authority,
        driver(&intent, &provider),
        prebound,
    );
    let observed = recovery
        .execute_or_observe(&frame.binding, operation, call(&frame))
        .await
        .expect("lookup original v1 occurrence");
    let EffectObservation::Completed(status) = &observed else {
        panic!("original file receipt recovered");
    };
    let status: serde_json::Value = serde_json::from_str(status).expect("legacy status JSON");
    assert_eq!(status["provider_occurrence_key"], legacy.as_str());
    assert_eq!(
        recovery
            .execute_or_observe(&frame.binding, operation, call(&frame))
            .await
            .expect("same terminal receipt replay"),
        observed
    );
    assert_eq!(provider.dispatches.load(Ordering::SeqCst), 1);
    assert_eq!(provider.lookups.load(Ordering::SeqCst), 1);
    assert_eq!(provider.payload(), call(&frame).arguments.as_bytes());
    assert_eq!(
        reopened
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await
            .expect("original immutable attempt"),
        Some(original)
    );
    drop(recovery);
    reopened.close().await;
}
