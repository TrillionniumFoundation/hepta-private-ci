//! Lossless public signature journal. No key bytes enter this representation.
use super::*;
use serde::{Deserialize, Serialize};

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Record {
    schema: String,
    distribution: String,
    generation: u64,
    evidence_id: String,
    principal_id: String,
    role: String,
    trust_digest: String,
    scope_digest: String,
    objective_digest: String,
    authority_epoch: u64,
    issued_at: u64,
    expires_at: u64,
    payload_digest: String,
    signature: Vec<u8>,
}
impl Record {
    pub(super) fn original(custody: &FileLearningCustodyV1, value: &SignedLearningEvidenceV1) -> Self {
        Self { schema:"hepta.file-custody-original-learning-signature.v1".into(),
            distribution:custody.distribution.to_string(), generation:custody.generation,
            evidence_id:value.evidence_id.to_string(), principal_id:value.principal_id.to_string(), role:custody.role.label().into(),
            trust_digest:value.trust_digest.to_string(), scope_digest:value.scope_digest.to_string(), objective_digest:value.objective_digest.to_string(),
            authority_epoch:value.authority_epoch, issued_at:value.issued_at, expires_at:value.expires_at,
            payload_digest:value.payload_digest.to_string(), signature:value.signature.to_vec() }
    }
    pub(super) fn claimed(self, custody: &FileLearningCustodyV1) -> Result<SignedLearningEvidenceV1> {
        if self.schema!="hepta.file-custody-original-learning-signature.v1" || self.distribution!=custody.distribution.to_string()
            || self.generation!=custody.generation || self.role!=custody.role.label() || self.principal_id!=custody.principal.principal_id.as_str() {
            return Err("original signature custody context differs".into());
        }
        Ok(SignedLearningEvidenceV1 { evidence_id:StableId::new(self.evidence_id)?, principal_id:StableId::new(self.principal_id)?,
            role:custody.role.native(), trust_digest:self.trust_digest.parse()?, scope_digest:self.scope_digest.parse()?,
            objective_digest:self.objective_digest.parse()?, authority_epoch:self.authority_epoch, issued_at:self.issued_at,
            expires_at:self.expires_at, payload_digest:self.payload_digest.parse()?,
            signature:self.signature.try_into().map_err(|_| "original signature length differs")? })
    }
}
