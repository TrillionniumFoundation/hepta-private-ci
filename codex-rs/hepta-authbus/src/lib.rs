//! Signed admission, replay fencing and durable authorization policy state.
//!
//! The signed admission API verifies issuer-bound Ed25519 or ML-DSA-65 messages
//! in an explicitly selected owner profile. The durable
//! authority store evaluates revision-bound policy against a persisted trusted-
//! time floor. Policy decisions and replay receipts do not reserve quota,
//! dispatch an effect or mint final-use authority. Successful receipts retain
//! `AuthorityPosture::DENY_ALL`.

#![forbid(unsafe_code)]

mod authority;
mod authority_schema;
mod authority_store;
mod crypto;
mod crypto_profile;
mod diagnostics;
mod health;
mod host;
mod metrics;
mod operation_lookup;
mod operational_snapshot_store;
mod operations;
mod owner;
#[cfg(feature = "qualification-issuer-retirement")]
mod qualification;
mod quota;
mod quota_store;
mod recovery;
mod registry;
mod registry_owner;
mod settlement;
mod settlement_store;
mod signed;
mod sqlite;
mod time_freshness;
mod trust;
mod trust_store;
mod verified_issuer;
mod worker;
pub use authority::AuthBusAuthorityError;
pub use authority::AuthPolicy;
pub use authority::PolicyDecision;
pub use authority::PolicyEffect;
pub use authority::PolicySpec;
pub use authority::TrustedTimeSample;
pub(crate) use authority_store::AuthBusAuthorityStore;
pub use crypto::AuthBusAlgorithm;
pub use crypto::AuthBusSignature;
pub use crypto::AuthBusVerifyingKey;
pub use diagnostics::AuthBusBlockingReason;
pub use diagnostics::AuthBusMutationDisposition;
pub use diagnostics::AuthBusOwnerDiagnostics;
pub use diagnostics::LatencyDistribution;
pub use health::AuthBusHealthAlertKind;
pub use health::AuthBusHealthMaintenanceReport;
pub use health::AuthBusHealthSnapshot;
pub use health::AuthBusSloThresholds;
pub(crate) use host::AuthBusAuthorityHost;
pub use operations::AuthBusAlertKind;
pub use operations::AuthBusAlertSeverity;
pub use operations::AuthBusMaintenanceReport;
pub use operations::AuthBusOperationalAlert;
pub use operations::AuthBusOperationalSnapshot;
pub use operations::AuthBusSloPolicy;
pub use operations::AuthorityAlert;
pub use operations::AuthorityMaintenanceConfig;
pub use operations::AuthorityMaintenanceReport;
pub use owner::AuthBusAdminPort;
pub use owner::AuthBusAuthorityOwner;
pub use owner::AuthBusEffectPort;
pub use owner::AuthBusMutationObservation;
pub use owner::AuthBusMutationPhase;
pub use owner::AuthBusMutationSnapshot;
pub use owner::AuthBusReadPort;
#[cfg(feature = "qualification-issuer-retirement")]
pub use qualification::retire_message_issuer_in_isolated_store;
pub use quota::ExpiredReservationSweep;
pub use quota::QuotaReservation;
pub use quota::QuotaSnapshot;
pub use quota::QuotaSpec;
pub use quota::ReservationRequest;
pub use quota::ReservationState;
pub use recovery::AuthorityCheckpoint;
pub use recovery::AuthorityOperationalSnapshot;
pub use registry::MessageIssuerRegistrySnapshot;
pub use registry::RoleIssuerRegistrySnapshot;
pub use settlement::Settlement;
pub use settlement::SettlementEvidenceClaims;
pub use settlement::SettlementStatus;
pub use settlement::SignedSettlementEvidence;
pub use signed::AuthenticatedMessage;
pub use signed::IssuerRegistration;
pub use signed::SignedMessage;
pub use signed::SignedMessageClaims;
pub use time_freshness::TrustedTimeChallenge;
pub use trust::IssuerLifecycleState;
pub use trust::IssuerPurpose;
pub use trust::IssuerRecord;
pub use trust::IssuerRetirement;
pub use trust::IssuerSpec;
pub use trust::SignedTrustedTimeAttestation;
pub use trust::TrustedTimeAttestationClaims;
pub use verified_issuer::IssuerRegistrationView;
pub use verified_issuer::VerifiedIssuerHandle;
pub use worker::AuthBusAuthorityWorker;
pub use worker::AuthBusAuthorityWorkerConfig;

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

const MAX_REPLAY_KEYS: usize = 16_384;

/// Envelope fields supplied only after a trusted upstream authentication
/// boundary has verified the referenced authentication material.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PreverifiedAuthEnvelope {
    pub message_id: StableId,
    pub subject_id: StableId,
    pub scope_digest: Digest32,
    pub payload_digest: Digest32,
    /// Opaque reference to authentication material already verified upstream.
    /// A nonzero value is structural data, not cryptographic proof.
    pub signature_digest: Digest32,
    pub sequence: u64,
    pub expires_at_ms: u64,
}

/// Trusted host context kept outside the untrusted envelope.
///
/// `issuer_id`, `key_epoch`, current time and revocation state must come from
/// the authenticated host boundary. Constructing this value does not itself
/// perform authentication.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrustedReplayContext {
    pub issuer_id: StableId,
    pub key_epoch: Generation,
    pub now_ms: u64,
    pub revoked: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct VerificationReceipt {
    pub message_id: StableId,
    pub issuer_id: StableId,
    pub key_epoch: Generation,
    pub subject_id: StableId,
    pub sequence: u64,
    pub envelope_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Error {
    EmptyDigest(&'static str),
    ZeroSequence,
    Revoked,
    Expired,
    ScopeMismatch,
    SubjectMismatch,
    ExternalCheckpointRequired,
    PayloadMismatch,
    Replay,
    CapacityExceeded,
    InvalidSignature,
    IssuerMismatch,
}

impl fmt::Display for Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for Error {}

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct ReplayKey {
    issuer_id: StableId,
    key_epoch: Generation,
    subject_id: StableId,
    scope_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ReplayWindow {
    highest_sequence: BTreeMap<ReplayKey, u64>,
    maximum_replay_keys: usize,
}

impl ReplayWindow {
    #[must_use]
    pub fn new(maximum_replay_keys: usize) -> Self {
        Self {
            highest_sequence: BTreeMap::new(),
            maximum_replay_keys: maximum_replay_keys.min(MAX_REPLAY_KEYS),
        }
    }

    pub fn verify(
        &mut self,
        context: TrustedReplayContext,
        envelope: PreverifiedAuthEnvelope,
        expected_scope: Digest32,
        expected_payload: Digest32,
    ) -> Result<VerificationReceipt, Error> {
        for (name, digest) in [
            ("scope", envelope.scope_digest),
            ("payload", envelope.payload_digest),
            ("signature", envelope.signature_digest),
        ] {
            if digest.is_zero() {
                return Err(Error::EmptyDigest(name));
            }
        }
        if envelope.sequence == 0 {
            return Err(Error::ZeroSequence);
        }
        if context.revoked {
            return Err(Error::Revoked);
        }
        if context.now_ms >= envelope.expires_at_ms {
            return Err(Error::Expired);
        }
        if envelope.scope_digest != expected_scope {
            return Err(Error::ScopeMismatch);
        }
        if envelope.payload_digest != expected_payload {
            return Err(Error::PayloadMismatch);
        }

        let replay_key = ReplayKey {
            issuer_id: context.issuer_id.clone(),
            key_epoch: context.key_epoch,
            subject_id: envelope.subject_id.clone(),
            scope_digest: envelope.scope_digest,
        };
        if self
            .highest_sequence
            .get(&replay_key)
            .is_some_and(|sequence| *sequence >= envelope.sequence)
        {
            return Err(Error::Replay);
        }
        if !self.highest_sequence.contains_key(&replay_key)
            && self.highest_sequence.len() >= self.maximum_replay_keys
        {
            return Err(Error::CapacityExceeded);
        }
        self.highest_sequence.insert(replay_key, envelope.sequence);

        let envelope_digest = envelope_digest(&context.issuer_id, context.key_epoch, &envelope);

        Ok(VerificationReceipt {
            message_id: envelope.message_id,
            issuer_id: context.issuer_id,
            key_epoch: context.key_epoch,
            subject_id: envelope.subject_id,
            sequence: envelope.sequence,
            envelope_digest,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

fn envelope_digest(
    issuer_id: &StableId,
    key_epoch: Generation,
    envelope: &PreverifiedAuthEnvelope,
) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.authbus.preverified-replay.v1\0");
    push_id(&mut bytes, issuer_id);
    bytes.extend_from_slice(&key_epoch.get().to_be_bytes());
    push_id(&mut bytes, &envelope.message_id);
    push_id(&mut bytes, &envelope.subject_id);
    bytes.extend_from_slice(envelope.scope_digest.as_array());
    bytes.extend_from_slice(envelope.payload_digest.as_array());
    bytes.extend_from_slice(envelope.signature_digest.as_array());
    bytes.extend_from_slice(&envelope.sequence.to_be_bytes());
    bytes.extend_from_slice(&envelope.expires_at_ms.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&u32::try_from(raw.len()).unwrap_or(u32::MAX).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
#[path = "lib_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "ownership_test_support.rs"]
mod ownership_test_support;
