//! Observer outcomes retaining the complete identity of a reserved Decision V3.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AuthenticatedOutcomeRecordV2;
use crate::LedgerError;
use crate::LedgerEvent;
use crate::LedgerRecord;

/// Exact original Decision identity. Its event commits every reservation,
/// input, output and trust field; it must resolve through the same ledger owner.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ReservedOutcomeBindingV1 {
    pub decision_record_id: StableId,
    pub decision_sequence: u64,
    pub decision_event_digest: Digest32,
    pub decision_chain_digest: Digest32,
}

impl ReservedOutcomeBindingV1 {
    /// Derive a claim from a typed record, without authenticating its origin.
    pub fn for_decision(record: &LedgerRecord) -> Result<Self, LedgerError> {
        let LedgerEvent::AuthenticatedDecisionV3(value) = &record.event else {
            return Err(LedgerError::ReservedDecisionProfileRequired);
        };
        Ok(Self {
            decision_record_id: value.decision.record_id.clone(),
            decision_sequence: record.sequence.get(),
            decision_event_digest: record.event_digest,
            decision_chain_digest: record.chain_digest,
        })
    }

    pub(crate) fn validate(&self) -> Result<(), LedgerError> {
        if self.decision_sequence == 0
            || self.decision_event_digest.is_zero()
            || self.decision_chain_digest.is_zero()
        {
            return Err(LedgerError::ReservedDecisionBinding);
        }
        Ok(())
    }

    pub(crate) fn encode(&self, bytes: &mut Vec<u8>) {
        let id = self.decision_record_id.as_str().as_bytes();
        bytes.extend_from_slice(&(id.len() as u32).to_be_bytes());
        bytes.extend_from_slice(id);
        bytes.extend_from_slice(&self.decision_sequence.to_be_bytes());
        bytes.extend_from_slice(self.decision_event_digest.as_array());
        bytes.extend_from_slice(self.decision_chain_digest.as_array());
    }
}

/// A distinct durable event and signature profile, never a V2 outcome downgrade.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AuthenticatedReservedOutcomeRecordV3 {
    pub outcome: AuthenticatedOutcomeRecordV2,
    pub decision: ReservedOutcomeBindingV1,
}

pub(crate) fn encode_reserved_outcome(
    bytes: &mut Vec<u8>,
    value: &AuthenticatedReservedOutcomeRecordV3,
) {
    let nested = crate::ledger::encode_event(&LedgerEvent::AuthenticatedOutcomeV2(
        value.outcome.clone(),
    ));
    bytes.extend_from_slice(&(nested.len() as u32).to_be_bytes());
    bytes.extend_from_slice(&nested);
    value.decision.encode(bytes);
}
