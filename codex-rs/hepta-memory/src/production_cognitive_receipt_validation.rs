//! Preserve both original digest computations around three HIA decisions.

use super::CognitiveWriteReceipt;
use super::ProductionCognitiveMutationReceiptV1;
use super::ProductionWriterError;
use super::Sha256Digest;
use super::production_cognitive_write_digest;
use codex_utils_hia_native::NativeAbiError;

#[path = "production_cognitive_receipt_codec.rs"]
mod codec;

use codec::Decision;
use codec::Frame;

pub(super) fn validate(
    receipt: &ProductionCognitiveMutationReceiptV1,
) -> Result<(), ProductionWriterError> {
    validate_with(
        receipt,
        production_cognitive_write_digest,
        ProductionCognitiveMutationReceiptV1::compute_receipt_sha256,
        codex_utils_hia_native::production_cognitive_receipt_validation,
    )
}

fn validate_with<W, R, F>(
    receipt: &ProductionCognitiveMutationReceiptV1,
    write_digest: W,
    receipt_digest: R,
    mut call: F,
) -> Result<(), ProductionWriterError>
where
    W: FnOnce(&CognitiveWriteReceipt) -> Result<Sha256Digest, ProductionWriterError>,
    R: FnOnce(&ProductionCognitiveMutationReceiptV1) -> Sha256Digest,
    F: FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
{
    if let Decision::Stale = Frame::header(receipt)?.invoke(&mut call)? {
        return Err(ProductionWriterError::StaleReceipt);
    }
    // Preserve the original fallible serialization/digest operation and error.
    let computed_write = write_digest(&receipt.write)?;
    if let Decision::Stale =
        Frame::write_digest(&receipt.write_digest, &computed_write)?.invoke(&mut call)?
    {
        return Err(ProductionWriterError::StaleReceipt);
    }
    // This call remains after a successful complete write-digest comparison.
    let computed_receipt = receipt_digest(receipt);
    match Frame::receipt_digest(&receipt.receipt_sha256, &computed_receipt)?.invoke(&mut call)? {
        Decision::Proceed => Ok(()),
        Decision::Stale => Err(ProductionWriterError::StaleReceipt),
    }
}

#[cfg(test)]
#[path = "production_cognitive_receipt_reference.rs"]
mod reference;

#[cfg(test)]
#[path = "production_cognitive_receipt_tests.rs"]
mod tests;
