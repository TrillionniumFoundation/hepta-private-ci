//! Bounded private persistence DTOs. These records mint no signer or permission.
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::super::AgentdPromptRuntimeError as Error;
use super::super::parse_id;

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct StoredPrincipal {
    principal_id: String,
    credential_chain_digest: [u8; 32],
    signing_key_digest: [u8; 32],
    scope_digest: [u8; 32],
    authority_epoch: u64,
    authenticated_at: u64,
    expires_at: u64,
}

impl From<&AuthenticatedPrincipalV1> for StoredPrincipal {
    fn from(value: &AuthenticatedPrincipalV1) -> Self {
        Self {
            principal_id: value.principal_id.to_string(),
            credential_chain_digest: value.credential_chain_digest.into_array(),
            signing_key_digest: value.signing_key_digest.into_array(),
            scope_digest: value.scope_digest.into_array(),
            authority_epoch: value.authority_epoch,
            authenticated_at: value.authenticated_at,
            expires_at: value.expires_at,
        }
    }
}

impl StoredPrincipal {
    pub(super) fn restore(&self) -> Result<AuthenticatedPrincipalV1, Error> {
        let value = AuthenticatedPrincipalV1 {
            principal_id: parse_id(self.principal_id.clone())?,
            credential_chain_digest: Digest32::from_array(self.credential_chain_digest),
            signing_key_digest: Digest32::from_array(self.signing_key_digest),
            scope_digest: Digest32::from_array(self.scope_digest),
            authority_epoch: self.authority_epoch,
            authenticated_at: self.authenticated_at,
            expires_at: self.expires_at,
        };
        value
            .validate(value.authenticated_at)
            .map_err(|_| Error::CorruptState)?;
        Ok(value)
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct StoredEvidence {
    evidence_id: String,
    principal_id: String,
    role: u8,
    trust_digest: [u8; 32],
    scope_digest: [u8; 32],
    objective_digest: [u8; 32],
    authority_epoch: u64,
    issued_at: u64,
    expires_at: u64,
    payload_digest: [u8; 32],
    signature: Vec<u8>,
}

impl From<&SignedLearningEvidenceV1> for StoredEvidence {
    fn from(value: &SignedLearningEvidenceV1) -> Self {
        Self {
            evidence_id: value.evidence_id.to_string(),
            principal_id: value.principal_id.to_string(),
            role: match value.role {
                LearningEvidenceRoleV1::Generator => 0,
                LearningEvidenceRoleV1::Observer => 1,
                LearningEvidenceRoleV1::Evaluator => 2,
                LearningEvidenceRoleV1::CreditAllocator => 3,
                LearningEvidenceRoleV1::UnlearningAuthority => 4,
                LearningEvidenceRoleV1::Selector => 5,
            },
            trust_digest: value.trust_digest.into_array(),
            scope_digest: value.scope_digest.into_array(),
            objective_digest: value.objective_digest.into_array(),
            authority_epoch: value.authority_epoch,
            issued_at: value.issued_at,
            expires_at: value.expires_at,
            payload_digest: value.payload_digest.into_array(),
            signature: value.signature.to_vec(),
        }
    }
}

impl StoredEvidence {
    pub(super) fn restore(&self) -> Result<SignedLearningEvidenceV1, Error> {
        if self.authority_epoch == 0
            || self.issued_at > self.expires_at
            || [
                self.trust_digest,
                self.scope_digest,
                self.objective_digest,
                self.payload_digest,
            ]
            .contains(&[0; 32])
        {
            return Err(Error::CorruptState);
        }
        Ok(SignedLearningEvidenceV1 {
            evidence_id: parse_id(self.evidence_id.clone())?,
            principal_id: parse_id(self.principal_id.clone())?,
            role: match self.role {
                0 => LearningEvidenceRoleV1::Generator,
                1 => LearningEvidenceRoleV1::Observer,
                2 => LearningEvidenceRoleV1::Evaluator,
                3 => LearningEvidenceRoleV1::CreditAllocator,
                4 => LearningEvidenceRoleV1::UnlearningAuthority,
                5 => LearningEvidenceRoleV1::Selector,
                _ => return Err(Error::CorruptState),
            },
            trust_digest: Digest32::from_array(self.trust_digest),
            scope_digest: Digest32::from_array(self.scope_digest),
            objective_digest: Digest32::from_array(self.objective_digest),
            authority_epoch: self.authority_epoch,
            issued_at: self.issued_at,
            expires_at: self.expires_at,
            payload_digest: Digest32::from_array(self.payload_digest),
            signature: self
                .signature
                .as_slice()
                .try_into()
                .map_err(|_| Error::CorruptState)?,
        })
    }
}
