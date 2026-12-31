//! Read-only projection of one active, independently witnessed retrieval fact.
//!
//! The returned view borrows the existing owner. It records an observation at
//! one ledger binding and witness frontier; it is not a permanent currentness,
//! model-delivery, reward, training, or write capability. A later consumer must
//! query the owner again before relying on the fact's active status.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::LedgerWriter;
use super::ProductionLedgerError;
use super::validate_witness_state;
use crate::AppendReceipt;
use crate::LedgerEvent;
use crate::LedgerRecord;
use crate::LedgerWitnessFrontier;
use crate::RetrievalAssignmentFact;

/// One owner-verified observation, with no public constructor or deserializer.
///
/// The lifetime keeps the source writer borrowed while the view is used. Data
/// copied from its getters is historical evidence, not a renewed authorization.
#[derive(Debug)]
pub struct VerifiedRetrievalAssignmentV1<'owner> {
    ledger_binding_digest: Digest32,
    record: &'owner LedgerRecord,
    assignment: &'owner RetrievalAssignmentFact,
    witness: LedgerWitnessFrontier,
}

impl VerifiedRetrievalAssignmentV1<'_> {
    #[must_use]
    pub fn ledger_binding_digest(&self) -> Digest32 {
        self.ledger_binding_digest
    }

    #[must_use]
    pub fn record(&self) -> &LedgerRecord {
        self.record
    }

    #[must_use]
    pub fn assignment(&self) -> &RetrievalAssignmentFact {
        self.assignment
    }

    #[must_use]
    pub fn witness(&self) -> LedgerWitnessFrontier {
        self.witness
    }
}

impl LedgerWriter {
    /// Select the row named by an append result through this configured owner.
    /// The original sequence and chain digest must still name that exact row;
    /// its current active/witness checks are the same as every other projection.
    /// This performs no append and does not promote the receipt to a grant.
    pub fn current_retrieval_assignment_from_receipt(
        &self,
        record_id: &StableId,
        receipt: &AppendReceipt,
    ) -> Result<VerifiedRetrievalAssignmentV1<'_>, ProductionLedgerError> {
        let view = self.current_retrieval_assignment(
            self.backend.binding(),
            record_id,
            receipt.event_digest,
        )?;
        if view.record().sequence != receipt.sequence
            || view.record().chain_digest != receipt.chain_digest
        {
            return Err(ProductionLedgerError::Binding(
                "retrieval projection original append receipt",
            ));
        }
        Ok(view)
    }

    /// Read the exact active assignment from this already-open writer.
    ///
    /// The expected binding and event digest must come from the original owner
    /// observation. Caller-created facts and a matching record ID alone are not
    /// accepted. This operation never appends, repairs a witness, or materializes
    /// a copy of the complete ledger. A committed but unwitnessed row is refused.
    pub fn current_retrieval_assignment(
        &self,
        expected_ledger_binding: Digest32,
        record_id: &StableId,
        expected_event_digest: Digest32,
    ) -> Result<VerifiedRetrievalAssignmentV1<'_>, ProductionLedgerError> {
        if expected_ledger_binding.is_zero() || self.backend.binding() != expected_ledger_binding {
            return Err(ProductionLedgerError::Binding(
                "retrieval projection ledger binding",
            ));
        }
        if expected_event_digest.is_zero() {
            return Err(ProductionLedgerError::Binding(
                "retrieval projection event digest",
            ));
        }

        let core = self.backend.core()?;
        let witness = self.witness.frontier()?;
        validate_witness_state(core.records(), self.backend.frontier()?, witness)?;
        let record = core
            .active_record_by_id(record_id)?
            .ok_or(ProductionLedgerError::Binding(
                "active retrieval assignment",
            ))?;
        if record.event_digest != expected_event_digest {
            return Err(ProductionLedgerError::Binding(
                "retrieval projection event digest",
            ));
        }
        let LedgerEvent::RetrievalAssignment(assignment) = &record.event else {
            return Err(ProductionLedgerError::Binding(
                "retrieval assignment record kind",
            ));
        };
        if record.sequence.get() > witness.anchor.sequence {
            return Err(ProductionLedgerError::WitnessLag);
        }

        Ok(VerifiedRetrievalAssignmentV1 {
            ledger_binding_digest: expected_ledger_binding,
            record,
            assignment,
            witness,
        })
    }
}

#[cfg(test)]
#[path = "retrieval_projection_tests.rs"]
mod tests;
