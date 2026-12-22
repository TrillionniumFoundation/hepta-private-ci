//! Explicit new-target authorization of an exact existing fixed-anchor state.
//! A child of fixed_anchor keeps reconstruction private; old V1 APIs are unchanged.
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::sync::Arc;
use tracing::Instrument;

use codex_hepta_intelligence::CellRidgeRowSourcesV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_types::Digest32;

use super::super::MAX_ROWS;
use super::super::MAX_SOURCE_BYTES;
use super::super::MAX_SOURCES;
use super::super::SharedRidgeSourceBatchV2;
use super::super::row_index_digest;
use super::FixedAnchorRidgeSnapshotV1;
use super::FixedAnchorRidgeStateV1;
use super::FixedAnchorStateInnerV1;
use crate::CurrentPublishedRidgeParent;
use crate::DescendantRidgeReplayHostV2;
use crate::SharedRidgeCellErrorV1;
use crate::shared_ridge_parent::RidgeParentUseGuardV2;
use crate::shared_ridge_rows::compile_rows;
use crate::verify_decision_replay_bindings_v1;

#[path = "shared_ridge_readout_restore.rs"]
mod readout_restore;
pub use readout_restore::RestoredSharedRidgeReadoutV3;
pub use readout_restore::RidgeReadoutRestoreFilesV3;
pub use readout_restore::SharedRidgeReadoutRestoreIdentityV3;
pub use readout_restore::SharedRidgeReadoutRestoreRecordV3;
pub use readout_restore::decode_shared_ridge_readout_restore_v3;
pub use readout_restore::encode_shared_ridge_readout_restore_v3;
pub use readout_restore::read_shared_ridge_readout_restore_v3;
pub use readout_restore::write_shared_ridge_readout_restore_v3;

/// Historical compilation metadata; it cannot authorize a fit or an install.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DescendantRidgeInputSummaryV2 {
    pub target_digest: Digest32,
    pub original_member_index_digest: Digest32,
    pub numerical_snapshot_digest: Digest32,
    pub training_closure_frontier: Digest32,
    pub running_g2_source_frontier: Digest32,
    pub member_count: usize,
    pub new_authorization_count: usize,
    pub source_dataset_digests: Vec<Digest32>,
}

struct AuthorizedDescendantInnerV2 {
    memory_owner: Arc<CognitiveStore>,
    original: FixedAnchorStateInnerV1,
    batches: Vec<SharedRidgeSourceBatchV2>,
}

/// An exact input collection with both old and new source obligations.
/// Any failed revalidation closes it. The readout fitter requires its own live slot checks.
pub struct PreparedDescendantRidgeInputV2 {
    summary: DescendantRidgeInputSummaryV2,
    inner: Option<AuthorizedDescendantInnerV2>,
}

impl PreparedDescendantRidgeInputV2 {
    /// Return the exact original-scope input collection by ownership transfer.
    /// New-scope grants are not renewed here. Any subsequent extension or
    /// descendant preparation must recheck every actual current owner again.
    pub(crate) fn into_fixed_anchor_state(
        mut self,
    ) -> Result<FixedAnchorRidgeStateV1, SharedRidgeCellErrorV1> {
        let previous = self
            .inner
            .take()
            .ok_or(SharedRidgeCellErrorV1::Binding("descendant input closed"))?;
        Ok(FixedAnchorRidgeStateV1 {
            inner: Some(previous.original),
        })
    }

    pub fn summary(&self) -> &DescendantRidgeInputSummaryV2 {
        &self.summary
    }

    pub fn snapshot(&self) -> Result<&FixedAnchorRidgeSnapshotV1, SharedRidgeCellErrorV1> {
        self.inner
            .as_ref()
            .map(|inner| &inner.original.snapshot)
            .ok_or(SharedRidgeCellErrorV1::Binding("descendant input closed"))
    }
}

struct ObservedDescendantSourceV2 {
    original: SharedExperienceUseV1,
    batch: SharedRidgeSourceBatchV2,
    relation_digest: Digest32,
    row_sources: CellRidgeRowSourcesV1,
}

impl DescendantRidgeReplayHostV2 {
    /// Consume an original-target collection and require explicit new-target
    /// authorization for every semantic member. This does not request grants,
    /// sign relations, fit, publish, install, or advance a model generation.
    pub async fn prepare_descendant_ridge_sources_v2(
        &self,
        mut state: FixedAnchorRidgeStateV1,
        parent: &mut CurrentPublishedRidgeParent,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        batches: &[SharedRidgeSourceBatchV2],
        now: u64,
    ) -> Result<PreparedDescendantRidgeInputV2, SharedRidgeCellErrorV1> {
        let mut guard = RidgeParentUseGuardV2::new(parent);
        let previous = state
            .inner
            .take()
            .ok_or(SharedRidgeCellErrorV1::Binding("fixed-anchor state closed"))?;
        let result = self
            .collect_descendant(&previous, guard.parent(), ledger, owner, batches, now)
            .await?;
        guard.commit();
        Ok(result)
    }

    /// Repeat all real old/new owner reads. Cached grants, statistics, historical
    /// ACKs and the target descriptor alone never renew permission.
    pub async fn revalidate_descendant_ridge_sources_v2(
        &self,
        prepared: &mut PreparedDescendantRidgeInputV2,
        parent: &mut CurrentPublishedRidgeParent,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<(), SharedRidgeCellErrorV1> {
        let mut guard = RidgeParentUseGuardV2::new(parent);
        let previous = prepared
            .inner
            .take()
            .ok_or(SharedRidgeCellErrorV1::Binding("descendant input closed"))?;
        if !Arc::ptr_eq(&previous.memory_owner, self.original.ridge_memory_owner()) {
            return Err(SharedRidgeCellErrorV1::Binding(
                "descendant prepared Memory owner",
            ));
        }
        let next = self
            .collect_descendant(
                &previous.original,
                guard.parent(),
                ledger,
                owner,
                &previous.batches,
                now,
            )
            .await?;
        if next.summary != prepared.summary {
            return Err(SharedRidgeCellErrorV1::Binding(
                "descendant closure changed",
            ));
        }
        prepared.inner = next.inner;
        guard.commit();
        Ok(())
    }

    #[allow(
        clippy::too_many_arguments,
        reason = "retain independent owners and exact previous collection"
    )]
    async fn collect_descendant(
        &self,
        previous: &FixedAnchorStateInnerV1,
        parent: &mut CurrentPublishedRidgeParent,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        batches: &[SharedRidgeSourceBatchV2],
        now: u64,
    ) -> Result<PreparedDescendantRidgeInputV2, SharedRidgeCellErrorV1> {
        self.target.require_parent(parent)?;
        if !Arc::ptr_eq(self.original.ridge_memory_owner(), &parent.memory_owner) {
            return Err(SharedRidgeCellErrorV1::Binding("descendant Memory owner"));
        }
        if batches.is_empty()
            || batches.len() > MAX_SOURCES
            || batches.iter().any(|batch| {
                !(1..=4096).contains(&batch.relations.len())
                    || !(1..=4096).contains(&batch.dataset.snapshot.source_record_digests.len())
            })
            || previous.snapshot.member_index_digest != row_index_digest(parent, &previous.rows)
        {
            return Err(SharedRidgeCellErrorV1::Binding(
                "descendant bounds/original row scope",
            ));
        }
        let original = self
            .original
            .collect_fixed_anchor_state(parent, ledger, owner, &previous.batches, now)
            .await?;
        if original.snapshot != previous.snapshot || original.rows != previous.rows {
            return Err(SharedRidgeCellErrorV1::Binding(
                "descendant original state changed",
            ));
        }
        let mut rows = BTreeMap::new();
        let mut observed = Vec::new();
        let mut entry_digests = BTreeSet::new();
        let mut dependencies: BTreeSet<_> = original
            .snapshot
            .source_dataset_digests
            .iter()
            .copied()
            .collect();
        let mut total_bytes = 0_usize;
        let mut total_rows = 0_usize;
        for batch in batches {
            let current = self
                .descendant
                .read_source(&batch.policy_id)
                .instrument(tracing::debug_span!(
                    "hepta.ridge.descendant.authorized_source"
                ))
                .await?;
            let SharedExperiencePurposeV1::Replay {
                parameter_scope, ..
            } = current.purpose()
            else {
                return Err(SharedRidgeCellErrorV1::Binding("descendant Replay purpose"));
            };
            if parameter_scope != self.target.parameter_scope()
                || current.consumer() != parent.source.original.consumer()
                || current.memory().content.len() > 1 << 20
            {
                return Err(SharedRidgeCellErrorV1::Binding(
                    "descendant exact Replay target",
                ));
            }
            total_bytes = total_bytes
                .checked_add(current.memory().content.len())
                .ok_or(SharedRidgeCellErrorV1::Binding("descendant source bytes"))?;
            let records = ledger.read_dataset_records(&batch.dataset, now)?;
            let relation_digest = verify_decision_replay_bindings_v1(
                &current,
                current.consumer(),
                &batch.dataset,
                &records,
                ledger.verifier(),
                &batch.relations,
                now,
            )?;
            let compiled = compile_rows(
                &current,
                &batch.dataset,
                &parent.source.profile,
                &records,
                relation_digest,
            )?;
            total_rows = total_rows
                .checked_add(compiled.rows.len())
                .ok_or(SharedRidgeCellErrorV1::Binding("descendant source rows"))?;
            if total_bytes > MAX_SOURCE_BYTES || total_rows > MAX_ROWS {
                return Err(SharedRidgeCellErrorV1::Binding(
                    "descendant aggregate bounds",
                ));
            }
            for row in compiled.rows {
                if let Some(previous_row) = rows.get(&row.member)
                    && previous_row != &row
                {
                    return Err(SharedRidgeCellErrorV1::Binding(
                        "conflicting descendant Decision row",
                    ));
                }
                rows.insert(row.member.clone(), row);
            }
            dependencies.extend(compiled.row_sources.source_dataset_digests());
            entry_digests.insert(compiled.row_sources.digest());
            observed.push(ObservedDescendantSourceV2 {
                original: current,
                batch: batch.clone(),
                relation_digest,
                row_sources: compiled.row_sources,
            });
        }
        // Compare exact semantic keys, sample identities and all coordinates.
        // A matching Gram/RHS alone is insufficient; dropped zero rows also fail.
        if rows != original.rows {
            return Err(SharedRidgeCellErrorV1::Binding(
                "descendant exact member coverage",
            ));
        }
        let numerical: Vec<_> = rows
            .values()
            .map(crate::shared_ridge_rows::AuthenticatedRidgeRowV1::training_row)
            .collect();
        let statistics =
            HeadStatisticsV1::from_rows(parent.source.profile.contract()?, &numerical)?;
        if statistics != original.snapshot.statistics {
            return Err(SharedRidgeCellErrorV1::Binding(
                "descendant fixed-anchor moments",
            ));
        }
        let numerical_snapshot_digest = statistics.snapshot_binding()?.0;
        dependencies.insert(numerical_snapshot_digest);
        if dependencies.len() > MAX_SOURCES {
            return Err(SharedRidgeCellErrorV1::Binding(
                "descendant 64-source union",
            ));
        }
        for source in &observed {
            let current = self
                .descendant
                .read_source(source.original.policy_id())
                .await?;
            if current != source.original {
                return Err(SharedRidgeCellErrorV1::Binding(
                    "descendant current grant changed",
                ));
            }
            let records = ledger.read_dataset_records(&source.batch.dataset, now)?;
            let relation = verify_decision_replay_bindings_v1(
                &current,
                current.consumer(),
                &source.batch.dataset,
                &records,
                ledger.verifier(),
                &source.batch.relations,
                now,
            )?;
            let compiled = compile_rows(
                &current,
                &source.batch.dataset,
                &parent.source.profile,
                &records,
                relation,
            )?;
            if relation != source.relation_digest || compiled.row_sources != source.row_sources {
                return Err(SharedRidgeCellErrorV1::Binding(
                    "descendant relation/source changed",
                ));
            }
        }
        let after = self
            .original
            .collect_fixed_anchor_state(parent, ledger, owner, &original.batches, now)
            .await?;
        self.target.require_parent(parent)?;
        if after.snapshot != original.snapshot || after.rows != original.rows {
            return Err(SharedRidgeCellErrorV1::Binding(
                "descendant original postcheck changed",
            ));
        }
        let mut closure = Vec::new();
        for values in [
            &original.snapshot.source_entry_digests,
            &entry_digests.iter().copied().collect::<Vec<_>>(),
            &dependencies.iter().copied().collect::<Vec<_>>(),
        ] {
            closure.extend_from_slice(&(values.len() as u64).to_be_bytes());
            for value in values {
                closure.extend_from_slice(value.as_array());
            }
        }
        let summary = DescendantRidgeInputSummaryV2 {
            target_digest: self.target.digest(),
            original_member_index_digest: original.snapshot.member_index_digest,
            numerical_snapshot_digest,
            training_closure_frontier: Digest32::of_parts(&[
                b"hepta.shared-ridge.dual-authorized-closure.v2",
                self.target.digest().as_array(),
                original.snapshot.member_index_digest.as_array(),
                numerical_snapshot_digest.as_array(),
                &closure,
            ]),
            running_g2_source_frontier: parent.source.row_sources.digest(),
            member_count: rows.len(),
            new_authorization_count: entry_digests.len(),
            source_dataset_digests: dependencies.into_iter().collect(),
        };
        Ok(PreparedDescendantRidgeInputV2 {
            summary,
            inner: Some(AuthorizedDescendantInnerV2 {
                memory_owner: Arc::clone(self.original.ridge_memory_owner()),
                original: after,
                batches: batches.to_vec(),
            }),
        })
    }
}

#[path = "shared_ridge_g4_sources.rs"]
mod g4_sources;
pub use g4_sources::PreparedRidgeG4InputV1;
pub use g4_sources::RidgeG4InputOriginV1;
pub use g4_sources::RidgeG4InputSummaryV1;

pub use g4_sources::LoadedSharedRidgeReadoutCandidateV4;
pub use g4_sources::RestoredSharedRidgeReadoutV4;
pub use g4_sources::RidgeReadoutRestoreFilesV4;
pub use g4_sources::SharedRidgeReadoutRestoreIdentityV4;
pub use g4_sources::SharedRidgeReadoutRestoreRecordV4;
pub use g4_sources::decode_shared_ridge_readout_restore_v4;
pub use g4_sources::encode_shared_ridge_readout_restore_v4;
pub use g4_sources::read_shared_ridge_readout_restore_v4;
pub use g4_sources::write_shared_ridge_readout_restore_v4;
