use serde::Serialize;

use super::ContextCompilerV2Error;
use super::ContextDeliveryPreparationV2;

const PREPARATION_ARCHIVE_SCHEMA: &str = "hepta.context-delivery-preparation-archive.v2";

#[derive(Serialize)]
struct PreparationArchiveV2 {
    schema: &'static str,
    preparation_id: String,
    attachment_digest: String,
    serialization_receipt_digest: String,
    payload_digest: String,
    model_profile_digest: String,
    provider_id_digest: String,
    provider_model_digest: String,
    admission_verifier_digest: String,
    admission_snapshot_digest: String,
    admission_snapshot_verification_digest: String,
    admission_snapshot_observed_unix_ms: u64,
    revocation_epoch: u64,
    preparation_digest: String,
}

impl ContextDeliveryPreparationV2 {
    /// Serializes the construction-closed preparation without raw context
    /// bytes. The archive is suitable for durable crash reconciliation but is
    /// not itself dispatch authority.
    pub fn canonical_archive_bytes(&self) -> Result<Vec<u8>, ContextCompilerV2Error> {
        serde_json::to_vec(&PreparationArchiveV2 {
            schema: PREPARATION_ARCHIVE_SCHEMA,
            preparation_id: self.preparation_id.as_str().to_owned(),
            attachment_digest: self.attachment_digest.to_string(),
            serialization_receipt_digest: self.serialization_receipt_digest.to_string(),
            payload_digest: self.payload_digest.to_string(),
            model_profile_digest: self.model_profile_digest.to_string(),
            provider_id_digest: self.provider_id_digest.to_string(),
            provider_model_digest: self.provider_model_digest.to_string(),
            admission_verifier_digest: self.admission_verifier_digest.to_string(),
            admission_snapshot_digest: self.admission_snapshot_digest.to_string(),
            admission_snapshot_verification_digest: self
                .admission_snapshot_verification_digest
                .to_string(),
            admission_snapshot_observed_unix_ms: self.admission_snapshot_observed_unix_ms,
            revocation_epoch: self.revocation_epoch,
            preparation_digest: self.preparation_digest.to_string(),
        })
        .map_err(|_| ContextCompilerV2Error::DeliveryEvidenceEncodingFailed)
    }
}
