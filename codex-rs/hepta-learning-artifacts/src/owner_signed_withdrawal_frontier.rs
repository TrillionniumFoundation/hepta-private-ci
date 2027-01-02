//! Explicit signed withdrawal-frontier profile of the original artifact writer.
//! It authenticates complete registry prefixes, not individual unsigned notices.

use super::*;

#[path = "owner_withdrawal_frontier_store.rs"]
mod store;

const DOMAIN: &[u8] = b"hepta.learning-artifacts.withdrawal-frontier.v1";
const DIRECTORY: &str = "withdrawal-frontier-v1";
const MAX_FRONTIER_ROWS: usize = 4_096;
#[cfg(unix)]
const MAX_FRONTIER_ROW_BYTES: usize = 4_096;
#[cfg(unix)]
const MAX_FRONTIER_BYTES: usize = 8 * 1024 * 1024;

/// An existing head authority's explicit endorsement of a complete withdrawal
/// registry prefix. All times use the original owner host's millisecond clock.
/// The public fields are signing material; only the original verifier/store can
/// admit them. This is a new domain, never an existing CURRENT signature.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SignedDatasetWithdrawalFrontierV1 {
    pub registry_id: StableId,
    pub withdrawal_scope_digest: Digest32,
    pub storage_binding: Digest32,
    pub statement_sequence: u64,
    pub predecessor_statement_digest: Digest32,
    pub records: u64,
    pub withdrawal_head_digest: Digest32,
    pub signer_id: StableId,
    pub signing_key_digest: Digest32,
    pub authority_epoch: u64,
    pub issued_at: u64,
    pub signature: [u8; 64],
}

impl SignedDatasetWithdrawalFrontierV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        let mut bytes = DOMAIN.to_vec();
        push_id(&mut bytes, &self.registry_id);
        bytes.extend_from_slice(self.withdrawal_scope_digest.as_array());
        bytes.extend_from_slice(self.storage_binding.as_array());
        bytes.extend_from_slice(&self.statement_sequence.to_be_bytes());
        bytes.extend_from_slice(self.predecessor_statement_digest.as_array());
        bytes.extend_from_slice(&self.records.to_be_bytes());
        bytes.extend_from_slice(self.withdrawal_head_digest.as_array());
        push_id(&mut bytes, &self.signer_id);
        bytes.extend_from_slice(self.signing_key_digest.as_array());
        bytes.extend_from_slice(&self.authority_epoch.to_be_bytes());
        bytes.extend_from_slice(&self.issued_at.to_be_bytes());
        bytes
    }

    #[must_use]
    pub fn statement_digest(&self) -> Digest32 {
        Digest32::of_bytes(&encode(self))
    }
}

pub(crate) enum FrontierVerification {
    CurrentInstallation,
    #[cfg(unix)]
    HistoricalRecord,
}

impl ArtifactOwnerVerifierV1 {
    pub(super) fn verify_withdrawal_frontier(
        &self,
        signed: &SignedDatasetWithdrawalFrontierV1,
        binding: Digest32,
        now: u64,
        verification: FrontierVerification,
    ) -> Result<(), ArtifactOwnerHostError> {
        if signed.registry_id != self.trust.registry_id
            || signed.registry_id.as_str().len() > 1_024
            || signed.signer_id.as_str().len() > 1_024
            || signed.withdrawal_scope_digest != self.trust.withdrawal_scope_digest
            || signed.storage_binding != binding
            || binding.is_zero()
            || signed.statement_sequence == 0
            || signed.statement_sequence > MAX_FRONTIER_ROWS as u64
            || signed.records > crate::limits::MAX_DURABLE_ARTIFACT_RECORDS as u64
            || signed.withdrawal_head_digest.is_zero()
            || signed.authority_epoch < self.trust.minimum_authority_epoch
            || signed.issued_at > now
            || (signed.statement_sequence == 1) != signed.predecessor_statement_digest.is_zero()
        {
            return Err(ArtifactOwnerHostError::WithdrawalFrontierConflict);
        }
        let signer = self
            .head_signers
            .get(&signed.signer_id)
            .ok_or(ArtifactOwnerHostError::UnknownSigner)?;
        let current = matches!(verification, FrontierVerification::CurrentInstallation);
        verify_signer_context(
            signer,
            signed.signing_key_digest,
            signed.authority_epoch,
            signed.issued_at,
            now,
            /*require_current*/ current,
        )?;
        verify_signature(
            &signer.verifying_key,
            &signed.signing_bytes(),
            &signed.signature,
        )
    }
}

fn encode(signed: &SignedDatasetWithdrawalFrontierV1) -> Vec<u8> {
    let mut bytes = signed.signing_bytes();
    bytes.extend_from_slice(&signed.signature);
    bytes
}

#[cfg(unix)]
fn decode(bytes: &[u8]) -> Result<SignedDatasetWithdrawalFrontierV1, ArtifactOwnerHostError> {
    if !bytes.starts_with(DOMAIN) || bytes.len() > MAX_FRONTIER_ROW_BYTES {
        return Err(ArtifactOwnerHostError::WithdrawalFrontierConflict);
    }
    let mut cursor = Cursor(&bytes[DOMAIN.len()..]);
    let signed = SignedDatasetWithdrawalFrontierV1 {
        registry_id: cursor.id()?,
        withdrawal_scope_digest: Digest32::from_array(cursor.take()?),
        storage_binding: Digest32::from_array(cursor.take()?),
        statement_sequence: u64::from_be_bytes(cursor.take()?),
        predecessor_statement_digest: Digest32::from_array(cursor.take()?),
        records: u64::from_be_bytes(cursor.take()?),
        withdrawal_head_digest: Digest32::from_array(cursor.take()?),
        signer_id: cursor.id()?,
        signing_key_digest: Digest32::from_array(cursor.take()?),
        authority_epoch: u64::from_be_bytes(cursor.take()?),
        issued_at: u64::from_be_bytes(cursor.take()?),
        signature: cursor.take()?,
    };
    if !cursor.0.is_empty() || encode(&signed) != bytes {
        return Err(ArtifactOwnerHostError::WithdrawalFrontierConflict);
    }
    Ok(signed)
}

#[cfg(unix)]
struct Cursor<'a>(&'a [u8]);
#[cfg(unix)]
impl Cursor<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], ArtifactOwnerHostError> {
        let (head, tail) = self
            .0
            .split_at_checked(N)
            .ok_or(ArtifactOwnerHostError::WithdrawalFrontierConflict)?;
        self.0 = tail;
        head.try_into()
            .map_err(|_| ArtifactOwnerHostError::WithdrawalFrontierConflict)
    }

    fn id(&mut self) -> Result<StableId, ArtifactOwnerHostError> {
        let length = usize::try_from(u64::from_be_bytes(self.take()?))
            .map_err(|_| ArtifactOwnerHostError::WithdrawalFrontierConflict)?;
        let (head, tail) = self
            .0
            .split_at_checked(length)
            .ok_or(ArtifactOwnerHostError::WithdrawalFrontierConflict)?;
        let text = std::str::from_utf8(head)
            .map_err(|_| ArtifactOwnerHostError::WithdrawalFrontierConflict)?;
        let id = StableId::new(text.to_owned())
            .map_err(|_| ArtifactOwnerHostError::WithdrawalFrontierConflict)?;
        self.0 = tail;
        Ok(id)
    }
}
