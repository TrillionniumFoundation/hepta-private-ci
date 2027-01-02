//! Strict loss preservation for every original declared source contribution.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use super::*;
use crate::CellActionHeadBindingV1;

pub const CELL_HEAD_ACTION_ONLY_SOURCE_RETENTION_UPDATE_PROFILE_V1: &str =
    "cell-head-action-only-onehot-per-source-retention-update-v1";

/// A bounded content commitment to paired holdout rows and one original source.
/// Its source must be the normalized contribution returned by SourceSet, not a
/// separately relabeled source or an incomplete shard. The original row-to-source
/// assignment is a host assertion requiring independent provenance/permission
/// checks; this type authenticates neither the user nor that assignment's truth.
/// It cannot certify independence, real-user benefit or unknown-task retention.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadSourceRetentionGroupV1 {
    context: Digest32,
    statistics: Digest32,
    rows: Vec<(Digest32, Digest32)>,
}

impl CellHeadSourceRetentionGroupV1 {
    /// Bind exact original source identity and every paired row's complete
    /// numerical content. The learner separately validates head/generation,
    /// exhaustive group coverage and disjoint inputs against all training rows.
    pub fn from_rows(
        source: &CellHeadActionOnlyStatisticsV1,
        rows: &[CellHeadRetentionSampleV1],
    ) -> Result<Self, CellExecutionError> {
        if rows.is_empty() || rows.len() > 256 {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut identities = BTreeMap::new();
        let mut inputs = BTreeSet::new();
        for row in rows {
            if identities.insert(row.row_id, row_digest(row)?).is_some()
                || !inputs.insert(row.parent_features.input_digest())
            {
                return Err(CellExecutionError::InvalidInput);
            }
        }
        Ok(Self {
            context: source.context_digest(),
            statistics: source.digest(),
            rows: identities.into_iter().collect(),
        })
    }
}

pub(super) struct SourceRetentionPartition {
    pub(super) row_sources: Box<[u8]>,
    pub(super) source_count: usize,
}

pub(super) fn row_digest(row: &CellHeadRetentionSampleV1) -> Result<Digest32, CellExecutionError> {
    let before = &row.parent_features;
    let after = &row.candidate_features;
    if row.row_id.is_zero()
        || row.source_digest.is_zero()
        || before.feature_vector_q24().len() > 64
        || after.feature_vector_q24().len() > 64
        || row.targets_q24.is_empty()
        || row.targets_q24.len() > 16
    {
        return Err(CellExecutionError::InvalidInput);
    }
    let bytes = serde_json::to_vec(&(
        "hepta.cell.source-retention.paired-row.v1",
        row.row_id.into_array(),
        row.source_digest.into_array(),
        [before, after].map(|features| {
            (
                features.encoder_digest().into_array(),
                features.generation().get(),
                features.input_digest().into_array(),
                features.feature_digest().into_array(),
                features.feature_vector_q24(),
            )
        }),
        &row.targets_q24,
    ))
    .map_err(|_| CellExecutionError::InvalidInput)?;
    Ok(Digest32::of_bytes(&bytes))
}

impl<'a> CellHeadUpdateLearnerV1<'a> {
    /// Require nonincreasing action loss for every original source's declared
    /// holdout group, in addition to the original aggregate/pointwise guards.
    /// Every normalized source must occur once, with nonempty rows. All declared
    /// retention rows must occur exactly once across groups. Source/group order
    /// does not change identity; changed assignment does. Withdrawn or reshaped
    /// contributions require new groups bound to their exact current digest.
    ///
    /// This distinct profile retains DENY_ALL and in-memory exact replay. It adds
    /// no live source authentication, durable admission, adoption or use rights.
    /// The host must independently validate the asserted row-to-source mapping.
    /// Construction/group hashing and borrowed inputs remain outside proposal
    /// timing; group accumulations/comparisons are included in its step bound.
    pub fn new_for_action_only_source_retention(
        binding: &CellActionHeadBindingV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
        sources: &'a CellHeadActionOnlySourceSetV1,
        groups: &[CellHeadSourceRetentionGroupV1],
    ) -> Result<Self, CellExecutionError> {
        sources
            .validate_update_inputs(binding, &data.scope, parent, &data.training)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let contributions = sources.contributions();
        if groups.len() != contributions.len() || data.retention.len() > 256 {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut ordered = BTreeMap::new();
        let mut count = 0;
        for group in groups {
            let index = contributions
                .binary_search_by_key(
                    &group.context,
                    CellHeadActionOnlyStatisticsV1::context_digest,
                )
                .map_err(|_| CellExecutionError::InvalidInput)?;
            count += group.rows.len();
            if contributions[index].digest() != group.statistics
                || count > 256
                || ordered.insert(group.context, (index, group)).is_some()
            {
                return Err(CellExecutionError::InvalidInput);
            }
        }
        if count != data.retention.len() {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut rows = BTreeMap::new();
        let mut canonical = Vec::new();
        for (context, (index, group)) in ordered {
            canonical.push((
                context.into_array(),
                group.statistics.into_array(),
                group
                    .rows
                    .iter()
                    .map(|(row, digest)| (row.into_array(), digest.into_array()))
                    .collect::<Vec<_>>(),
            ));
            for &(row_id, digest) in &group.rows {
                if rows.insert(row_id, (digest, index as u8)).is_some() {
                    return Err(CellExecutionError::InvalidInput);
                }
            }
        }
        let mut row_sources = Vec::with_capacity(data.retention.len());
        for row in &data.retention {
            let (digest, index) = rows
                .remove(&row.row_id)
                .ok_or(CellExecutionError::InvalidInput)?;
            if row_digest(row)? != digest {
                return Err(CellExecutionError::InvalidInput);
            }
            row_sources.push(index);
        }
        let bytes = serde_json::to_vec(&(
            CELL_HEAD_ACTION_ONLY_SOURCE_RETENTION_UPDATE_PROFILE_V1,
            sources.context_digest().into_array(),
            sources.digest().into_array(),
            canonical,
        ))
        .map_err(|_| CellExecutionError::InvalidInput)?;
        let context_digest = Digest32::of_bytes(&bytes);
        let mut learner = Self::build_bound(
            data::UpdateDatasetBinding {
                target_channels: TargetChannels::ActionOnlyOneHot,
                domain: "hepta.cell.action-only-onehot.source-retention-dataset.v1",
                context_digest,
                parent_artifact_digest: binding.spec.artifact_digest,
                proposal_base_digest: context_digest,
                statistics: Some(UpdateStatistics::SourceSet(sources)),
            },
            parent,
            data,
            plan,
        )?;
        learner.source_retention = Some(SourceRetentionPartition {
            row_sources: row_sources.into_boxed_slice(),
            source_count: contributions.len(),
        });
        learner.steps += 2 * data.retention.len() as u64 + contributions.len() as u64;
        // At most 256 one-byte indices and two 16-entry u128 accumulators.
        learner.working_bytes += 768;
        Ok(learner)
    }
}
