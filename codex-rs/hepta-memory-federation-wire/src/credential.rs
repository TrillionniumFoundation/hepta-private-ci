use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_types::StableId;
use zeroize::Zeroize;

#[path = "credential_compact.rs"]
mod compact;
pub use compact::CompactPeerCredentialRegistryV2;
#[path = "credential_owner.rs"]
mod owner;
pub(crate) use owner::CurrentCredentialLookup;
pub(crate) use owner::PeerCredentialOwner;

pub const FEDERATION_MAC_KEY_BYTES: usize = 32;
/// Includes retained generation metadata, so rotation cannot erase anti-rollback state.
pub const MAX_FEDERATION_CREDENTIAL_ENTRIES: usize = 16_384;

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct CredentialIdentity {
    sender_peer_id: StableId,
    receiver_peer_id: StableId,
    key_id: StableId,
    generation: u64,
}

pub struct PeerCredentialV1 {
    identity: CredentialIdentity,
    effective_unix_ms: u64,
    expires_unix_ms: u64,
    secret: [u8; FEDERATION_MAC_KEY_BYTES],
}

impl PeerCredentialV1 {
    pub fn new(
        sender_peer_id: StableId,
        receiver_peer_id: StableId,
        key_id: StableId,
        generation: u64,
        effective_unix_ms: u64,
        expires_unix_ms: u64,
        secret: [u8; FEDERATION_MAC_KEY_BYTES],
    ) -> Result<Self, CredentialError> {
        if sender_peer_id == receiver_peer_id {
            return Err(CredentialError::SamePeer);
        }
        if generation == 0 {
            return Err(CredentialError::ZeroGeneration);
        }
        if effective_unix_ms == 0 || effective_unix_ms >= expires_unix_ms {
            return Err(CredentialError::InvalidLifetime);
        }
        if secret.iter().all(|byte| *byte == 0) {
            return Err(CredentialError::ZeroSecret);
        }
        Ok(Self {
            identity: CredentialIdentity {
                sender_peer_id,
                receiver_peer_id,
                key_id,
                generation,
            },
            effective_unix_ms,
            expires_unix_ms,
            secret,
        })
    }

    pub fn sender_peer_id(&self) -> &StableId {
        &self.identity.sender_peer_id
    }

    pub fn receiver_peer_id(&self) -> &StableId {
        &self.identity.receiver_peer_id
    }

    pub fn key_id(&self) -> &StableId {
        &self.identity.key_id
    }

    pub const fn generation(&self) -> u64 {
        self.identity.generation
    }

    pub const fn effective_unix_ms(&self) -> u64 {
        self.effective_unix_ms
    }

    pub const fn expires_unix_ms(&self) -> u64 {
        self.expires_unix_ms
    }

    pub(crate) fn require_frame_interval(
        &self,
        issued_unix_ms: u64,
        expires_unix_ms: u64,
    ) -> Result<(), CredentialError> {
        if issued_unix_ms < self.effective_unix_ms
            || issued_unix_ms >= self.expires_unix_ms
            || expires_unix_ms > self.expires_unix_ms
        {
            return Err(CredentialError::Expired);
        }
        Ok(())
    }

    pub(crate) fn secret(&self) -> &[u8; FEDERATION_MAC_KEY_BYTES] {
        &self.secret
    }
}

impl fmt::Debug for PeerCredentialV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("PeerCredentialV1")
            .field("sender_peer_id", self.sender_peer_id())
            .field("receiver_peer_id", self.receiver_peer_id())
            .field("key_id", self.key_id())
            .field("generation", &self.generation())
            .field("effective_unix_ms", &self.effective_unix_ms())
            .field("expires_unix_ms", &self.expires_unix_ms())
            .field("secret", &"<redacted>")
            .finish()
    }
}

impl Drop for PeerCredentialV1 {
    fn drop(&mut self) {
        self.secret.zeroize();
    }
}

/// Bounded in-memory trust state. Retired generations keep their identity metadata
/// for anti-rollback checks, but their MAC secrets are zeroized immediately.
/// Capacity exhaustion fails closed; entries are never evicted to admit new trust.
/// Enrollment, durable persistence and restart recovery remain the host's responsibility.
pub struct PeerCredentialRegistryV1 {
    capacity: usize,
    credentials: BTreeMap<CredentialIdentity, PeerCredentialV1>,
    revoked: BTreeSet<CredentialIdentity>,
}

impl Default for PeerCredentialRegistryV1 {
    fn default() -> Self {
        Self {
            capacity: MAX_FEDERATION_CREDENTIAL_ENTRIES,
            credentials: BTreeMap::new(),
            revoked: BTreeSet::new(),
        }
    }
}

impl PeerCredentialRegistryV1 {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn with_capacity(capacity: usize) -> Result<Self, CredentialError> {
        if capacity == 0 || capacity > MAX_FEDERATION_CREDENTIAL_ENTRIES {
            return Err(CredentialError::InvalidCapacity(capacity));
        }
        Ok(Self {
            capacity,
            credentials: BTreeMap::new(),
            revoked: BTreeSet::new(),
        })
    }

    /// Enrolls the first generation for one directional key identity.
    /// Subsequent generations must use `rotate`; direct enrollment may not
    /// create two simultaneously-current generations for the same key.
    pub fn enroll(&mut self, credential: PeerCredentialV1) -> Result<(), CredentialError> {
        if self.has_directional_key(&credential) {
            return Err(CredentialError::DuplicateCredential);
        }
        let identity = credential.identity.clone();
        if self.revoked.contains(&identity) {
            return Err(CredentialError::Revoked);
        }
        self.require_capacity()?;
        self.credentials.insert(identity, credential);
        Ok(())
    }

    /// Installs a strictly newer directional key generation and revokes all
    /// older generations for the same sender, receiver and key identity.
    pub fn rotate(&mut self, credential: PeerCredentialV1) -> Result<(), CredentialError> {
        let generation = credential.generation();
        let prior = self
            .credentials
            .keys()
            .filter(|identity| same_directional_key(identity, &credential.identity))
            .cloned()
            .collect::<Vec<_>>();
        if prior.is_empty() {
            return Err(CredentialError::MissingCredential);
        }
        if prior
            .iter()
            .any(|identity| identity.generation >= generation)
        {
            return Err(CredentialError::NonIncreasingGeneration);
        }
        let identity = credential.identity.clone();
        if self.revoked.contains(&identity) || self.credentials.contains_key(&identity) {
            return Err(CredentialError::Revoked);
        }
        self.require_capacity()?;
        self.credentials.insert(identity, credential);
        for identity in prior {
            if let Some(retired) = self.credentials.get_mut(&identity) {
                retired.secret.zeroize();
            }
            self.revoked.insert(identity);
        }
        Ok(())
    }

    pub fn revoke(
        &mut self,
        sender_peer_id: &StableId,
        receiver_peer_id: &StableId,
        key_id: &StableId,
        generation: u64,
    ) -> Result<(), CredentialError> {
        let identity = CredentialIdentity {
            sender_peer_id: sender_peer_id.clone(),
            receiver_peer_id: receiver_peer_id.clone(),
            key_id: key_id.clone(),
            generation,
        };
        let credential = self
            .credentials
            .get_mut(&identity)
            .ok_or(CredentialError::MissingCredential)?;
        credential.secret.zeroize();
        self.revoked.insert(identity);
        Ok(())
    }

    pub fn require_current(
        &self,
        sender_peer_id: &StableId,
        receiver_peer_id: &StableId,
        key_id: &StableId,
        generation: u64,
        now_unix_ms: u64,
    ) -> Result<&PeerCredentialV1, CredentialError> {
        let identity = CredentialIdentity {
            sender_peer_id: sender_peer_id.clone(),
            receiver_peer_id: receiver_peer_id.clone(),
            key_id: key_id.clone(),
            generation,
        };
        if self.revoked.contains(&identity) {
            return Err(CredentialError::Revoked);
        }
        let credential = self
            .credentials
            .get(&identity)
            .ok_or(CredentialError::MissingCredential)?;
        if now_unix_ms < credential.effective_unix_ms() {
            return Err(CredentialError::NotYetEffective);
        }
        if now_unix_ms >= credential.expires_unix_ms() {
            return Err(CredentialError::Expired);
        }
        Ok(credential)
    }

    fn require_capacity(&self) -> Result<(), CredentialError> {
        if self.credentials.len() >= self.capacity {
            return Err(CredentialError::CapacityExhausted);
        }
        Ok(())
    }

    fn has_directional_key(&self, credential: &PeerCredentialV1) -> bool {
        self.credentials
            .keys()
            .any(|identity| same_directional_key(identity, &credential.identity))
    }
}

fn same_directional_key(left: &CredentialIdentity, right: &CredentialIdentity) -> bool {
    left.sender_peer_id == right.sender_peer_id
        && left.receiver_peer_id == right.receiver_peer_id
        && left.key_id == right.key_id
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CredentialError {
    InvalidCapacity(usize),
    CapacityExhausted,
    SamePeer,
    ZeroGeneration,
    InvalidLifetime,
    ZeroSecret,
    DuplicateCredential,
    MissingCredential,
    NonIncreasingGeneration,
    Revoked,
    NotYetEffective,
    Expired,
}

impl fmt::Display for CredentialError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidCapacity(capacity) => {
                write!(formatter, "invalid credential capacity {capacity}")
            }
            Self::CapacityExhausted => {
                formatter.write_str("credential registry capacity is exhausted")
            }
            Self::SamePeer => formatter
                .write_str("directional credential cannot use the same sender and receiver"),
            Self::ZeroGeneration => formatter.write_str("credential generation must be non-zero"),
            Self::InvalidLifetime => formatter.write_str("credential lifetime is invalid"),
            Self::ZeroSecret => formatter.write_str("credential secret cannot be all zero"),
            Self::DuplicateCredential => formatter
                .write_str("directional credential is already enrolled; use explicit rotation"),
            Self::MissingCredential => formatter.write_str("credential identity is not enrolled"),
            Self::NonIncreasingGeneration => {
                formatter.write_str("rotated credential generation must strictly increase")
            }
            Self::Revoked => formatter.write_str("credential is revoked"),
            Self::NotYetEffective => formatter.write_str("credential is not yet effective"),
            Self::Expired => formatter.write_str("credential is expired"),
        }
    }
}

impl Error for CredentialError {}

#[cfg(test)]
#[path = "credential_tests.rs"]
mod tests;
