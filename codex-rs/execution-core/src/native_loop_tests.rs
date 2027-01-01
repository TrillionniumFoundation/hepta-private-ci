use pretty_assertions::assert_eq;

use super::*;
use crate::Currentness;
use crate::EXECUTION_SCHEMA_VERSION;
use crate::FinalUse;

fn digest(value: u8) -> String {
    format!("{value:064x}")
}

fn binding() -> ExecutionBinding {
    ExecutionBinding {
        schema_version: EXECUTION_SCHEMA_VERSION,
        run_id: "run-native-1".into(),
        turn_id: "turn-native-1".into(),
        cell_id: Some("cell-1".into()),
        organ_id: None,
        operation_id: "operation-native-1".into(),
        principal: "agent-1".into(),
        objective_digest: digest(/*value*/ 1),
        policy_digest: digest(/*value*/ 2),
        candidate_digest: digest(/*value*/ 3),
        host: "host-1".into(),
        generation: 1,
        idempotency_key: "idem-1".into(),
        predecessor: None,
        currentness: Currentness::Current,
        final_use: FinalUse::NotGranted,
        rollback_reference: Some("rollback-native-1".into()),
    }
}

struct Deny;

impl NativeLoopObserver for Deny {
    fn verify_external(
        &self,
        _: &NativeLoopCursorV1,
        _: &NativeExternalObservationV1,
    ) -> Result<(), PortError> {
        Err(PortError::Denied)
    }

    fn verify_completion(&self, _: &NativeLoopCursorV1, _: &str) -> Result<(), PortError> {
        Err(PortError::Denied)
    }
}

struct TrustedFixture;

impl NativeLoopObserver for TrustedFixture {
    fn verify_external(
        &self,
        _: &NativeLoopCursorV1,
        _: &NativeExternalObservationV1,
    ) -> Result<(), PortError> {
        Ok(())
    }

    fn verify_completion(&self, _: &NativeLoopCursorV1, _: &str) -> Result<(), PortError> {
        Ok(())
    }
}

fn start() -> NativeLoopCursorV1 {
    NativeLoopCursorV1::begin(
        binding(),
        digest(/*value*/ 4),
        /*max_steps*/ 3,
        /*deadline_unix_ms*/ 10_000,
    )
    .unwrap()
}

fn proposed(
    cursor: &NativeLoopCursorV1,
    disposition: AgentStepDisposition,
) -> AgentStepObservationV1 {
    AgentStepObservationV1 {
        request_digest: cursor
            .next_request(/*now_unix_ms*/ 1)
            .unwrap()
            .digest()
            .unwrap(),
        disposition,
        next_state_digest: Some(digest(/*value*/ 5)),
        action_digest: Some(digest(/*value*/ 6)),
        observation_digest: digest(/*value*/ 7),
    }
}

fn external(kind: NativeExternalKindV1) -> NativeExternalObservationV1 {
    NativeExternalObservationV1 {
        operation_id: "operation-native-1".into(),
        generation: 1,
        kind,
        action_digest: Some(digest(/*value*/ 6)),
        step_observation_digest: digest(/*value*/ 7),
        status: PortTerminal::Succeeded,
        observation_digest: digest(/*value*/ 8),
    }
}

#[test]
fn model_continuation_requires_independent_observation_and_no_replay() {
    let base = start();
    let before = base.checkpoint_digest().unwrap();
    let waiting = base
        .accept_step(
            &proposed(&base, AgentStepDisposition::InvokeModel),
            /*now_unix_ms*/ 1,
        )
        .unwrap();
    assert!(matches!(
        waiting.phase(),
        NativeLoopPhaseV1::AwaitingExternal { .. }
    ));
    assert!(waiting.next_request(/*now_unix_ms*/ 2).is_err());
    let unchanged = waiting.checkpoint_digest().unwrap();
    assert!(matches!(
        waiting.accept_external(
            &external(NativeExternalKindV1::Model),
            &Deny,
            /*now_unix_ms*/ 3
        ),
        Err(PortError::Denied)
    ));
    assert_eq!(waiting.checkpoint_digest().unwrap(), unchanged);
    let resumed = waiting
        .accept_external(
            &external(NativeExternalKindV1::Model),
            &TrustedFixture,
            /*now_unix_ms*/ 3,
        )
        .unwrap();
    assert_eq!(resumed.next_step(), 1);
    assert_ne!(resumed.state_digest(), digest(/*value*/ 5));
    assert_ne!(resumed.checkpoint_digest().unwrap(), before);
    assert!(
        resumed
            .accept_external(
                &external(NativeExternalKindV1::Model),
                &TrustedFixture,
                /*now_unix_ms*/ 4
            )
            .is_err()
    );
    assert!(resumed.next_request(/*now_unix_ms*/ 4).is_ok());
}

#[test]
fn model_cannot_relabel_tool_outcome_or_change_correlation() {
    let base = start();
    let waiting = base
        .accept_step(
            &proposed(&base, AgentStepDisposition::ProposeTool),
            /*now_unix_ms*/ 1,
        )
        .unwrap();
    assert!(
        waiting
            .accept_external(
                &external(NativeExternalKindV1::Model),
                &TrustedFixture,
                /*now_unix_ms*/ 3
            )
            .is_err()
    );
    let mut altered = external(NativeExternalKindV1::Tool);
    altered.generation = 2;
    assert!(
        waiting
            .accept_external(&altered, &TrustedFixture, /*now_unix_ms*/ 3)
            .is_err()
    );
    altered.generation = 1;
    altered.action_digest = Some(digest(/*value*/ 9));
    assert!(
        waiting
            .accept_external(&altered, &TrustedFixture, /*now_unix_ms*/ 3)
            .is_err()
    );
}

#[test]
fn indeterminate_effect_and_cancel_remain_quarantined() {
    let base = start();
    let waiting = base
        .accept_step(
            &proposed(&base, AgentStepDisposition::ProposeTool),
            /*now_unix_ms*/ 1,
        )
        .unwrap();
    let mut observation = external(NativeExternalKindV1::Tool);
    observation.status = PortTerminal::Indeterminate;
    let blocked = waiting
        .accept_external(&observation, &TrustedFixture, /*now_unix_ms*/ 2)
        .unwrap();
    assert!(matches!(
        blocked.phase(),
        NativeLoopPhaseV1::Quarantined { .. }
    ));
    assert!(blocked.next_request(/*now_unix_ms*/ 3).is_err());
    assert!(matches!(
        waiting.request_cancel().phase(),
        NativeLoopPhaseV1::Quarantined { .. }
    ));
    assert!(matches!(
        base.request_cancel().phase(),
        NativeLoopPhaseV1::Cancelled
    ));
    assert!(
        waiting
            .accept_external(&observation, &TrustedFixture, /*now_unix_ms*/ 10_001)
            .is_err()
    );
}

#[test]
fn completion_is_a_candidate_until_verified_by_independent_observer() {
    let base = start();
    let mut candidate = proposed(&base, AgentStepDisposition::Completed);
    candidate.action_digest = None;
    candidate.next_state_digest = None;
    let candidate = base.accept_step(&candidate, /*now_unix_ms*/ 1).unwrap();
    assert!(matches!(
        candidate.phase(),
        NativeLoopPhaseV1::CompletionCandidate { .. }
    ));
    assert!(matches!(
        candidate.accept_completion(&digest(/*value*/ 9), &Deny, /*now_unix_ms*/ 2),
        Err(PortError::Denied)
    ));
    let cancelled = candidate.request_cancel();
    assert!(matches!(cancelled.phase(), NativeLoopPhaseV1::Cancelled));
    assert!(
        cancelled
            .accept_completion(
                &digest(/*value*/ 9),
                &TrustedFixture,
                /*now_unix_ms*/ 2
            )
            .is_err()
    );
    let done = candidate
        .accept_completion(
            &digest(/*value*/ 9),
            &TrustedFixture,
            /*now_unix_ms*/ 2,
        )
        .unwrap();
    assert!(matches!(done.phase(), NativeLoopPhaseV1::Completed { .. }));
    assert!(done.next_request(/*now_unix_ms*/ 2).is_err());
    assert!(matches!(
        done.request_cancel().phase(),
        NativeLoopPhaseV1::Completed { .. }
    ));
}

#[test]
fn deadline_and_step_budgets_reject_reopening() {
    let base = NativeLoopCursorV1::begin(
        binding(),
        digest(/*value*/ 4),
        /*max_steps*/ 1,
        /*deadline_unix_ms*/ 100,
    )
    .unwrap();
    assert!(matches!(
        base.next_request(/*now_unix_ms*/ 100),
        Err(PortError::Cancelled)
    ));
    assert!(
        base.accept_step(
            &proposed(&start(), AgentStepDisposition::InvokeModel),
            /*now_unix_ms*/ 1
        )
        .is_err()
    );
    assert!(
        NativeLoopCursorV1::begin(
            binding(),
            digest(/*value*/ 4),
            /*max_steps*/ 0,
            /*deadline_unix_ms*/ 100
        )
        .is_err()
    );
    assert!(
        NativeLoopCursorV1::begin(
            binding(),
            digest(/*value*/ 0),
            /*max_steps*/ 3,
            /*deadline_unix_ms*/ 100
        )
        .is_err()
    );
}

#[test]
fn continuation_digest_is_bound_to_run_and_operation() {
    let first = start();
    let first_waiting = first
        .accept_step(
            &proposed(&first, AgentStepDisposition::InvokeModel),
            /*now_unix_ms*/ 1,
        )
        .unwrap();
    let first_done = first_waiting
        .accept_external(
            &external(NativeExternalKindV1::Model),
            &TrustedFixture,
            /*now_unix_ms*/ 2,
        )
        .unwrap();
    let mut distinct_binding = binding();
    distinct_binding.operation_id = "operation-native-2".into();
    let second = NativeLoopCursorV1::begin(
        distinct_binding,
        digest(/*value*/ 4),
        /*max_steps*/ 3,
        /*deadline_unix_ms*/ 10_000,
    )
    .unwrap();
    let second_waiting = second
        .accept_step(
            &proposed(&second, AgentStepDisposition::InvokeModel),
            /*now_unix_ms*/ 1,
        )
        .unwrap();
    let mut observed = external(NativeExternalKindV1::Model);
    observed.operation_id = "operation-native-2".into();
    let second_done = second_waiting
        .accept_external(&observed, &TrustedFixture, /*now_unix_ms*/ 2)
        .unwrap();
    assert_ne!(first_done.state_digest(), second_done.state_digest());
}

#[test]
fn expired_completion_remains_unverified_even_if_observer_approves() {
    let base = start();
    let mut proposed_completion = proposed(&base, AgentStepDisposition::Completed);
    proposed_completion.action_digest = None;
    proposed_completion.next_state_digest = None;
    let candidate = base
        .accept_step(&proposed_completion, /*now_unix_ms*/ 9_999)
        .unwrap();
    let before = candidate.checkpoint_digest().unwrap();

    // Deadline equality must fail closed; an observer cannot extend the run.
    for now in [10_000, 10_001, u64::MAX] {
        assert!(matches!(
            candidate.accept_completion(&digest(/*value*/ 9), &TrustedFixture, now),
            Err(PortError::Cancelled)
        ));
        assert_eq!(candidate.checkpoint_digest().unwrap(), before);
    }
    let before_deadline = candidate
        .accept_completion(
            &digest(/*value*/ 9),
            &TrustedFixture,
            /*now_unix_ms*/ 9_999,
        )
        .unwrap();
    assert!(matches!(
        before_deadline.phase(),
        NativeLoopPhaseV1::Completed { .. }
    ));
}

#[test]
fn variable_length_run_and_operation_ids_cannot_alias_successor_state() {
    // With the old unframed concatenation these two different pairs produced
    // identical successor state SHA-256 digests despite independent bindings.
    let mut first_binding = binding();
    first_binding.run_id = "a".into();
    first_binding.operation_id = "bc".into();
    let mut second_binding = binding();
    second_binding.run_id = "ab".into();
    second_binding.operation_id = "c".into();

    let first = NativeLoopCursorV1::begin(
        first_binding,
        digest(/*value*/ 4),
        /*max_steps*/ 3,
        /*deadline_unix_ms*/ 10_000,
    )
    .unwrap();
    let second = NativeLoopCursorV1::begin(
        second_binding,
        digest(/*value*/ 4),
        /*max_steps*/ 3,
        /*deadline_unix_ms*/ 10_000,
    )
    .unwrap();
    let first_waiting = first
        .accept_step(
            &proposed(&first, AgentStepDisposition::InvokeModel),
            /*now_unix_ms*/ 1,
        )
        .unwrap();
    let second_waiting = second
        .accept_step(
            &proposed(&second, AgentStepDisposition::InvokeModel),
            /*now_unix_ms*/ 1,
        )
        .unwrap();
    let mut first_observation = external(NativeExternalKindV1::Model);
    first_observation.operation_id = "bc".into();
    let mut second_observation = external(NativeExternalKindV1::Model);
    second_observation.operation_id = "c".into();

    let first_done = first_waiting
        .accept_external(&first_observation, &TrustedFixture, /*now_unix_ms*/ 2)
        .unwrap();
    let second_done = second_waiting
        .accept_external(&second_observation, &TrustedFixture, /*now_unix_ms*/ 2)
        .unwrap();
    assert_ne!(first_done.state_digest(), second_done.state_digest());
}

#[test]
fn action_and_step_receipt_identity_are_part_of_successor_state() {
    let initial = start();
    let first_proposal = proposed(&initial, AgentStepDisposition::InvokeModel);
    let mut second_proposal = first_proposal.clone();
    second_proposal.action_digest = Some(digest(/*value*/ 9));

    let first_waiting = initial
        .accept_step(&first_proposal, /*now_unix_ms*/ 1)
        .unwrap();
    let second_waiting = initial
        .accept_step(&second_proposal, /*now_unix_ms*/ 1)
        .unwrap();
    let first_observation = external(NativeExternalKindV1::Model);
    let mut second_observation = first_observation.clone();
    second_observation.action_digest = Some(digest(/*value*/ 9));

    let first_done = first_waiting
        .accept_external(&first_observation, &TrustedFixture, /*now_unix_ms*/ 2)
        .unwrap();
    let second_done = second_waiting
        .accept_external(&second_observation, &TrustedFixture, /*now_unix_ms*/ 2)
        .unwrap();
    assert_ne!(first_done.state_digest(), second_done.state_digest());

    // Different step receipts must also produce distinct replay state, even if
    // the model or tool output digest is identical.
    let mut third_proposal = first_proposal;
    third_proposal.observation_digest = digest(/*value*/ 10);
    let third_waiting = initial
        .accept_step(&third_proposal, /*now_unix_ms*/ 1)
        .unwrap();
    let mut third_observation = first_observation;
    third_observation.step_observation_digest = digest(/*value*/ 10);
    let third_done = third_waiting
        .accept_external(&third_observation, &TrustedFixture, /*now_unix_ms*/ 2)
        .unwrap();
    assert_ne!(first_done.state_digest(), third_done.state_digest());
}

#[test]
fn full_binding_and_resource_envelope_are_committed_in_successor_state() {
    let base = start();
    let mut other_binding = binding();
    other_binding.host = "host-2".into();
    other_binding.policy_digest = digest(/*value*/ 13);
    let other = NativeLoopCursorV1::begin(
        other_binding,
        digest(/*value*/ 4),
        /*max_steps*/ 3,
        /*deadline_unix_ms*/ 10_000,
    )
    .unwrap();

    let base_waiting = base
        .accept_step(
            &proposed(&base, AgentStepDisposition::InvokeModel),
            /*now_unix_ms*/ 1,
        )
        .unwrap();
    let other_waiting = other
        .accept_step(
            &proposed(&other, AgentStepDisposition::InvokeModel),
            /*now_unix_ms*/ 1,
        )
        .unwrap();
    let outcome = external(NativeExternalKindV1::Model);
    let base_result = base_waiting
        .accept_external(&outcome, &TrustedFixture, /*now_unix_ms*/ 2)
        .unwrap();
    let other_result = other_waiting
        .accept_external(&outcome, &TrustedFixture, /*now_unix_ms*/ 2)
        .unwrap();

    // The result may look identical to a model, but belongs to different
    // principal/policy/host boundary metadata and cannot share state identity.
    assert_ne!(base_result.state_digest(), other_result.state_digest());
}
