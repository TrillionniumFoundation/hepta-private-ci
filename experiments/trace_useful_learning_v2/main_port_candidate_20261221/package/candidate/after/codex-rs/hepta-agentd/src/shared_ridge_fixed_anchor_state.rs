//! Fixed original-anchor moments for a bounded collection of admitted rows.
//! This is input state, not a trained successor, install observation or grant.
//! Model generations never advance here; the original g1 objective stays fixed.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::fs::File;

use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::SharedRidgeContinuationOutcomeV2;
use super::SharedRidgeSourceBatchV2;
use super::row_index_digest;
use crate::AgentdSharedReplayHostV1;
use crate::CurrentPublishedRidgeParent;
use crate::SharedRidgeCellErrorV1;
use crate::shared_ridge_rows::AuthenticatedRidgeRowV1;
use crate::shared_ridge_rows::RidgeRowInstanceKeyV2;

#[path = "shared_ridge_fixed_anchor_codec.rs"]
mod codec;
#[path = "shared_ridge_descendant_sources.rs"]
mod descendant_sources;
pub use descendant_sources::DescendantRidgeInputSummaryV2;
pub use descendant_sources::PreparedDescendantRidgeInputV2;
pub use descendant_sources::RestoredSharedRidgeReadoutV3;
pub use descendant_sources::RidgeReadoutRestoreFilesV3;
pub use descendant_sources::SharedRidgeReadoutRestoreIdentityV3;
pub use descendant_sources::SharedRidgeReadoutRestoreRecordV3;
pub use descendant_sources::decode_shared_ridge_readout_restore_v3;
pub use descendant_sources::encode_shared_ridge_readout_restore_v3;
pub use descendant_sources::read_shared_ridge_readout_restore_v3;
pub use descendant_sources::write_shared_ridge_readout_restore_v3;

/// Expected identity retained independently by the host, outside checkpoint
/// bytes. It is not a permission, monotonic checkpoint owner or trusted clock.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FixedAnchorRidgeCheckpointV1 {
    pub bytes_digest: Digest32,
    pub byte_count: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FixedAnchorRidgeMemberV1 {
    pub record_id: StableId,
    pub event_digest: Digest32,
    pub sample_id: Digest32,
    pub values_digest: Digest32,
}

/// Historical numerical values only. Neither possession nor serialization
/// authorizes fitting, publication, adoption or continued source use.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FixedAnchorRidgeSnapshotV1 {
    pub parent_artifact_id: StableId,
    pub parent_manifest_digest: Digest32,
    pub parent_head_digest: Digest32,
    pub anchor: CellHeadV1,
    pub statistics: HeadStatisticsV1,
    pub member_index_digest: Digest32,
    pub members: Vec<FixedAnchorRidgeMemberV1>,
    pub source_entry_digests: Vec<Digest32>,
    pub source_dataset_digests: Vec<Digest32>,
}

struct FixedAnchorStateInnerV1 {
    snapshot: FixedAnchorRidgeSnapshotV1,
    rows: BTreeMap<RidgeRowInstanceKeyV2, AuthenticatedRidgeRowV1>,
    batches: Vec<SharedRidgeSourceBatchV2>,
}

/// Opaque, bounded pending input collection rooted at one published g2 artifact.
/// Failure closes this collection. It is not the history of adopted models.
pub struct FixedAnchorRidgeStateV1 {
    inner: Option<FixedAnchorStateInnerV1>,
}

impl FixedAnchorRidgeStateV1 {
    pub fn snapshot(&self) -> Result<&FixedAnchorRidgeSnapshotV1, SharedRidgeCellErrorV1> {
        self.inner
            .as_ref()
            .map(|inner| &inner.snapshot)
            .ok_or(SharedRidgeCellErrorV1::Binding("fixed-anchor state closed"))
    }
}

impl AgentdSharedReplayHostV1 {
    /// Admit a collection under the unchanged original Replay target. All
    /// historical and new rows use the profile's actual original g1 anchor.
    pub async fn prepare_fixed_anchor_ridge_state_v1(
        &self,
        parent: &mut CurrentPublishedRidgeParent,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        batches: &[SharedRidgeSourceBatchV2],
        now: u64,
    ) -> Result<FixedAnchorRidgeStateV1, SharedRidgeCellErrorV1> {
        let inner = self
            .collect_fixed_anchor_state(parent, ledger, owner, batches, now)
            .await?;
        Ok(FixedAnchorRidgeStateV1 { inner: Some(inner) })
    }

    /// Merge only new unique observations, retaining their identity even if a
    /// future numerical fit would leave weights unchanged. No fit occurs here.
    /// Fresh whole-collection reconstruction is an exact check, not a speed claim.
    pub async fn extend_fixed_anchor_ridge_state_v1(
        &self,
        state: &mut FixedAnchorRidgeStateV1,
        parent: &mut CurrentPublishedRidgeParent,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        batches: &[SharedRidgeSourceBatchV2],
        now: u64,
    ) -> Result<(), SharedRidgeCellErrorV1> {
        let previous = state
            .inner
            .take()
            .ok_or(SharedRidgeCellErrorV1::Binding("fixed-anchor state closed"))?;
        // Preserve the old Ledger/consumer/principal space even when another
        // fresh parent has identical artifact and row bytes.
        if previous.snapshot.member_index_digest != row_index_digest(parent, &previous.rows) {
            parent.loaded.take();
            return Err(SharedRidgeCellErrorV1::Binding(
                "fixed-anchor original row scope",
            ));
        }
        if previous
            .batches
            .len()
            .checked_add(batches.len())
            .is_none_or(|count| count >= 64)
        {
            return Err(SharedRidgeCellErrorV1::Binding(
                "fixed-anchor source bounds",
            ));
        }
        let mut all = previous.batches.clone();
        all.extend_from_slice(batches);
        let mut next = self
            .collect_fixed_anchor_state(parent, ledger, owner, &all, now)
            .await?;
        if previous.snapshot.parent_artifact_id != next.snapshot.parent_artifact_id
            || previous.snapshot.parent_manifest_digest != next.snapshot.parent_manifest_digest
            || previous.snapshot.parent_head_digest != next.snapshot.parent_head_digest
            || previous.snapshot.anchor != next.snapshot.anchor
            || previous
                .rows
                .iter()
                .any(|(key, row)| next.rows.get(key) != Some(row))
        {
            return Err(SharedRidgeCellErrorV1::Binding(
                "fixed-anchor base or members",
            ));
        }
        let delta: Vec<_> = next
            .rows
            .iter()
            .filter(|(key, _)| !previous.rows.contains_key(*key))
            .map(|(_, row)| row.training_row())
            .collect();
        let merged = if delta.is_empty() {
            previous.snapshot.statistics
        } else {
            previous
                .snapshot
                .statistics
                .merge_exact(&HeadStatisticsV1::from_rows(
                    previous.snapshot.statistics.contract().clone(),
                    &delta,
                )?)?
        };
        if merged != next.snapshot.statistics {
            return Err(SharedRidgeCellErrorV1::Binding(
                "fixed-anchor cumulative moments",
            ));
        }
        next.snapshot.statistics = merged;
        state.inner = Some(next);
        Ok(())
    }

    /// Refresh owners, write an empty caller-owned staged file and sync bytes,
    /// then refresh owners again. The caller owns rename/directory durability
    /// and independent retention of the returned identity. Any failure may leave
    /// untrusted staged bytes but closes this state; no model was published.
    #[allow(
        clippy::too_many_arguments,
        reason = "retain independent owners and staged file"
    )]
    pub async fn write_fixed_anchor_ridge_state_v1(
        &self,
        state: &mut FixedAnchorRidgeStateV1,
        parent: &mut CurrentPublishedRidgeParent,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        file: File,
        now: u64,
    ) -> Result<FixedAnchorRidgeCheckpointV1, SharedRidgeCellErrorV1> {
        let previous = state
            .inner
            .take()
            .ok_or(SharedRidgeCellErrorV1::Binding("fixed-anchor state closed"))?;
        let refreshed = self
            .collect_fixed_anchor_state(parent, ledger, owner, &previous.batches, now)
            .await?;
        if refreshed.snapshot != previous.snapshot {
            return Err(SharedRidgeCellErrorV1::Binding(
                "fixed-anchor changed before checkpoint",
            ));
        }
        let bytes = codec::encode(&refreshed)?;
        let identity = FixedAnchorRidgeCheckpointV1 {
            bytes_digest: Digest32::of_bytes(&bytes),
            byte_count: bytes.len() as u64,
        };
        codec::write_staged(file, &bytes)?;
        let after = self
            .collect_fixed_anchor_state(parent, ledger, owner, &refreshed.batches, now)
            .await?;
        if after.snapshot != refreshed.snapshot {
            return Err(SharedRidgeCellErrorV1::Binding(
                "fixed-anchor changed after checkpoint",
            ));
        }
        state.inner = Some(after);
        Ok(identity)
    }

    /// Restore the independently pinned checkpoint, never a decoded capability.
    /// The caller first obtains a fresh real published parent. All batch claims
    /// are reread through actual owners; exact canonical moments, members and
    /// provenance must match. This does not establish monotonic history.
    #[allow(
        clippy::too_many_arguments,
        reason = "retain expected identity and independent owners"
    )]
    pub async fn load_fixed_anchor_ridge_state_v1(
        &self,
        file: File,
        expected: &FixedAnchorRidgeCheckpointV1,
        parent: &mut CurrentPublishedRidgeParent,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<FixedAnchorRidgeStateV1, SharedRidgeCellErrorV1> {
        let bytes = codec::read_pinned(file, expected)?;
        let batches = codec::decode_batches(&bytes)?;
        let inner = self
            .collect_fixed_anchor_state(parent, ledger, owner, &batches, now)
            .await?;
        if codec::encode(&inner)? != bytes {
            return Err(SharedRidgeCellErrorV1::Binding(
                "fixed-anchor checkpoint reconstruction",
            ));
        }
        Ok(FixedAnchorRidgeStateV1 { inner: Some(inner) })
    }

    async fn collect_fixed_anchor_state(
        &self,
        parent: &mut CurrentPublishedRidgeParent,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        batches: &[SharedRidgeSourceBatchV2],
        now: u64,
    ) -> Result<FixedAnchorStateInnerV1, SharedRidgeCellErrorV1> {
        let compiled = self
            .prepare_ridge_continuation_sources_v2(parent, ledger, owner, batches, now)
            .await?;
        let parent_source = parent.source.row_sources.digest();
        let (rows, sources) = match compiled {
            SharedRidgeContinuationOutcomeV2::NoUpdate => (
                parent
                    .source
                    .rows
                    .iter()
                    .map(|row| (row.member.clone(), row.clone()))
                    .collect(),
                BTreeMap::from([(parent_source, parent.source.clone())]),
            ),
            SharedRidgeContinuationOutcomeV2::Prepared(prepared) => {
                let closure = prepared.closure.ok_or(SharedRidgeCellErrorV1::Binding(
                    "continuation sources closed",
                ))?;
                // Discard the moving-prior delta statistics. They cannot be
                // merged into original-anchor cumulative moments.
                (closure.rows, closure.sources)
            }
        };
        let numerical: Vec<_> = rows
            .values()
            .map(AuthenticatedRidgeRowV1::training_row)
            .collect();
        let statistics =
            HeadStatisticsV1::from_rows(parent.source.profile.contract()?, &numerical)?;
        let anchor = parent.source.profile.prior_head()?;
        statistics.contract().require_head(&anchor)?;
        let mut dependencies: BTreeSet<_> =
            parent.source_dataset_digests().iter().copied().collect();
        for source in sources.values() {
            dependencies.extend(source.row_sources.source_dataset_digests());
        }
        dependencies.insert(statistics.snapshot_binding()?.0);
        if dependencies.len() > 64 {
            return Err(SharedRidgeCellErrorV1::Binding(
                "fixed-anchor 64-source union",
            ));
        }
        let members = rows
            .values()
            .map(|row| {
                let mut values = Vec::new();
                for coordinates in [&row.features_q24, &row.targets_q24] {
                    values.extend_from_slice(&(coordinates.len() as u64).to_be_bytes());
                    for value in coordinates {
                        values.extend_from_slice(&value.to_be_bytes());
                    }
                }
                FixedAnchorRidgeMemberV1 {
                    record_id: row.member.record_id.clone(),
                    event_digest: row.member.event_digest,
                    sample_id: row.sample_id,
                    values_digest: Digest32::of_parts(&[
                        b"hepta.fixed-anchor.row-values.v1",
                        &values,
                    ]),
                }
            })
            .collect();
        let snapshot = FixedAnchorRidgeSnapshotV1 {
            parent_artifact_id: parent.artifact_id().clone(),
            parent_manifest_digest: parent.manifest.manifest_digest,
            parent_head_digest: parent.head_digest(),
            anchor,
            statistics,
            member_index_digest: row_index_digest(parent, &rows),
            members,
            source_entry_digests: sources.keys().copied().collect(),
            source_dataset_digests: dependencies.into_iter().collect(),
        };
        let batches = sources
            .into_iter()
            .filter(|(key, _)| *key != parent_source)
            .map(|(_, source)| SharedRidgeSourceBatchV2 {
                policy_id: source.original.policy_id().clone(),
                dataset: source.dataset,
                relations: source.relations,
            })
            .collect();
        Ok(FixedAnchorStateInnerV1 {
            snapshot,
            rows,
            batches,
        })
    }
}

pub use descendant_sources::PreparedRidgeG4InputV1;
pub use descendant_sources::RidgeG4InputOriginV1;
pub use descendant_sources::RidgeG4InputSummaryV1;

pub use descendant_sources::LoadedSharedRidgeReadoutCandidateV4;
pub use descendant_sources::RestoredSharedRidgeReadoutV4;
pub use descendant_sources::RidgeReadoutRestoreFilesV4;
pub use descendant_sources::SharedRidgeReadoutRestoreIdentityV4;
pub use descendant_sources::SharedRidgeReadoutRestoreRecordV4;
pub use descendant_sources::decode_shared_ridge_readout_restore_v4;
pub use descendant_sources::encode_shared_ridge_readout_restore_v4;
pub use descendant_sources::read_shared_ridge_readout_restore_v4;
pub use descendant_sources::write_shared_ridge_readout_restore_v4;
