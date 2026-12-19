//! Bounded V3 sequence reuse. Owner validation and FinalUse remain external.
//! Charges canonical payload bytes, including retired Arc borrowers, not RSS.
use std::collections::BTreeMap;
use std::sync::Arc;
use std::sync::Weak;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::FeatureCoordinatesV3;
use super::FeatureSequenceIdentityV3;
use super::ImmutableFeatureSequenceV3;
use super::MAX_CACHE_ENTRIES;
use super::SequenceFeatureErrorV3;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SequenceCacheErrorV4 {
    Feature(SequenceFeatureErrorV3),
    Fenced,
    FenceCapacityExceeded,
}

impl From<SequenceFeatureErrorV3> for SequenceCacheErrorV4 {
    fn from(error: SequenceFeatureErrorV3) -> Self {
        Self::Feature(error)
    }
}

impl std::fmt::Display for SequenceCacheErrorV4 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for SequenceCacheErrorV4 {}

#[derive(Debug, Default)]
struct ScopeFence {
    minimum_epoch: u64,
    generation: Option<Generation>,
}

#[derive(Debug)]
struct Retired {
    snapshot: Weak<ImmutableFeatureSequenceV3>,
    values: Weak<[i64]>,
    mask: Weak<[u8]>,
    coordinates: Weak<[FeatureCoordinatesV3]>,
    bytes: usize,
}

impl Retired {
    fn live(&self) -> bool {
        self.snapshot.strong_count() > 0
            || self.values.strong_count() > 0
            || self.mask.strong_count() > 0
            || self.coordinates.strong_count() > 0
    }
}

/// Compatible alternative to the V3 data-only cache; does not issue authority.
/// Fence keys are (principal, purpose), across all source scopes in that pair.
#[derive(Debug)]
pub struct SequenceFeatureCacheV4 {
    maximum_entries: usize,
    maximum_bytes: usize,
    resident_bytes: usize,
    snapshots: BTreeMap<String, Arc<ImmutableFeatureSequenceV3>>,
    retired: Vec<Retired>,
    fences: BTreeMap<(StableId, StableId), ScopeFence>,
    sealed: bool,
}

impl SequenceFeatureCacheV4 {
    pub fn new(maximum_entries: usize, maximum_bytes: usize) -> Result<Self, SequenceCacheErrorV4> {
        if maximum_entries == 0 || maximum_entries > MAX_CACHE_ENTRIES || maximum_bytes == 0 {
            return Err(SequenceFeatureErrorV3::CapacityExceeded.into());
        }
        Ok(Self {
            maximum_entries,
            maximum_bytes,
            resident_bytes: 0,
            snapshots: BTreeMap::new(),
            retired: Vec::new(),
            fences: BTreeMap::new(),
            sealed: false,
        })
    }

    pub fn len(&self) -> usize {
        self.snapshots.len()
    }

    pub fn is_empty(&self) -> bool {
        self.snapshots.is_empty()
    }

    /// Includes retired payloads; maintenance can reclaim fully dropped payloads.
    /// Shared arrays across different entries are conservatively charged per entry.
    pub fn resident_payload_bytes(&self) -> usize {
        self.resident_bytes
    }

    pub fn insert(
        &mut self,
        now_ms: u64,
        snapshot: ImmutableFeatureSequenceV3,
    ) -> Result<Arc<ImmutableFeatureSequenceV3>, SequenceCacheErrorV4> {
        let key = snapshot.identity.digest()?.to_string();
        self.check_scope(&snapshot.identity)?;
        if now_ms >= snapshot.expires_at_ms {
            return Err(SequenceFeatureErrorV3::Expired.into());
        }
        self.reclaim_retired();
        if self
            .snapshots
            .get(&key)
            .is_some_and(|old| now_ms >= old.expires_at_ms)
        {
            self.purge_expired(now_ms);
        }
        if let Some(old) = self.snapshots.get(&key) {
            return if old.as_ref() == &snapshot {
                Ok(Arc::clone(old))
            } else {
                Err(SequenceFeatureErrorV3::ConflictingSnapshot.into())
            };
        }
        if self.full(snapshot.payload_bytes) {
            self.purge_expired(now_ms);
        }
        if self.full(snapshot.payload_bytes) {
            return Err(SequenceFeatureErrorV3::CapacityExceeded.into());
        }
        self.resident_bytes = self
            .resident_bytes
            .checked_add(snapshot.payload_bytes)
            .ok_or(SequenceFeatureErrorV3::Overflow)?;
        let item = Arc::new(snapshot);
        self.snapshots.insert(key, Arc::clone(&item));
        Ok(item)
    }

    pub fn get(
        &self,
        now_ms: u64,
        identity: &FeatureSequenceIdentityV3,
        expected_content: Digest32,
    ) -> Result<Option<Arc<ImmutableFeatureSequenceV3>>, SequenceCacheErrorV4> {
        let key = identity.digest()?.to_string();
        self.check_scope(identity)?;
        if expected_content.is_zero() {
            return Err(SequenceFeatureErrorV3::ContentMismatch.into());
        }
        let Some(item) = self.snapshots.get(&key) else {
            return Ok(None);
        };
        if item.identity != *identity || now_ms >= item.expires_at_ms {
            return Ok(None);
        }
        if item.content_digest != expected_content {
            return Err(SequenceFeatureErrorV3::ContentMismatch.into());
        }
        Ok(Some(Arc::clone(item)))
    }

    /// Only the owner may supply an independently verified current epoch.
    pub fn revoke_before_epoch(
        &mut self,
        principal: &StableId,
        purpose: &StableId,
        minimum_epoch: u64,
    ) -> Result<usize, SequenceCacheErrorV4> {
        if minimum_epoch == 0 {
            return Err(SequenceFeatureErrorV3::InvalidIdentity.into());
        }
        let fence = self.fence_mut(principal, purpose)?;
        fence.minimum_epoch = fence.minimum_epoch.max(minimum_epoch);
        let effective = fence.minimum_epoch;
        Ok(self.retain(|s| {
            s.identity.base.principal_id != *principal
                || s.identity.base.purpose_id != *purpose
                || s.identity.base.authority_epoch >= effective
        }))
    }

    /// Exact selected generation, monotonically advanced; never rolled back.
    pub fn advance_generation(
        &mut self,
        principal: &StableId,
        purpose: &StableId,
        generation: Generation,
    ) -> Result<usize, SequenceCacheErrorV4> {
        let fence = self.fence_mut(principal, purpose)?;
        let effective = fence.generation.unwrap_or(generation).max(generation);
        fence.generation = Some(effective);
        Ok(self.retain(|s| {
            s.identity.base.principal_id != *principal
                || s.identity.base.purpose_id != *purpose
                || s.identity.base.generation == effective
        }))
    }

    pub fn purge_expired(&mut self, now_ms: u64) -> usize {
        self.retain(|s| now_ms < s.expires_at_ms)
    }

    fn full(&self, extra: usize) -> bool {
        self.snapshots.len() + self.retired.len() >= self.maximum_entries
            || self
                .resident_bytes
                .checked_add(extra)
                .is_none_or(|n| n > self.maximum_bytes)
    }

    fn check_scope(
        &self,
        identity: &FeatureSequenceIdentityV3,
    ) -> Result<(), SequenceCacheErrorV4> {
        if self.sealed {
            return Err(SequenceCacheErrorV4::FenceCapacityExceeded);
        }
        let base = &identity.base;
        if self
            .fences
            .get(&(base.principal_id.clone(), base.purpose_id.clone()))
            .is_some_and(|f| {
                base.authority_epoch < f.minimum_epoch
                    || f.generation.is_some_and(|g| g != base.generation)
            })
        {
            return Err(SequenceCacheErrorV4::Fenced);
        }
        Ok(())
    }

    fn fence_mut(
        &mut self,
        principal: &StableId,
        purpose: &StableId,
    ) -> Result<&mut ScopeFence, SequenceCacheErrorV4> {
        if self.sealed {
            return Err(SequenceCacheErrorV4::FenceCapacityExceeded);
        }
        let key = (principal.clone(), purpose.clone());
        if self.fences.len() >= self.maximum_entries && !self.fences.contains_key(&key) {
            // Never evict a fence to make room: disable all admission and reuse.
            self.sealed = true;
            self.retain(|_| false);
            return Err(SequenceCacheErrorV4::FenceCapacityExceeded);
        }
        Ok(self.fences.entry(key).or_default())
    }

    fn retain(&mut self, keep: impl Fn(&ImmutableFeatureSequenceV3) -> bool) -> usize {
        let old = self.snapshots.len();
        let retired = &mut self.retired;
        self.snapshots.retain(|_, s| {
            if keep(s) {
                return true;
            }
            retired.push(Retired {
                snapshot: Arc::downgrade(s),
                values: Arc::downgrade(&s.values_q24),
                mask: Arc::downgrade(&s.mask),
                coordinates: Arc::downgrade(&s.coordinates),
                bytes: s.payload_bytes,
            });
            false
        });
        self.reclaim_retired();
        old - self.snapshots.len()
    }

    fn reclaim_retired(&mut self) {
        let bytes = &mut self.resident_bytes;
        self.retired.retain(|r| {
            if r.live() {
                return true;
            }
            *bytes -= r.bytes;
            false
        });
    }
}

#[cfg(test)]
#[path = "sequence_feature_cache_v4_tests.rs"]
mod tests;
