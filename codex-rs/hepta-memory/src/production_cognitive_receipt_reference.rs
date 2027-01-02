//! Full original receipt validation, independent of the HIA implementation.

use super::super::*;

impl ProductionCognitiveMutationReceiptV1 {
    pub(super) fn validate_original(&self) -> Result<(), ProductionWriterError> {
        if self.schema_version != PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION
            || self.namespace != PRODUCTION_COGNITIVE_MUTATION_NAMESPACE
            || self.external_effect
            || self.write_digest != production_cognitive_write_digest(&self.write)?
            || self.receipt_sha256 != self.compute_receipt_sha256()
        {
            return Err(ProductionWriterError::StaleReceipt);
        }
        Ok(())
    }

    pub(super) fn validate_with_digests_original<W, R>(
        &self,
        write: W,
        receipt: R,
    ) -> Result<(), ProductionWriterError>
    where
        W: FnOnce(&CognitiveWriteReceipt) -> Result<Sha256Digest, ProductionWriterError>,
        R: FnOnce(&ProductionCognitiveMutationReceiptV1) -> Sha256Digest,
    {
        if self.schema_version != PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION
            || self.namespace != PRODUCTION_COGNITIVE_MUTATION_NAMESPACE
            || self.external_effect
            || self.write_digest != write(&self.write)?
            || self.receipt_sha256 != receipt(self)
        {
            return Err(ProductionWriterError::StaleReceipt);
        }
        Ok(())
    }
}
