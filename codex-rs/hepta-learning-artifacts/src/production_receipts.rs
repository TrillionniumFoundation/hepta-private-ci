use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::LogicalSequence;
use codex_hepta_types::StableId;
use ed25519_dalek::Signature;
use ed25519_dalek::VerifyingKey;
use super::ARTIFACT_LOAD_RECEIPT_SCHEMA_V1;
use super::ARTIFACT_WRITE_RECEIPT_SCHEMA_V1;
use super::ProductionOwnerError;
use super::STATE_COMMIT_RECEIPT_SCHEMA_V1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactWriteReceiptV1 {
    pub operation_id: StableId,
    pub artifact_id: StableId,
    pub artifact_digest: Digest32,
    pub encoded_size_bytes: u64,
    pub registry_head_digest: Digest32,
    pub path_digest: Digest32,
    pub owner_id: StableId,
    pub host_evidence_digest: Option<Digest32>,
    pub observer_evidence_digest: Option<Digest32>,
    pub authority: AuthorityPosture,
    pub receipt_digest: Digest32,
    pub signature: [u8; 64],
}

impl ArtifactWriteReceiptV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        digest_receipt_fields(
            ARTIFACT_WRITE_RECEIPT_SCHEMA_V1,
            &[
                self.operation_id.as_str().as_bytes(),
                self.artifact_id.as_str().as_bytes(),
                self.artifact_digest.as_array(),
                &self.encoded_size_bytes.to_be_bytes(),
                self.registry_head_digest.as_array(),
                self.path_digest.as_array(),
                self.owner_id.as_str().as_bytes(),
                self.host_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
                self.observer_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
            ],
        )
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.signing_bytes())
    }

    pub fn verify(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        if self.receipt_digest != self.content_digest()
            || self.authority.grants_any()
            || self.host_evidence_digest.is_some_and(Digest32::is_zero)
            || self.observer_evidence_digest.is_some_and(Digest32::is_zero)
        {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        key.verify_strict(
            &self.signing_bytes(),
            &Signature::from_bytes(&self.signature),
        )
        .map_err(|_| ProductionOwnerError::SignatureInvalid)
    }

    /// Production qualification additionally requires both independent host
    /// and observer evidence.  `verify` remains the repository qualification
    /// path so existing replay fixtures can explicitly carry no host data.
    pub fn verify_production(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        self.verify(key)?;
        require_production_evidence(self.host_evidence_digest, self.observer_evidence_digest)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactLoadReceiptV1 {
    pub operation_id: StableId,
    pub artifact_id: StableId,
    pub artifact_digest: Digest32,
    pub encoded_size_bytes: u64,
    pub payload_digest: Digest32,
    pub registry_head_digest: Digest32,
    pub path_digest: Digest32,
    pub owner_id: StableId,
    pub host_evidence_digest: Option<Digest32>,
    pub observer_evidence_digest: Option<Digest32>,
    pub authority: AuthorityPosture,
    pub receipt_digest: Digest32,
    pub signature: [u8; 64],
}

impl ArtifactLoadReceiptV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        digest_receipt_fields(
            ARTIFACT_LOAD_RECEIPT_SCHEMA_V1,
            &[
                self.operation_id.as_str().as_bytes(),
                self.artifact_id.as_str().as_bytes(),
                self.artifact_digest.as_array(),
                &self.encoded_size_bytes.to_be_bytes(),
                self.payload_digest.as_array(),
                self.registry_head_digest.as_array(),
                self.path_digest.as_array(),
                self.owner_id.as_str().as_bytes(),
                self.host_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
                self.observer_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
            ],
        )
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.signing_bytes())
    }

    pub fn verify(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        if self.receipt_digest != self.content_digest()
            || self.authority.grants_any()
            || self.host_evidence_digest.is_some_and(Digest32::is_zero)
            || self.observer_evidence_digest.is_some_and(Digest32::is_zero)
        {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        key.verify_strict(
            &self.signing_bytes(),
            &Signature::from_bytes(&self.signature),
        )
        .map_err(|_| ProductionOwnerError::SignatureInvalid)
    }

    pub fn verify_production(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        self.verify(key)?;
        require_production_evidence(self.host_evidence_digest, self.observer_evidence_digest)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StateCommitReceiptV1 {
    pub operation_id: StableId,
    pub cell_id: StableId,
    pub generation: Generation,
    pub state_schema_digest: Digest32,
    pub predecessor_state_digest: Digest32,
    pub state_digest: Digest32,
    pub encoded_size_bytes: u64,
    pub sequence: LogicalSequence,
    pub owner_id: StableId,
    pub host_evidence_digest: Option<Digest32>,
    pub observer_evidence_digest: Option<Digest32>,
    pub authority: AuthorityPosture,
    pub receipt_digest: Digest32,
    pub signature: [u8; 64],
}

impl StateCommitReceiptV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        digest_receipt_fields(
            STATE_COMMIT_RECEIPT_SCHEMA_V1,
            &[
                self.operation_id.as_str().as_bytes(),
                self.cell_id.as_str().as_bytes(),
                &self.generation.get().to_be_bytes(),
                self.state_schema_digest.as_array(),
                self.predecessor_state_digest.as_array(),
                self.state_digest.as_array(),
                &self.encoded_size_bytes.to_be_bytes(),
                &self.sequence.get().to_be_bytes(),
                self.owner_id.as_str().as_bytes(),
                self.host_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
                self.observer_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
            ],
        )
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.signing_bytes())
    }

    pub fn verify(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        if self.receipt_digest != self.content_digest()
            || self.authority.grants_any()
            || self.state_schema_digest.is_zero()
            || self.state_digest.is_zero()
            || self.encoded_size_bytes == 0
            || self.host_evidence_digest.is_some_and(Digest32::is_zero)
            || self.observer_evidence_digest.is_some_and(Digest32::is_zero)
        {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        key.verify_strict(
            &self.signing_bytes(),
            &Signature::from_bytes(&self.signature),
        )
        .map_err(|_| ProductionOwnerError::SignatureInvalid)
    }

    pub fn verify_production(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        self.verify(key)?;
        require_production_evidence(self.host_evidence_digest, self.observer_evidence_digest)
    }
}

/// Signed retirement witness for a state domain.  A tombstone is durable
/// owner state; it is not inferred from an in-memory phase transition.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StateTombstoneReceiptV1 {
    pub cell_id: StableId,
    pub generation: Generation,
    pub reason_digest: Digest32,
    pub owner_id: StableId,
    pub host_evidence_digest: Option<Digest32>,
    pub observer_evidence_digest: Option<Digest32>,
    pub authority: AuthorityPosture,
    pub receipt_digest: Digest32,
    pub signature: [u8; 64],
}

impl StateTombstoneReceiptV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        digest_receipt_fields(
            "hepta.state-tombstone-receipt.v1",
            &[
                self.cell_id.as_str().as_bytes(),
                &self.generation.get().to_be_bytes(),
                self.reason_digest.as_array(),
                self.owner_id.as_str().as_bytes(),
                self.host_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
                self.observer_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
            ],
        )
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.signing_bytes())
    }

    pub fn verify(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        if self.receipt_digest != self.content_digest()
            || self.cell_id.as_str().is_empty()
            || self.reason_digest.is_zero()
            || self.owner_id.as_str().is_empty()
            || self.authority.grants_any()
            || self.host_evidence_digest.is_some_and(Digest32::is_zero)
            || self.observer_evidence_digest.is_some_and(Digest32::is_zero)
        {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        key.verify_strict(
            &self.signing_bytes(),
            &Signature::from_bytes(&self.signature),
        )
        .map_err(|_| ProductionOwnerError::SignatureInvalid)
    }

    pub fn verify_production(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        self.verify(key)?;
        require_production_evidence(self.host_evidence_digest, self.observer_evidence_digest)
    }
}

fn digest_receipt_fields(domain: &str, fields: &[&[u8]]) -> Vec<u8> {
    let mut bytes = domain.as_bytes().to_vec();
    for field in fields {
        bytes.extend_from_slice(&(field.len() as u64).to_be_bytes());
        bytes.extend_from_slice(field);
    }
    bytes
}

fn require_production_evidence(
    host: Option<Digest32>,
    observer: Option<Digest32>,
) -> Result<(), ProductionOwnerError> {
    let (Some(host), Some(observer)) = (host, observer) else {
        return Err(ProductionOwnerError::InvalidReceipt);
    };
    if host.is_zero() || observer.is_zero() || host == observer {
        return Err(ProductionOwnerError::InvalidReceipt);
    }
    Ok(())
}
