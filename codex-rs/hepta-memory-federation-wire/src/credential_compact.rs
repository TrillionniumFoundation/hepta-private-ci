//! Explicit V2 trust storage: one current secret and a retained generation floor
//! for each directional key. Enrollment/restart persistence remains owned by the
//! host. No automatic conversion can discard the V1 owner's historical records.

use std::collections::BTreeMap;

use codex_hepta_types::StableId;

use super::CredentialError;
#[cfg(test)]
use super::FEDERATION_MAC_KEY_BYTES;
use super::MAX_FEDERATION_CREDENTIAL_ENTRIES;
use super::PeerCredentialV1;

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct DirectionalKey {
    sender_peer_id: StableId,
    receiver_peer_id: StableId,
    key_id: StableId,
}

struct CompactEntry {
    revoked_through_generation: u64,
    current: Option<PeerCredentialV1>,
}

/// Bounded per-directional-key trust owner with strict revocation and explicit
/// idempotent acknowledgement. Rotation reuses the existing key record; retired
/// secrets are dropped through `PeerCredentialV1`'s zeroizing destructor.
/// Generation floors are never evicted to admit another key. The caller must
/// restore authorized current credentials and revocation floors on restart.
pub struct CompactPeerCredentialRegistryV2 {
    capacity: usize,
    entries: BTreeMap<DirectionalKey, CompactEntry>,
}

impl Default for CompactPeerCredentialRegistryV2 {
    fn default() -> Self {
        Self {
            capacity: MAX_FEDERATION_CREDENTIAL_ENTRIES,
            entries: BTreeMap::new(),
        }
    }
}

impl CompactPeerCredentialRegistryV2 {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn with_capacity(capacity: usize) -> Result<Self, CredentialError> {
        if capacity == 0 || capacity > MAX_FEDERATION_CREDENTIAL_ENTRIES {
            return Err(CredentialError::InvalidCapacity(capacity));
        }
        Ok(Self {
            capacity,
            entries: BTreeMap::new(),
        })
    }

    pub fn enroll(&mut self, credential: PeerCredentialV1) -> Result<(), CredentialError> {
        let key = directional_key(&credential.identity);
        if let Some(entry) = self.entries.get(&key) {
            return Err(
                if credential.generation() <= entry.revoked_through_generation {
                    CredentialError::Revoked
                } else {
                    CredentialError::DuplicateCredential
                },
            );
        }
        if self.entries.len() >= self.capacity {
            return Err(CredentialError::CapacityExhausted);
        }
        self.entries.insert(
            key,
            CompactEntry {
                revoked_through_generation: 0,
                current: Some(credential),
            },
        );
        Ok(())
    }

    pub fn rotate(&mut self, credential: PeerCredentialV1) -> Result<(), CredentialError> {
        let key = directional_key(&credential.identity);
        let entry = self
            .entries
            .get_mut(&key)
            .ok_or(CredentialError::MissingCredential)?;
        let previous_generation = entry.current.as_ref().map_or(
            entry.revoked_through_generation,
            PeerCredentialV1::generation,
        );
        if credential.generation() <= previous_generation {
            return Err(CredentialError::NonIncreasingGeneration);
        }
        entry.revoked_through_generation = previous_generation;
        entry.current = Some(credential);
        Ok(())
    }

    pub fn revoke(
        &mut self,
        sender_peer_id: &StableId,
        receiver_peer_id: &StableId,
        key_id: &StableId,
        generation: u64,
    ) -> Result<(), CredentialError> {
        if generation == 0 {
            return Err(CredentialError::ZeroGeneration);
        }
        let entry = self
            .entries
            .get_mut(&DirectionalKey {
                sender_peer_id: sender_peer_id.clone(),
                receiver_peer_id: receiver_peer_id.clone(),
                key_id: key_id.clone(),
            })
            .ok_or(CredentialError::MissingCredential)?;
        if generation <= entry.revoked_through_generation {
            return Err(CredentialError::Revoked);
        }
        if entry.current.as_ref().map(PeerCredentialV1::generation) != Some(generation) {
            return Err(CredentialError::MissingCredential);
        }
        entry.revoked_through_generation = generation;
        entry.current = None;
        Ok(())
    }

    pub fn revoke_idempotent(
        &mut self,
        sender_peer_id: &StableId,
        receiver_peer_id: &StableId,
        key_id: &StableId,
        generation: u64,
    ) -> Result<(), CredentialError> {
        match self.revoke(sender_peer_id, receiver_peer_id, key_id, generation) {
            Ok(()) | Err(CredentialError::Revoked) => Ok(()),
            Err(error) => Err(error),
        }
    }

    pub fn require_current(
        &self,
        sender_peer_id: &StableId,
        receiver_peer_id: &StableId,
        key_id: &StableId,
        generation: u64,
        now_unix_ms: u64,
    ) -> Result<&PeerCredentialV1, CredentialError> {
        if generation == 0 {
            return Err(CredentialError::ZeroGeneration);
        }
        let entry = self
            .entries
            .get(&DirectionalKey {
                sender_peer_id: sender_peer_id.clone(),
                receiver_peer_id: receiver_peer_id.clone(),
                key_id: key_id.clone(),
            })
            .ok_or(CredentialError::MissingCredential)?;
        if generation <= entry.revoked_through_generation {
            return Err(CredentialError::Revoked);
        }
        let credential = entry
            .current
            .as_ref()
            .filter(|credential| credential.generation() == generation)
            .ok_or(CredentialError::MissingCredential)?;
        if now_unix_ms < credential.effective_unix_ms() {
            return Err(CredentialError::NotYetEffective);
        }
        if now_unix_ms >= credential.expires_unix_ms() {
            return Err(CredentialError::Expired);
        }
        Ok(credential)
    }

    pub fn len(&self) -> usize {
        self.entries.len()
    }

    pub fn is_empty(&self) -> bool {
        self.entries.is_empty()
    }

    pub fn active_len(&self) -> usize {
        self.entries
            .values()
            .filter(|entry| entry.current.is_some())
            .count()
    }
}

fn directional_key(identity: &super::CredentialIdentity) -> DirectionalKey {
    DirectionalKey {
        sender_peer_id: identity.sender_peer_id.clone(),
        receiver_peer_id: identity.receiver_peer_id.clone(),
        key_id: identity.key_id.clone(),
    }
}

#[cfg(test)]
#[path = "credential_incoming_tests.rs"]
mod incoming_tests;
