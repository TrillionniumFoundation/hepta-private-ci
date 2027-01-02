//! One-way projection of original owner facts to the versioned data-only wire.
use codex_hepta_agent_protocol::cognitive_learning as wire;
use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::CandidateSetCompleteness;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::HistoricalRetrievalAssignmentV1;
use codex_hepta_learning_ledger::RetrievalAssignmentFact;

use super::RetrievalAppendIntentV2;
use super::RetrievalCommitProgressV2;
use super::RetrievalCommitQueryV2;
use super::RetrievalCommitStateV2;
use super::RetrievalRecordingErrorV2;

pub(crate) fn key(query: &RetrievalCommitQueryV2) -> wire::RetrievalCommitKeyV2 {
    wire::RetrievalCommitKeyV2 {
        owner_agent_id: query.owner().clone(),
        ledger_binding_digest: query.ledger_binding().to_string(),
        original_body_generation: query.body_generation(),
        operation_id: query.operation_id().to_string(),
        request_digest: query.request_digest().to_string(),
        record_id: query.record_id().to_string(),
        episode_id: query.episode_id().to_string(),
    }
}

pub(crate) fn progress(value: &RetrievalCommitProgressV2) -> wire::RetrievalCommitObservationV2 {
    let prepared = value
        .intent()
        .map(|intent: &RetrievalAppendIntentV2| assignment(intent.assignment()));
    let evidence = match value.state() {
        RetrievalCommitStateV2::NotSubmitted => wire::RetrievalCommitEvidenceV2::NotSubmitted,
        RetrievalCommitStateV2::Unresolved => wire::RetrievalCommitEvidenceV2::Unresolved {
            prepared_assignment: prepared,
        },
        RetrievalCommitStateV2::LedgerCommitted {
            append: receipt,
            witness_acknowledged,
        } => wire::RetrievalCommitEvidenceV2::Committed {
            assignment: prepared,
            append: append(receipt),
            witness_acknowledged: *witness_acknowledged,
        },
        RetrievalCommitStateV2::Historical {
            original,
            prepared_assignment_matched,
        } => observed(original, *prepared_assignment_matched),
    };
    wire::RetrievalCommitObservationV2 {
        key: key(value.query()),
        evidence,
    }
}

pub(crate) fn observed(
    row: &HistoricalRetrievalAssignmentV1,
    prepared_assignment_matched: bool,
) -> wire::RetrievalCommitEvidenceV2 {
    wire::RetrievalCommitEvidenceV2::Observed {
        assignment: assignment(&row.assignment),
        original_predecessor: row.predecessor.to_string(),
        append: append(&row.receipt.append),
        witness: wire::RetrievalWitnessV2 {
            sequence: row.receipt.witness.anchor.sequence,
            chain_digest: row.receipt.witness.anchor.chain_digest.to_string(),
            segment: row.receipt.witness.segment.map(|segment| segment as u64),
            sealed: row.receipt.witness.sealed,
        },
        witness_acknowledged: row.receipt.state == HistoricalAppendStateV1::WitnessAcknowledged,
        prepared_assignment_matched,
    }
}

pub(crate) fn failure(error: &RetrievalRecordingErrorV2) -> wire::CognitiveLearningFailureV2 {
    match error {
        RetrievalRecordingErrorV2::InvalidIdentity => {
            wire::CognitiveLearningFailureV2::InvalidRequest
        }
        RetrievalRecordingErrorV2::IdentityConflict => {
            wire::CognitiveLearningFailureV2::IntentConflict
        }
        RetrievalRecordingErrorV2::InvalidBridge(_) => {
            wire::CognitiveLearningFailureV2::AssignmentRejected
        }
        RetrievalRecordingErrorV2::WitnessUnacknowledged => {
            wire::CognitiveLearningFailureV2::WitnessUnacknowledged
        }
        RetrievalRecordingErrorV2::OriginalCommitObserved => {
            wire::CognitiveLearningFailureV2::OriginalCommitObserved
        }
        RetrievalRecordingErrorV2::WriterLock => wire::CognitiveLearningFailureV2::OwnerUnavailable,
        RetrievalRecordingErrorV2::Owner(_) | RetrievalRecordingErrorV2::WorkerUnresolved => {
            wire::CognitiveLearningFailureV2::SubmissionUnresolved
        }
    }
}

fn append(value: &AppendReceipt) -> wire::RetrievalAppendReceiptV2 {
    wire::RetrievalAppendReceiptV2 {
        sequence: value.sequence.get(),
        event_digest: value.event_digest.to_string(),
        chain_digest: value.chain_digest.to_string(),
        idempotent_replay: value.disposition == AppendDisposition::IdempotentReplay,
    }
}

pub(crate) fn assignment(value: &RetrievalAssignmentFact) -> wire::RetrievalAssignmentV2 {
    wire::RetrievalAssignmentV2 {
        cue_digest: value.cue_digest.to_string(),
        policy_digest: value.policy_digest.to_string(),
        source_completeness_digest: value.source_completeness_digest.to_string(),
        candidate_union_digest: value.candidate_union_digest.to_string(),
        recall_packet_digest: value.recall_packet_digest.to_string(),
        enumerated_candidate_digests: value
            .enumerated_candidate_digests
            .iter()
            .map(ToString::to_string)
            .collect(),
        legal_candidate_indices: value.legal_candidate_indices.clone(),
        selected_candidate_indices: value.selected_candidate_indices.clone(),
        delivered_candidate_indices: value.delivered_candidate_indices.clone(),
        context_exposed: value.context_exposed,
        published_context_digest: value
            .published_context_digest
            .map(|digest| digest.to_string()),
        omitted_by_policy_limits: value.omitted_by_policy_limits,
        assignment_propensity_q32: value.assignment_propensity.raw(),
        downstream_policy_digest: value
            .downstream_policy_digest
            .map(|digest| digest.to_string()),
        delivery_propensity_q32: value.delivery_propensity.raw(),
        candidate_set_complete: value.completeness == CandidateSetCompleteness::Complete,
        support_digest: value.support_digest.to_string(),
    }
}
