use super::Reader;
use crate::AuthenticatedInputReservationRecordV1;
use crate::DurableLedgerError;
use crate::InputReservationContextV1;

pub(super) fn decode_reservation(
    reader: &mut Reader<'_>,
) -> Result<AuthenticatedInputReservationRecordV1, DurableLedgerError> {
    Ok(AuthenticatedInputReservationRecordV1 {
        record_id: reader.id()?,
        episode_id: reader.id()?,
        context: InputReservationContextV1 {
            ledger_binding: reader.digest()?,
            predecessor_chain_digest: reader.digest()?,
            run_start_owner: reader.id()?,
            run_start_sequence: u64::from_be_bytes(reader.take()?),
            run_start_record_digest: reader.digest()?,
            run_start_chain_digest: reader.digest()?,
            run_start_authentication_digest: reader.digest()?,
            capture_scope_digest: reader.digest()?,
            capture_sequence: u64::from_be_bytes(reader.take()?),
            capture_record_digest: reader.digest()?,
            capture_chain_digest: reader.digest()?,
            request_bytes: u32::from_be_bytes(reader.take()?),
            request_digest: reader.digest()?,
            run_context_bytes: u32::from_be_bytes(reader.take()?),
            run_context_digest: reader.digest()?,
            run_snapshot_digest: reader.digest()?,
            objective_digest: reader.digest()?,
            policy_digest: reader.digest()?,
            input_profile_digest: reader.digest()?,
            budget_digest: reader.digest()?,
            lifecycle_fence_digest: reader.digest()?,
            authority_epoch: u64::from_be_bytes(reader.take()?),
            lifecycle_generation: u64::from_be_bytes(reader.take()?),
        },
        generator_id: reader.id()?,
        generator_controller_id: reader.id()?,
        generator_credential_chain_digest: reader.digest()?,
        generator_signing_key_digest: reader.digest()?,
        generator_scope_digest: reader.digest()?,
        generator_authority_epoch: u64::from_be_bytes(reader.take()?),
        trust_distribution_digest: reader.digest()?,
        trust_generation: u64::from_be_bytes(reader.take()?),
        authentication_digest: reader.digest()?,
    })
}
