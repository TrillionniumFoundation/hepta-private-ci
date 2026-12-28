use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub const MAX_FEDERATION_REPLAY_ENTRIES: usize = 16_384;
pub const MAX_FEDERATION_REPLAY_ENTRIES_PER_CREDENTIAL: usize = 1_024;
pub const FEDERATION_REPLAY_CLEANUP_BATCH: usize = 64;

/// Exact directional identity shared by the live and durable replay owners.
#[derive(Clone, Copy, Debug)]
pub struct FederationReplayKeyV1<'a> {
    pub sender_peer_id: &'a StableId,
    pub receiver_peer_id: &'a StableId,
    pub key_id: &'a StableId,
    pub generation: u64,
    pub nonce: &'a [u8; 32],
}

/// The exact authenticated directional identity and validity interval to record.
#[derive(Clone, Copy, Debug)]
pub struct ReplayAdmissionV1<'a> {
    pub sender_peer_id: &'a StableId,
    pub receiver_peer_id: &'a StableId,
    pub key_id: &'a StableId,
    pub generation: u64,
    pub nonce: &'a [u8; 32],
    pub expires_unix_ms: u64,
    pub now_unix_ms: u64,
}

#[derive(Clone)]
pub struct ReplayCacheV1 {
    capacity: usize,
    per_credential_capacity: usize,
    entries: BTreeMap<[u8; 32], ReplayEntry>,
    expiries: BTreeSet<(u64, [u8; 32])>,
    credential_counts: BTreeMap<[u8; 32], usize>,
    last_observed_unix_ms: u64,
    cleanup: AdmissionCleanup,
}

#[derive(Clone)]
struct ReplayEntry {
    credential_scope: [u8; 32],
    expires_unix_ms: u64,
}

#[derive(Clone, Copy)]
enum AdmissionCleanup {
    Complete,
    Bounded,
}

impl ReplayCacheV1 {
    pub fn new(capacity: usize) -> Result<Self, ReplayError> {
        if capacity == 0 || capacity > MAX_FEDERATION_REPLAY_ENTRIES {
            return Err(ReplayError::InvalidCapacity(capacity));
        }
        Ok(Self {
            capacity,
            per_credential_capacity: capacity,
            entries: BTreeMap::new(),
            expiries: BTreeSet::new(),
            credential_counts: BTreeMap::new(),
            last_observed_unix_ms: 0,
            cleanup: AdmissionCleanup::Complete,
        })
    }

    /// A partitioned host cache with bounded admission maintenance. The legacy
    /// `new` constructor retains its original global-capacity/full-cleanup API.
    pub fn with_limits(
        capacity: usize,
        per_credential_capacity: usize,
    ) -> Result<Self, ReplayError> {
        let mut cache = Self::new(capacity)?;
        if per_credential_capacity == 0
            || per_credential_capacity > capacity
            || per_credential_capacity > MAX_FEDERATION_REPLAY_ENTRIES_PER_CREDENTIAL
        {
            return Err(ReplayError::InvalidPerCredentialCapacity(
                per_credential_capacity,
            ));
        }
        cache.per_credential_capacity = per_credential_capacity;
        cache.cleanup = AdmissionCleanup::Bounded;
        Ok(cache)
    }

    /// Admits a nonce exactly once for its authenticated directional key.
    ///
    /// A full cache fails closed rather than evicting an unexpired nonce, since
    /// eviction would reopen the replay window under load.
    pub fn admit(&mut self, admission: ReplayAdmissionV1<'_>) -> Result<(), ReplayError> {
        let ReplayAdmissionV1 {
            sender_peer_id,
            receiver_peer_id,
            key_id,
            generation,
            nonce,
            expires_unix_ms,
            now_unix_ms,
        } = admission;
        if generation == 0 {
            return Err(ReplayError::ZeroGeneration);
        }
        if expires_unix_ms <= now_unix_ms {
            return Err(ReplayError::Expired);
        }
        let maximum = match self.cleanup {
            AdmissionCleanup::Complete => self.capacity,
            AdmissionCleanup::Bounded => FEDERATION_REPLAY_CLEANUP_BATCH,
        };
        self.purge_expired_bounded(now_unix_ms, maximum)?;
        let key = replay_key(sender_peer_id, receiver_peer_id, key_id, generation, nonce);
        if self.entries.contains_key(&key) {
            return Err(ReplayError::Replay);
        }
        if self.entries.len() >= self.capacity {
            return Err(ReplayError::CapacityExhausted);
        }
        let scope = credential_scope(sender_peer_id, receiver_peer_id, key_id, generation);
        if self.credential_counts.get(&scope).copied().unwrap_or(0)
            >= self.per_credential_capacity
        {
            return Err(ReplayError::CredentialCapacityExhausted);
        }
        self.entries.insert(
            key,
            ReplayEntry {
                credential_scope: scope,
                expires_unix_ms,
            },
        );
        self.expiries.insert((expires_unix_ms, key));
        *self.credential_counts.entry(scope).or_default() += 1;
        Ok(())
    }

    /// Remove only expired nonces, examining at most the requested number of
    /// indexed entries. Even zero-work maintenance retains the observed clock.
    pub fn purge_expired_bounded(
        &mut self,
        now_unix_ms: u64,
        maximum_entries: usize,
    ) -> Result<usize, ReplayError> {
        if now_unix_ms < self.last_observed_unix_ms {
            return Err(ReplayError::ClockRegression);
        }
        self.last_observed_unix_ms = now_unix_ms;
        let mut removed = 0;
        while removed < maximum_entries {
            let Some(&(expiry, key)) = self.expiries.first() else {
                break;
            };
            if expiry > now_unix_ms {
                break;
            }
            self.expiries.remove(&(expiry, key));
            if let Some(entry) = self.entries.remove(&key) {
                debug_assert_eq!(entry.expires_unix_ms, expiry);
                if let Some(count) = self.credential_counts.get_mut(&entry.credential_scope) {
                    *count -= 1;
                    if *count == 0 {
                        self.credential_counts.remove(&entry.credential_scope);
                    }
                }
                removed += 1;
            }
        }
        Ok(removed)
    }

    pub const fn last_observed_unix_ms(&self) -> u64 {
        self.last_observed_unix_ms
    }

    pub fn len(&self) -> usize {
        self.entries.len()
    }

    pub fn is_empty(&self) -> bool {
        self.entries.is_empty()
    }
}

fn credential_scope(
    sender_peer_id: &StableId,
    receiver_peer_id: &StableId,
    key_id: &StableId,
    generation: u64,
) -> [u8; 32] {
    let mut bytes = b"hepta.memory-federation.replay-credential.v1".to_vec();
    push_id(&mut bytes, sender_peer_id);
    push_id(&mut bytes, receiver_peer_id);
    push_id(&mut bytes, key_id);
    bytes.extend_from_slice(&generation.to_be_bytes());
    *Digest32::of_bytes(&bytes).as_array()
}

fn replay_key(
    sender_peer_id: &StableId,
    receiver_peer_id: &StableId,
    key_id: &StableId,
    generation: u64,
    nonce: &[u8; 32],
) -> [u8; 32] {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.memory-federation.replay.v1");
    push_id(&mut bytes, sender_peer_id);
    push_id(&mut bytes, receiver_peer_id);
    push_id(&mut bytes, key_id);
    bytes.extend_from_slice(&generation.to_be_bytes());
    bytes.extend_from_slice(nonce);
    *Digest32::of_bytes(&bytes).as_array()
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&u32::try_from(raw.len()).unwrap_or(u32::MAX).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ReplayError {
    InvalidCapacity(usize),
    InvalidPerCredentialCapacity(usize),
    ZeroGeneration,
    ClockRegression,
    Expired,
    Replay,
    CapacityExhausted,
    CredentialCapacityExhausted,
}

impl fmt::Display for ReplayError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidCapacity(value) => write!(formatter, "invalid replay capacity {value}"),
            Self::InvalidPerCredentialCapacity(value) => {
                write!(formatter, "invalid per-credential replay capacity {value}")
            }
            Self::ZeroGeneration => formatter.write_str("replay key generation must be non-zero"),
            Self::ClockRegression => formatter.write_str("replay clock moved backwards"),
            Self::Expired => formatter.write_str("replay entry is already expired"),
            Self::Replay => formatter.write_str("authenticated federation frame was replayed"),
            Self::CapacityExhausted => {
                formatter.write_str("replay cache is full with unexpired entries")
            }
            Self::CredentialCapacityExhausted => {
                formatter.write_str("directional credential replay capacity is exhausted")
            }
        }
    }
}

impl Error for ReplayError {}

#[cfg(test)]
#[path = "replay_index_tests.rs"]
mod index_tests;
