//! Closed, crate-private selection of reviewed credential storage semantics.

use codex_hepta_types::StableId;

use super::CompactPeerCredentialRegistryV2;
use super::CredentialError;
use super::PeerCredentialRegistryV1;
use super::PeerCredentialV1;

/// Supplies a credential only after the selected owner checks the exact
/// direction, generation, revocation state and observation time. This private
/// boundary does not let external callers inject an authentication provider.
pub(crate) trait CurrentCredentialLookup {
    fn require_current(
        &self,
        sender_peer_id: &StableId,
        receiver_peer_id: &StableId,
        key_id: &StableId,
        generation: u64,
        now_unix_ms: u64,
    ) -> Result<&PeerCredentialV1, CredentialError>;
}

impl CurrentCredentialLookup for PeerCredentialRegistryV1 {
    fn require_current(
        &self,
        sender_peer_id: &StableId,
        receiver_peer_id: &StableId,
        key_id: &StableId,
        generation: u64,
        now_unix_ms: u64,
    ) -> Result<&PeerCredentialV1, CredentialError> {
        Self::require_current(
            self,
            sender_peer_id,
            receiver_peer_id,
            key_id,
            generation,
            now_unix_ms,
        )
    }
}

pub(crate) enum PeerCredentialOwner {
    Legacy(PeerCredentialRegistryV1),
    Compact(CompactPeerCredentialRegistryV2),
}

impl PeerCredentialOwner {
    pub(crate) fn enroll(&mut self, credential: PeerCredentialV1) -> Result<(), CredentialError> {
        match self {
            Self::Legacy(owner) => owner.enroll(credential),
            Self::Compact(owner) => owner.enroll(credential),
        }
    }

    pub(crate) fn rotate(&mut self, credential: PeerCredentialV1) -> Result<(), CredentialError> {
        match self {
            Self::Legacy(owner) => owner.rotate(credential),
            Self::Compact(owner) => owner.rotate(credential),
        }
    }

    pub(crate) fn revoke(
        &mut self,
        sender_peer_id: &StableId,
        receiver_peer_id: &StableId,
        key_id: &StableId,
        generation: u64,
    ) -> Result<(), CredentialError> {
        match self {
            Self::Legacy(owner) => {
                owner.revoke(sender_peer_id, receiver_peer_id, key_id, generation)
            }
            Self::Compact(owner) => {
                owner.revoke(sender_peer_id, receiver_peer_id, key_id, generation)
            }
        }
    }
}

impl CurrentCredentialLookup for PeerCredentialOwner {
    fn require_current(
        &self,
        sender_peer_id: &StableId,
        receiver_peer_id: &StableId,
        key_id: &StableId,
        generation: u64,
        now_unix_ms: u64,
    ) -> Result<&PeerCredentialV1, CredentialError> {
        match self {
            Self::Legacy(owner) => owner.require_current(
                sender_peer_id,
                receiver_peer_id,
                key_id,
                generation,
                now_unix_ms,
            ),
            Self::Compact(owner) => owner.require_current(
                sender_peer_id,
                receiver_peer_id,
                key_id,
                generation,
                now_unix_ms,
            ),
        }
    }
}
