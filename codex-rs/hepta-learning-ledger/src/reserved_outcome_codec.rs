use super::Reader;
use crate::AuthenticatedReservedOutcomeRecordV3;
use crate::DurableLedgerError;
use crate::LedgerEvent;
use crate::ReservedOutcomeBindingV1;

pub(super) fn decode_reserved_outcome(
    reader: &mut Reader<'_>,
) -> Result<AuthenticatedReservedOutcomeRecordV3, DurableLedgerError> {
    let len = u32::from_be_bytes(reader.take()?) as usize;
    if len > super::MAX_EVENT || len > reader.0.len() {
        return Err(DurableLedgerError::Corrupt);
    }
    let (nested, remaining) = reader.0.split_at(len);
    // Reject recursive nesting before entering the shared bounded decoder.
    if nested
        .strip_prefix(super::DOMAIN)
        .and_then(|bytes| bytes.first())
        != Some(&4)
    {
        return Err(DurableLedgerError::Corrupt);
    }
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = super::decode_event(nested)? else {
        return Err(DurableLedgerError::Corrupt);
    };
    reader.0 = remaining;
    Ok(AuthenticatedReservedOutcomeRecordV3 {
        outcome,
        decision: ReservedOutcomeBindingV1 {
            decision_record_id: reader.id()?,
            decision_sequence: u64::from_be_bytes(reader.take()?),
            decision_event_digest: reader.digest()?,
            decision_chain_digest: reader.digest()?,
        },
    })
}
