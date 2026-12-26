use crate::AuthBusAlgorithm;
use crate::AuthBusSignature;
use crate::AuthBusVerifyingKey;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::Error;
use crate::PreverifiedAuthEnvelope;
use crate::ReplayWindow;
use crate::TrustedReplayContext;
use crate::VerificationReceipt;
use crate::push_id;

/// Registration obtained from the host's trusted identity/policy store, never
/// from the message being admitted. Revocation must be refreshed for each call.
#[derive(Clone, Debug)]
pub struct IssuerRegistration {
    pub issuer_id: StableId,
    pub key_epoch: Generation,
    pub verifying_key: AuthBusVerifyingKey,
    pub revoked: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SignedMessageClaims {
    pub issuer_id: StableId,
    pub key_epoch: Generation,
    pub message_id: StableId,
    pub subject_id: StableId,
    pub scope_digest: Digest32,
    pub payload_digest: Digest32,
    pub sequence: u64,
    pub expires_at_ms: u64,
}

impl SignedMessageClaims {
    /// Canonical, length-delimited signed preimage. The domain and every replay
    /// field are signed; signatures cannot be moved between issuers or epochs.
    pub fn signing_bytes(&self) -> Vec<u8> {
        self.signing_bytes_for(AuthBusAlgorithm::Ed25519V1)
    }

    pub fn signing_bytes_for(&self, algorithm: AuthBusAlgorithm) -> Vec<u8> {
        let mut bytes = Vec::with_capacity(640);
        bytes.extend_from_slice(match algorithm {
            AuthBusAlgorithm::Ed25519V1 => b"hepta.authbus.signed-message.v1\0",
            AuthBusAlgorithm::MlDsa65V2 => b"hepta.authbus.signed-message.pq.v2\0".as_slice(),
        });
        push_id(&mut bytes, &self.issuer_id);
        bytes.extend_from_slice(&self.key_epoch.get().to_be_bytes());
        push_id(&mut bytes, &self.message_id);
        push_id(&mut bytes, &self.subject_id);
        bytes.extend_from_slice(self.scope_digest.as_array());
        bytes.extend_from_slice(self.payload_digest.as_array());
        bytes.extend_from_slice(&self.sequence.to_be_bytes());
        bytes.extend_from_slice(&self.expires_at_ms.to_be_bytes());
        bytes
    }
}

pub struct SignedMessage {
    pub claims: SignedMessageClaims,
    pub signature: AuthBusSignature,
}

/// Cryptographically admitted message. Construction is private; admission alone
/// does not consume a durable replay sequence or grant effect authority.
pub struct AuthenticatedMessage {
    claims: SignedMessageClaims,
    receipt: VerificationReceipt,
}

impl SignedMessage {
    /// Deterministic correlation with the original durable outbox. This is an
    /// identity calculation only: it neither verifies the signature nor admits
    /// a message. It lets a caller look up the same delivery after a lost reply
    /// without minting a new signature, sequence, or Core user-message ID.
    pub fn delivery_id(&self) -> Digest32 {
        crate::envelope_digest(
            &self.claims.issuer_id,
            self.claims.key_epoch,
            &PreverifiedAuthEnvelope {
                message_id: self.claims.message_id.clone(),
                subject_id: self.claims.subject_id.clone(),
                scope_digest: self.claims.scope_digest,
                payload_digest: self.claims.payload_digest,
                signature_digest: Digest32::of_bytes(&self.signature),
                sequence: self.claims.sequence,
                expires_at_ms: self.claims.expires_at_ms,
            },
        )
    }

    /// Authenticate against an immutable snapshot from the retained owner or
    /// private file registry. Callers refresh the snapshot at each admission.
    pub fn authenticate_verified(
        &self,
        issuer: &crate::VerifiedIssuerHandle,
        expected_scope: Digest32,
        expected_payload: Digest32,
        now_ms: u64,
    ) -> Result<AuthenticatedMessage, Error> {
        if issuer.purpose() != crate::IssuerPurpose::Message {
            return Err(Error::IssuerMismatch);
        }
        self.authenticate(issuer, expected_scope, expected_payload, now_ms)
    }

    pub fn authenticate(
        &self,
        issuer: &IssuerRegistration,
        expected_scope: Digest32,
        expected_payload: Digest32,
        now_ms: u64,
    ) -> Result<AuthenticatedMessage, Error> {
        if self.claims.issuer_id != issuer.issuer_id || self.claims.key_epoch != issuer.key_epoch {
            return Err(Error::IssuerMismatch);
        }
        issuer
            .verifying_key
            .verify(
                &self
                    .claims
                    .signing_bytes_for(issuer.verifying_key.algorithm()),
                &self.signature,
            )
            .map_err(|_| Error::InvalidSignature)?;
        // Reuse the structural/expiry/scope checks, but do not represent this
        // temporary single-message model as durable replay protection.
        let receipt = ReplayWindow::new(/*maximum_replay_keys*/ 1).verify(
            TrustedReplayContext {
                issuer_id: issuer.issuer_id.clone(),
                key_epoch: issuer.key_epoch,
                now_ms,
                revoked: issuer.revoked,
            },
            PreverifiedAuthEnvelope {
                message_id: self.claims.message_id.clone(),
                subject_id: self.claims.subject_id.clone(),
                scope_digest: self.claims.scope_digest,
                payload_digest: self.claims.payload_digest,
                signature_digest: Digest32::of_bytes(&self.signature),
                sequence: self.claims.sequence,
                expires_at_ms: self.claims.expires_at_ms,
            },
            expected_scope,
            expected_payload,
        )?;
        Ok(AuthenticatedMessage {
            claims: self.claims.clone(),
            receipt,
        })
    }
}

impl AuthenticatedMessage {
    pub fn claims(&self) -> &SignedMessageClaims {
        &self.claims
    }

    pub fn receipt(&self) -> &VerificationReceipt {
        &self.receipt
    }
}

#[cfg(test)]
#[path = "signed_tests.rs"]
mod tests;
