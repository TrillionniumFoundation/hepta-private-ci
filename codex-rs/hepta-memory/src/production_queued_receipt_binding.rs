//! HIA comparisons on complete receipt values; the original writer owns effects.
//!
//! The external verifier and current SQLx lease checks still run at each caller.
//! The original digest constructors run only after the same preceding receipt
//! checks have succeeded. No supplied hash, scope number, or native reply grants
//! writer authority, and no failure falls back to the Rust predicate.

use super::*;
use codex_utils_hia_native::NativeAbiError;

#[path = "production_queued_receipt_codec.rs"]
mod codec;
use codec::Field;
use codec::Policy;

pub(super) fn validate(
    writer: &ProductionDurableWriter,
    receipt: &ProductionQueuedReceipt,
) -> Result<(), ProductionWriterError> {
    validate_with(
        writer,
        receipt,
        &mut codex_utils_hia_native::production_queued_receipt_binding,
    )
}

fn validate_with(
    writer: &ProductionDurableWriter,
    receipt: &ProductionQueuedReceipt,
    call: &mut impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<(), ProductionWriterError> {
    let mut policy = Policy { call };
    policy.scalar(
        Field::Schema,
        u64::from(receipt.schema_version),
        u64::from(PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION),
    )?;
    policy.bytes(
        Field::Namespace,
        receipt.namespace.as_bytes(),
        PRODUCTION_DURABLE_WRITER_NAMESPACE.as_bytes(),
    )?;
    policy.bytes(
        Field::Lease,
        receipt.lease_id.as_bytes(),
        writer.lease_id().as_bytes(),
    )?;
    policy.bytes(
        Field::Owner,
        receipt.owner_agent_id.as_str().as_bytes(),
        writer.store.owner_agent_id().as_str().as_bytes(),
    )?;
    policy.bytes(
        Field::Grant,
        receipt.authority_grant_digest.as_str().as_bytes(),
        writer.authority.grant_digest.as_str().as_bytes(),
    )?;
    policy.scalar(
        Field::AuthorityEpoch,
        receipt.authority_epoch,
        writer.authority.authority_epoch,
    )?;
    policy.scalar(
        Field::OwnerEpoch,
        receipt.owner_epoch,
        writer.authority.owner_epoch,
    )?;
    policy.scalar(
        Field::Generation,
        receipt.generation,
        writer.lease.generation(),
    )?;
    policy.inherited(receipt.inherited_from_generation, receipt.generation)?;
    let fence = writer.authority.fencing_token_digest()?;
    policy.bytes(
        Field::Fence,
        receipt.fencing_token_digest.as_str().as_bytes(),
        fence.as_str().as_bytes(),
    )?;
    let payload = Sha256Digest::for_bytes(receipt.payload_json.as_bytes());
    policy.bytes(
        Field::Payload,
        receipt.payload_sha256.as_str().as_bytes(),
        payload.as_str().as_bytes(),
    )?;
    Ok(())
}

#[cfg(test)]
#[path = "production_queued_receipt_tests.rs"]
mod tests;
