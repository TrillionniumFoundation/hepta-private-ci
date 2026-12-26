use std::sync::Arc;

use super::ImmutableFeatureSnapshotV2;
use super::RetiredFeatureSnapshot;
use super::SharedFeatureCacheV2;
use super::SharedFeatureErrorV2;
use super::SharedFeatureIdentityV2;

impl SharedFeatureCacheV2 {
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
            fence_capacity_exhausted: self.fence_capacity_exhausted,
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
}
