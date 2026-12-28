use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::LearningLedger;
use crate::AppendDisposition;
use crate::CandidateSetCompleteness;
use crate::LedgerError;
use crate::LedgerEvent;
use crate::RetrievalAssignmentFact;

fn assignment() -> RetrievalAssignmentFact {
    let digest = Digest32::from_array([7; 32]);
    RetrievalAssignmentFact {
        record_id: StableId::new("retrieval-validation-record").expect("valid fixture identity"),
        episode_id: StableId::new("retrieval-validation-episode").expect("valid fixture identity"),
        cue_digest: digest,
        policy_digest: digest,
        source_completeness_digest: digest,
        candidate_union_digest: digest,
        recall_packet_digest: digest,
        enumerated_candidate_digests: (1..=3)
            .map(|value| Digest32::from_array([value; 32]))
            .collect(),
        legal_candidate_indices: vec![0, 1, 2],
        selected_candidate_indices: vec![0, 2],
        delivered_candidate_indices: vec![2],
        context_exposed: true,
        published_context_digest: Some(digest),
        omitted_by_policy_limits: 0,
        assignment_propensity: ProbabilityQ32::ONE,
        downstream_policy_digest: None,
        delivery_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompleteness::Complete,
        support_digest: digest,
    }
}

#[test]
fn retrieval_validation_errors_preserve_all_ledger_state() {
    let mut ledger = LearningLedger::new();
    let before = format!("{ledger:?}");
    let mut cases = Vec::new();
    let mut value = assignment();
    value.selected_candidate_indices = (0..17).collect();
    value.enumerated_candidate_digests = (1..=17)
        .map(|byte| Digest32::from_array([byte; 32]))
        .collect();
    value.assignment_propensity = ProbabilityQ32::ZERO;
    cases.push((value, LedgerError::RetrievalCandidateLimitExceeded));
    let mut value = assignment();
    value.assignment_propensity = ProbabilityQ32::ZERO;
    value.delivery_propensity = ProbabilityQ32::ZERO;
    value.legal_candidate_indices.clear();
    cases.push((value, LedgerError::ZeroSelectedPropensity));
    let mut value = assignment();
    value.delivery_propensity = ProbabilityQ32::ZERO;
    value.legal_candidate_indices.clear();
    cases.push((value, LedgerError::ZeroDeliveryPropensity));
    let mut value = assignment();
    value.legal_candidate_indices = vec![0];
    value.delivered_candidate_indices = vec![1];
    cases.push((value, LedgerError::RetrievalSelectionOutsideLegal));
    let mut value = assignment();
    value.delivered_candidate_indices = vec![1];
    value.context_exposed = false;
    cases.push((value, LedgerError::RetrievalDeliveryOutsideSelection));
    let mut value = assignment();
    value.context_exposed = false;
    cases.push((value, LedgerError::RetrievalExposureStateMismatch));
    for (value, error) in cases {
        assert_eq!(
            ledger.append(LedgerEvent::RetrievalAssignment(value)),
            Err(error)
        );
        assert_eq!(format!("{ledger:?}"), before);
    }
}

#[test]
fn retrieval_validation_keeps_normalization_and_digest_error_priority() {
    let mut ledger = LearningLedger::new();
    let before = format!("{ledger:?}");
    let mut value = assignment();
    value.assignment_propensity = ProbabilityQ32::ZERO;
    value.legal_candidate_indices.push(u32::MAX);
    assert_eq!(
        ledger.append(LedgerEvent::RetrievalAssignment(value)),
        Err(LedgerError::RetrievalIndexOutOfRange)
    );
    let mut value = assignment();
    value.assignment_propensity = ProbabilityQ32::ZERO;
    value.legal_candidate_indices.push(0);
    assert_eq!(
        ledger.append(LedgerEvent::RetrievalAssignment(value)),
        Err(LedgerError::DuplicateRetrievalIndex)
    );
    let mut value = assignment();
    value.assignment_propensity = ProbabilityQ32::ZERO;
    value.support_digest = Digest32::ZERO;
    assert_eq!(
        ledger.append(LedgerEvent::RetrievalAssignment(value)),
        Err(LedgerError::EmptyDigest("retrieval assignment support"))
    );
    assert_eq!(format!("{ledger:?}"), before);
}

#[test]
fn retrieval_validation_remapping_replay_and_snapshot_use_the_same_caller() {
    let mut ledger = LearningLedger::new();
    let mut value = assignment();
    value.enumerated_candidate_digests.rotate_right(1);
    value.legal_candidate_indices = vec![2, 0, 1];
    value.selected_candidate_indices = vec![0, 2];
    value.delivered_candidate_indices = vec![0];
    let first = ledger
        .append(LedgerEvent::RetrievalAssignment(value))
        .expect("append reordered retrieval fact");
    let mut canonical = assignment();
    canonical.selected_candidate_indices = vec![1, 2];
    let before = format!("{ledger:?}");
    let replay = ledger
        .append(LedgerEvent::RetrievalAssignment(canonical))
        .expect("replay canonical retrieval fact");
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(replay.event_digest, first.event_digest);
    assert_eq!(replay.chain_digest, first.chain_digest);
    assert_eq!(format!("{ledger:?}"), before);
    let snapshot = ledger.snapshot();
    let recovered = LearningLedger::from_snapshot(snapshot.clone()).expect("replay full snapshot");
    assert_eq!(recovered.snapshot(), snapshot);
    assert_eq!(format!("{recovered:?}"), before);
    let mut invalid = snapshot;
    if let LedgerEvent::RetrievalAssignment(value) = &mut invalid.records[0].event {
        value.legal_candidate_indices = vec![0];
    }
    assert_eq!(
        LearningLedger::from_snapshot(invalid).err(),
        Some(LedgerError::RetrievalSelectionOutsideLegal)
    );
}

#[cfg(feature = "hia-native")]
#[test]
fn retrieval_native_typed_transport_matches_original_all_small_subsets() {
    let ledger = LearningLedger::new();
    for legal in 0_u32..8 {
        for selected in 0_u32..8 {
            for delivered in 0_u32..8 {
                for flags in 0..4 {
                    let mut value = assignment();
                    let indices =
                        |mask: u32| (0..3).filter(|index| mask & (1 << index) != 0).collect();
                    value.legal_candidate_indices = indices(legal);
                    value.selected_candidate_indices = indices(selected);
                    value.delivered_candidate_indices = indices(delivered);
                    value.context_exposed = flags & 1 != 0;
                    value.published_context_digest = (flags & 2 != 0).then_some(Digest32::ZERO);
                    assert_eq!(
                        ledger.validate_retrieval_assignment(&value),
                        super::retrieval_validation_oracle::evaluate(&value),
                        "legal={legal} selected={selected} delivered={delivered} flags={flags}"
                    );
                }
            }
        }
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn retrieval_native_typed_transport_preserves_unsorted_duplicate_and_boundary_inputs() {
    let ledger = LearningLedger::new();
    for count in [0, 1, 2, 511, 512, 513] {
        for length in [0, 1, 15, 16, 17, 513] {
            for propensities in [
                (ProbabilityQ32::ZERO, ProbabilityQ32::ZERO),
                (ProbabilityQ32::ZERO, ProbabilityQ32::ONE),
                (ProbabilityQ32::ONE, ProbabilityQ32::ZERO),
                (ProbabilityQ32::ONE, ProbabilityQ32::ONE),
            ] {
                let mut value = assignment();
                value.enumerated_candidate_digests = vec![Digest32::ZERO; count];
                value.legal_candidate_indices = vec![0; length];
                value.selected_candidate_indices = vec![1, 0, 1];
                value.delivered_candidate_indices = vec![0, 1];
                (value.assignment_propensity, value.delivery_propensity) = propensities;
                assert_eq!(
                    ledger.validate_retrieval_assignment(&value),
                    super::retrieval_validation_oracle::evaluate(&value)
                );
            }
        }
    }
}
