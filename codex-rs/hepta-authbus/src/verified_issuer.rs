//! Immutable issuer snapshots resolved by the retained owner or private registry.

use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::AuthBusAuthorityError;
use crate::AuthBusVerifyingKey;
use crate::IssuerLifecycleState;
use crate::IssuerPurpose;
use crate::IssuerRecord;
use crate::push_id;

/// Read-only issuer metadata exposed through [`VerifiedIssuerHandle`]. This
/// value is intentionally inert: constructing metadata does not create a
/// verified handle and no authority API accepts it.
pub type IssuerRegistrationView = crate::IssuerRegistration;

/// Sealed proof that an issuer entry was resolved from an accepted persistent
/// registry. The public API deliberately exposes no constructor from a naked
/// key, epoch, revocation bit or purpose and never implements `DerefMut`.
#[derive(Clone)]
pub struct VerifiedIssuerHandle {
    view: IssuerRegistrationView,
    purpose: IssuerPurpose,
    state: IssuerLifecycleState,
    registry_revision: u64,
    registry_digest: Digest32,
}

impl std::ops::Deref for VerifiedIssuerHandle {
    type Target = IssuerRegistrationView;

    fn deref(&self) -> &Self::Target {
        &self.view
    }
}

impl fmt::Debug for VerifiedIssuerHandle {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("VerifiedIssuerHandle")
            .field("issuer_id", &self.issuer_id)
            .field("purpose", &self.purpose)
            .field("key_epoch", &self.key_epoch)
            .field("state", &self.state)
            .field("registry_revision", &self.registry_revision)
            .field("registry_digest", &self.registry_digest)
            .field("signing_identity_digest", &self.signing_identity_digest())
            .finish()
    }
}

impl VerifiedIssuerHandle {
    pub fn issuer_id(&self) -> &StableId {
        &self.issuer_id
    }

    pub fn purpose(&self) -> IssuerPurpose {
        self.purpose
    }

    pub fn key_epoch(&self) -> Generation {
        self.key_epoch
    }

    pub fn state(&self) -> IssuerLifecycleState {
        self.state
    }

    pub fn is_active(&self) -> bool {
        self.state == IssuerLifecycleState::Active
    }

    pub fn is_revoked(&self) -> bool {
        self.state != IssuerLifecycleState::Active
    }

    pub fn registry_revision(&self) -> u64 {
        self.registry_revision
    }

    pub fn registry_digest(&self) -> Digest32 {
        self.registry_digest
    }

    pub fn signing_identity_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.verifying_key.to_bytes())
    }

    /// Public keys are not secret; this read-only copy lets downstream evidence
    /// bind a receipt to the exact signing identity without exposing a trusted
    /// registration constructor.
    pub fn verifying_key_bytes(&self) -> Vec<u8> {
        self.verifying_key.to_bytes()
    }

    pub fn verifying_key(&self) -> &AuthBusVerifyingKey {
        &self.verifying_key
    }

    pub(crate) fn from_record(record: &IssuerRecord) -> Result<Self, AuthBusAuthorityError> {
        Self::new(
            record.issuer_id.clone(),
            record.purpose,
            record.key_epoch,
            record.verifying_key.clone(),
            record.state,
            record.revision,
            record_digest(record),
        )
    }

    pub(crate) fn from_registry_entry(
        issuer_id: StableId,
        purpose: IssuerPurpose,
        key_epoch: Generation,
        verifying_key: AuthBusVerifyingKey,
        state: IssuerLifecycleState,
        registry_revision: u64,
        registry_digest: Digest32,
    ) -> Result<Self, AuthBusAuthorityError> {
        Self::new(
            issuer_id,
            purpose,
            key_epoch,
            verifying_key,
            state,
            registry_revision,
            registry_digest,
        )
    }

    fn new(
        issuer_id: StableId,
        purpose: IssuerPurpose,
        key_epoch: Generation,
        verifying_key: AuthBusVerifyingKey,
        state: IssuerLifecycleState,
        registry_revision: u64,
        registry_digest: Digest32,
    ) -> Result<Self, AuthBusAuthorityError> {
        if registry_revision == 0 || registry_digest.is_zero() {
            return Err(AuthBusAuthorityError::InvalidIssuerRegistry);
        }
        Ok(Self {
            view: IssuerRegistrationView {
                issuer_id,
                key_epoch,
                verifying_key,
                revoked: state != IssuerLifecycleState::Active,
            },
            purpose,
            state,
            registry_revision,
            registry_digest,
        })
    }
}

fn record_digest(record: &IssuerRecord) -> Digest32 {
    let mut bytes = b"hepta.authbus.verified-issuer-record.v2\0".to_vec();
    bytes.extend_from_slice(
        &record
            .verifying_key
            .algorithm()
            .schema_version()
            .to_be_bytes(),
    );
    push_id(&mut bytes, &record.issuer_id);
    bytes.push(purpose_code(record.purpose));
    bytes.extend_from_slice(&record.key_epoch.get().to_be_bytes());
    bytes.extend_from_slice(&record.verifying_key.to_bytes());
    bytes.push(state_code(record.state));
    bytes.extend_from_slice(&record.revision.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

pub(crate) fn purpose_code(purpose: IssuerPurpose) -> u8 {
    match purpose {
        IssuerPurpose::Message => 1,
        IssuerPurpose::Settlement => 2,
        IssuerPurpose::TrustedTime => 3,
    }
}

pub(crate) fn state_code(state: IssuerLifecycleState) -> u8 {
    match state {
        IssuerLifecycleState::Active => 1,
        IssuerLifecycleState::Revoked => 2,
        IssuerLifecycleState::Retired => 3,
    }
}
