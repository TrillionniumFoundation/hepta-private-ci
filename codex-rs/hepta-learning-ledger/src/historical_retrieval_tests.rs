//! Retrieval history through the original durable writer and witness.
//! These fixtures do not create retrieval, context, training or use authority.

use super::*;
use crate::CandidateSetCompleteness;
use crate::HistoricalRetrievalAssignmentV1;
use pretty_assertions::assert_eq;

fn assignment(record: &str) -> RetrievalAssignmentFact {
    let mut candidates = vec![digest("memory-a"), digest("memory-b"), digest("memory-c")];
    candidates.sort();
    RetrievalAssignmentFact {
        record_id: id(record),
        episode_id: id("retrieval-episode"),
        cue_digest: digest("cue"),
        policy_digest: digest("retrieval-policy"),
        source_completeness_digest: digest("source-completeness"),
        candidate_union_digest: digest("candidate-union"),
        recall_packet_digest: digest("recall-packet"),
        enumerated_candidate_digests: candidates,
        legal_candidate_indices: vec![0, 1, 2],
        selected_candidate_indices: vec![0, 2],
        delivered_candidate_indices: vec![2],
        context_exposed: true,
        published_context_digest: Some(digest("published-context")),
        omitted_by_policy_limits: 3,
        assignment_propensity: ProbabilityQ32::ONE,
        downstream_policy_digest: Some(digest("downstream-policy")),
        delivery_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompleteness::Incomplete,
        support_digest: digest("complete-original-observation"),
    }
}

#[test]
fn retrieval_history_keeps_original_fact_after_later_append_and_cold_reopen() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let original = assignment("retrieval-a");
    let first = must(writer.append_retrieval_assignment_current(original.clone()));
    let later = must(writer.append_retrieval_assignment_current(assignment("retrieval-b")));
    let expected = HistoricalRetrievalAssignmentV1 {
        assignment: original.clone(),
        predecessor: episode.outcome_receipt.chain_digest,
        receipt: expected_history(
            &writer,
            &first,
            HistoricalAppendStateV1::WitnessAcknowledged,
        ),
    };
    assert_ne!(expected.predecessor, later.chain_digest);
    assert_ne!(expected.receipt.append.chain_digest, later.chain_digest);
    let before = persistent_state(&mut writer);
    assert_eq!(
        must(writer.historical_retrieval_assignment(
            binding(),
            &original.record_id,
            &original.episode_id,
        )),
        Some(expected.clone())
    );
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);

    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    assert_eq!(persistent_state(&mut writer), before);
    assert_eq!(
        must(writer.historical_retrieval_assignment(
            binding(),
            &original.record_id,
            &original.episode_id,
        )),
        Some(expected)
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn retrieval_history_distinguishes_absence_from_binding_episode_and_kind_conflicts() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let original = assignment("retrieval-later");
    let absent = persistent_state(&mut writer);
    assert_eq!(
        must(writer.historical_retrieval_assignment(
            binding(),
            &original.record_id,
            &original.episode_id,
        )),
        None
    );
    assert!(matches!(
        writer.historical_retrieval_assignment(
            digest("another-ledger"),
            &original.record_id,
            &original.episode_id,
        ),
        Err(ProductionLedgerError::Binding(_))
    ));
    assert_eq!(persistent_state(&mut writer), absent);

    // This is the fixture's original append, not a retry licensed by None.
    // An earlier read cannot promise that the original task will never commit.
    let committed = must(writer.append_retrieval_assignment_current(original.clone()));
    let before = persistent_state(&mut writer);
    assert!(matches!(
        writer.historical_retrieval_assignment(
            digest("another-ledger"),
            &original.record_id,
            &original.episode_id,
        ),
        Err(ProductionLedgerError::Binding(_))
    ));
    assert!(matches!(
        writer.historical_retrieval_assignment(
            binding(),
            &original.record_id,
            &id("another-episode"),
        ),
        Err(ProductionLedgerError::Binding(_))
    ));
    assert!(matches!(
        writer.historical_retrieval_assignment(
            binding(),
            &episode.decision.record_id,
            &episode.decision.episode_id,
        ),
        Err(ProductionLedgerError::Binding(_))
    ));
    assert_eq!(
        must(writer.historical_retrieval_assignment(
            binding(),
            &id("not-recorded"),
            &original.episode_id,
        )),
        None
    );
    assert_eq!(
        must(writer.historical_retrieval_assignment(
            binding(),
            &original.record_id,
            &original.episode_id,
        )),
        Some(HistoricalRetrievalAssignmentV1 {
            assignment: original,
            predecessor: episode.outcome_receipt.chain_digest,
            receipt: expected_history(
                &writer,
                &committed,
                HistoricalAppendStateV1::WitnessAcknowledged,
            ),
        })
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn retrieval_history_returns_stored_canonical_fact_without_inventing_exposure() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let mut canonical = assignment("retrieval-withheld");
    canonical.context_exposed = false;
    canonical.published_context_digest = None;
    canonical.delivered_candidate_indices.clear();
    let mut incoming = canonical.clone();
    incoming.enumerated_candidate_digests.reverse();
    incoming.legal_candidate_indices = vec![2, 1, 0];
    incoming.selected_candidate_indices = vec![2, 0];
    assert_ne!(incoming, canonical);
    let committed = must(writer.append_retrieval_assignment_current(incoming));
    let before = persistent_state(&mut writer);
    assert_eq!(
        must(writer.historical_retrieval_assignment(
            binding(),
            &canonical.record_id,
            &canonical.episode_id,
        )),
        Some(HistoricalRetrievalAssignmentV1 {
            assignment: canonical,
            predecessor: Digest32::ZERO,
            receipt: expected_history(
                &writer,
                &committed,
                HistoricalAppendStateV1::WitnessAcknowledged,
            ),
        })
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[cfg(unix)]
#[test]
fn retrieval_history_rejects_poison_and_preserves_unacknowledged_commit_after_reopen() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let earlier = assignment("retrieval-acknowledged");
    let acknowledged = must(writer.append_retrieval_assignment_current(earlier.clone()));
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ true);
    let original = assignment("retrieval-unacknowledged");
    let committed = match writer.append_retrieval_assignment_current(original.clone()) {
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
        other => panic!("readonly witness must fail after retrieval ledger commit: {other:?}"),
    };
    let poisoned = persistent_state(&mut writer);
    assert_eq!(poisoned.3, Err(DurableLedgerError::Poisoned));
    for record in [&earlier.record_id, &original.record_id, &id("not-recorded")] {
        assert!(matches!(
            writer.historical_retrieval_assignment(binding(), record, &original.episode_id),
            Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
        ));
    }
    assert_eq!(persistent_state(&mut writer), poisoned);
    drop(writer);

    // The original lifecycle reopens the same files; the query performs no
    // recovery, append or witness advancement.
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    let before = persistent_state(&mut writer);
    assert_eq!(
        must(writer.witness_frontier()).anchor.sequence,
        acknowledged.sequence.get()
    );
    assert_eq!(must(writer.snapshot()).records().len(), 2);
    assert_eq!(
        must(writer.historical_retrieval_assignment(
            binding(),
            &earlier.record_id,
            &earlier.episode_id,
        )),
        Some(HistoricalRetrievalAssignmentV1 {
            assignment: earlier,
            predecessor: Digest32::ZERO,
            receipt: expected_history(
                &writer,
                &acknowledged,
                HistoricalAppendStateV1::WitnessAcknowledged,
            ),
        })
    );
    assert_eq!(
        must(writer.historical_retrieval_assignment(
            binding(),
            &original.record_id,
            &original.episode_id,
        )),
        Some(HistoricalRetrievalAssignmentV1 {
            assignment: original,
            predecessor: acknowledged.chain_digest,
            receipt: expected_history(
                &writer,
                &committed,
                HistoricalAppendStateV1::LedgerCommittedUnacknowledged,
            ),
        })
    );
    assert_eq!(persistent_state(&mut writer), before);
    assert_eq!(before.0, poisoned.0);
    assert_eq!(before.1, poisoned.1);
}
