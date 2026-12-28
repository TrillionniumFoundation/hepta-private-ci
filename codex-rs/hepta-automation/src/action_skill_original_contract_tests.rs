use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn completed_skill_dispatch_preserves_bound_goal_receipt() {
    let contract = contract();
    let wire = contract
        .encode_invocation(b"create".to_vec())
        .expect("wire");
    let intent = effect(&wire);
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let mut driver = GoalCheckedActionSkillDriver::new(
        contract,
        ProbeProvider {
            calls: Arc::clone(&calls),
            status: ProviderEffectAckStatus::Completed,
        },
        ProbeObserver(ObservationCase::Satisfied),
    )
    .expect("driver");

    let receipt = invoke(&mut driver, &intent, &wire)
        .await
        .expect("fixture request")
        .expect("completed provider and bound satisfied goal");
    assert_eq!(receipt.outcome, AuthorizedEffectOutcome::Succeeded);
    assert!(Sha256Digest::parse(receipt.receipt_digest.as_str()).is_ok());
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn bound_provider_observation_keeps_terminal_state_without_dispatch() {
    let contract = contract();
    let wire = contract
        .encode_invocation(b"create".to_vec())
        .expect("wire");
    let intent = effect(&wire);
    let logical_id = format!("taskflow:{}:{}", intent.run_id, intent.step_id);
    let key = ProviderEffectKey::for_logical_effect(&intent.destination_id, &logical_id)
        .expect("original provider identity");
    let pending = AuthorizedEffectPending {
        owner_agent_id: codex_hepta_contracts::AgentId::parse(
            "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c52",
        )
        .expect("fixture owner"),
        exact_recovery: false,
        wire_payload: None,
        provider_ack: None,
        provider_effect_key: Some(key.clone()),
        run_id: intent.run_id.clone(),
        step_id: intent.step_id.clone(),
        attempt: intent.attempt,
        intent_digest: intent.digest().expect("intent"),
        payload_digest: intent.payload_digest.clone(),
        binding_digest: Sha256Digest::for_bytes(b"binding"),
        destination_id: intent.destination_id.clone(),
        authority_epoch: 1,
        grant_id: "grant".to_string(),
        started_at_ms: 1,
    };
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let driver = GoalCheckedActionSkillDriver::new(
        contract,
        LookupProbeProvider(ProbeProvider {
            calls: Arc::clone(&calls),
            status: ProviderEffectAckStatus::Completed,
        }),
        ProbeObserver(ObservationCase::Satisfied),
    )
    .expect("driver");

    let view = driver
        .observe_pending_state(&pending, &wire)
        .await
        .expect("bound terminal observation");
    assert_eq!(view.provider_outcome, AuthorizedEffectOutcome::Succeeded);
    assert_eq!(view.observation.binding.provider_intent.key, key);
    assert_eq!(
        view.state,
        ActionRuntimeStateV1::Terminal {
            outcome: ActionTerminalOutcomeV1::Succeeded,
        }
    );
    let AuthorizedProviderEffectLookup::Observed(receipt) = driver.lookup(&pending, &wire).await
    else {
        panic!("a completed provider and satisfied goal must retain a terminal receipt");
    };
    assert_eq!(receipt.outcome, AuthorizedEffectOutcome::Succeeded);
    assert!(Sha256Digest::parse(receipt.receipt_digest.as_str()).is_ok());
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}
