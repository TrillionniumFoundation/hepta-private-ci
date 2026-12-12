use pretty_assertions::assert_eq;

use super::*;
use crate::IterationEvidenceKindV1;
use crate::IterationEvidenceV1;
use crate::IterationLedgerError;
use crate::IterationLedgerV1;
use crate::test_support::FixtureValue;

fn id(value: &str) -> StableId {
    StableId::new(value).fixture("valid id")
}

fn envelope() -> IterationEnvelopeV1 {
    IterationEnvelopeV1 {
        envelope_id: id("env"),
        base_commit: Digest32::of_bytes(b"commit"),
        base_tree: Digest32::of_bytes(b"tree"),
        objective_digest: Digest32::of_bytes(b"objective"),
        grammar_digest: Digest32::of_bytes(b"grammar"),
        maximum_files: 1,
        maximum_diff_bytes: 1,
        maximum_candidates: 2,
        maximum_parallel_sandboxes: 1,
        expiry_unix_seconds: 10,
    }
}

fn candidate() -> IterationCandidateV1 {
    IterationCandidateV1 {
        candidate_id: id("candidate"),
        envelope_id: id("env"),
        generator_identity: id("generator"),
        semantic_diff_digest: Digest32::of_bytes(b"diff"),
        test_plan_digest: Digest32::of_bytes(b"tests"),
        rollback_digest: Digest32::of_bytes(b"rollback"),
        predecessor: Some(id("base")),
        state: IterationCandidateStateV1::Drafted,
    }
}

fn receipt(kind: IterationEvidenceKindV1, sequence: usize) -> IterationEvidenceV1 {
    IterationEvidenceV1 {
        evidence_id: id(&format!("evidence-{sequence}")),
        candidate_id: id("candidate"),
        actor_id: id("independent-actor"),
        kind,
        evidence_digest: Digest32::of_bytes(format!("receipt-{sequence}").as_bytes()),
        observed_unix_seconds: 1,
    }
}

#[test]
fn direct_transition_rejects_missing_rollback_without_mutation() {
    let mut candidate = candidate();
    candidate.predecessor = None;
    let before = candidate.clone();
    assert!(
        candidate
            .transition(&envelope(), IterationCandidateStateV1::StaticallyValidated)
            .is_err()
    );
    assert_eq!(candidate, before);
}

#[test]
fn direct_transition_rejects_self_rollback_without_mutation() {
    let mut candidate = candidate();
    candidate.predecessor = Some(candidate.candidate_id.clone());
    let before = candidate.clone();
    assert!(candidate.validate(&envelope()).is_err());
    assert!(
        candidate
            .transition(&envelope(), IterationCandidateStateV1::StaticallyValidated)
            .is_err()
    );
    assert_eq!(candidate, before);
}

#[test]
fn ledger_rejection_preserves_snapshot_and_does_not_consume_evidence() {
    let mut ledger = IterationLedgerV1::new(envelope()).fixture("ledger");
    let mut draft = candidate();
    draft.predecessor = None;
    ledger
        .append_candidate(draft)
        .fixture("draft may lack predecessor");
    let before = ledger.snapshot();
    let proof = receipt(
        IterationEvidenceKindV1::StaticValidation,
        /*sequence*/ 1,
    );
    assert!(matches!(
        ledger.transition(
            &id("candidate"),
            IterationCandidateStateV1::StaticallyValidated,
            proof.clone(),
        ),
        Err(IterationLedgerError::InvalidTransition(_))
    ));
    assert_eq!(ledger.snapshot(), before);

    let mut ready = candidate();
    ready.candidate_id = id("ready");
    ledger.append_candidate(ready).fixture("valid candidate");
    let mut proof = proof;
    proof.candidate_id = id("ready");
    let event = ledger
        .transition(
            &id("ready"),
            IterationCandidateStateV1::StaticallyValidated,
            proof,
        )
        .fixture("rejected transition did not reserve the receipt");
    assert_eq!(event.sequence.get(), 1);
}

#[test]
fn recovered_history_cannot_promote_a_candidate_without_rollback() {
    let mut ledger = IterationLedgerV1::new(envelope()).fixture("ledger");
    ledger.append_candidate(candidate()).fixture("candidate");
    ledger
        .transition(
            &id("candidate"),
            IterationCandidateStateV1::StaticallyValidated,
            receipt(
                IterationEvidenceKindV1::StaticValidation,
                /*sequence*/ 1,
            ),
        )
        .fixture("valid transition");
    let mut snapshot = ledger.snapshot();
    snapshot.candidates[0].predecessor = None;
    assert!(matches!(
        IterationLedgerV1::from_snapshot(snapshot),
        Err(IterationLedgerError::InvalidTransition(_))
    ));
}

#[test]
fn valid_candidate_and_ledger_share_every_transition_and_recover_exactly() {
    let mut ledger = IterationLedgerV1::new(envelope()).fixture("ledger");
    let mut direct = candidate();
    ledger.append_candidate(direct.clone()).fixture("candidate");
    for (sequence, (state, kind)) in [
        (
            IterationCandidateStateV1::StaticallyValidated,
            IterationEvidenceKindV1::StaticValidation,
        ),
        (
            IterationCandidateStateV1::SandboxTested,
            IterationEvidenceKindV1::Sandbox,
        ),
        (
            IterationCandidateStateV1::IndependentlyEvaluated,
            IterationEvidenceKindV1::Evaluation,
        ),
        (
            IterationCandidateStateV1::ReviewRequested,
            IterationEvidenceKindV1::Review,
        ),
        (
            IterationCandidateStateV1::AcceptedCandidate,
            IterationEvidenceKindV1::Decision,
        ),
        (
            IterationCandidateStateV1::Selected,
            IterationEvidenceKindV1::Selection,
        ),
        (
            IterationCandidateStateV1::Promoted,
            IterationEvidenceKindV1::Promotion,
        ),
        (
            IterationCandidateStateV1::Released,
            IterationEvidenceKindV1::Release,
        ),
    ]
    .into_iter()
    .enumerate()
    {
        direct
            .transition(&envelope(), state)
            .fixture("direct transition");
        ledger
            .transition(&id("candidate"), state, receipt(kind, sequence))
            .fixture("ledger transition");
        assert_eq!(ledger.candidate(&id("candidate")), Some(&direct));
        let restored = IterationLedgerV1::from_snapshot(ledger.snapshot()).fixture("recovery");
        assert_eq!(restored.snapshot(), ledger.snapshot());
    }
}
