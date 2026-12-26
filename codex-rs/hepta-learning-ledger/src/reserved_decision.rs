//! Explicit original-reservation ancestry for a staged ledger Decision V3.
//!
//! These pure-core values are assertions, not signatures or worker capabilities.
//! Production admission and actual worker completion require separate typed
//! owners. Existing V1/V2 consumers cannot discard this ancestry.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AuthenticatedDecisionRecordV2;
use crate::InputReservationContextV1;
use crate::LedgerError;
use crate::LedgerEvent;

/// Original chain identity plus the actual output commitments that a later
/// production Generator must sign after the reserved worker has completed.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DecisionReservationBindingV1 {
    pub reservation_record_id: StableId,
    pub reservation_sequence: u64,
    pub reservation_event_digest: Digest32,
    pub reservation_chain_digest: Digest32,
    pub input_context_digest: Digest32,
    pub canonical_envelope_digest: Digest32,
    pub canonical_trace_digest: Digest32,
    pub prepared_policy_digest: Digest32,
}

/// A separate ledger format. Reusing the complete V2 field representation does
/// not make its inner value a V2-signed event or permit a compatibility downgrade.
/// The authentication digest belongs to the future independent V3 payload.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AuthenticatedDecisionRecordV3 {
    pub decision: AuthenticatedDecisionRecordV2,
    pub reservation: DecisionReservationBindingV1,
    pub trust_distribution_digest: Digest32,
    pub trust_generation: u64,
}

/// Commit every bounded original input-context field without including results.
pub fn input_reservation_context_digest_v1(
    context: &InputReservationContextV1,
) -> Result<Digest32, LedgerError> {
    context.validate_structure()?;
    let mut bytes = b"hepta.learning-ledger.input-reservation-context.v1".to_vec();
    crate::input_reservation::encode_context(&mut bytes, context);
    Ok(Digest32::of_bytes(&bytes))
}

impl AuthenticatedDecisionRecordV3 {
    pub(crate) fn validate_binding_structure(&self) -> Result<(), LedgerError> {
        if self.reservation.reservation_sequence == 0 || self.trust_generation == 0 {
            return Err(LedgerError::ReservedDecisionBinding);
        }
        for digest in [
            self.reservation.reservation_event_digest,
            self.reservation.reservation_chain_digest,
            self.reservation.input_context_digest,
            self.reservation.canonical_envelope_digest,
            self.reservation.canonical_trace_digest,
            self.reservation.prepared_policy_digest,
            self.trust_distribution_digest,
        ] {
            if digest.is_zero() {
                return Err(LedgerError::EmptyDigest("reserved decision commitment"));
            }
        }
        Ok(())
    }
}

pub(crate) fn encode_reserved_decision(bytes: &mut Vec<u8>, value: &AuthenticatedDecisionRecordV3) {
    // A bounded, explicitly tagged nested V2 field representation keeps its
    // existing encoder unchanged. The decoder accepts only nested tag 7, never
    // recursive tag 11. The outer event digest always includes its new tag 11.
    let decision = crate::ledger::encode_event(&LedgerEvent::AuthenticatedDecisionV2(
        value.decision.clone(),
    ));
    bytes.extend_from_slice(&(decision.len() as u32).to_be_bytes());
    bytes.extend_from_slice(&decision);
    let binding = &value.reservation;
    let id = binding.reservation_record_id.as_str().as_bytes();
    bytes.extend_from_slice(&(id.len() as u32).to_be_bytes());
    bytes.extend_from_slice(id);
    bytes.extend_from_slice(&binding.reservation_sequence.to_be_bytes());
    for digest in [
        binding.reservation_event_digest,
        binding.reservation_chain_digest,
        binding.input_context_digest,
        binding.canonical_envelope_digest,
        binding.canonical_trace_digest,
        binding.prepared_policy_digest,
        value.trust_distribution_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&value.trust_generation.to_be_bytes());
}
