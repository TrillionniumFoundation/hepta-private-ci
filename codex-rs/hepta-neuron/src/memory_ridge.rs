//! Exact bounded statistics for a frozen HMCELL3 feature epoch.
//!
//! The caller owns Replay grants, global event identity, revocation and serving
//! adoption. Declared digests bind this numerical state; they are not permits.
//! Mutations are synchronous, revision checked and publish after all recoverable
//! errors. This in-process object is not a durable or distributed transaction.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;

use super::MEMORY_CELL_DRIVE_PROFILE_V1;
use super::MEMORY_CELL_Q12_PROFILE_V1;
use super::MemoryCellArtifactV1;
use super::MemoryCellModelError;

#[path = "memory_ridge_expand.rs"]
mod expansion;

pub use expansion::MEMORY_CELL_RIDGE_EXPANSION_PROFILE_V1;
pub use expansion::MemoryCellRidgeExpansionErrorV1;
pub use expansion::MemoryCellRidgeExpansionReceiptV1;
pub use expansion::MemoryCellRidgeExpansionRequestV1;
pub use expansion::MemoryCellRidgeExpansionV1;

#[path = "memory_ridge_lifecycle.rs"]
mod lifecycle;
#[path = "memory_ridge_proposal.rs"]
mod proposal;
#[path = "memory_ridge_rank_one.rs"]
mod rank_one;
#[cfg(test)]
#[path = "memory_ridge_rank_one_trace.rs"]
mod rank_one_trace;
#[path = "memory_ridge_solve.rs"]
mod solve;
#[path = "memory_ridge_stats.rs"]
mod stats;

pub use proposal::MemoryCellRidgeObjectiveV1;
pub use proposal::MemoryCellRidgeProposalErrorV1;
pub use proposal::MemoryCellRidgeProposalReceiptV1;
pub use proposal::MemoryCellRidgeProposalRequestV1;
pub use proposal::MemoryCellRidgeProposalV1;
pub use rank_one::MEMORY_CELL_RIDGE_RANK_ONE_PROFILE_V1;
pub use rank_one::MemoryCellRidgeRankOneErrorV1;
pub use rank_one::MemoryCellRidgeRankOneInitReceiptV1;
pub use rank_one::MemoryCellRidgeRankOneMutationReceiptV1;
pub use rank_one::MemoryCellRidgeRankOneStateV1;
pub use solve::MEMORY_CELL_RIDGE_SOLVER_PROFILE_V1;
pub use solve::MemoryCellRidgeSolveErrorV1;
pub use solve::MemoryCellRidgeSolveReportV1;

use stats::ExactStatistics;

#[cfg(test)]
#[path = "memory_ridge_tests.rs"]
mod tests;

/// Raw Q12 features and raw Q24 targets; the bias feature is exactly 4096.
pub const MEMORY_CELL_RIDGE_PROFILE_V1: &[u8] = b"hepta.memory.anchored-ridge.v1:feature=actual-q12-hidden-with-bias;target=raw-q24;weight=u16;lambda=raw-integer;statistics=checked-i128;anchor=once;merge=disjoint;removal=tombstone;max-hidden=256;max-bits=16;max-identities=4096";

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum MemoryCellRidgeErrorV1 {
    InvalidConfiguration,
    InvalidObservation,
    UnsupportedShape,
    EpochMismatch,
    StaleRevision,
    IdentityConflict,
    RemovedIdentity,
    MissingIdentity,
    Capacity,
    Overlap,
    EmptyShard,
    ArithmeticOverflow,
    InvalidStatistics,
    Input(MemoryCellModelError),
}

impl fmt::Display for MemoryCellRidgeErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for MemoryCellRidgeErrorV1 {}

/// A fixed numerical epoch. All upstream identities require external validation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryCellRidgeEpochV1 {
    pub epoch: Digest32,
    pub encoder: Digest32,
    pub preprocessor: Digest32,
    pub target_projection: Digest32,
    pub objective: Digest32,
    pub source_scope: Digest32,
    pub lambda_raw: u64,
    /// Lifetime count includes zero-weight records and removed identities.
    pub identity_capacity: usize,
}

/// An original bounded row; hidden features cannot be supplied by the caller.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryCellRidgeObservationV1 {
    pub identity: Digest32,
    pub source_binding: Digest32,
    pub input_q12: Vec<i16>,
    pub target_logits_q24: Vec<i64>,
    pub weight: u16,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MemoryCellRidgeMutationV1 {
    Applied,
    AlreadyPresent,
    AlreadyRemoved,
    AlreadyMerged,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryCellRidgeSnapshotV1 {
    pub epoch_binding: Digest32,
    pub contribution_set: Digest32,
    pub revision: u64,
    pub active_identities: usize,
    pub lifetime_identities: usize,
    /// Exact numeric arrays only; excludes records, allocations and process RSS.
    pub statistics_bytes: usize,
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct ActiveRow {
    observation: MemoryCellRidgeObservationV1,
    hidden_q12: Vec<i64>,
    content_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
enum IdentityRecord {
    Active(ActiveRow),
    Removed,
}

/// The constructor and mutations are the only producers of trusted statistics.
/// No deserializer or arbitrary-statistics constructor is provided.
#[derive(Clone, Debug)]
pub struct MemoryCellRidgeStateV1 {
    epoch: MemoryCellRidgeEpochV1,
    epoch_binding: Digest32,
    anchor: MemoryCellArtifactV1,
    statistics: ExactStatistics,
    identities: BTreeMap<Digest32, IdentityRecord>,
    imported: BTreeSet<Digest32>,
    revision: u64,
}

impl MemoryCellRidgeStateV1 {
    pub fn new(
        anchor: &MemoryCellArtifactV1,
        epoch: MemoryCellRidgeEpochV1,
    ) -> Result<Self, MemoryCellRidgeErrorV1> {
        use MemoryCellRidgeErrorV1 as E;
        if anchor.hidden_width > 256 || anchor.output_bits > 16 {
            return Err(E::UnsupportedShape);
        }
        let bindings = [
            epoch.epoch,
            epoch.encoder,
            epoch.preprocessor,
            epoch.target_projection,
            epoch.objective,
            epoch.source_scope,
        ];
        if bindings.contains(&Digest32::ZERO)
            || !(1..=1_u64 << 48).contains(&epoch.lambda_raw)
            || !(1..=4096).contains(&epoch.identity_capacity)
        {
            return Err(E::InvalidConfiguration);
        }
        let mut binding = Digest32Builder::default();
        binding.update(MEMORY_CELL_RIDGE_PROFILE_V1);
        binding.update(MEMORY_CELL_Q12_PROFILE_V1);
        binding.update(MEMORY_CELL_DRIVE_PROFILE_V1);
        binding.update(anchor.digest.as_array());
        for digest in bindings {
            binding.update(digest.as_array());
        }
        binding.update(&epoch.lambda_raw.to_le_bytes());
        binding.update(&(epoch.identity_capacity as u64).to_le_bytes());
        let statistics = ExactStatistics::anchored(anchor, epoch.lambda_raw)?;
        Ok(Self {
            epoch,
            epoch_binding: binding.finish(),
            anchor: anchor.clone(),
            statistics,
            identities: BTreeMap::new(),
            imported: BTreeSet::new(),
            revision: 0,
        })
    }

    pub fn snapshot(&self) -> MemoryCellRidgeSnapshotV1 {
        let mut digest = Digest32Builder::default();
        digest.update(b"hepta.memory.ridge.contribution-set.v1\0");
        digest.update(self.epoch_binding.as_array());
        digest.update(&(self.identities.len() as u64).to_le_bytes());
        let mut active = 0;
        for (identity, record) in &self.identities {
            digest.update(identity.as_array());
            match record {
                IdentityRecord::Active(row) => {
                    active += 1;
                    digest.update(&[1]);
                    digest.update(row.content_digest.as_array());
                }
                IdentityRecord::Removed => digest.update(&[0]),
            }
        }
        MemoryCellRidgeSnapshotV1 {
            epoch_binding: self.epoch_binding,
            contribution_set: digest.finish(),
            revision: self.revision,
            active_identities: active,
            lifetime_identities: self.identities.len(),
            statistics_bytes: self.statistics.numeric_bytes(),
        }
    }

    /// Append once after actual feature extraction. Exact active retries do not
    /// re-extract features; a tombstone is checked before any retry acceptance.
    pub fn observe(
        &mut self,
        expected_epoch: Digest32,
        expected_revision: u64,
        observation: MemoryCellRidgeObservationV1,
    ) -> Result<MemoryCellRidgeMutationV1, MemoryCellRidgeErrorV1> {
        use MemoryCellRidgeErrorV1 as E;
        self.require_current(expected_epoch, expected_revision)?;
        if observation.identity.is_zero()
            || observation.source_binding.is_zero()
            || observation.target_logits_q24.len() != self.anchor.output_bits
            || observation
                .target_logits_q24
                .iter()
                .any(|value| !(-(1_i64 << 38)..=1_i64 << 38).contains(value))
        {
            return Err(E::InvalidObservation);
        }
        match self.identities.get(&observation.identity) {
            Some(IdentityRecord::Removed) => return Err(E::RemovedIdentity),
            Some(IdentityRecord::Active(row)) => {
                return if row.observation == observation {
                    Ok(MemoryCellRidgeMutationV1::AlreadyPresent)
                } else {
                    Err(E::IdentityConflict)
                };
            }
            None => {}
        }
        if self.identities.len() == self.epoch.identity_capacity {
            return Err(E::Capacity);
        }
        let next_revision = self.revision.checked_add(1).ok_or(E::ArithmeticOverflow)?;
        let hidden_q12 = self
            .anchor
            .hidden_q12(&observation.input_q12)
            .map_err(E::Input)?;
        let mut content = Digest32Builder::default();
        content.update(b"hepta.memory.ridge.observation.v1\0");
        content.update(self.epoch_binding.as_array());
        content.update(observation.identity.as_array());
        content.update(observation.source_binding.as_array());
        content.update(&observation.weight.to_le_bytes());
        for value in &observation.input_q12 {
            content.update(&value.to_le_bytes());
        }
        for value in &observation.target_logits_q24 {
            content.update(&value.to_le_bytes());
        }
        let row = ActiveRow {
            observation,
            hidden_q12,
            content_digest: content.finish(),
        };
        let statistics = self.statistics.with_row(&row, stats::RowChange::Add)?;
        self.identities
            .insert(row.observation.identity, IdentityRecord::Active(row));
        self.statistics = statistics;
        self.revision = next_revision;
        Ok(MemoryCellRidgeMutationV1::Applied)
    }

    fn require_current(
        &self,
        expected_epoch: Digest32,
        expected_revision: u64,
    ) -> Result<(), MemoryCellRidgeErrorV1> {
        if self.epoch_binding != expected_epoch {
            return Err(MemoryCellRidgeErrorV1::EpochMismatch);
        }
        if self.revision != expected_revision {
            return Err(MemoryCellRidgeErrorV1::StaleRevision);
        }
        Ok(())
    }
}
