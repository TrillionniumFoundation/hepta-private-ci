//! Atomic batches for the existing non-authorizing feature cache.

use super::*;

const MAX_BATCH_ENTRIES: usize = 32;

/// One explicitly bound feature insertion; none of these fields grants authority.
#[derive(Debug)]
pub struct SharedFeatureBatchEntryV2 {
    /// Complete caller-supplied identity, including independent pipeline domains.
    pub identity: SharedFeatureIdentityV2,
    /// Exclusive validity deadline in the same clock domain as the insertion.
    pub expires_at_ms: u64,
    /// Immutable Q24 values, validated by the existing single-entry insertion.
    pub features_q24: Arc<[i64]>,
}

impl SharedFeatureCacheV2 {
    /// Applies one bounded batch, or leaves every cache field unchanged.
    ///
    /// The private staging map shares existing Arc values and copies all retired
    /// reader records and monotone fences. It never exposes a staged snapshot on
    /// failure and does not provide a public Clone implementation or callbacks.
    ///
    /// Capacity is checked against the peak live state: the original map remains
    /// an owner until commit. An expired replacement may therefore need room for
    /// both old and new values even when no external strong reader is visible.
    /// A caller may explicitly purge expired entries before starting a separate
    /// transaction; this method never forgets reader charges or owner fences.
    ///
    /// No hit or inserted snapshot confers execution or reuse authorization.
    pub fn insert_batch_atomic(
        &mut self,
        now_ms: u64,
        entries: Vec<SharedFeatureBatchEntryV2>,
    ) -> Result<Vec<Arc<ImmutableFeatureSnapshotV2>>, SharedFeatureErrorV2> {
        if entries.is_empty() || entries.len() > MAX_BATCH_ENTRIES {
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
                    snapshot: Weak::clone(&entry.snapshot),
                    features: Weak::clone(&entry.features),
                    bytes: entry.bytes,
                })
                .collect(),
            scope_fences: self
                .scope_fences
                .iter()
                .map(|(key, fence)| {
                    (
                        key.clone(),
                        ScopeFence {
                            minimum_epoch: fence.minimum_epoch,
                            generation: fence.generation,
                        },
                    )
                })
                .collect(),
            fence_capacity_exhausted: self.fence_capacity_exhausted,
        };
        let mut snapshots = Vec::with_capacity(entries.len());
        for entry in entries {
            snapshots.push(staged.insert(
                now_ms,
                entry.identity,
                entry.expires_at_ms,
                entry.features_q24,
            )?);
        }
        // Release only this transaction's original ownership before checking
        // retired Weak references. External snapshot and buffer owners remain.
        let original = std::mem::replace(self, staged);
        drop(original);
        self.reclaim_retired();
        Ok(snapshots)
    }
}

#[cfg(test)]
#[path = "shared_feature_batch_v2_tests.rs"]
mod tests;
