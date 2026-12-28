use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn retained_provider_keys_are_shared_with_the_current_authorized_owner() {
    let contract = contract();
    let wire = contract
        .encode_invocation(b"create".to_vec())
        .expect("wire");
    let intent = effect(&wire);
    let legacy = ProviderEffectKey::for_logical_effect(
        &intent.destination_id,
        &format!("taskflow:{}:{}", intent.run_id, intent.step_id),
    )
    .expect("legacy key");
    let current = ProviderEffectKey::for_taskflow_step(
        &intent.destination_id,
        &intent.run_id,
        &intent.step_id,
    )
    .expect("current key");
    assert_ne!(legacy, current);
    for (retained, expected) in [
        (None, legacy.clone()),
        (Some(legacy.clone()), legacy.clone()),
        (Some(current.clone()), current.clone()),
    ] {
        let calls = Arc::new(AtomicUsize::new(0));
        let driver = GoalCheckedActionSkillDriver::new(
            contract.clone(),
            LookupProbeProvider(ProbeProvider {
                calls: Arc::clone(&calls),
                status: ProviderEffectAckStatus::Completed,
            }),
            ProbeObserver(ObservationCase::Satisfied),
        )
        .expect("driver");
        let mut pending = AuthorizedEffectPending {
            owner_agent_id: codex_hepta_contracts::AgentId::parse(
                "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c52",
            )
            .expect("fixture owner"),
            exact_recovery: false,
            wire_payload: None,
            provider_ack: None,
            provider_effect_key: retained,
            run_id: intent.run_id.clone(),
            step_id: intent.step_id.clone(),
            attempt: intent.attempt,
            intent_digest: intent.digest().expect("intent"),
            payload_digest: intent.payload_digest.clone(),
            binding_digest: Sha256Digest::for_bytes(b"binding"),
            destination_id: intent.destination_id.clone(),
            authority_epoch: 1,
            grant_id: "grant".into(),
            started_at_ms: 1,
        };
        let observed = driver
            .observe_pending_state(&pending, &wire)
            .await
            .expect("original readback");
        assert_eq!(observed.observation.binding.provider_intent.key, expected);
        assert_eq!(
            observed.state,
            ActionRuntimeStateV1::Terminal {
                outcome: ActionTerminalOutcomeV1::Succeeded,
            }
        );
        assert_eq!(calls.load(Ordering::SeqCst), 0);
        pending.provider_effect_key = Some(
            ProviderEffectKey::for_taskflow_step(
                &intent.destination_id,
                &intent.run_id,
                "different-step",
            )
            .expect("other key"),
        );
        assert_eq!(
            driver.observe_pending_state(&pending, &wire).await,
            Err(ActionSkillError::Invocation),
        );
        assert_eq!(calls.load(Ordering::SeqCst), 0);
    }
}
