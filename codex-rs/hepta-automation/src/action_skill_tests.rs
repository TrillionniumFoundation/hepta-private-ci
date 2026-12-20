use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::ProviderEffectAck;
use codex_hepta_contracts::ProviderEffectAckStatus;
use codex_hepta_contracts::ProviderEffectAdapter;
use codex_hepta_contracts::ProviderEffectDispatch;
use codex_hepta_contracts::ProviderEffectFuture;
use codex_hepta_contracts::ProviderEffectIdempotencyCapability;
use codex_hepta_contracts::ProviderEffectIntent;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::ProviderEffectLookup;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;

use crate::*;

struct ProbeProvider {
    calls: Arc<AtomicUsize>,
    status: ProviderEffectAckStatus,
}

impl ProviderEffectAdapter for ProbeProvider {
    fn capability(&self) -> ProviderEffectIdempotencyCapability {
        ProviderEffectIdempotencyCapability::KeyAndStatusLookup
    }

    fn dispatch<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectDispatch> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Box::pin(async move {
            ProviderEffectDispatch::Ack(ProviderEffectAck::new(
                intent.key.clone(),
                intent.payload_sha256.clone(),
                Sha256Digest::for_bytes(b"provider-operation"),
                self.status,
            ))
        })
    }

    fn lookup<'a>(
        &'a self,
        _key: &'a ProviderEffectKey,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        Box::pin(async { ProviderEffectLookup::NotFound })
    }
}

/// A completed status lookup for the runtime-view tests. The original probe's
/// NotFound behavior remains unchanged for the existing recovery tests.
struct LookupProbeProvider(ProbeProvider);

impl ProviderEffectAdapter for LookupProbeProvider {
    fn capability(&self) -> ProviderEffectIdempotencyCapability {
        self.0.capability()
    }

    fn dispatch<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectDispatch> {
        self.0.dispatch(intent)
    }

    fn lookup<'a>(
        &'a self,
        key: &'a ProviderEffectKey,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        self.0.lookup(key)
    }

    fn lookup_for_intent<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        Box::pin(async move {
            ProviderEffectLookup::Ack(ProviderEffectAck::new(
                intent.key.clone(),
                intent.payload_sha256.clone(),
                Sha256Digest::for_bytes(b"provider-operation"),
                ProviderEffectAckStatus::Completed,
            ))
        })
    }
}

#[derive(Clone, Copy)]
enum ObservationCase {
    Satisfied,
    Error,
    OldAttempt,
    WrongContract,
    WrongPayload,
    WrongObserver,
    WrongProviderReceipt,
    Timeout,
    Partial,
    Waiting,
}

struct ProbeObserver(ObservationCase);

impl ActionSkillObserver for ProbeObserver {
    fn observer_id(&self) -> &str {
        "independent-observer"
    }

    async fn check_initiation(
        &self,
        binding: &ActionSkillBindingV1,
        _body: &[u8],
    ) -> Result<ActionInitiationObservationV1, ActionSkillError> {
        Ok(ActionInitiationObservationV1 {
            binding: binding.clone(),
            observer_id: self.observer_id().to_string(),
            evidence_digest: Sha256Digest::for_bytes(b"initiation"),
            condition: ActionConditionV1::Met,
        })
    }

    async fn observe(
        &self,
        binding: &ActionSkillBindingV1,
        provider_receipt_digest: &Sha256Digest,
    ) -> Result<ActionSkillObservationV1, ActionSkillError> {
        let mut observed = ActionSkillObservationV1 {
            binding: binding.clone(),
            provider_receipt_digest: provider_receipt_digest.clone(),
            observer_id: self.observer_id().to_string(),
            evidence_digest: Sha256Digest::for_bytes(b"goal"),
            absence_proof_digest: None,
            execution: ActionExecutionStateV1::Returned { exit_code: Some(0) },
            cancellation: ActionCancellationStateV1::Requested,
            termination: ActionConditionV1::Met,
            goal: ActionGoalStateV1::Satisfied,
        };
        match self.0 {
            ObservationCase::Satisfied => {}
            ObservationCase::Error => return Err(ActionSkillError::Observation),
            ObservationCase::OldAttempt => {
                observed.binding.effect_intent_digest = Sha256Digest::for_bytes(b"old-attempt")
            }
            ObservationCase::WrongContract => {
                observed.binding.contract_digest = Sha256Digest::for_bytes(b"other-skill")
            }
            ObservationCase::WrongPayload => {
                observed.binding.provider_intent.payload_sha256 =
                    Sha256Digest::for_bytes(b"other-payload")
            }
            ObservationCase::WrongObserver => observed.observer_id = "another-observer".to_string(),
            ObservationCase::WrongProviderReceipt => {
                observed.provider_receipt_digest = Sha256Digest::for_bytes(b"another-receipt")
            }
            ObservationCase::Timeout => std::future::pending::<()>().await,
            ObservationCase::Partial => observed.goal = ActionGoalStateV1::Partial,
            ObservationCase::Waiting => {
                observed.execution = ActionExecutionStateV1::WaitingForInput
            }
        }
        Ok(observed)
    }
}

#[tokio::test]
async fn act2_runtime_view_rejects_unavailable_or_mismatched_observer_evidence() {
    for case in [
        ObservationCase::Satisfied,
        ObservationCase::Error,
        ObservationCase::OldAttempt,
        ObservationCase::WrongContract,
        ObservationCase::WrongPayload,
        ObservationCase::WrongObserver,
        ObservationCase::WrongProviderReceipt,
        ObservationCase::Timeout,
    ] {
        let mut contract = contract();
        if matches!(case, ObservationCase::Timeout) {
            contract.budget.observer_timeout_ms = 1;
        }
        let wire = contract
            .encode_invocation(b"create".to_vec())
            .expect("wire");
        let intent = effect(&wire);
        let pending = AuthorizedEffectPending {
            owner_agent_id: observation_fixture_owner(),
            exact_recovery: false,
            wire_payload: None,
            provider_ack: None,
            run_id: intent.run_id.clone(),
            step_id: intent.step_id.clone(),
            attempt: intent.attempt,
            intent_digest: intent.digest().expect("intent"),
            payload_digest: intent.payload_digest.clone(),
            provider_effect_key: None,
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
            ProbeObserver(case),
        )
        .expect("driver");
        let result = driver.observe_pending_state(&pending, &wire).await;
        if matches!(case, ObservationCase::Satisfied) {
            let view = result.expect("bound completed provider and satisfied goal");
            assert_eq!(view.provider_outcome, AuthorizedEffectOutcome::Succeeded);
            assert_eq!(
                view.state,
                ActionRuntimeStateV1::Terminal {
                    outcome: ActionTerminalOutcomeV1::Succeeded,
                }
            );
        } else {
            assert_eq!(result, Err(ActionSkillError::Observation));
        }
        assert_eq!(calls.load(Ordering::SeqCst), 0);
    }
}

fn contract() -> ActionSkillContractV1 {
    ActionSkillContractV1 {
        schema_version: ACTION_SKILL_SCHEMA_VERSION,
        skill_id: "create-task".to_string(),
        version: 1,
        destination_id: "automation-test".to_string(),
        observer_id: "independent-observer".to_string(),
        initiation_digest: Sha256Digest::for_bytes(b"initiate"),
        policy_digest: Sha256Digest::for_bytes(b"policy"),
        termination_digest: Sha256Digest::for_bytes(b"terminal"),
        goal_digest: Sha256Digest::for_bytes(b"goal"),
        budget: ActionSkillBudgetV1 {
            max_wire_bytes: 4096,
            provider_timeout_ms: 1000,
            observer_timeout_ms: 1000,
        },
        recovery: ActionSkillRecoveryV1::ReconcileOriginalIdentity,
    }
}

fn effect(wire: &[u8]) -> AuthorizedEffectIntent {
    AuthorizedEffectIntent {
        run_id: "run".to_string(),
        step_id: "step".to_string(),
        attempt: 1,
        operation_id: "operation".to_string(),
        subject_id: "agent".to_string(),
        destination_id: "automation-test".to_string(),
        payload_digest: Sha256Digest::for_bytes(wire),
        final_use_scope_digest: Sha256Digest::for_bytes(b"scope"),
        policy_generation: 1,
        expected_predecessor_digest: None,
        dependencies: Vec::new(),
        compensation_for: None,
    }
}

// Decorator-level probes only; the ACT-1 integration suite uses the durable
// AutomationStore owner and independent final-use authority.
async fn invoke(
    driver: &mut GoalCheckedActionSkillDriver<ProbeProvider, ProbeObserver>,
    intent: &AuthorizedEffectIntent,
    wire: &[u8],
) -> Result<AuthorizedEffectProviderReceipt, AuthorizedEffectDriverError> {
    let digest = intent.digest().expect("intent");
    let operation = intent.operation_intent_v1().expect("operation");
    let binding = intent.final_use_binding().expect("binding");
    let key = ProviderEffectKey::for_logical_effect(&intent.destination_id, "taskflow:run:step")
        .expect("key");
    driver
        .dispatch(AuthorizedProviderEffectRequest {
            owner_agent_id: &observation_fixture_owner(),
            exact_recovery: false,
            operation_intent: &operation,
            intent,
            intent_digest: &digest,
            binding: &binding,
            provider_intent: ProviderEffectIntent::new(key, intent.payload_digest.clone()),
            wire_payload: wire,
        })
        .await
}

#[tokio::test]
async fn changed_skill_contract_is_rejected_before_provider_contact() {
    let mut contract = contract();
    let wire = contract
        .encode_invocation(b"create".to_vec())
        .expect("wire");
    contract.policy_digest = Sha256Digest::for_bytes(b"changed-policy");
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
    assert_eq!(
        invoke(&mut driver, &effect(&wire), &wire).await,
        Err(AuthorizedEffectDriverError::BeforeProviderContact)
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}

#[tokio::test]
async fn unbound_or_nonterminal_evidence_never_closes_a_completed_provider_effect() {
    for case in [
        ObservationCase::Error,
        ObservationCase::OldAttempt,
        ObservationCase::WrongContract,
        ObservationCase::WrongPayload,
        ObservationCase::Partial,
        ObservationCase::Waiting,
    ] {
        let contract = contract();
        let wire = contract
            .encode_invocation(b"create".to_vec())
            .expect("wire");
        let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
        let mut driver = GoalCheckedActionSkillDriver::new(
            contract,
            ProbeProvider {
                calls: Arc::clone(&calls),
                status: ProviderEffectAckStatus::Completed,
            },
            ProbeObserver(case),
        )
        .expect("driver");
        let receipt = invoke(&mut driver, &effect(&wire), &wire)
            .await
            .expect("contact is not absence");
        assert_eq!(receipt.outcome, AuthorizedEffectOutcome::Indeterminate);
        assert_eq!(calls.load(Ordering::SeqCst), 1);
    }
}

#[tokio::test]
async fn cancellation_and_rejection_do_not_erase_observed_effects() {
    for (status, case, expected) in [
        (
            ProviderEffectAckStatus::Completed,
            ObservationCase::Satisfied,
            AuthorizedEffectOutcome::Succeeded,
        ),
        (
            ProviderEffectAckStatus::Rejected,
            ObservationCase::Partial,
            AuthorizedEffectOutcome::Indeterminate,
        ),
        (
            ProviderEffectAckStatus::Rejected,
            ObservationCase::Satisfied,
            AuthorizedEffectOutcome::Indeterminate,
        ),
    ] {
        let contract = contract();
        let wire = contract
            .encode_invocation(b"create".to_vec())
            .expect("wire");
        let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
        let mut driver = GoalCheckedActionSkillDriver::new(
            contract,
            ProbeProvider {
                calls: Arc::clone(&calls),
                status,
            },
            ProbeObserver(case),
        )
        .expect("driver");
        let intent = effect(&wire);
        assert_eq!(
            invoke(&mut driver, &intent, &wire)
                .await
                .expect("observed")
                .outcome,
            expected
        );
        let pending = AuthorizedEffectPending {
            owner_agent_id: observation_fixture_owner(),
            exact_recovery: false,
            wire_payload: None,
            provider_ack: None,
            run_id: intent.run_id.clone(),
            step_id: intent.step_id.clone(),
            attempt: intent.attempt,
            intent_digest: intent.digest().expect("intent"),
            payload_digest: intent.payload_digest.clone(),
            provider_effect_key: None,
            binding_digest: Sha256Digest::for_bytes(b"binding"),
            destination_id: intent.destination_id.clone(),
            authority_epoch: 1,
            grant_id: "grant".to_string(),
            started_at_ms: 1,
        };
        // A provider NotFound after contact never grants a new attempt.
        assert_eq!(
            driver.lookup(&pending, &wire).await,
            AuthorizedProviderEffectLookup::Unresolved
        );
        let feedback = driver
            .observe_pending(&pending, &wire)
            .await
            .expect("read-only feedback");
        assert_eq!(feedback.cancellation, ActionCancellationStateV1::Requested);
        let plan = ActionCheckPlanV1 {
            binding: feedback.binding.clone(),
            generation: 1,
            effective_model_digest: Sha256Digest::for_bytes(b"model"),
            source_frontier_digest: Sha256Digest::for_bytes(b"source"),
            checker_digest: Sha256Digest::for_bytes(b"checker"),
            remediation_digest: Sha256Digest::for_bytes(b"response"),
            cost_unit: "test-unit".to_string(),
            timing: ActionCheckTimeV1::Unknown,
            estimate: ActionCheckEstimateV1 {
                error_ppm: 1_000_000,
                detection_ppm: 1_000_000,
                false_positive_ppm: 0,
                remediation_success_ppm: 1_000_000,
                error_loss: 100,
                check_cost: 1,
                true_positive_response_cost: 1,
                false_positive_response_cost: 1,
            },
        };
        assert_eq!(
            driver
                .observe_check_plan(&pending, &wire, &plan, &ActionCheckClockV1::Unknown)
                .await,
            Ok(ActionCheckReadbackV1 {
                observation: feedback,
                assessment: plan
                    .assess(&plan.binding, &ActionCheckClockV1::Unknown)
                    .expect("assessment"),
            })
        );
        // Readback never dispatches, even when its estimate favors checking.
        assert_eq!(calls.load(Ordering::SeqCst), 1);
    }
}

// Positive-only native qualification. These in-memory adapters perform no
// external I/O and do not grant authority or settle a durable attempt.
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
        owner_agent_id: observation_fixture_owner(),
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

// Count both observation lookups and physical dispatches at the real adapter
// seam. Recovery of a stored identity must never cross the dispatch boundary.
struct RecoveryLookupProbeProvider {
    provider: ProbeProvider,
    lookup_keys: Arc<std::sync::Mutex<Vec<ProviderEffectKey>>>,
}

impl ProviderEffectAdapter for RecoveryLookupProbeProvider {
    fn capability(&self) -> ProviderEffectIdempotencyCapability {
        self.provider.capability()
    }

    fn dispatch<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectDispatch> {
        self.provider.dispatch(intent)
    }

    fn lookup<'a>(
        &'a self,
        key: &'a ProviderEffectKey,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        self.lookup_keys
            .lock()
            .expect("lookup key log")
            .push(key.clone());
        Box::pin(async { ProviderEffectLookup::NotFound })
    }

    fn lookup_for_intent<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        self.lookup_keys
            .lock()
            .expect("lookup key log")
            .push(intent.key.clone());
        Box::pin(async move {
            ProviderEffectLookup::Ack(ProviderEffectAck::new(
                intent.key.clone(),
                intent.payload_sha256.clone(),
                Sha256Digest::for_bytes(b"provider-operation"),
                ProviderEffectAckStatus::Completed,
            ))
        })
    }
}

#[tokio::test]
async fn action_skill_recovery_retains_current_legacy_and_keyless_provider_identity() {
    let contract = contract();
    let wire = contract
        .encode_invocation(b"create".to_vec())
        .expect("wire");
    let intent = effect(&wire);
    let current_key = ProviderEffectKey::for_taskflow_step(
        &intent.destination_id,
        &intent.run_id,
        &intent.step_id,
    )
    .expect("current provider identity");
    let logical_id = format!("taskflow:{}:{}", intent.run_id, intent.step_id);
    let legacy_key = ProviderEffectKey::for_logical_effect(&intent.destination_id, &logical_id)
        .expect("legacy provider identity");

    for (stored_key, expected_key) in [
        (Some(current_key.clone()), current_key),
        (Some(legacy_key.clone()), legacy_key.clone()),
        (None, legacy_key),
    ] {
        let pending = AuthorizedEffectPending {
            owner_agent_id: observation_fixture_owner(),
            exact_recovery: false,
            wire_payload: None,
            provider_ack: None,
            provider_effect_key: stored_key,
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
        let lookup_keys = Arc::new(std::sync::Mutex::new(Vec::new()));
        let driver = GoalCheckedActionSkillDriver::new(
            contract.clone(),
            RecoveryLookupProbeProvider {
                provider: ProbeProvider {
                    calls: Arc::clone(&calls),
                    status: ProviderEffectAckStatus::Completed,
                },
                lookup_keys: Arc::clone(&lookup_keys),
            },
            ProbeObserver(ObservationCase::Satisfied),
        )
        .expect("driver");

        let view = driver
            .observe_pending_state(&pending, &wire)
            .await
            .expect("stored identity must remain observable");
        assert_eq!(
            view.observation.binding.provider_intent,
            ProviderEffectIntent::new(expected_key.clone(), intent.payload_digest.clone())
        );
        assert_eq!(view.provider_outcome, AuthorizedEffectOutcome::Succeeded);
        assert_eq!(
            view.state,
            ActionRuntimeStateV1::Terminal {
                outcome: ActionTerminalOutcomeV1::Succeeded,
            }
        );
        let AuthorizedProviderEffectLookup::Observed(receipt) =
            driver.lookup(&pending, &wire).await
        else {
            panic!("the original identity must retain the completed provider and satisfied goal");
        };
        assert_eq!(receipt.outcome, AuthorizedEffectOutcome::Succeeded);
        assert_eq!(
            *lookup_keys.lock().expect("lookup key log"),
            vec![expected_key.clone(), expected_key]
        );
        assert_eq!(calls.load(Ordering::SeqCst), 0);
    }
}

#[tokio::test]
async fn action_skill_recovery_rejects_foreign_provider_identity_before_lookup() {
    let contract = contract();
    let wire = contract
        .encode_invocation(b"create".to_vec())
        .expect("wire");
    let intent = effect(&wire);
    let foreign_key = ProviderEffectKey::for_taskflow_step(
        &intent.destination_id,
        &intent.run_id,
        "another-step",
    )
    .expect("another effect identity");
    let pending = AuthorizedEffectPending {
        owner_agent_id: observation_fixture_owner(),
        exact_recovery: false,
        wire_payload: None,
        provider_ack: None,
        provider_effect_key: Some(foreign_key),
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
    let lookup_keys = Arc::new(std::sync::Mutex::new(Vec::new()));
    let driver = GoalCheckedActionSkillDriver::new(
        contract,
        RecoveryLookupProbeProvider {
            provider: ProbeProvider {
                calls: Arc::clone(&calls),
                status: ProviderEffectAckStatus::Completed,
            },
            lookup_keys: Arc::clone(&lookup_keys),
        },
        ProbeObserver(ObservationCase::Satisfied),
    )
    .expect("driver");

    assert_eq!(
        driver.observe_pending_state(&pending, &wire).await,
        Err(ActionSkillError::Invocation)
    );
    assert_eq!(
        driver.lookup(&pending, &wire).await,
        AuthorizedProviderEffectLookup::Unresolved
    );
    assert_eq!(
        *lookup_keys.lock().expect("lookup key log"),
        Vec::<ProviderEffectKey>::new()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}

// Driver-only observations carry an explicit fixture identity, not authority.
fn observation_fixture_owner() -> codex_hepta_contracts::AgentId {
    codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")
        .expect("observation fixture owner")
}
