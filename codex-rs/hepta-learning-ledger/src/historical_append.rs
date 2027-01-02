//! Read-only reconciliation of an exact previously admitted append.
//!
//! The current owner authenticates historical facts through its already verified
//! ledger and independent witness. Expiry or revocation does not erase that
//! history. These receipts never authorize new appends, training or model use.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AppendDisposition;
use crate::AppendReceipt;
use crate::AuthenticatedDecisionRecordV2;
use crate::AuthenticatedInputReservationRecordV1;
use crate::AuthenticatedOutcomeRecordV2;
use crate::AuthenticatedOutcomeTerminality;
use crate::AuthenticatedOutcomeV1;
use crate::CreditAllocationBatchRecordV2;
use crate::CreditAllocationBatchV1;
use crate::CreditAllocationRecordV2;
use crate::LearningEvidenceRoleV1;
use crate::LedgerEvent;
use crate::LedgerRecord;
use crate::LedgerWitnessFrontier;
use crate::OutcomeTerminalityV1;
use crate::RetrievalAssignmentFact;
use crate::SignedLearningEvidenceV1;
use crate::causal_v2::canonical_credit_batch_receipt;
use crate::causal_v2::historical_credit_digest;

use super::LedgerWriter;
use super::ProductionDecisionV2;
use super::ProductionInputReservationV1;
use super::ProductionLedgerError;
use super::credit_batch_signing_payload_v2;
use super::decision_signing_payload_v2;
use super::input_reservation_signing_payload_v1;
use super::outcome_signing_payload_v2;
use super::signed_evidence_digest;
use super::validate_production_completeness;
use super::validate_witness_state;

#[path = "reserved_decision_writer.rs"]
mod reserved_decision_writer;
pub use reserved_decision_writer::ProductionReservedDecisionV3;
pub use reserved_decision_writer::reserved_decision_signing_payload_v3;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HistoricalAppendStateV1 {
    WitnessAcknowledged,
    LedgerCommittedUnacknowledged,
}

/// Historical fact from the existing owner, not a new acknowledgement or grant.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HistoricalAppendReceiptV1 {
    pub state: HistoricalAppendStateV1,
    pub ledger_binding_digest: Digest32,
    pub append: AppendReceipt,
    pub witness: LedgerWitnessFrontier,
}

/// Complete stored retrieval fact and its historical acknowledgement state.
///
/// This is historical data, not a current context, learning grant or proof of
/// provider/model attachment. It does not recover a missing external request.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HistoricalRetrievalAssignmentV1 {
    pub assignment: RetrievalAssignmentFact,
    pub predecessor: Digest32,
    pub receipt: HistoricalAppendReceiptV1,
}

impl LedgerWriter {
    /// Read an original retrieval assignment from this ledger and witness.
    ///
    /// The expected binding, record and episode identify the original ledger
    /// event. Complete content comes only from that owner's verified history;
    /// no caller snapshot or reconstructed assignment is accepted.
    ///
    /// None means not observed at this read, not permission to replay a write.
    /// A poisoned witness is an error. A valid one-record witness lag preserves
    /// LedgerCommittedUnacknowledged and never advances the witness.
    pub fn historical_retrieval_assignment(
        &self,
        expected_ledger_binding: Digest32,
        record_id: &StableId,
        expected_episode_id: &StableId,
    ) -> Result<Option<HistoricalRetrievalAssignmentV1>, ProductionLedgerError> {
        if self.backend.binding() != expected_ledger_binding {
            return Err(ProductionLedgerError::Binding(
                "historical retrieval ledger binding",
            ));
        }
        let Some((record, witness)) = self.historical_record(record_id)? else {
            return Ok(None);
        };
        let LedgerEvent::RetrievalAssignment(assignment) = &record.event else {
            return Err(ProductionLedgerError::Binding("historical retrieval type"));
        };
        if &assignment.episode_id != expected_episode_id {
            return Err(ProductionLedgerError::Binding(
                "historical retrieval episode",
            ));
        }
        let receipt = self.historical_receipt(record, witness, record.event.clone())?;
        Ok(Some(HistoricalRetrievalAssignmentV1 {
            assignment: assignment.clone(),
            predecessor: record.predecessor_chain_digest,
            receipt,
        }))
    }

    /// Inspect the exact original reservation even after signer expiry, trust
    /// rotation or record withdrawal. This never advances the witness, retries
    /// execution or constructs FreshAcknowledgedInputReservationV1.
    pub fn historical_input_reservation_receipt_v1(
        &self,
        request: &ProductionInputReservationV1,
        evidence: &SignedLearningEvidenceV1,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError> {
        let Some((record, witness)) = self.historical_record(&request.record_id)? else {
            return Ok(None);
        };
        let LedgerEvent::AuthenticatedInputReservationV1(original) = &record.event else {
            return Err(ProductionLedgerError::Binding(
                "historical input reservation type",
            ));
        };
        let payload = input_reservation_signing_payload_v1(request)?;
        if request.context.ledger_binding != self.backend.binding()
            || record.predecessor_chain_digest != request.context.predecessor_chain_digest
            || evidence.role != LearningEvidenceRoleV1::Generator
            || evidence.principal_id != original.generator_id
            || evidence.payload_digest != Digest32::of_bytes(&payload)
        {
            return Err(ProductionLedgerError::Binding(
                "historical input reservation request",
            ));
        }
        let expected = AuthenticatedInputReservationRecordV1 {
            record_id: request.record_id.clone(),
            episode_id: request.episode_id.clone(),
            context: request.context.clone(),
            generator_id: original.generator_id.clone(),
            generator_controller_id: original.generator_controller_id.clone(),
            generator_credential_chain_digest: original.generator_credential_chain_digest,
            generator_signing_key_digest: original.generator_signing_key_digest,
            generator_scope_digest: original.generator_scope_digest,
            generator_authority_epoch: original.generator_authority_epoch,
            trust_distribution_digest: request.expected_trust_distribution_digest,
            trust_generation: request.expected_trust_generation,
            authentication_digest: signed_evidence_digest(evidence),
        };
        self.historical_receipt(
            record,
            witness,
            LedgerEvent::AuthenticatedInputReservationV1(expected),
        )
        .map(Some)
    }

    /// Inspect the exact original Decision and evidence without admitting it.
    ///
    /// Current evidence expiry/revocation is deliberately irrelevant. The
    /// original signed-evidence commitment and complete stored event must match.
    /// An absent record returns None; a conflicting request is an error. Neither
    /// result authorizes a retry, re-signing or a witness advance.
    pub fn historical_decision_receipt(
        &self,
        expected_predecessor: Digest32,
        request: &ProductionDecisionV2,
        evidence: &SignedLearningEvidenceV1,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError> {
        let Some((record, witness)) = self.historical_record(&request.record_id)? else {
            return Ok(None);
        };
        let LedgerEvent::AuthenticatedDecisionV2(original) = &record.event else {
            return Err(ProductionLedgerError::Binding("historical Decision type"));
        };
        let payload = decision_signing_payload_v2(request)?;
        if record.predecessor_chain_digest != expected_predecessor
            || evidence.role != LearningEvidenceRoleV1::Generator
            || evidence.principal_id != original.generator_id
            || evidence.payload_digest != Digest32::of_bytes(&payload)
        {
            return Err(ProductionLedgerError::Binding(
                "historical Decision request",
            ));
        }
        // Preserve the ledger's canonical event identity, including candidate
        // permutation semantics. The shared readonly path below uses prepare,
        // but never applies its result or advances the witness.
        let expected = AuthenticatedDecisionRecordV2 {
            record_id: request.record_id.clone(),
            episode_id: request.episode_id.clone(),
            run_snapshot_digest: request.run_snapshot_digest,
            objective_digest: request.objective_digest,
            policy_digest: request.policy_digest,
            generator_id: original.generator_id.clone(),
            generator_controller_id: original.generator_controller_id.clone(),
            generator_credential_chain_digest: original.generator_credential_chain_digest,
            generator_signing_key_digest: original.generator_signing_key_digest,
            generator_scope_digest: original.generator_scope_digest,
            generator_authority_epoch: original.generator_authority_epoch,
            candidate_ids: request.candidate_ids.clone(),
            selected_candidate_id: request.selected_candidate_id.clone(),
            selected_propensity: request.selected_propensity,
            candidate_completeness_digest: validate_production_completeness(request)?,
            support_digest: request.support_digest,
            authentication_digest: signed_evidence_digest(evidence),
        };
        self.historical_receipt(
            record,
            witness,
            LedgerEvent::AuthenticatedDecisionV2(expected),
        )
        .map(Some)
    }

    /// Inspect an exact original Outcome without refreshing Observer authority.
    ///
    /// Revoked or corrected source records remain historical facts. Current
    /// training eligibility must still be checked through the normal owner API.
    pub fn historical_outcome_receipt(
        &self,
        expected_predecessor: Digest32,
        outcome: &AuthenticatedOutcomeV1,
        evidence: &SignedLearningEvidenceV1,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError> {
        let Some((record, witness)) = self.historical_record(&outcome.record_id)? else {
            return Ok(None);
        };
        let LedgerEvent::AuthenticatedOutcomeV2(original) = &record.event else {
            return Err(ProductionLedgerError::Binding("historical Outcome type"));
        };
        if record.predecessor_chain_digest != expected_predecessor
            || evidence.role != LearningEvidenceRoleV1::Observer
            || evidence.principal_id != original.observer_id
            || evidence.payload_digest != Digest32::of_bytes(&outcome_signing_payload_v2(outcome))
        {
            return Err(ProductionLedgerError::Binding("historical Outcome request"));
        }
        let expected = AuthenticatedOutcomeRecordV2 {
            record_id: outcome.record_id.clone(),
            outcome_id: outcome.outcome_id.clone(),
            episode_id: outcome.episode_id.clone(),
            observer_id: outcome.observer.principal_id.clone(),
            observer_controller_id: original.observer_controller_id.clone(),
            observer_credential_chain_digest: outcome.observer.credential_chain_digest,
            observer_signing_key_digest: outcome.observer.signing_key_digest,
            observer_scope_digest: outcome.observer.scope_digest,
            observer_authority_epoch: outcome.observer.authority_epoch,
            observed_at: outcome.observed_at,
            value: outcome.value,
            unit_profile_digest: outcome.unit_profile_digest,
            support_digest: outcome.support_digest,
            latest_observable_at: outcome.watermark.latest_observable_at,
            expected_delay_profile_digest: outcome.watermark.expected_delay_profile_digest,
            terminality: match outcome.watermark.terminality {
                OutcomeTerminalityV1::Pending => AuthenticatedOutcomeTerminality::Pending,
                OutcomeTerminalityV1::Censored => AuthenticatedOutcomeTerminality::Censored,
                OutcomeTerminalityV1::Terminal => AuthenticatedOutcomeTerminality::Terminal,
            },
            censoring_reason: outcome.watermark.censoring_reason.clone(),
            correction_predecessor: outcome.watermark.correction_predecessor.clone(),
            finalized_at: outcome.watermark.finalized_at,
            authentication_digest: signed_evidence_digest(evidence),
        };
        self.historical_receipt(
            record,
            witness,
            LedgerEvent::AuthenticatedOutcomeV2(expected),
        )
        .map(Some)
    }

    /// Recover a previously submitted credit intent without executing a write.
    ///
    /// Match the original evidence and predecessor against recovered history.
    /// Current trust and time apply to new requests only. This result grants
    /// no permission to allocate again or to advance the witness.
    pub fn historical_credit_receipt(
        &self,
        expected_predecessor: Digest32,
        batch: &CreditAllocationBatchV1,
        evidence: &SignedLearningEvidenceV1,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError> {
        let Some((record, witness)) = self.historical_record(&batch.batch_id)? else {
            return Ok(None);
        };
        let LedgerEvent::CreditBatchV2(original) = &record.event else {
            return Err(ProductionLedgerError::Binding("historical credit type"));
        };
        if record.predecessor_chain_digest != expected_predecessor
            || evidence.role != LearningEvidenceRoleV1::CreditAllocator
            || evidence.principal_id != original.allocator_id
            || evidence.principal_id != batch.allocator.principal_id
        {
            return Err(ProductionLedgerError::Binding("historical credit request"));
        }
        let digest = historical_credit_digest(batch)?;
        let payload = credit_batch_signing_payload_v2(batch, digest);
        if evidence.payload_digest != Digest32::of_bytes(&payload) {
            return Err(ProductionLedgerError::Binding("historical credit payload"));
        }
        // Only the original verified controller comes from the event. The
        // allocator, allocations, residual, support and evidence are supplied
        // by the caller and compared by the existing canonical replay path.
        let expected = CreditAllocationBatchRecordV2 {
            record_id: batch.batch_id.clone(),
            batch_id: batch.batch_id.clone(),
            episode_id: batch.episode_id.clone(),
            outcome_id: batch.outcome_id.clone(),
            allocator_id: batch.allocator.principal_id.clone(),
            allocator_controller_id: original.allocator_controller_id.clone(),
            allocator_credential_chain_digest: batch.allocator.credential_chain_digest,
            allocator_signing_key_digest: batch.allocator.signing_key_digest,
            allocator_scope_digest: batch.allocator.scope_digest,
            allocator_authority_epoch: batch.allocator.authority_epoch,
            terminal_outcome: batch.terminal_outcome,
            allocations: batch
                .allocations
                .iter()
                .map(|allocation| CreditAllocationRecordV2 {
                    target_artifact_id: allocation.target_id.clone(),
                    credit: allocation.credit,
                })
                .collect(),
            conservation_residual: batch.conservation_residual,
            support_digest: batch.support_digest,
            authentication_digest: signed_evidence_digest(evidence),
        };
        self.historical_receipt(record, witness, LedgerEvent::CreditBatchV2(expected))
            .map(Some)
    }

    /// Inspect the exact original conserved CreditBatch, including its original
    /// signed evidence. This neither refreshes allocator authority nor advances
    /// a witness that has not acknowledged the durable event.
    ///
    /// Allocation permutation follows the existing canonical batch identity.
    /// Missing local history is not evidence that an external effect never ran.
    pub fn historical_credit_batch_receipt(
        &self,
        expected_predecessor: Digest32,
        batch: &CreditAllocationBatchV1,
        evidence: &SignedLearningEvidenceV1,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError> {
        let Some((record, witness)) = self.historical_record(&batch.batch_id)? else {
            return Ok(None);
        };
        self.historical_credit_batch_for_record(
            record,
            witness,
            expected_predecessor,
            batch,
            evidence,
        )
    }

    /// Inspect an already stored batch using its recorded predecessor.
    ///
    /// This is the read-only counterpart of `append_credit_batch_current`:
    /// unrelated facts may precede the original credit. The predecessor comes
    /// from this same validated owner's record, never from the current head or
    /// from an invented historical time. Complete original inputs and evidence
    /// still pass the same exact-record check as the explicit-predecessor API.
    pub fn historical_credit_batch_receipt_at_recorded_predecessor(
        &self,
        batch: &CreditAllocationBatchV1,
        evidence: &SignedLearningEvidenceV1,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError> {
        let Some((record, witness)) = self.historical_record(&batch.batch_id)? else {
            return Ok(None);
        };
        self.historical_credit_batch_for_record(
            record,
            witness,
            record.predecessor_chain_digest,
            batch,
            evidence,
        )
    }

    fn historical_credit_batch_for_record(
        &self,
        record: &LedgerRecord,
        witness: LedgerWitnessFrontier,
        expected_predecessor: Digest32,
        batch: &CreditAllocationBatchV1,
        evidence: &SignedLearningEvidenceV1,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError> {
        let LedgerEvent::CreditBatchV2(original) = &record.event else {
            return Err(ProductionLedgerError::Binding(
                "historical CreditBatch type",
            ));
        };
        crate::causal_v2::validate_credit_batch_shape(batch)?;
        let canonical = canonical_credit_batch_receipt(batch.clone())?;
        let payload = credit_batch_signing_payload_v2(batch, canonical.batch_digest);
        if record.predecessor_chain_digest != expected_predecessor
            || evidence.role != LearningEvidenceRoleV1::CreditAllocator
            || evidence.principal_id != original.allocator_id
            || evidence.payload_digest != Digest32::of_bytes(&payload)
        {
            return Err(ProductionLedgerError::Binding(
                "historical CreditBatch request",
            ));
        }
        let expected = CreditAllocationBatchRecordV2 {
            record_id: batch.batch_id.clone(),
            batch_id: batch.batch_id.clone(),
            episode_id: batch.episode_id.clone(),
            outcome_id: batch.outcome_id.clone(),
            allocator_id: batch.allocator.principal_id.clone(),
            allocator_controller_id: original.allocator_controller_id.clone(),
            allocator_credential_chain_digest: batch.allocator.credential_chain_digest,
            allocator_signing_key_digest: batch.allocator.signing_key_digest,
            allocator_scope_digest: batch.allocator.scope_digest,
            allocator_authority_epoch: batch.allocator.authority_epoch,
            terminal_outcome: batch.terminal_outcome,
            allocations: batch
                .allocations
                .iter()
                .map(|allocation| CreditAllocationRecordV2 {
                    target_artifact_id: allocation.target_id.clone(),
                    credit: allocation.credit,
                })
                .collect(),
            conservation_residual: batch.conservation_residual,
            support_digest: batch.support_digest,
            authentication_digest: signed_evidence_digest(evidence),
        };
        self.historical_receipt(record, witness, LedgerEvent::CreditBatchV2(expected))
            .map(Some)
    }

    fn historical_record(
        &self,
        record_id: &StableId,
    ) -> Result<Option<(&LedgerRecord, LedgerWitnessFrontier)>, ProductionLedgerError> {
        let core = self.backend.core()?;
        let records = core.records();
        let frontier = self.backend.frontier()?;
        // A poisoned witness is not a readable historical proof. Its owner must
        // recover it through the existing file lifecycle; this query never does.
        let witness = self.witness.frontier()?;
        validate_witness_state(records, frontier, witness)?;
        Ok(core
            .record_by_id(record_id)?
            .map(|record| (record, witness)))
    }

    fn historical_receipt(
        &self,
        record: &LedgerRecord,
        witness: LedgerWitnessFrontier,
        expected: LedgerEvent,
    ) -> Result<HistoricalAppendReceiptV1, ProductionLedgerError> {
        // This existing pure check canonicalizes the event, checks its complete
        // digest against the historical index, and returns the original record.
        // Only its exact replay branch is accepted; prepare alone writes nothing.
        let replay = self.backend.core()?.prepare(expected)?;
        if replay.disposition != AppendDisposition::IdempotentReplay || &replay.record != record {
            return Err(ProductionLedgerError::Binding("historical append record"));
        }
        Ok(HistoricalAppendReceiptV1 {
            state: if record.sequence.get() <= witness.anchor.sequence {
                HistoricalAppendStateV1::WitnessAcknowledged
            } else {
                // validate_witness_state permits at most the final record to
                // be ahead. This does not upgrade that commit to an ACK.
                HistoricalAppendStateV1::LedgerCommittedUnacknowledged
            },
            ledger_binding_digest: self.backend.binding(),
            append: AppendReceipt {
                disposition: AppendDisposition::IdempotentReplay,
                sequence: record.sequence,
                event_digest: record.event_digest,
                chain_digest: record.chain_digest,
            },
            witness,
        })
    }
}
