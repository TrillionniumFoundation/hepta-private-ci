//! The write path validates the live allocator before entering this module.
//! Historical comparison uses only the commitment of an already stored event.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use super::CausalV2Error;
use super::CreditAllocationBatchV1;
use super::CreditAllocationReceiptV1;
use super::MAX_CREDIT_ALLOCATIONS;
use super::push_id;
use super::push_principal;
use super::require_digest;

pub(crate) fn historical_credit_digest(
    batch: &CreditAllocationBatchV1,
) -> Result<Digest32, CausalV2Error> {
    // Bound the borrowed input before copying the vector for canonical sorting.
    if batch.allocations.len() > MAX_CREDIT_ALLOCATIONS {
        return Err(CausalV2Error::CreditLimit);
    }
    Ok(canonical_credit_batch(batch.clone())?.batch_digest)
}

pub(super) fn canonical_credit_batch(
    mut batch: CreditAllocationBatchV1,
) -> Result<CreditAllocationReceiptV1, CausalV2Error> {
    require_digest(batch.support_digest, "credit support")?;
    if !batch.finalized {
        return Err(CausalV2Error::CreditNotFinalized);
    }
    if batch.allocations.is_empty() || batch.allocations.len() > MAX_CREDIT_ALLOCATIONS {
        return Err(CausalV2Error::CreditLimit);
    }
    batch
        .allocations
        .sort_by_key(|allocation| allocation.target_id.clone());
    for adjacent in batch.allocations.windows(2) {
        if adjacent[0].target_id == adjacent[1].target_id {
            return Err(CausalV2Error::DuplicateCreditTarget(
                adjacent[0].target_id.to_string(),
            ));
        }
    }

    let allocated = batch
        .allocations
        .iter()
        .try_fold(0_i128, |sum, allocation| {
            sum.checked_add(i128::from(allocation.credit.raw()))
                .ok_or(CausalV2Error::Arithmetic)
        })?;
    let conserved = allocated
        .checked_add(i128::from(batch.conservation_residual.raw()))
        .ok_or(CausalV2Error::Arithmetic)?;
    if conserved != i128::from(batch.terminal_outcome.raw()) {
        return Err(CausalV2Error::CreditConservation);
    }

    let mut bytes = b"hepta.learning-ledger.credit-allocation-batch.v1".to_vec();
    push_id(&mut bytes, &batch.batch_id);
    push_id(&mut bytes, &batch.episode_id);
    push_id(&mut bytes, &batch.outcome_id);
    push_principal(&mut bytes, &batch.allocator);
    bytes.extend_from_slice(&batch.terminal_outcome.raw().to_be_bytes());
    bytes.extend_from_slice(
        &u32::try_from(batch.allocations.len())
            .map_err(|_| CausalV2Error::Arithmetic)?
            .to_be_bytes(),
    );
    for allocation in &batch.allocations {
        push_id(&mut bytes, &allocation.target_id);
        bytes.extend_from_slice(&allocation.credit.raw().to_be_bytes());
    }
    bytes.extend_from_slice(&batch.conservation_residual.raw().to_be_bytes());
    bytes.extend_from_slice(batch.support_digest.as_array());
    bytes.push(u8::from(batch.finalized));
    Ok(CreditAllocationReceiptV1 {
        batch_id: batch.batch_id,
        allocation_count: u32::try_from(batch.allocations.len())
            .map_err(|_| CausalV2Error::Arithmetic)?,
        conservation_residual: batch.conservation_residual,
        batch_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
    })
}
