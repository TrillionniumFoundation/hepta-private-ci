//! P2 shared-worker, routing, cache and batching contracts.
//!
//! These types keep logical cells in one host worker pool. They contain no OS
//! process creation, model authority or online parameter mutation.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::cell_batch::CellBatchError;
use crate::cell_batch::FairCellQueueV1;
use crate::cell_batch::ImmutableFeatureSnapshotV1;
use crate::cell_batch::MAX_BATCH_ITEMS;
use crate::cell_batch::QueuedCellRequestV1;

const MAX_INDEX_ENTRIES: usize = 16_384;

/// Stable hash-based router over a sorted set of logical cells.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DeterministicRouterV1 {
    cells: Vec<StableId>,
}

impl DeterministicRouterV1 {
    pub fn new(mut cells: Vec<StableId>) -> Result<Self, CellWorkerError> {
        if cells.len() > MAX_INDEX_ENTRIES {
            return Err(CellWorkerError::IndexCapacity);
        }
        cells.sort();
        cells.dedup();
        if cells.is_empty() {
            return Err(CellWorkerError::EmptyCellSet);
        }
        Ok(Self { cells })
    }

    #[must_use]
    pub fn route(&self, routing_seed: Digest32) -> StableId {
        let mut bytes = [0; 8];
        bytes.copy_from_slice(&routing_seed.as_array()[..8]);
        let index = (u64::from_be_bytes(bytes) % self.cells.len() as u64) as usize;
        self.cells[index].clone()
    }

    #[must_use]
    pub fn cells(&self) -> &[StableId] {
        &self.cells
    }
}

#[derive(Clone, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
pub struct FeatureCacheKeyV1 {
    pub scope_id: StableId,
    pub encoder_digest: Digest32,
    pub input_digest: Digest32,
}

/// Generation-aware immutable feature cache.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct FeatureCacheV1 {
    entries: BTreeMap<FeatureCacheKeyV1, ImmutableFeatureSnapshotV1>,
    // Invalidating the last snapshot must not reopen a retired scope generation.
    scope_high_watermarks: BTreeMap<StableId, Generation>,
    // An explicit cutover fences even scopes that have not cached a feature.
    minimum_generation: Option<Generation>,
}

impl FeatureCacheV1 {
    pub fn insert(
        &mut self,
        scope_id: StableId,
        snapshot: ImmutableFeatureSnapshotV1,
    ) -> Result<(), CellWorkerError> {
        let generation = snapshot.generation();
        if self
            .minimum_generation
            .is_some_and(|minimum| generation.get() < minimum.get())
            || self
                .scope_high_watermarks
                .get(&scope_id)
                .is_some_and(|previous| generation.get() < previous.get())
        {
            return Err(CellWorkerError::StaleFeatureGeneration);
        }
        // Watermarks are bounded independently from live entries because old
        // keys may disappear during a generation cutover.
        if !self.scope_high_watermarks.contains_key(&scope_id)
            && self.scope_high_watermarks.len() >= MAX_INDEX_ENTRIES
        {
            return Err(CellWorkerError::IndexCapacity);
        }
        let key = FeatureCacheKeyV1 {
            scope_id: scope_id.clone(),
            encoder_digest: snapshot.encoder_digest(),
            input_digest: snapshot.input_digest(),
        };
        // One scope, encoder and input must have exactly one immutable snapshot.
        // A changed generation requires explicit invalidation of this key before
        // replacement; otherwise cells could consume conflicting representations.
        if let Some(existing) = self.entries.get(&key) {
            if existing.generation().get() > snapshot.generation().get() {
                return Err(CellWorkerError::StaleFeatureGeneration);
            }
            if existing != &snapshot {
                return Err(CellWorkerError::FeatureSnapshotConflict);
            }
        }
        // Advancing a scope makes all its older feature snapshots unreadable.
        // Reclaim their slots at admission, not only on explicit cutovers.
        let advances_scope = self
            .scope_high_watermarks
            .get(&scope_id)
            .is_some_and(|previous| previous.get() < generation.get());
        // Validate capacity before changing entries or fences. Only this
        // scope's retired keys may release capacity for its successor.
        if !self.entries.contains_key(&key)
            && self.entries.len() >= MAX_INDEX_ENTRIES
            && !(advances_scope
                && self.entries.iter().any(|(cached_key, cached)| {
                    cached_key.scope_id == scope_id && cached.generation().get() < generation.get()
                }))
        {
            return Err(CellWorkerError::IndexCapacity);
        }
        if advances_scope {
            self.entries.retain(|cached_key, cached| {
                cached_key.scope_id != scope_id || cached.generation() == generation
            });
        }
        self.entries.insert(key, snapshot);
        self.scope_high_watermarks.insert(scope_id, generation);
        Ok(())
    }

    #[must_use]
    pub fn get(
        &self,
        key: &FeatureCacheKeyV1,
        expected_generation: Generation,
    ) -> Option<&ImmutableFeatureSnapshotV1> {
        self.entries.get(key).filter(|snapshot| {
            // An older key may still be present after a newer encoder/input
            // was inserted in this scope. Physical presence is not a live
            // generation permit, even if a caller requests the stale epoch.
            snapshot.generation() == expected_generation
                && self
                    .scope_high_watermarks
                    .get(&key.scope_id)
                    .is_some_and(|current| *current == expected_generation)
                && self
                    .minimum_generation
                    .is_none_or(|minimum| expected_generation.get() >= minimum.get())
        })
    }

    /// Fence one independently versioned scope without evicting other scopes.
    ///
    /// Per-scope generations need not be numerically synchronized. A global
    /// cutover uses `invalidate_generation`; an organ-local cutover must not
    /// discard valid features owned by an unrelated organ at an older epoch.
    /// Record the watermark even when this scope had no cached feature.
    pub fn invalidate_scope_generation(
        &mut self,
        scope_id: StableId,
        generation: Generation,
    ) -> Result<(), CellWorkerError> {
        if self
            .minimum_generation
            .is_some_and(|minimum| generation.get() < minimum.get())
            || self
                .scope_high_watermarks
                .get(&scope_id)
                .is_some_and(|previous| generation.get() < previous.get())
        {
            return Err(CellWorkerError::StaleFeatureGeneration);
        }
        if !self.scope_high_watermarks.contains_key(&scope_id)
            && self.scope_high_watermarks.len() >= MAX_INDEX_ENTRIES
        {
            return Err(CellWorkerError::IndexCapacity);
        }
        self.scope_high_watermarks
            .insert(scope_id.clone(), generation);
        self.entries.retain(|key, snapshot| {
            key.scope_id != scope_id || snapshot.generation() == generation
        });
        Ok(())
    }

    /// Checked fleet-wide cutover. Reject a stale epoch before changing any
    /// entries or fences. A global cutover must not evict a newer scoped
    /// snapshot, even when its own floor has not advanced yet.
    ///
    /// Scopes with independent timelines must instead use
    /// `invalidate_scope_generation`.
    pub fn try_invalidate_generation(
        &mut self,
        generation: Generation,
    ) -> Result<(), CellWorkerError> {
        if self
            .minimum_generation
            .is_some_and(|minimum| generation.get() < minimum.get())
            || self
                .scope_high_watermarks
                .values()
                .any(|current| generation.get() < current.get())
        {
            return Err(CellWorkerError::StaleFeatureGeneration);
        }
        self.minimum_generation = Some(generation);
        self.entries
            .retain(|_, snapshot| snapshot.generation() == generation);
        Ok(())
    }

    /// Compatibility entry point: a stale fleet-wide cutover is a no-op, never
    /// a destructive eviction. New Control callers must use the checked API
    /// to observe and reject stale cutover requests explicitly.
    pub fn invalidate_generation(&mut self, generation: Generation) {
        let _ = self.try_invalidate_generation(generation);
    }

    #[must_use]
    pub fn len(&self) -> usize {
        self.entries.len()
    }

    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.entries.is_empty()
    }
}

#[derive(Clone, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
pub struct CompatibleModelKeyV1 {
    pub model_digest: Digest32,
    pub encoder_digest: Digest32,
    pub output_width: u16,
}

/// Second index for heads that can consume the same model/encoder shape.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct CompatibleModelIndexV1 {
    entries: BTreeMap<CompatibleModelKeyV1, BTreeSet<StableId>>,
    // Each live cell is bound to exactly one compatible model/encoder shape.
    // Explicit retirement is required before re-registering a different key.
    cell_bindings: BTreeMap<StableId, CompatibleModelKeyV1>,
    entry_count: usize,
}

impl CompatibleModelIndexV1 {
    pub fn register(
        &mut self,
        key: CompatibleModelKeyV1,
        cell_id: StableId,
    ) -> Result<(), CellWorkerError> {
        if key.model_digest.is_zero() || key.encoder_digest.is_zero() || key.output_width == 0 {
            return Err(CellWorkerError::InvalidModelKey);
        }
        if let Some(existing_key) = self.cell_bindings.get(&cell_id) {
            if existing_key != &key {
                return Err(CellWorkerError::CellModelConflict);
            }
            // Re-registering the identical identity is idempotent and does not
            // consume additional capacity.
            return Ok(());
        }
        if self.entry_count >= MAX_INDEX_ENTRIES {
            return Err(CellWorkerError::IndexCapacity);
        }
        self.entries
            .entry(key.clone())
            .or_default()
            .insert(cell_id.clone());
        self.cell_bindings.insert(cell_id, key);
        // Keep registration O(log N): scanning all sets on every insert
        // made the model's "second index" O(N^2) for large cell fleets.
        self.entry_count += 1;
        Ok(())
    }

    #[must_use]
    pub fn lookup(&self, key: &CompatibleModelKeyV1) -> Vec<StableId> {
        self.entries
            .get(key)
            .map(|cells| cells.iter().cloned().collect())
            .unwrap_or_default()
    }

    /// Explicitly retire one cell from this compatible-model index. A retired
    /// cell must not remain discoverable after a generation-fenced cutover.
    /// Idempotent retries cannot decrement the capacity accounting twice.
    pub fn unregister(&mut self, key: &CompatibleModelKeyV1, cell_id: &StableId) -> bool {
        if self.cell_bindings.get(cell_id) != Some(key) {
            return false;
        }
        let Some(cells) = self.entries.get_mut(key) else {
            return false;
        };
        if !cells.remove(cell_id) {
            return false;
        }
        let empty = cells.is_empty();
        self.cell_bindings.remove(cell_id);
        self.entry_count -= 1;
        if empty {
            self.entries.remove(key);
        }
        true
    }

    /// Evict every indexed cell for a retired model digest. Actual writer
    /// fencing and CNS route retirement remain the Control plane's job.
    pub fn invalidate_model(&mut self, model_digest: Digest32) -> usize {
        let mut removed = 0;
        self.entries.retain(|key, cells| {
            if key.model_digest == model_digest {
                removed += cells.len();
                false
            } else {
                true
            }
        });
        self.cell_bindings
            .retain(|_, key| key.model_digest != model_digest);
        self.entry_count -= removed;
        removed
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedWorkerBatchV1 {
    pub requests: Vec<QueuedCellRequestV1>,
    pub group_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GroupCommitMetricsV1 {
    /// Batches removed from the queue; not terminal execution or durable commit.
    pub groups_drained: u64,
    /// Activations removed from the queue; not verified worker completions.
    pub activations_drained: u64,
    /// Original dequeue API spelling for the same scheduling counts.
    pub groups_dequeued: u64,
    pub activations_dequeued: u64,
    /// Original preparation API spelling for the same dequeued scheduling count.
    pub groups_prepared: u64,
    pub activations_prepared: u64,
    /// Must remain zero until an independently observed commit is wired.
    pub groups_committed: u64,
    /// Must remain zero until an independently observed commit is wired.
    pub activations_committed: u64,
    pub dropped_requests: u64,
}

/// One in-process worker pool shared by many logical cells.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedWorkerPoolV1 {
    queue: FairCellQueueV1,
    maximum_batch: usize,
    metrics: GroupCommitMetricsV1,
}

impl SharedWorkerPoolV1 {
    pub fn new(maximum_queue: usize, maximum_batch: usize) -> Result<Self, CellWorkerError> {
        if maximum_batch == 0 {
            return Err(CellWorkerError::ZeroBatchSize);
        }
        if maximum_batch > MAX_BATCH_ITEMS {
            return Err(CellWorkerError::Queue(CellBatchError::BatchCapacity));
        }
        Ok(Self {
            queue: FairCellQueueV1::new(maximum_queue).map_err(CellWorkerError::Queue)?,
            maximum_batch,
            metrics: GroupCommitMetricsV1 {
                groups_drained: 0,
                activations_drained: 0,
                groups_dequeued: 0,
                activations_dequeued: 0,
                groups_prepared: 0,
                activations_prepared: 0,
                groups_committed: 0,
                activations_committed: 0,
                dropped_requests: 0,
            },
        })
    }

    pub fn submit(&mut self, request: QueuedCellRequestV1) -> Result<(), CellWorkerError> {
        if let Err(error) = self.queue.push(request) {
            self.metrics.dropped_requests = self.metrics.dropped_requests.saturating_add(1);
            return Err(CellWorkerError::Queue(error));
        }
        Ok(())
    }

    pub fn drain(&mut self) -> SharedWorkerBatchV1 {
        let requests = self.queue.drain_batch_same_generation(self.maximum_batch);
        let group_digest = digest_batch(&requests);
        if !requests.is_empty() {
            // Dequeue is not a terminal tool result or a persisted group commit.
            // Never count a batch as committed before independent worker evidence.
            self.metrics.groups_drained = self.metrics.groups_drained.saturating_add(1);
            self.metrics.activations_drained = self
                .metrics
                .activations_drained
                .saturating_add(requests.len() as u64);
            self.metrics.groups_dequeued = self.metrics.groups_drained;
            self.metrics.activations_dequeued = self.metrics.activations_drained;
            self.metrics.groups_prepared = self.metrics.groups_drained;
            self.metrics.activations_prepared = self.metrics.activations_drained;
        }
        SharedWorkerBatchV1 {
            requests,
            group_digest,
        }
    }

    #[must_use]
    pub const fn metrics(&self) -> &GroupCommitMetricsV1 {
        &self.metrics
    }
}

fn digest_batch(requests: &[QueuedCellRequestV1]) -> Digest32 {
    // The former unframed encoding omitted cell_id and allowed identities
    // split across adjacent string fields to share one digest.
    let mut bytes = b"hepta.cell.worker.batch.v2.length-framed.v1".to_vec();
    bytes.extend_from_slice(&(requests.len() as u64).to_be_bytes());
    for request in requests {
        for identity in [&request.request_id, &request.cell_id, &request.scope_id] {
            let value = identity.as_str().as_bytes();
            bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
            bytes.extend_from_slice(value);
        }
        bytes.extend_from_slice(&request.feature_generation.get().to_be_bytes());
    }
    Digest32::of_bytes(&bytes)
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellWorkerError {
    EmptyCellSet,
    IndexCapacity,
    FeatureSnapshotConflict,
    StaleFeatureGeneration,
    InvalidModelKey,
    CellModelConflict,
    ZeroBatchSize,
    Queue(CellBatchError),
}

impl fmt::Display for CellWorkerError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for CellWorkerError {}

#[cfg(test)]
#[path = "cell_worker_tests.rs"]
mod tests;
