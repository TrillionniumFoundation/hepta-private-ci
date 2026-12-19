use super::Reader;
use crate::AuthenticatedDecisionRecordV3;
use crate::DecisionReservationBindingV1;
use crate::DurableLedgerError;
use crate::LedgerEvent;

pub(super) fn decode_reserved_decision(
    reader: &mut Reader<'_>,
) -> Result<AuthenticatedDecisionRecordV3, DurableLedgerError> {
    let len = u32::from_be_bytes(reader.take()?) as usize;
    if len > super::MAX_EVENT || len > reader.0.len() {
        return Err(DurableLedgerError::Corrupt);
    }
    let (nested, remaining) = reader.0.split_at(len);
    // Check the exact old tag before calling the shared decoder. Otherwise a
    // malicious nest of V3 frames could consume unbounded stack depth.
    if nested
        .strip_prefix(super::DOMAIN)
        .and_then(|bytes| bytes.first())
        != Some(&7)
    {
        return Err(DurableLedgerError::Corrupt);
    }
    let LedgerEvent::AuthenticatedDecisionV2(decision) = super::decode_event(nested)? else {
        return Err(DurableLedgerError::Corrupt);
    };
    reader.0 = remaining;
    Ok(AuthenticatedDecisionRecordV3 {
        decision,
        reservation: DecisionReservationBindingV1 {
            reservation_record_id: reader.id()?,
            reservation_sequence: u64::from_be_bytes(reader.take()?),
            reservation_event_digest: reader.digest()?,
            reservation_chain_digest: reader.digest()?,
            input_context_digest: reader.digest()?,
            canonical_envelope_digest: reader.digest()?,
            canonical_trace_digest: reader.digest()?,
            prepared_policy_digest: reader.digest()?,
        },
        trust_distribution_digest: reader.digest()?,
        trust_generation: u64::from_be_bytes(reader.take()?),
    })
}
