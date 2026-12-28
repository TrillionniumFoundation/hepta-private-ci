//! Reconnect the original process occurrence retained by a keyless legacy row.
use super::*;
use codex_hepta_contracts::ProviderEffectKey;
use pretty_assertions::assert_eq;

struct LegacyProcessDriver {
    process: Process,
    intent: ProviderEffectIntent,
}

impl AuthorizedEffectDriver for LegacyProcessDriver {
    fn dispatch(
        &mut self,
        request: &AuthorizedEffectRequest<'_>,
    ) -> std::result::Result<AuthorizedEffectProviderReceipt, AuthorizedEffectDriverError> {
        assert!(request.provider_effect_key.is_none());
        assert_eq!(request.intent.payload_digest, self.intent.payload_sha256);
        let mut state = self
            .process
            .0
            .lock()
            .expect("same explicit process fixture");
        assert!(state.request.is_none());
        state.dispatches += 1;
        state.request = Some((self.intent.clone(), request.wire_payload.to_vec()));
        Ok(AuthorizedEffectProviderReceipt {
            provider_ack: None,
            outcome: AuthorizedEffectOutcome::Indeterminate,
            receipt_digest: Sha256Digest::for_bytes(b"keyless legacy process reply unavailable"),
        })
    }
}

#[tokio::test]
async fn keyless_legacy_runtime_receipt_uses_original_key_after_cold_reopen() {
    let fixture = Fixture::new();
    let (store, fence, frame) = fixture.native_with_tool(RUNTIME_PROCESS_TOOL_NAME).await;
    let intent = prepare_effect(&store, &fence, &frame).await;
    let (authority, grant) = fixture.authority(&intent);
    let legacy = ProviderEffectKey::for_logical_effect(
        &intent.destination_id,
        &format!("taskflow:{}:{}", intent.run_id, intent.step_id),
    )
    .expect("original process occurrence");
    let current = ProviderEffectKey::for_taskflow_step(
        &intent.destination_id,
        &intent.run_id,
        &intent.step_id,
    )
    .expect("current occurrence would be different");
    assert_ne!(legacy, current);
    let process = Process::default();
    let mut original_driver = LegacyProcessDriver {
        process: process.clone(),
        intent: ProviderEffectIntent::new(legacy.clone(), intent.payload_digest.clone()),
    };
    store
        .execute_authorized_taskflow_effect(
            &authority,
            &mut original_driver,
            AuthorizedEffectExecutionRequest {
                intent: &intent,
                wire_payload: call(&frame).arguments.as_bytes(),
                fence: &fence,
                command_id: "fixture-process-dispatch",
                now_ms: clock(),
            },
            &grant,
            &intent.final_use_binding().expect("original signed binding"),
        )
        .await
        .expect("original keyless synchronous owner entry");
    let pending = store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await
        .expect("legacy durable row")
        .expect("row exists");
    assert!(pending.provider_effect_key.is_none());
    assert_eq!(
        store
            .taskflow_provider_effect_intent(&intent, call(&frame).arguments.as_bytes())
            .await
            .expect("owner resolves keyless history")
            .key,
        legacy
    );
    drop(original_driver);
    store.close().await;
    let reopened = AutomationStore::open(&fixture.layout)
        .await
        .expect("cold reopen original owner");
    let admitted = prebound(&frame, &intent, &fence, &grant);
    let operation = admitted.operation_key();
    let mut recovery =
        RuntimeProcessEffectOwner::new(&reopened, &authority, process.clone(), admitted);
    assert_eq!(
        recovery
            .execute_or_observe(&frame.binding, operation, call(&frame))
            .await
            .expect("same original still-unresolved process"),
        EffectObservation::Unresolved
    );
    process
        .0
        .lock()
        .expect("original process terminal observation")
        .terminal = Some(result(
        RuntimeProcessStatus::Succeeded,
        "legacy retained output",
    ));
    let observed = recovery
        .execute_or_observe(&frame.binding, operation, call(&frame))
        .await
        .expect("original process evidence recovery");
    let EffectObservation::Completed(output) = &observed else {
        panic!("original terminal output");
    };
    let output: serde_json::Value = serde_json::from_str(output).expect("output JSON");
    assert_eq!(output["provider_occurrence_key"], legacy.as_str());
    assert_eq!(output["output"]["stdout"], "legacy retained output");
    assert_eq!(
        recovery
            .execute_or_observe(&frame.binding, operation, call(&frame))
            .await
            .expect("terminal replay without dispatch"),
        observed
    );
    assert_eq!(
        reopened
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await
            .expect("immutable original row"),
        Some(pending)
    );
    {
        let state = process.0.lock().expect("original process counts");
        assert_eq!(state.dispatches, 1);
        assert_eq!(state.cancellations, 0);
        assert_eq!(
            state.request.as_ref().expect("original request").0.key,
            legacy
        );
    }
    drop(recovery);
    reopened.close().await;
}
