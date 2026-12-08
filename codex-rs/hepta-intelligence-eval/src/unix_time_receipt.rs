//! Checked time-unit derivation from original, millisecond-domain signatures.
//! The verifier and its CURRENT/revocation clock retain their original units.
//! No signed field, payload byte, credential, or signature is converted in place.

use std::error::Error;
use std::fmt;

use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::VerifiedLearningEvidenceV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct UnixMillisecondsV1(pub u64);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct UnixMicrosecondsV1(pub u64);

impl UnixMillisecondsV1 {
    pub fn checked_microseconds(self) -> Result<UnixMicrosecondsV1, UnixTimeReceiptErrorV1> {
        self.0
            .checked_mul(1_000)
            .map(UnixMicrosecondsV1)
            .ok_or(UnixTimeReceiptErrorV1::Overflow)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum UnixTimeReceiptErrorV1 {
    Evidence(SignedEvidenceError),
    Overflow,
}
impl fmt::Display for UnixTimeReceiptErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for UnixTimeReceiptErrorV1 {}
impl From<SignedEvidenceError> for UnixTimeReceiptErrorV1 {
    fn from(value: SignedEvidenceError) -> Self {
        Self::Evidence(value)
    }
}

/// Derived time receipt, not a new signed attestation or a qualification token.
/// Original bytes remain available, and reuse requires current revalidation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct VerifiedUnixMillisecondTimeReceiptV1 {
    original: SignedLearningEvidenceV1,
    original_payload: Vec<u8>,
    verified: VerifiedLearningEvidenceV1,
    issued: UnixMicrosecondsV1,
    expires: UnixMicrosecondsV1,
    verified_at: UnixMicrosecondsV1,
    digest: Digest32,
}

impl VerifiedUnixMillisecondTimeReceiptV1 {
    /// `verifier` must be the host's original millisecond-domain verifier.
    /// Verify original bytes FIRST, then perform checked, separately typed math.
    pub fn verify_original(
        role: LearningEvidenceRoleV1,
        original: &SignedLearningEvidenceV1,
        payload: &[u8],
        verifier: &LearningEvidenceVerifierV1,
        now: UnixMillisecondsV1,
    ) -> Result<Self, UnixTimeReceiptErrorV1> {
        let verified = verifier.verify(role, original, payload, now.0)?;
        let issued = UnixMillisecondsV1(original.issued_at).checked_microseconds()?;
        let expires = UnixMillisecondsV1(original.expires_at).checked_microseconds()?;
        let verified_at = now.checked_microseconds()?;
        let mut bytes = b"hepta.signed-evidence.verified-ms-to-us-derived-time.v1".to_vec();
        bytes.extend_from_slice(&original.signing_bytes());
        bytes.extend_from_slice(&original.signature);
        bytes.extend_from_slice(Digest32::of_bytes(payload).as_array());
        for time in [issued, expires, verified_at] {
            bytes.extend_from_slice(&time.0.to_be_bytes());
        }
        Ok(Self {
            original: original.clone(),
            original_payload: payload.to_vec(),
            verified,
            issued,
            expires,
            verified_at,
            digest: Digest32::of_bytes(&bytes),
        })
    }

    pub fn original(&self) -> &SignedLearningEvidenceV1 {
        &self.original
    }
    pub fn original_payload(&self) -> &[u8] {
        &self.original_payload
    }
    pub(crate) fn original_verified(&self) -> &VerifiedLearningEvidenceV1 {
        &self.verified
    }
    pub fn issued_at(&self) -> UnixMicrosecondsV1 {
        self.issued
    }
    pub fn expires_at(&self) -> UnixMicrosecondsV1 {
        self.expires
    }
    pub fn verified_at(&self) -> UnixMicrosecondsV1 {
        self.verified_at
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    pub fn revalidate_current(
        &self,
        verifier: &LearningEvidenceVerifierV1,
        now: UnixMillisecondsV1,
    ) -> Result<(), UnixTimeReceiptErrorV1> {
        self.verified.revalidate_current(verifier, now.0)?;
        now.checked_microseconds()?;
        Ok(())
    }
}

#[cfg(test)]
#[path = "unix_time_receipt_tests.rs"]
mod tests;
