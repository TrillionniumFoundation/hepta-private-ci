//! Strict disjoint imports and permanent removal identities for one epoch.

use codex_hepta_types::Digest32;

use super::ExactStatistics;
use super::IdentityRecord;
use super::MemoryCellRidgeErrorV1 as E;
use super::MemoryCellRidgeMutationV1 as M;
use super::MemoryCellRidgeStateV1;
use super::stats::RowChange;

impl MemoryCellRidgeStateV1 {
    /// Remove the exact retained contribution while retaining its identity.
    /// This cannot erase influence already present in an anchor or encoder.
    pub fn remove(
        &mut self,
        expected_epoch: Digest32,
        expected_revision: u64,
        identity: Digest32,
    ) -> Result<M, E> {
        self.require_current(expected_epoch, expected_revision)?;
        let row = match self.identities.get(&identity) {
            Some(IdentityRecord::Active(row)) => row,
            Some(IdentityRecord::Removed) => return Ok(M::AlreadyRemoved),
            None => return Err(E::MissingIdentity),
        };
        let revision = self.revision.checked_add(1).ok_or(E::ArithmeticOverflow)?;
        let statistics = self.statistics.with_row(row, RowChange::Remove)?;
        self.identities.insert(identity, IdentityRecord::Removed);
        self.statistics = statistics;
        self.revision = revision;
        Ok(M::Applied)
    }

    /// Merge typed, disjoint state from exactly the same immutable epoch.
    /// Replaying an exact imported contribution set is a no-op; a tombstoned
    /// local identity always blocks an incoming active record before that check.
    pub fn merge_disjoint(
        &mut self,
        expected_epoch: Digest32,
        expected_revision: u64,
        shard: &Self,
    ) -> Result<M, E> {
        self.require_current(expected_epoch, expected_revision)?;
        if self.epoch_binding != shard.epoch_binding
            || self.epoch != shard.epoch
            || self.anchor.input_dimension != shard.anchor.input_dimension
            || self.anchor.hidden_width != shard.anchor.hidden_width
            || self.anchor.output_bits != shard.anchor.output_bits
            || self.anchor.weights != shard.anchor.weights
        {
            return Err(E::EpochMismatch);
        }
        if shard.identities.is_empty() {
            return Err(E::EmptyShard);
        }
        for (identity, incoming) in &shard.identities {
            if matches!(incoming, IdentityRecord::Active(_))
                && matches!(self.identities.get(identity), Some(IdentityRecord::Removed))
            {
                return Err(E::RemovedIdentity);
            }
        }
        let shard_digest = shard.snapshot().contribution_set;
        if self.imported.contains(&shard_digest) {
            return Ok(M::AlreadyMerged);
        }
        if shard
            .identities
            .keys()
            .any(|identity| self.identities.contains_key(identity))
        {
            return Err(E::Overlap);
        }
        let count = self
            .identities
            .len()
            .checked_add(shard.identities.len())
            .ok_or(E::Capacity)?;
        if count > self.epoch.identity_capacity {
            return Err(E::Capacity);
        }
        let revision = self.revision.checked_add(1).ok_or(E::ArithmeticOverflow)?;
        let anchor = ExactStatistics::anchored(&self.anchor, self.epoch.lambda_raw)?;
        let statistics = self.statistics.merge_disjoint(&shard.statistics, &anchor)?;
        // Prepare complete ownership before the publication below. There is no
        // fallible callback between replacing the records, arrays and revision.
        let mut identities = self.identities.clone();
        identities.extend(shard.identities.clone());
        let mut imported = self.imported.clone();
        imported.insert(shard_digest);
        self.identities = identities;
        self.imported = imported;
        self.statistics = statistics;
        self.revision = revision;
        Ok(M::Applied)
    }
}
