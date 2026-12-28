//! Exact zero-head embedding and source-row migration into a wider feature epoch.
//!
//! This is a numerical proposal over retained, caller-authorized observations.
//! It does not renew Replay rights, migrate a serving owner, or establish utility.

use std::error::Error;
use std::fmt;
use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;

use super::super::MemoryCellHeadEditErrorV1;
use super::super::MemoryCellModelError;
use super::super::Q12;
use super::IdentityRecord;
use super::MemoryCellArtifactV1;
use super::MemoryCellRidgeErrorV1;
use super::MemoryCellRidgeSnapshotV1;
use super::MemoryCellRidgeStateV1;

pub const MEMORY_CELL_RIDGE_EXPANSION_PROFILE_V1: &[u8] = b"hepta.memory.ridge.feature-expansion.v1:append-first-layer-columns-by-row;zero-new-head-rows;bias-last;reextract-active-original-inputs;new-epoch-content-digests;preserve-tombstones-capacity-import-history;cross-epoch-import-overlap-refused;request-binds-import-history;exact-old-statistics-block;no-adoption";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryCellRidgeExpansionRequestV1 {
    pub expected_epoch: Digest32,
    pub expected_revision: u64,
    pub expected_active_digest: Digest32,
    /// Declared owner binding; this numerical API does not authenticate it.
    pub active_generation: u64,
    pub new_epoch: Digest32,
    pub additional_hidden_width: usize,
    /// Input rows followed by the bias row, each with the new columns only.
    pub first_layer_columns: Vec<i16>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum MemoryCellRidgeExpansionErrorV1 {
    State(MemoryCellRidgeErrorV1),
    InvalidRequest,
    ActiveBinding,
    FeatureMap(MemoryCellHeadEditErrorV1),
    Artifact(MemoryCellModelError),
    StatisticsBlockChanged,
    RetainedFeaturesChanged,
}

impl fmt::Display for MemoryCellRidgeExpansionErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for MemoryCellRidgeExpansionErrorV1 {}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryCellRidgeExpansionReceiptV1 {
    pub request_digest: Digest32,
    pub source: MemoryCellRidgeSnapshotV1,
    pub expanded: MemoryCellRidgeSnapshotV1,
    pub source_anchor_digest: Digest32,
    pub source_active_digest: Digest32,
    pub active_generation: u64,
    pub expanded_anchor_digest: Digest32,
    pub expanded_active_digest: Digest32,
    pub appended_columns_digest: Digest32,
    pub source_statistics_digest: Digest32,
    pub expanded_statistics_digest: Digest32,
    pub historical_imports_digest: Digest32,
    pub historical_import_count: usize,
    pub reextracted_active_rows: usize,
    pub retained_zero_weight_rows: usize,
    pub retained_removed_identities: usize,
    pub old_hidden_width: usize,
    pub expanded_hidden_width: usize,
    /// Encoded tensor words only, not RSS, runtime allocation or inference cost.
    pub added_parameter_words: usize,
    /// Exact all-valid-input bound for this constructed zero-head embedding.
    /// It is not the bound for a later optimized head.
    pub initial_raw_logit_delta_bound_q24: Vec<i64>,
    /// Whole method wall time only; not process CPU or useful-work evidence.
    pub total_wall_nanos: u128,
    pub source_authority_revalidated: bool,
    pub serving_adoption_authorized: bool,
    pub feature_novelty_established: bool,
    pub useful_work_established: bool,
}

/// Both artifacts are exact HMCELL3 bytes. The source object is unchanged.
#[derive(Clone, Debug)]
pub struct MemoryCellRidgeExpansionV1 {
    pub state: MemoryCellRidgeStateV1,
    pub padded_anchor_artifact: Vec<u8>,
    pub padded_active_artifact: Vec<u8>,
    pub receipt: MemoryCellRidgeExpansionReceiptV1,
}

fn padded_artifact(
    source: &MemoryCellArtifactV1,
    additional: usize,
    columns: &[i16],
) -> Result<(Vec<u8>, MemoryCellArtifactV1), MemoryCellRidgeExpansionErrorV1> {
    let d = source.input_dimension;
    let h = source.hidden_width;
    let k = source.output_bits;
    let expanded = h + additional;
    let parameters = (d + 1) * expanded + (expanded + 1) * k;
    let mut bytes = Vec::with_capacity(24 + 2 * parameters);
    bytes.extend_from_slice(b"HMCELL3\0");
    for word in [1_u16, d as u16, expanded as u16, k as u16] {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    bytes.extend_from_slice(&(Q12 as u32).to_le_bytes());
    bytes.extend_from_slice(&(parameters as u32).to_le_bytes());
    for row in 0..=d {
        for word in &source.weights[row * h..(row + 1) * h] {
            bytes.extend_from_slice(&word.to_le_bytes());
        }
        for word in &columns[row * additional..(row + 1) * additional] {
            bytes.extend_from_slice(&word.to_le_bytes());
        }
    }
    let second = (d + 1) * h;
    for word in &source.weights[second..second + h * k] {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    bytes.resize(bytes.len() + 2 * additional * k, 0);
    for word in &source.weights[second + h * k..] {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    let artifact = MemoryCellArtifactV1::from_bytes(&bytes)
        .map_err(MemoryCellRidgeExpansionErrorV1::Artifact)?;
    Ok((bytes, artifact))
}

fn statistics_digest(state: &MemoryCellRidgeStateV1) -> Digest32 {
    let statistics = &state.statistics;
    let mut digest = Digest32Builder::default();
    digest.update(b"hepta.memory.ridge.exact-statistics.v1\0");
    digest.update(&(statistics.width as u64).to_le_bytes());
    digest.update(&(statistics.outputs as u64).to_le_bytes());
    for value in statistics.s.iter().chain(&statistics.b) {
        digest.update(&value.to_le_bytes());
    }
    digest.update(&statistics.c.to_le_bytes());
    digest.finish()
}

fn imported_digest(state: &MemoryCellRidgeStateV1) -> Digest32 {
    let mut digest = Digest32Builder::default();
    digest.update(b"hepta.memory.ridge.historical-imports.v1\0");
    digest.update(&(state.imported.len() as u64).to_le_bytes());
    for imported in &state.imported {
        digest.update(imported.as_array());
    }
    digest.finish()
}

fn mapped_index(old_index: usize, old_hidden: usize, new_hidden: usize) -> usize {
    if old_index == old_hidden {
        new_hidden
    } else {
        old_index
    }
}

impl MemoryCellRidgeStateV1 {
    /// Construct a wider candidate epoch after current source use is established
    /// by the caller. Every active original row, including zero-weight rows, is
    /// re-extracted. Removed rows are never evaluated or restored.
    ///
    /// Historical imported digests are retained, not reinterpreted in the new
    /// epoch. Independently expanding an already imported shard can produce an
    /// overlap refusal; it cannot create another contribution.
    pub fn expand_features(
        &self,
        active: &MemoryCellArtifactV1,
        request: &MemoryCellRidgeExpansionRequestV1,
    ) -> Result<MemoryCellRidgeExpansionV1, MemoryCellRidgeExpansionErrorV1> {
        use MemoryCellRidgeExpansionErrorV1 as E;
        let started = Instant::now();
        self.require_current(request.expected_epoch, request.expected_revision)
            .map_err(E::State)?;
        let revision = self
            .revision
            .checked_add(1)
            .ok_or(E::State(MemoryCellRidgeErrorV1::ArithmeticOverflow))?;
        let (d, h, k) = (
            self.anchor.input_dimension,
            self.anchor.hidden_width,
            self.anchor.output_bits,
        );
        let additional = request.additional_hidden_width;
        let expanded = h.checked_add(additional).ok_or(E::InvalidRequest)?;
        if request.new_epoch.is_zero()
            || request.new_epoch == self.epoch.epoch
            || request.active_generation == 0
            || additional == 0
            || expanded > 256
            || (d + 1).checked_mul(additional) != Some(request.first_layer_columns.len())
        {
            return Err(E::InvalidRequest);
        }
        if active.digest != request.expected_active_digest {
            return Err(E::ActiveBinding);
        }
        self.anchor.head_edit_bound(active).map_err(E::FeatureMap)?;
        if self.statistics.width != h + 1
            || self.statistics.outputs != k
            || self.statistics.s.len() != (h + 1) * (h + 2) / 2
            || self.statistics.b.len() != (h + 1) * k
            || self.identities.len() > self.epoch.identity_capacity
        {
            return Err(E::State(MemoryCellRidgeErrorV1::InvalidStatistics));
        }
        let source = self.snapshot();
        let (padded_anchor_artifact, anchor) =
            padded_artifact(&self.anchor, additional, &request.first_layer_columns)?;
        let (padded_active_artifact, padded_active) =
            padded_artifact(active, additional, &request.first_layer_columns)?;
        let mut epoch = self.epoch.clone();
        epoch.epoch = request.new_epoch;
        let mut next = Self::new(&anchor, epoch).map_err(E::State)?;
        let (mut reextracted, mut zero_weight, mut removed) = (0_usize, 0_usize, 0_usize);
        for (identity, record) in &self.identities {
            match record {
                IdentityRecord::Active(row) => {
                    if row.observation.identity != *identity || row.hidden_q12.len() != h + 1 {
                        return Err(E::State(MemoryCellRidgeErrorV1::InvalidStatistics));
                    }
                    next.observe(next.epoch_binding, next.revision, row.observation.clone())
                        .map_err(E::State)?;
                    let Some(IdentityRecord::Active(migrated)) = next.identities.get(identity)
                    else {
                        return Err(E::State(MemoryCellRidgeErrorV1::InvalidStatistics));
                    };
                    for index in 0..=h {
                        if row.hidden_q12[index]
                            != migrated.hidden_q12[mapped_index(index, h, expanded)]
                        {
                            return Err(E::RetainedFeaturesChanged);
                        }
                    }
                    reextracted += 1;
                    zero_weight += usize::from(row.observation.weight == 0);
                }
                IdentityRecord::Removed => {
                    next.identities.insert(*identity, IdentityRecord::Removed);
                    removed += 1;
                }
            }
        }
        if next.statistics.c != self.statistics.c {
            return Err(E::StatisticsBlockChanged);
        }
        for column in 0..=h {
            let new_column = mapped_index(column, h, expanded);
            for row in 0..=column {
                if self.statistics.at(row, column)
                    != next
                        .statistics
                        .at(mapped_index(row, h, expanded), new_column)
                {
                    return Err(E::StatisticsBlockChanged);
                }
            }
            for output in 0..k {
                if self.statistics.b[column * k + output]
                    != next.statistics.b[new_column * k + output]
                {
                    return Err(E::StatisticsBlockChanged);
                }
            }
        }
        next.imported = self.imported.clone();
        next.revision = revision;
        let mut column_digest = Digest32Builder::default();
        column_digest.update(b"hepta.memory.ridge.appended-columns.v1\0");
        column_digest.update(&(d as u64).to_le_bytes());
        column_digest.update(&(additional as u64).to_le_bytes());
        for value in &request.first_layer_columns {
            column_digest.update(&value.to_le_bytes());
        }
        let appended_columns_digest = column_digest.finish();
        let historical_imports_digest = imported_digest(self);
        let mut request_digest = Digest32Builder::default();
        request_digest.update(MEMORY_CELL_RIDGE_EXPANSION_PROFILE_V1);
        for digest in [
            source.epoch_binding,
            source.contribution_set,
            active.digest,
            request.new_epoch,
            appended_columns_digest,
            historical_imports_digest,
        ] {
            request_digest.update(digest.as_array());
        }
        request_digest.update(&request.expected_revision.to_le_bytes());
        request_digest.update(&request.active_generation.to_le_bytes());
        let receipt = MemoryCellRidgeExpansionReceiptV1 {
            request_digest: request_digest.finish(),
            source,
            expanded: next.snapshot(),
            source_anchor_digest: self.anchor.digest,
            source_active_digest: active.digest,
            active_generation: request.active_generation,
            expanded_anchor_digest: anchor.digest,
            expanded_active_digest: padded_active.digest,
            appended_columns_digest,
            source_statistics_digest: statistics_digest(self),
            expanded_statistics_digest: statistics_digest(&next),
            historical_imports_digest,
            historical_import_count: self.imported.len(),
            reextracted_active_rows: reextracted,
            retained_zero_weight_rows: zero_weight,
            retained_removed_identities: removed,
            old_hidden_width: h,
            expanded_hidden_width: expanded,
            added_parameter_words: additional * (d + 1 + k),
            initial_raw_logit_delta_bound_q24: vec![0; k],
            total_wall_nanos: started.elapsed().as_nanos(),
            source_authority_revalidated: false,
            serving_adoption_authorized: false,
            feature_novelty_established: false,
            useful_work_established: false,
        };
        Ok(MemoryCellRidgeExpansionV1 {
            state: next,
            padded_anchor_artifact,
            padded_active_artifact,
            receipt,
        })
    }
}

#[cfg(test)]
#[path = "memory_ridge_expand_tests.rs"]
mod tests;
