//! Thread-local transport fault and original typed fixtures for native owner tests.

use std::cell::Cell;
use std::fmt::Debug;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use crate::AuthenticatedDecisionRecordV2;
use crate::AuthenticatedOutcomeRecordV2;
use crate::AuthenticatedOutcomeTerminality;
use crate::CandidateSetCompleteness;
use crate::CreditAllocationBatchRecordV2;
use crate::CreditAllocationRecordV2;
use crate::LedgerError;
use crate::LedgerEvent;
use crate::RetrievalAssignmentFact;

thread_local! {
    static UNAVAILABLE: Cell<bool> = const { Cell::new(false) };
}

pub(crate) fn check_transport() -> Result<(), LedgerError> {
    if UNAVAILABLE.get() {
        Err(LedgerError::NativeBoundary)
    } else {
        Ok(())
    }
}

pub(crate) fn with_unavailable<T>(operation: impl FnOnce() -> T) -> T {
    struct Restore(bool);
    impl Drop for Restore {
        fn drop(&mut self) {
            UNAVAILABLE.set(self.0);
        }
    }
    let _restore = Restore(UNAVAILABLE.replace(true));
    operation()
}

pub(crate) fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

pub(crate) fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

pub(crate) fn authenticated_decision() -> AuthenticatedDecisionRecordV2 {
    AuthenticatedDecisionRecordV2 {
        record_id: id("record-auth-decision-1"),
        episode_id: id("episode-1"),
        run_snapshot_digest: Digest32::of_bytes(b"run-snapshot"),
        objective_digest: Digest32::of_bytes(b"objective"),
        policy_digest: Digest32::of_bytes(b"policy"),
        generator_id: id("generator"),
        generator_controller_id: id("generator-controller"),
        generator_credential_chain_digest: Digest32::of_bytes(b"generator-credential"),
        generator_signing_key_digest: Digest32::of_bytes(b"generator-key"),
        generator_scope_digest: Digest32::of_bytes(b"learning-scope"),
        generator_authority_epoch: 7,
        candidate_ids: vec![id("action"), id("abstain")],
        selected_candidate_id: id("action"),
        selected_propensity: ProbabilityQ32::ONE,
        candidate_completeness_digest: Digest32::of_bytes(b"candidate-completeness"),
        support_digest: Digest32::of_bytes(b"decision-support-v2"),
        authentication_digest: Digest32::of_bytes(b"signed-generator-evidence"),
    }
}

pub(crate) fn authenticated_outcome(
    record: &str,
    outcome_id: &str,
    predecessor: Option<&str>,
    value: i64,
) -> AuthenticatedOutcomeRecordV2 {
    AuthenticatedOutcomeRecordV2 {
        record_id: id(record),
        outcome_id: id(outcome_id),
        episode_id: id("episode-1"),
        observer_id: id("independent-observer"),
        observer_controller_id: id("observer-controller"),
        observer_credential_chain_digest: Digest32::of_bytes(b"observer-credential"),
        observer_signing_key_digest: Digest32::of_bytes(b"observer-key"),
        observer_scope_digest: Digest32::of_bytes(b"learning-scope"),
        observer_authority_epoch: 7,
        observed_at: Some(40),
        value: Some(FixedQ32::from_raw(value)),
        unit_profile_digest: Digest32::of_bytes(b"reward-unit"),
        support_digest: Digest32::of_bytes(b"outcome-evidence"),
        latest_observable_at: 45,
        expected_delay_profile_digest: Digest32::of_bytes(b"delay-profile"),
        terminality: AuthenticatedOutcomeTerminality::Terminal,
        censoring_reason: None,
        correction_predecessor: predecessor.map(id),
        finalized_at: Some(46),
        authentication_digest: Digest32::of_bytes(b"signed-observer-evidence"),
    }
}

pub(crate) fn atomic_credit_batch(
    outcome_id: &str,
    terminal: i64,
) -> CreditAllocationBatchRecordV2 {
    CreditAllocationBatchRecordV2 {
        record_id: id("record-credit-batch-1"),
        batch_id: id("credit-batch-1"),
        episode_id: id("episode-1"),
        outcome_id: id(outcome_id),
        allocator_id: id("independent-allocator"),
        allocator_controller_id: id("allocator-controller"),
        allocator_credential_chain_digest: Digest32::of_bytes(b"allocator-credential"),
        allocator_signing_key_digest: Digest32::of_bytes(b"allocator-key"),
        allocator_scope_digest: Digest32::of_bytes(b"learning-scope"),
        allocator_authority_epoch: 7,
        terminal_outcome: FixedQ32::from_raw(terminal),
        allocations: vec![
            CreditAllocationRecordV2 {
                target_artifact_id: id("artifact-b"),
                credit: FixedQ32::from_raw(50),
            },
            CreditAllocationRecordV2 {
                target_artifact_id: id("artifact-a"),
                credit: FixedQ32::from_raw(60),
            },
        ],
        conservation_residual: FixedQ32::from_raw(terminal - 110),
        support_digest: Digest32::of_bytes(b"credit-support-v2"),
        authentication_digest: Digest32::of_bytes(b"signed-credit-evidence"),
    }
}

pub(crate) fn retrieval_assignment() -> LedgerEvent {
    LedgerEvent::RetrievalAssignment(RetrievalAssignmentFact {
        record_id: id("retrieval-assignment-1"),
        episode_id: id("retrieval-episode-1"),
        cue_digest: Digest32::of_bytes(b"cue"),
        policy_digest: Digest32::of_bytes(b"policy"),
        source_completeness_digest: Digest32::of_bytes(b"complete"),
        candidate_union_digest: Digest32::of_bytes(b"union"),
        recall_packet_digest: Digest32::of_bytes(b"packet"),
        enumerated_candidate_digests: vec![
            Digest32::of_bytes(b"candidate-b"),
            Digest32::of_bytes(b"candidate-a"),
        ],
        legal_candidate_indices: vec![1, 0],
        selected_candidate_indices: vec![1],
        delivered_candidate_indices: vec![1],
        context_exposed: true,
        published_context_digest: Some(Digest32::of_bytes(b"published-context")),
        omitted_by_policy_limits: 0,
        assignment_propensity: ProbabilityQ32::ONE,
        downstream_policy_digest: Some(Digest32::of_bytes(b"ranker-policy")),
        delivery_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompleteness::Complete,
        support_digest: Digest32::of_bytes(b"retrieval-observation"),
    })
}
