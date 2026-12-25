//! Bounded, scope-fenced, immutable feature snapshots for many logical Neuron Cells.
//!
//! This is a local, non-authorizing cache and a typed identity contract. The caller
//! must first verify source freshness, privacy/reuse eligibility, reservation and
//! the final-use grant. No cache hit carries or creates execution authority.
//! A feature computed from question+options+state is NOT interchangeable with a
//! state-only embedding; the exact admitted input digest belongs in the key.

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;
use std::sync::Weak;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

const MAX_DIMENSION: usize = 512;
const Q24_ABSOLUTE_LIMIT: i64 = 8 * (1 << 24);

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedFeatureIdentityV2 {
    pub principal_id: StableId,
    pub purpose_id: StableId,
    /// Caller-supplied isolation boundary; the owner must attest it at final use.
    pub scope_id: StableId,
    pub generation: Generation,
    pub authority_epoch: u64,
    pub encoder_digest: Digest32,
    pub tokenizer_digest: Digest32,
    /// Do not alias the preprocessor revision with the normalizer revision.
    pub preprocessor_digest: Digest32,
    pub normalizer_digest: Digest32,
    pub quantization_digest: Digest32,
    /// Source frontier changes invalidate even byte-identical input digests.
    pub source_frontier_digest: Digest32,
    /// Hash of the complete, admitted model input (not an unconditioned state).
    pub input_digest: Digest32,
}

impl SharedFeatureIdentityV2 {
    pub fn digest(&self) -> Result<Digest32, SharedFeatureErrorV2> {
        if self.authority_epoch == 0
            || [
                self.encoder_digest,
                self.tokenizer_digest,
                self.preprocessor_digest,
                self.normalizer_digest,
                self.quantization_digest,
                self.source_frontier_digest,
                self.input_digest,
            ]
            .iter()
            .any(|digest| digest.is_zero())
        {
            return Err(SharedFeatureErrorV2::InvalidIdentity);
        }
        let mut bytes = b"hepta.infer.shared-feature-identity.v2".to_vec();
        for id in [&self.principal_id, &self.purpose_id, &self.scope_id] {
            let raw = id.as_str().as_bytes();
            bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
            bytes.extend_from_slice(raw);
        }
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        bytes.extend_from_slice(&self.authority_epoch.to_be_bytes());
        for digest in [
            self.encoder_digest,
            self.tokenizer_digest,
            self.preprocessor_digest,
            self.normalizer_digest,
            self.quantization_digest,
            self.source_frontier_digest,
            self.input_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ImmutableFeatureSnapshotV2 {
    pub identity: SharedFeatureIdentityV2,
    pub content_digest: Digest32,
    pub expires_at_ms: u64,
    /// Immutable, shared Q24 buffer. Never contains writable Cell state or grants.
    pub features_q24: Arc<[i64]>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SharedFeatureErrorV2 {
    InvalidIdentity,
    InvalidFeature,
    Expired,
    Fenced,
    CapacityExceeded,
    ConflictingSnapshot,
    Overflow,
}

impl fmt::Display for SharedFeatureErrorV2 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl StdError for SharedFeatureErrorV2 {}

/// Owner-issued cache fences are defense-in-depth only; they do not grant
/// source reuse or final-use authority. They survive tensor eviction/expiry.
#[derive(Clone, Copy, Debug)]
struct ScopeFenceV2 {
    minimum_epoch: u64,
    current_generation: Option<u64>,
}

#[derive(Debug)]
struct RetiredFeatureSnapshot {
    snapshot: Weak<ImmutableFeatureSnapshotV2>,
    features: Weak<[i64]>,
    bytes: usize,
}

/// The identity + full bytes are checked even when a digest key matches.
#[derive(Debug)]
pub struct SharedFeatureCacheV2 {
    maximum_entries: usize,
    maximum_bytes: usize,
    resident_bytes: usize,
    snapshots: BTreeMap<String, Arc<ImmutableFeatureSnapshotV2>>,
    retired: Vec<RetiredFeatureSnapshot>,
    // Bounded separately from tensor entries; no eviction of revoked scope
    // watermarks that would permit an old producer to reinsert stale data.
    scope_fences: BTreeMap<(String, String), ScopeFenceV2>,
    fences_sealed: bool,
}

impl SharedFeatureCacheV2 {
    pub fn new(maximum_entries: usize, maximum_bytes: usize) -> Result<Self, SharedFeatureErrorV2> {
        if maximum_entries == 0 || maximum_bytes == 0 {
            return Err(SharedFeatureErrorV2::CapacityExceeded);
        }
        Ok(Self {
            maximum_entries,
            maximum_bytes,
            resident_bytes: 0,
            snapshots: BTreeMap::new(),
            retired: Vec::new(),
            scope_fences: BTreeMap::new(),
            fences_sealed: false,
        })
    }

    pub fn len(&self) -> usize {
        self.snapshots.len()
    }

    pub fn is_empty(&self) -> bool {
        self.snapshots.is_empty()
    }

    /// Charged feature bytes, including retired entries still held by readers.
    /// A released reader's charge is reclaimed on the next cache mutation.
    /// This is not a measured OS RSS or accelerator allocation.
    pub fn resident_bytes(&self) -> usize {
        self.resident_bytes
    }

    fn scope_key(principal_id: &StableId, purpose_id: &StableId) -> (String, String) {
        (
            principal_id.as_str().to_owned(),
            purpose_id.as_str().to_owned(),
        )
    }

    fn admits_scope(
        &self,
        identity: &SharedFeatureIdentityV2,
    ) -> Result<bool, SharedFeatureErrorV2> {
        if self.fences_sealed {
            return Err(SharedFeatureErrorV2::CapacityExceeded);
        }
        Ok(self
            .scope_fences
            .get(&Self::scope_key(
                &identity.principal_id,
                &identity.purpose_id,
            ))
            .is_none_or(|fence| {
                identity.authority_epoch >= fence.minimum_epoch
                    && fence
                        .current_generation
                        .is_none_or(|generation| identity.generation.get() == generation)
            }))
    }

    fn scope_fence_mut(
        &mut self,
        principal_id: &StableId,
        purpose_id: &StableId,
    ) -> Option<&mut ScopeFenceV2> {
        if self.fences_sealed {
            return None;
        }
        let key = Self::scope_key(principal_id, purpose_id);
        if !self.scope_fences.contains_key(&key) && self.scope_fences.len() >= self.maximum_entries
        {
            // The revocation API returns a removed-count, not a Result.
            // When a monotonic watermark cannot be retained, seal all cache
            // reuse rather than silently forgetting old revocations.
            self.fences_sealed = true;
            return None;
        }
        Some(self.scope_fences.entry(key).or_insert(ScopeFenceV2 {
            minimum_epoch: 0,
            current_generation: None,
        }))
    }

    pub fn insert(
        &mut self,
        now_ms: u64,
        identity: SharedFeatureIdentityV2,
        expires_at_ms: u64,
        features_q24: Arc<[i64]>,
    ) -> Result<Arc<ImmutableFeatureSnapshotV2>, SharedFeatureErrorV2> {
        let identity_digest = identity.digest()?.to_string();
        if !self.admits_scope(&identity)? {
            return Err(SharedFeatureErrorV2::Fenced);
        }
        if expires_at_ms <= now_ms {
            return Err(SharedFeatureErrorV2::Expired);
        }
        if features_q24.is_empty()
            || features_q24.len() > MAX_DIMENSION
            || features_q24
                .iter()
                .any(|v| !(-Q24_ABSOLUTE_LIMIT..=Q24_ABSOLUTE_LIMIT).contains(v))
        {
            return Err(SharedFeatureErrorV2::InvalidFeature);
        }
        let content_digest = feature_content_digest_v2(&features_q24);
        self.reclaim_retired();
        // An expired key may be re-admitted, but a live immutable identity
        // must never be silently replaced. Old Arc readers remain immutable
        // and still require independent final-use checks.
        if self
            .snapshots
            .get(&identity_digest)
            .is_some_and(|existing| now_ms >= existing.expires_at_ms)
        {
            self.purge_expired(now_ms);
        }
        if let Some(existing) = self.snapshots.get(&identity_digest) {
            if existing.identity == identity
                && existing.expires_at_ms == expires_at_ms
                && existing.content_digest == content_digest
                && existing.features_q24.as_ref() == features_q24.as_ref()
            {
                return Ok(Arc::clone(existing));
            }
            // No silent replacement of an immutable feature under the same identity.
            return Err(SharedFeatureErrorV2::ConflictingSnapshot);
        }
        let bytes = features_q24
            .len()
            .checked_mul(std::mem::size_of::<i64>())
            .ok_or(SharedFeatureErrorV2::Overflow)?;
        let mut next_bytes = self
            .resident_bytes
            .checked_add(bytes)
            .ok_or(SharedFeatureErrorV2::Overflow)?;
        // Reclaim expired capacity only when needed. Live entries are never
        // evicted to satisfy a different Cell or principal.
        if self.snapshots.len().saturating_add(self.retired.len()) >= self.maximum_entries
            || next_bytes > self.maximum_bytes
        {
            self.purge_expired(now_ms);
            next_bytes = self
                .resident_bytes
                .checked_add(bytes)
                .ok_or(SharedFeatureErrorV2::Overflow)?;
        }
        if self.snapshots.len().saturating_add(self.retired.len()) >= self.maximum_entries
            || next_bytes > self.maximum_bytes
        {
            return Err(SharedFeatureErrorV2::CapacityExceeded);
        }
        let snapshot = Arc::new(ImmutableFeatureSnapshotV2 {
            identity,
            content_digest,
            expires_at_ms,
            features_q24,
        });
        self.snapshots
            .insert(identity_digest, Arc::clone(&snapshot));
        self.resident_bytes = next_bytes;
        Ok(snapshot)
    }

    /// Publish at most 32 snapshots together after every unchanged insert check
    /// succeeds. No independent cache owner escapes this method: epoch/generation
    /// fences, sealed state, and retained-reader charges remain owned here.
    ///
    /// This bounded research staging copies O(cache_entries) map metadata and
    /// shares existing tensors. Keeping the old map alive until commit can
    /// conservatively reject a batch that needs expired-entry capacity.
    /// Snapshots remain non-authorizing and require independent final-use checks.
    pub fn insert_batch_atomically(
        &mut self,
        now_ms: u64,
        expires_at_ms: u64,
        entries: Vec<(SharedFeatureIdentityV2, Arc<[i64]>)>,
    ) -> Result<Vec<Arc<ImmutableFeatureSnapshotV2>>, SharedFeatureErrorV2> {
        if entries.is_empty() || entries.len() > 32 {
            return Err(SharedFeatureErrorV2::CapacityExceeded);
        }
        let mut staged = Self {
            maximum_entries: self.maximum_entries,
            maximum_bytes: self.maximum_bytes,
            resident_bytes: self.resident_bytes,
            snapshots: self.snapshots.clone(),
            retired: self
                .retired
                .iter()
                .map(|entry| RetiredFeatureSnapshot {
                    snapshot: entry.snapshot.clone(),
                    features: entry.features.clone(),
                    bytes: entry.bytes,
                })
                .collect(),
            scope_fences: self.scope_fences.clone(),
            fences_sealed: self.fences_sealed,
        };
        let mut snapshots = Vec::with_capacity(entries.len());
        for (identity, features_q24) in entries {
            snapshots.push(staged.insert(now_ms, identity, expires_at_ms, features_q24)?);
        }
        *self = staged;
        // Old map ownership has now been released. Only real surviving readers
        // retain the weak-accounted charge; never refund their feature buffers.
        self.reclaim_retired();
        Ok(snapshots)
    }

    pub fn get(
        &self,
        now_ms: u64,
        identity: &SharedFeatureIdentityV2,
    ) -> Result<Option<Arc<ImmutableFeatureSnapshotV2>>, SharedFeatureErrorV2> {
        let key = identity.digest()?.to_string();
        if self.fences_sealed || !self.admits_scope(identity)? {
            return Ok(None);
        }
        let Some(existing) = self.snapshots.get(&key) else {
            return Ok(None);
        };
        if existing.identity != *identity || now_ms >= existing.expires_at_ms {
            return Ok(None);
        }
        Ok(Some(Arc::clone(existing)))
    }

    /// Called only by the cache owner after an independently verified scope fence.
    /// Old entries are removed; existing Arc readers remain immutable and still
    /// need their own final-use admission before any subsequent physical action.
    pub fn revoke_before_epoch(
        &mut self,
        principal_id: &StableId,
        purpose_id: &StableId,
        minimum_epoch: u64,
    ) -> usize {
        if minimum_epoch == 0 {
            self.reclaim_retired();
            return 0;
        }
        let effective_epoch = self.scope_fence_mut(principal_id, purpose_id).map(|fence| {
            fence.minimum_epoch = fence.minimum_epoch.max(minimum_epoch);
            fence.minimum_epoch
        });
        self.retain(|snapshot| {
            snapshot.identity.principal_id != *principal_id
                || snapshot.identity.purpose_id != *purpose_id
                || effective_epoch.is_some_and(|epoch| snapshot.identity.authority_epoch >= epoch)
        })
    }

    pub fn invalidate_other_generations(
        &mut self,
        principal_id: &StableId,
        purpose_id: &StableId,
        current_generation: Generation,
    ) -> usize {
        let requested_generation = current_generation.get();
        let effective_generation =
            if let Some(fence) = self.scope_fence_mut(principal_id, purpose_id) {
                match fence.current_generation {
                    Some(previous) if requested_generation < previous => previous,
                    _ => {
                        fence.current_generation = Some(requested_generation);
                        requested_generation
                    }
                }
            } else {
                // A valid Generation is nonzero. Seal/reject every targeted
                // snapshot when we could not preserve another fence entry.
                0
            };
        self.retain(|snapshot| {
            snapshot.identity.principal_id != *principal_id
                || snapshot.identity.purpose_id != *purpose_id
                || snapshot.identity.generation.get() == effective_generation
        })
    }

    pub fn purge_expired(&mut self, now_ms: u64) -> usize {
        self.retain(|snapshot| now_ms < snapshot.expires_at_ms)
    }

    fn retain(&mut self, keep: impl Fn(&ImmutableFeatureSnapshotV2) -> bool) -> usize {
        let old_count = self.snapshots.len();
        let retired = &mut self.retired;
        self.snapshots.retain(|_, snapshot| {
            if keep(snapshot) {
                return true;
            }
            // Check liveness only after releasing the map's ownership; a reader
            // can upgrade a weak reference while the map still holds its Arc.
            retired.push(RetiredFeatureSnapshot {
                snapshot: Arc::downgrade(snapshot),
                features: Arc::downgrade(&snapshot.features_q24),
                bytes: std::mem::size_of_val(snapshot.features_q24.as_ref()),
            });
            false
        });
        self.reclaim_retired();
        old_count - self.snapshots.len()
    }

    fn reclaim_retired(&mut self) {
        let resident_bytes = &mut self.resident_bytes;
        self.retired.retain(|entry| {
            let retained = entry.snapshot.strong_count() > 0 || entry.features.strong_count() > 0;
            if !retained {
                *resident_bytes -= entry.bytes;
            }
            retained
        });
    }
}

pub fn feature_content_digest_v2(features_q24: &[i64]) -> Digest32 {
    let mut bytes = b"hepta.infer.shared-feature-content.v2".to_vec();
    bytes.extend_from_slice(&(features_q24.len() as u64).to_be_bytes());
    for value in features_q24 {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
mod tests {
    use super::*;
    use pretty_assertions::assert_eq;

    fn identity(principal: &str, purpose: &str, epoch: u64) -> SharedFeatureIdentityV2 {
        SharedFeatureIdentityV2 {
            principal_id: StableId::new(principal.to_string()).expect("principal"),
            purpose_id: StableId::new(purpose.to_string()).expect("purpose"),
            scope_id: StableId::new("scope.decision").expect("scope"),
            generation: Generation::new(/*value*/ 5).expect("generation"),
            authority_epoch: epoch,
            encoder_digest: Digest32::of_bytes(b"encoder"),
            tokenizer_digest: Digest32::of_bytes(b"tokenizer"),
            preprocessor_digest: Digest32::of_bytes(b"preprocessor"),
            normalizer_digest: Digest32::of_bytes(b"normalizer"),
            quantization_digest: Digest32::of_bytes(b"quantization"),
            source_frontier_digest: Digest32::of_bytes(b"source frontier revision"),
            input_digest: Digest32::of_bytes(b"complete question, options and state"),
        }
    }

    #[test]
    fn shared_immutable_buffer_is_reused_without_scope_alias() {
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 2, /*maximum_bytes*/ 128).expect("cache");
        let id = identity("principal.a", "purpose.read", /*epoch*/ 2);
        let frame = cache
            .insert(
                /*now_ms*/ 10,
                id.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([1_i64, 2, 3]),
            )
            .expect("insert");
        let hit = cache
            .get(/*now_ms*/ 20, &id)
            .expect("lookup")
            .expect("present");
        assert!(Arc::ptr_eq(&frame, &hit));
        assert_eq!(cache.resident_bytes(), 24);
        assert!(
            cache
                .get(
                    /*now_ms*/ 20,
                    &identity("principal.b", "purpose.read", /*epoch*/ 2)
                )
                .expect("lookup")
                .is_none()
        );
        assert!(
            cache
                .get(
                    /*now_ms*/ 20,
                    &identity("principal.a", "purpose.write", /*epoch*/ 2)
                )
                .expect("lookup")
                .is_none()
        );
        assert!(
            cache
                .get(
                    /*now_ms*/ 20,
                    &identity("principal.a", "purpose.read", /*epoch*/ 3)
                )
                .expect("lookup")
                .is_none()
        );
        assert!(cache.get(/*now_ms*/ 100, &id).expect("lookup").is_none());
    }

    #[test]
    fn never_replace_cached_identity_with_different_bytes_or_expiry() {
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 2, /*maximum_bytes*/ 128).expect("cache");
        let id = identity("p", "q", /*epoch*/ 2);
        let existing = cache
            .insert(
                /*now_ms*/ 10,
                id.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([2_i64, 4]),
            )
            .expect("insert");
        assert!(Arc::ptr_eq(
            &existing,
            &cache
                .insert(
                    /*now_ms*/ 10,
                    id.clone(),
                    /*expires_at_ms*/ 100,
                    Arc::from([2_i64, 4])
                )
                .expect("idempotent")
        ));
        assert_eq!(
            cache.insert(
                /*now_ms*/ 10,
                id.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([2_i64, 5])
            ),
            Err(SharedFeatureErrorV2::ConflictingSnapshot)
        );
        assert_eq!(
            cache.insert(
                /*now_ms*/ 10,
                id,
                /*expires_at_ms*/ 110,
                Arc::from([2_i64, 4])
            ),
            Err(SharedFeatureErrorV2::ConflictingSnapshot)
        );
    }

    #[test]
    fn capacity_bounds_and_q24_validation_fail_closed() {
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 1, /*maximum_bytes*/ 16).expect("cache");
        assert_eq!(
            cache.insert(
                /*now_ms*/ 10,
                identity("p", "q", /*epoch*/ 2),
                /*expires_at_ms*/ 11,
                Arc::from([9_i64 << 24])
            ),
            Err(SharedFeatureErrorV2::InvalidFeature)
        );
        cache
            .insert(
                /*now_ms*/ 10,
                identity("p", "q", /*epoch*/ 2),
                /*expires_at_ms*/ 20,
                Arc::from([1_i64, 2]),
            )
            .expect("insert");
        assert_eq!(
            cache.insert(
                /*now_ms*/ 10,
                identity("p2", "q", /*epoch*/ 2),
                /*expires_at_ms*/ 20,
                Arc::from([1_i64])
            ),
            Err(SharedFeatureErrorV2::CapacityExceeded)
        );
        assert_eq!(cache.len(), 1);
        assert_eq!(cache.resident_bytes(), 16);
        assert_eq!(cache.purge_expired(/*now_ms*/ 20), 1);
        assert!(cache.is_empty());
        assert_eq!(cache.resident_bytes(), 0);
    }

    #[test]
    fn expired_capacity_is_reclaimed_without_evicting_live_entries() {
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 2, /*maximum_bytes*/ 24).expect("cache");
        let old_id = identity("old", "purpose", /*epoch*/ 2);
        let old_snapshot = cache
            .insert(
                /*now_ms*/ 10,
                old_id.clone(),
                /*expires_at_ms*/ 20,
                Arc::from([1_i64]),
            )
            .expect("old snapshot");
        let live_id = identity("live", "purpose", /*epoch*/ 2);
        let live_snapshot = cache
            .insert(
                /*now_ms*/ 10,
                live_id.clone(),
                /*expires_at_ms*/ 40,
                Arc::from([2_i64]),
            )
            .expect("live snapshot");
        let new_id = identity("new", "purpose", /*epoch*/ 2);
        assert_eq!(
            cache.insert(
                /*now_ms*/ 19,
                new_id.clone(),
                /*expires_at_ms*/ 40,
                Arc::from([3_i64])
            ),
            Err(SharedFeatureErrorV2::CapacityExceeded)
        );
        assert_eq!(
            cache.insert(
                /*now_ms*/ 20,
                new_id.clone(),
                /*expires_at_ms*/ 40,
                Arc::from([9_i64 << 24])
            ),
            Err(SharedFeatureErrorV2::InvalidFeature)
        );
        assert_eq!(cache.len(), 2);
        assert_eq!(
            cache.insert(
                /*now_ms*/ 20,
                new_id.clone(),
                /*expires_at_ms*/ 40,
                Arc::from([3_i64])
            ),
            Err(SharedFeatureErrorV2::CapacityExceeded)
        );
        assert_eq!(cache.len(), 1);
        assert_eq!(cache.resident_bytes(), 16);
        assert_eq!(old_snapshot.features_q24.as_ref(), &[1]);
        drop(old_snapshot);
        cache
            .insert(
                /*now_ms*/ 20,
                new_id.clone(),
                /*expires_at_ms*/ 40,
                Arc::from([3_i64]),
            )
            .expect("released expired capacity may be reused");
        assert_eq!(cache.len(), 2);
        assert_eq!(cache.resident_bytes(), 16);
        assert!(
            cache
                .get(/*now_ms*/ 20, &old_id)
                .expect("expired lookup")
                .is_none()
        );
        assert!(
            cache
                .get(/*now_ms*/ 20, &new_id)
                .expect("new lookup")
                .is_some()
        );
        let live_hit = cache
            .get(/*now_ms*/ 20, &live_id)
            .expect("live lookup")
            .expect("present");
        assert!(Arc::ptr_eq(&live_snapshot, &live_hit));
    }

    #[test]
    fn expired_identity_can_be_readmitted_without_mutating_old_readers() {
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 2, /*maximum_bytes*/ 32).expect("cache");
        let id = identity("p", "q", /*epoch*/ 2);
        let original = cache
            .insert(
                /*now_ms*/ 10,
                id.clone(),
                /*expires_at_ms*/ 20,
                Arc::from([1_i64, 2]),
            )
            .expect("original");
        assert_eq!(
            cache.insert(
                /*now_ms*/ 19,
                id.clone(),
                /*expires_at_ms*/ 30,
                Arc::from([3_i64, 4])
            ),
            Err(SharedFeatureErrorV2::ConflictingSnapshot)
        );
        let replacement = cache
            .insert(
                /*now_ms*/ 20,
                id,
                /*expires_at_ms*/ 30,
                Arc::from([3_i64, 4]),
            )
            .expect("expired identity may be readmitted");
        assert_ne!(original.content_digest, replacement.content_digest);
        assert_eq!(original.features_q24.as_ref(), &[1, 2]);
        assert_eq!(replacement.features_q24.as_ref(), &[3, 4]);
        assert_eq!(cache.len(), 1);
        assert_eq!(cache.resident_bytes(), 32);
        drop(original);
        assert_eq!(cache.purge_expired(/*now_ms*/ 20), 0);
        assert_eq!(cache.resident_bytes(), 16);
    }

    #[test]
    fn revoked_feature_buffer_remains_charged_until_the_last_reader_drops() {
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 2, /*maximum_bytes*/ 16).expect("cache");
        let old_id = identity("p", "purpose", /*epoch*/ 2);
        let snapshot = cache
            .insert(
                /*now_ms*/ 10,
                old_id.clone(),
                /*expires_at_ms*/ 40,
                Arc::from([1_i64, 2]),
            )
            .expect("old snapshot");
        let retained = Arc::clone(&snapshot.features_q24);
        drop(snapshot);

        assert_eq!(
            cache.revoke_before_epoch(
                &old_id.principal_id,
                &old_id.purpose_id,
                /*minimum_epoch*/ 3
            ),
            1
        );
        assert!(cache.is_empty());
        assert!(
            cache
                .get(/*now_ms*/ 11, &old_id)
                .expect("old lookup")
                .is_none()
        );
        assert_eq!(cache.resident_bytes(), 16);
        let new_id = identity("p", "purpose", /*epoch*/ 3);
        assert_eq!(
            cache.insert(
                /*now_ms*/ 11,
                new_id.clone(),
                /*expires_at_ms*/ 40,
                Arc::from([3_i64])
            ),
            Err(SharedFeatureErrorV2::CapacityExceeded)
        );
        assert_eq!(retained.as_ref(), &[1, 2]);
        drop(retained);

        cache
            .insert(
                /*now_ms*/ 11,
                new_id,
                /*expires_at_ms*/ 40,
                Arc::from([3_i64]),
            )
            .expect("released buffer capacity may be reused");
        assert_eq!(cache.resident_bytes(), 8);
    }

    #[test]
    fn generation_and_epoch_fences_invalidate_only_target_scope() {
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 4, /*maximum_bytes*/ 256).expect("cache");
        for (principal, epoch) in [("p", 2), ("p", 3), ("other", 2)] {
            cache
                .insert(
                    /*now_ms*/ 5,
                    identity(principal, "purpose", epoch),
                    /*expires_at_ms*/ 100,
                    Arc::from([1_i64]),
                )
                .expect("insert");
        }
        let p = StableId::new("p".to_string()).expect("p");
        let purpose = StableId::new("purpose".to_string()).expect("purpose");
        assert_eq!(
            cache.revoke_before_epoch(&p, &purpose, /*minimum_epoch*/ 3),
            1
        );
        assert!(
            cache
                .get(/*now_ms*/ 6, &identity("p", "purpose", /*epoch*/ 2))
                .expect("lookup")
                .is_none()
        );
        assert!(
            cache
                .get(/*now_ms*/ 6, &identity("p", "purpose", /*epoch*/ 3))
                .expect("lookup")
                .is_some()
        );
        assert!(
            cache
                .get(
                    /*now_ms*/ 6,
                    &identity("other", "purpose", /*epoch*/ 2)
                )
                .expect("lookup")
                .is_some()
        );
        assert_eq!(
            cache.invalidate_other_generations(
                &p,
                &purpose,
                Generation::new(/*value*/ 8).expect("generation")
            ),
            1
        );
        assert_eq!(cache.len(), 1);
    }

    #[test]
    fn late_producer_cannot_reinsert_a_revoked_epoch() {
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 3, /*maximum_bytes*/ 128).expect("cache");
        let stale = identity("p", "purpose", /*epoch*/ 2);
        let current = identity("p", "purpose", /*epoch*/ 3);
        let unrelated = identity("other", "purpose", /*epoch*/ 2);
        let frame = cache
            .insert(
                /*now_ms*/ 1,
                stale.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([1_i64]),
            )
            .expect("stale initial");
        let principal = StableId::new("p".to_string()).expect("principal");
        let purpose = StableId::new("purpose".to_string()).expect("purpose");
        assert_eq!(
            cache.revoke_before_epoch(&principal, &purpose, /*minimum_epoch*/ 3),
            1
        );
        assert_eq!(
            cache.insert(
                /*now_ms*/ 2,
                stale.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([1_i64])
            ),
            Err(SharedFeatureErrorV2::Fenced)
        );
        assert!(
            cache
                .get(/*now_ms*/ 2, &stale)
                .expect("stale lookup")
                .is_none()
        );
        assert_eq!(
            cache.revoke_before_epoch(&principal, &purpose, /*minimum_epoch*/ 2),
            0
        );
        assert_eq!(
            cache.insert(
                /*now_ms*/ 2,
                stale,
                /*expires_at_ms*/ 100,
                Arc::from([1_i64])
            ),
            Err(SharedFeatureErrorV2::Fenced)
        );
        cache
            .insert(
                /*now_ms*/ 2,
                current.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([2_i64]),
            )
            .expect("new epoch");
        cache
            .insert(
                /*now_ms*/ 2,
                unrelated,
                /*expires_at_ms*/ 100,
                Arc::from([3_i64]),
            )
            .expect("unrelated scope");
        assert!(
            cache
                .get(/*now_ms*/ 3, &current)
                .expect("new lookup")
                .is_some()
        );
        assert_eq!(frame.features_q24.as_ref(), &[1]);
    }

    #[test]
    fn late_producer_cannot_rollback_a_generation_fence() {
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 3, /*maximum_bytes*/ 128).expect("cache");
        let old = identity("p", "purpose", /*epoch*/ 2);
        let mut current = old.clone();
        current.generation = Generation::new(/*value*/ 8).expect("new generation");
        cache
            .insert(
                /*now_ms*/ 1,
                old.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([1_i64]),
            )
            .expect("old frame");
        let principal = StableId::new("p".to_string()).expect("principal");
        let purpose = StableId::new("purpose".to_string()).expect("purpose");
        assert_eq!(
            cache.invalidate_other_generations(&principal, &purpose, current.generation),
            1
        );
        assert_eq!(
            cache.insert(
                /*now_ms*/ 2,
                old.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([1_i64])
            ),
            Err(SharedFeatureErrorV2::Fenced)
        );
        cache
            .insert(
                /*now_ms*/ 2,
                current.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([2_i64]),
            )
            .expect("new generation");
        assert_eq!(
            cache.invalidate_other_generations(
                &principal,
                &purpose,
                Generation::new(/*value*/ 5).expect("old generation")
            ),
            0
        );
        assert!(cache.get(/*now_ms*/ 3, &old).expect("old lookup").is_none());
        assert!(
            cache
                .get(/*now_ms*/ 3, &current)
                .expect("current lookup")
                .is_some()
        );
    }

    #[test]
    fn exhausted_fence_capacity_seals_future_cache_access() {
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 1, /*maximum_bytes*/ 64).expect("cache");
        let principal_a = StableId::new("a".to_string()).expect("a");
        let principal_b = StableId::new("b".to_string()).expect("b");
        let purpose = StableId::new("purpose".to_string()).expect("purpose");
        let identity_a = identity("a", "purpose", /*epoch*/ 3);
        cache
            .insert(
                /*now_ms*/ 1,
                identity_a.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([2_i64]),
            )
            .expect("initial frame");
        assert_eq!(
            cache.revoke_before_epoch(&principal_a, &purpose, /*minimum_epoch*/ 3),
            0
        );
        assert_eq!(
            cache.revoke_before_epoch(&principal_b, &purpose, /*minimum_epoch*/ 4),
            0
        );
        assert_eq!(
            cache.insert(
                /*now_ms*/ 2,
                identity("b", "purpose", /*epoch*/ 4),
                /*expires_at_ms*/ 100,
                Arc::from([3_i64])
            ),
            Err(SharedFeatureErrorV2::CapacityExceeded)
        );
        assert!(
            cache
                .get(/*now_ms*/ 2, &identity_a)
                .expect("fallback lookup")
                .is_none()
        );
        assert_eq!(
            cache.insert_batch_atomically(
                /*now_ms*/ 2,
                /*expires_at_ms*/ 100,
                vec![(identity_a, Arc::from([2_i64]))]
            ),
            Err(SharedFeatureErrorV2::CapacityExceeded)
        );
    }

    #[test]
    fn zero_epoch_cutoff_does_not_consume_fence_capacity() {
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 1, /*maximum_bytes*/ 64).expect("cache");
        let old = identity("p", "purpose", /*epoch*/ 3);
        cache
            .insert(
                /*now_ms*/ 1,
                old.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([1_i64]),
            )
            .expect("initial frame");
        let unused = StableId::new("unused".to_string()).expect("unused scope");
        assert_eq!(
            cache.revoke_before_epoch(&unused, &old.purpose_id, /*minimum_epoch*/ 0),
            0
        );
        assert!(cache.get(/*now_ms*/ 2, &old).expect("lookup").is_some());
        assert_eq!(
            cache.revoke_before_epoch(&old.principal_id, &old.purpose_id, /*minimum_epoch*/ 4),
            1
        );
        let current = identity("p", "purpose", /*epoch*/ 4);
        cache
            .insert(
                /*now_ms*/ 2,
                current.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([2_i64]),
            )
            .expect("zero cutoff leaves capacity for the real fence");
        assert!(cache.get(/*now_ms*/ 3, &current).expect("lookup").is_some());
    }

    #[test]
    fn fence_capacity_exhaustion_retires_maximum_epoch_entries() {
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 2, /*maximum_bytes*/ 64).expect("cache");
        let target = identity("target", "purpose", u64::MAX);
        cache
            .insert(
                /*now_ms*/ 1,
                target.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([1_i64]),
            )
            .expect("maximum valid epoch");
        for principal in ["first", "second"] {
            assert_eq!(
                cache.revoke_before_epoch(
                    &StableId::new(principal.to_string()).expect("fenced principal"),
                    &target.purpose_id,
                    /*minimum_epoch*/ 1
                ),
                0
            );
        }
        assert_eq!(
            cache.revoke_before_epoch(
                &target.principal_id,
                &target.purpose_id,
                /*minimum_epoch*/ 2
            ),
            1
        );
        assert_eq!((cache.len(), cache.resident_bytes()), (0, 0));
        assert!(cache.get(/*now_ms*/ 2, &target).expect("lookup").is_none());
    }

    #[test]
    fn feature_digest_binds_shape_order_and_q24_values() {
        assert_ne!(
            feature_content_digest_v2(&[1, 2]),
            feature_content_digest_v2(&[2, 1])
        );
        assert_ne!(
            feature_content_digest_v2(&[1, 2]),
            feature_content_digest_v2(&[1, 2, 0])
        );
        let a = identity("p", "q", /*epoch*/ 2);
        let mut b = a.clone();
        b.input_digest = Digest32::of_bytes(b"new candidate set");
        assert_ne!(a.digest().expect("a"), b.digest().expect("b"));
    }

    #[test]
    fn four_thousand_ninety_six_logical_readers_share_one_feature_allocation() {
        let key = identity("principal", "purpose", /*epoch*/ 2);
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 1, MAX_DIMENSION * 8).expect("cache");
        let original = cache
            .insert(
                /*now_ms*/ 1,
                key.clone(),
                /*expires_at_ms*/ 1000,
                Arc::from(vec![0_i64; MAX_DIMENSION]),
            )
            .expect("insert");
        let mut readers = Vec::with_capacity(4096);
        for _ in 0..4096 {
            readers.push(
                cache
                    .get(/*now_ms*/ 2, &key)
                    .expect("lookup")
                    .expect("resident snapshot"),
            );
        }
        assert_eq!(cache.len(), 1);
        assert_eq!(cache.resident_bytes(), MAX_DIMENSION * 8);
        assert!(
            readers
                .iter()
                .all(|reader| Arc::ptr_eq(&reader.features_q24, &original.features_q24))
        );
    }

    #[test]
    fn isolation_preprocessing_and_source_frontier_each_change_cache_identity() {
        let source = identity("principal", "purpose", /*epoch*/ 3);
        let mut cache =
            SharedFeatureCacheV2::new(/*maximum_entries*/ 4, /*maximum_bytes*/ 128).expect("cache");
        cache
            .insert(
                /*now_ms*/ 1,
                source.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([1_i64 << 24]),
            )
            .expect("insert");
        let mut changed = source.clone();
        changed.scope_id = StableId::new("scope.other").expect("scope");
        assert_ne!(
            source.digest().expect("source"),
            changed.digest().expect("changed")
        );
        assert!(cache.get(/*now_ms*/ 2, &changed).expect("lookup").is_none());
        changed = source.clone();
        changed.preprocessor_digest = Digest32::of_bytes(b"different preprocessing");
        assert_ne!(
            source.digest().expect("source"),
            changed.digest().expect("changed")
        );
        assert!(cache.get(/*now_ms*/ 2, &changed).expect("lookup").is_none());
        changed = source.clone();
        changed.source_frontier_digest = Digest32::of_bytes(b"new source revision");
        assert_ne!(
            source.digest().expect("source"),
            changed.digest().expect("changed")
        );
        assert!(cache.get(/*now_ms*/ 2, &changed).expect("lookup").is_none());
        assert!(cache.get(/*now_ms*/ 2, &source).expect("lookup").is_some());
        changed = source.clone();
        changed.preprocessor_digest = Digest32::ZERO;
        assert_eq!(changed.digest(), Err(SharedFeatureErrorV2::InvalidIdentity));
        changed = source;
        changed.source_frontier_digest = Digest32::ZERO;
        assert_eq!(changed.digest(), Err(SharedFeatureErrorV2::InvalidIdentity));
    }
    mod source16d_original_cache_tests {
        use super::*;
        use pretty_assertions::assert_eq;

        #[test]
        fn expired_capacity_is_reclaimed_without_evicting_live_entries() {
            let mut cache = SharedFeatureCacheV2::new(2, 16).expect("cache");
            let old_id = identity("old", "purpose", 2);
            let old_snapshot = cache
                .insert(10, old_id.clone(), 20, Arc::from([1_i64]))
                .expect("old snapshot");
            let live_id = identity("live", "purpose", 2);
            let live_snapshot = cache
                .insert(10, live_id.clone(), 40, Arc::from([2_i64]))
                .expect("live snapshot");
            let new_id = identity("new", "purpose", 2);
            assert_eq!(
                cache.insert(19, new_id.clone(), 40, Arc::from([3_i64])),
                Err(SharedFeatureErrorV2::CapacityExceeded)
            );
            assert_eq!(
                cache.insert(20, new_id.clone(), 40, Arc::from([9_i64 << 24])),
                Err(SharedFeatureErrorV2::InvalidFeature)
            );
            assert_eq!(cache.len(), 2);
            // The old reader still owns physical memory even after the cache
            // expires its map entry. Reject admission rather than undercount it.
            assert_eq!(
                cache.insert(20, new_id.clone(), 40, Arc::from([3_i64])),
                Err(SharedFeatureErrorV2::CapacityExceeded)
            );
            assert_eq!(cache.len(), 1);
            assert_eq!(cache.resident_bytes(), 16);
            assert_eq!(old_snapshot.features_q24.as_ref(), &[1]);
            drop(old_snapshot);
            cache
                .insert(20, new_id.clone(), 40, Arc::from([3_i64]))
                .expect("released expired reader capacity may be reused");
            assert_eq!(cache.len(), 2);
            assert_eq!(cache.resident_bytes(), 16);
            assert!(cache.get(20, &old_id).expect("expired lookup").is_none());
            assert!(cache.get(20, &new_id).expect("new lookup").is_some());
            let live_hit = cache
                .get(20, &live_id)
                .expect("live lookup")
                .expect("present");
            assert!(Arc::ptr_eq(&live_snapshot, &live_hit));
        }

        #[test]
        fn expired_identity_can_be_readmitted_without_mutating_old_readers() {
            let mut cache = SharedFeatureCacheV2::new(1, 16).expect("cache");
            let id = identity("p", "q", 2);
            let original = cache
                .insert(10, id.clone(), 20, Arc::from([1_i64, 2]))
                .expect("original");
            assert_eq!(
                cache.insert(19, id.clone(), 30, Arc::from([3_i64, 4])),
                Err(SharedFeatureErrorV2::ConflictingSnapshot)
            );
            let original_digest = original.content_digest;
            assert_eq!(
                cache.insert(20, id.clone(), 30, Arc::from([3_i64, 4])),
                Err(SharedFeatureErrorV2::CapacityExceeded)
            );
            assert_eq!(original.features_q24.as_ref(), &[1, 2]);
            drop(original);
            let replacement = cache
                .insert(20, id, 30, Arc::from([3_i64, 4]))
                .expect("expired identity may be readmitted after old reader drops");
            assert_ne!(original_digest, replacement.content_digest);
            assert_eq!(replacement.features_q24.as_ref(), &[3, 4]);
            assert_eq!(cache.len(), 1);
            assert_eq!(cache.resident_bytes(), 16);
        }

        #[test]
        fn detached_feature_arc_still_consumes_quota_after_snapshot_eviction() {
            let key = identity("old", "purpose", 2);
            let new_key = identity("new", "purpose", 2);
            let mut cache = SharedFeatureCacheV2::new(1, 16).expect("cache");
            let detached: Arc<[i64]> = Arc::from([1_i64, 2]);
            let snapshot = cache
                .insert(1, key, 5, Arc::clone(&detached))
                .expect("insert");
            drop(snapshot);
            assert_eq!(cache.purge_expired(5), 1);
            assert_eq!(cache.len(), 0);
            assert_eq!(cache.resident_bytes(), 16);
            assert_eq!(
                cache.insert(5, new_key.clone(), 20, Arc::from([3_i64, 4])),
                Err(SharedFeatureErrorV2::CapacityExceeded)
            );
            drop(detached);
            cache
                .insert(5, new_key, 20, Arc::from([3_i64, 4]))
                .expect("detached buffer finally freed");
            assert_eq!(cache.resident_bytes(), 16);
        }
    }
}
