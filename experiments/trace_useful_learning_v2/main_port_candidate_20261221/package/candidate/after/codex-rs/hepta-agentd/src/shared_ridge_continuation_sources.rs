//! Bounded source closure and unique-row compilation, with no fit entry point.
//! Original Replay targets remain exact. These previews do not extend a V1 grant
//! to descendant training, and do not attest to a currently installed head.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::ridge_prior_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdSharedReplayHostV1;
use crate::CurrentPublishedRidgeParent;
use crate::SharedRidgeCellErrorV1;
use crate::SignedDecisionReplayBindingV1;
use crate::shared_ridge_rows::AuthenticatedRidgeRowV1;
use crate::shared_ridge_rows::RidgeRowInstanceKeyV2;
use crate::shared_ridge_source::SharedRidgeSourceV1;

#[path = "shared_ridge_fixed_anchor_state.rs"]
mod fixed_anchor;
pub use fixed_anchor::DescendantRidgeInputSummaryV2;
pub use fixed_anchor::FixedAnchorRidgeCheckpointV1;
pub use fixed_anchor::FixedAnchorRidgeMemberV1;
pub use fixed_anchor::FixedAnchorRidgeSnapshotV1;
pub use fixed_anchor::FixedAnchorRidgeStateV1;
pub use fixed_anchor::PreparedDescendantRidgeInputV2;
pub use fixed_anchor::RestoredSharedRidgeReadoutV3;
pub use fixed_anchor::RidgeReadoutRestoreFilesV3;
pub use fixed_anchor::SharedRidgeReadoutRestoreIdentityV3;
pub use fixed_anchor::SharedRidgeReadoutRestoreRecordV3;
pub use fixed_anchor::decode_shared_ridge_readout_restore_v3;
pub use fixed_anchor::encode_shared_ridge_readout_restore_v3;
pub use fixed_anchor::read_shared_ridge_readout_restore_v3;
pub use fixed_anchor::write_shared_ridge_readout_restore_v3;

const MAX_SOURCES: usize = 64;
const MAX_ROWS: usize = 65_536;
const MAX_SOURCE_BYTES: usize = 64 << 20;

/// Untrusted requests, all reread through the parent's exact original profile
/// and the same actual Memory/consumer and Ledger owner/scope.
#[derive(Clone)]
pub struct SharedRidgeSourceBatchV2 {
    pub policy_id: Sha256Digest,
    pub dataset: DatasetSnapshotReceiptV3,
    pub relations: Vec<SignedDecisionReplayBindingV1>,
}

/// Diagnostic metadata only; it cannot authorize fitting or adoption.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedRidgeContinuationSummaryV2 {
    pub parent_artifact_id: StableId,
    pub parent_manifest_digest: Digest32,
    pub parent_head_digest: Digest32,
    pub historical_rows: usize,
    pub new_rows: usize,
    pub total_rows: usize,
    pub retained_sources: usize,
    pub source_dataset_digests: Vec<Digest32>,
    pub row_index_digest: Digest32,
    pub closure_digest: Digest32,
    pub delta_snapshot_digest: Digest32,
}

struct RidgeSourceClosureV2 {
    sources: BTreeMap<Digest32, SharedRidgeSourceV1>,
    rows: BTreeMap<RidgeRowInstanceKeyV2, AuthenticatedRidgeRowV1>,
    statistics: HeadStatisticsV1,
}

/// Immutable admitted rows, not a renewable permission. Revalidation failure
/// permanently closes this value; metadata remains available for reconciliation.
pub struct PreparedSharedRidgeContinuationV2 {
    summary: SharedRidgeContinuationSummaryV2,
    closure: Option<RidgeSourceClosureV2>,
}

impl PreparedSharedRidgeContinuationV2 {
    pub fn summary(&self) -> &SharedRidgeContinuationSummaryV2 {
        &self.summary
    }
}

pub enum SharedRidgeContinuationOutcomeV2 {
    /// All requested rows already belong to the published parent. No empty
    /// statistics, new generation, publication or pointer update is created.
    NoUpdate,
    Prepared(Box<PreparedSharedRidgeContinuationV2>),
}

impl AgentdSharedReplayHostV1 {
    /// Compile exact new unique rows against a real published g2 parent.
    /// Same member/different values rejects the whole batch; different Decisions
    /// with equal values remain distinct. Both old and new sources are rechecked.
    pub async fn prepare_ridge_continuation_sources_v2(
        &self,
        parent: &mut CurrentPublishedRidgeParent,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        batches: &[SharedRidgeSourceBatchV2],
        now: u64,
    ) -> Result<SharedRidgeContinuationOutcomeV2, SharedRidgeCellErrorV1> {
        // Take before any await or request validation. Errors cannot leave a
        // retained consumer that a stale clock or unrelated source could revive.
        let mut loaded = parent
            .loaded
            .take()
            .ok_or(SharedRidgeCellErrorV1::Binding("published parent closed"))?;
        if batches.len() >= MAX_SOURCES
            || batches.iter().any(|batch| {
                !(1..=4096).contains(&batch.relations.len())
                    || !(1..=4096).contains(&batch.dataset.snapshot.source_record_digests.len())
            })
        {
            return Err(SharedRidgeCellErrorV1::Binding(
                "continuation source bounds",
            ));
        }
        self.check_ridge_parent_current(parent, &mut loaded, ledger, owner, now)
            .await?;
        let mut rows: BTreeMap<_, _> = parent
            .source
            .rows
            .iter()
            .map(|row| (row.member.clone(), row.clone()))
            .collect();
        let historical: BTreeSet<_> = rows.keys().cloned().collect();
        let mut sources =
            BTreeMap::from([(parent.source.row_sources.digest(), parent.source.clone())]);
        let mut observed = Vec::new();
        let mut total_bytes = parent.source.original.memory().content.len();
        let mut admitted_rows = rows.len();
        for batch in batches {
            let prepared = self
                .prepare_ridge(
                    &batch.policy_id,
                    ledger,
                    &batch.dataset,
                    parent.source.profile.clone(),
                    batch.relations.clone(),
                    now,
                )
                .await?;
            let source = prepared.source;
            if source.original.consumer() != parent.source.original.consumer() {
                return Err(SharedRidgeCellErrorV1::Binding("continuation consumer"));
            }
            total_bytes += source.original.memory().content.len();
            admitted_rows += source.rows.len();
            if total_bytes > MAX_SOURCE_BYTES || admitted_rows > MAX_ROWS {
                return Err(SharedRidgeCellErrorV1::Binding(
                    "continuation aggregate bounds",
                ));
            }
            let mut contributes = false;
            for row in &source.rows {
                contributes |= !historical.contains(&row.member);
                if let Some(previous) = rows.get(&row.member) {
                    if previous != row {
                        return Err(SharedRidgeCellErrorV1::Binding("conflicting Decision row"));
                    }
                } else {
                    rows.insert(row.member.clone(), row.clone());
                }
            }
            // Retain every batch source that supplies a new member relative to
            // the parent, even if another batch wrapper supplied it as well.
            // This conservative union is independent of batch order.
            if contributes {
                sources.insert(source.row_sources.digest(), source.clone());
            }
            observed.push(source);
        }
        let delta: Vec<_> = rows
            .values()
            .filter(|row| !historical.contains(&row.member))
            .map(AuthenticatedRidgeRowV1::training_row)
            .collect();
        let outcome = if delta.is_empty() {
            SharedRidgeContinuationOutcomeV2::NoUpdate
        } else {
            // This is the moving-prior input contract, not cumulative ridge.
            // No learner or update owner is invoked, and V1 fit remains closed
            // to this type and to trained parents.
            let mut contract = parent.source.profile.contract()?;
            contract.generation = parent.head.generation();
            contract.prior_digest =
                ridge_prior_digest_v1(&parent.head, parent.source.profile.action_ids())?;
            let statistics = HeadStatisticsV1::from_rows(contract, &delta)?;
            let (delta_snapshot_digest, _) = statistics.snapshot_binding()?;
            let mut dependencies: BTreeSet<_> =
                parent.source_dataset_digests().iter().copied().collect();
            for source in sources.values() {
                dependencies.extend(source.row_sources.source_dataset_digests());
            }
            dependencies.insert(delta_snapshot_digest);
            if dependencies.len() > MAX_SOURCES {
                return Err(SharedRidgeCellErrorV1::Binding(
                    "continuation 64-source union",
                ));
            }
            let row_index_digest = row_index_digest(parent, &rows);
            let mut closure_bytes = Vec::new();
            for source in sources.keys().chain(dependencies.iter()) {
                closure_bytes.extend_from_slice(source.as_array());
            }
            let closure_digest = Digest32::of_parts(&[
                b"hepta.shared-ridge.source-closure.preview.v2",
                parent.manifest.manifest_digest.as_array(),
                row_index_digest.as_array(),
                delta_snapshot_digest.as_array(),
                &(sources.len() as u64).to_be_bytes(),
                &(dependencies.len() as u64).to_be_bytes(),
                &closure_bytes,
            ]);
            let summary = SharedRidgeContinuationSummaryV2 {
                parent_artifact_id: parent.artifact_id().clone(),
                parent_manifest_digest: parent.manifest.manifest_digest,
                parent_head_digest: parent.head_digest(),
                historical_rows: historical.len(),
                new_rows: delta.len(),
                total_rows: rows.len(),
                retained_sources: sources.len(),
                source_dataset_digests: dependencies.into_iter().collect(),
                row_index_digest,
                closure_digest,
                delta_snapshot_digest,
            };
            SharedRidgeContinuationOutcomeV2::Prepared(Box::new(
                PreparedSharedRidgeContinuationV2 {
                    summary,
                    closure: Some(RidgeSourceClosureV2 {
                        sources,
                        rows,
                        statistics,
                    }),
                },
            ))
        };
        for source in &observed {
            self.revalidate_ridge_source(source, ledger, now).await?;
        }
        self.check_ridge_parent_current(parent, &mut loaded, ledger, owner, now)
            .await?;
        parent.loaded = Some(loaded);
        Ok(outcome)
    }

    /// Refresh every retained dependency, including the published parent's
    /// original grant. A newer wrapper cannot replace a revoked old dependency.
    pub async fn revalidate_ridge_continuation_sources_v2(
        &self,
        prepared: &mut PreparedSharedRidgeContinuationV2,
        parent: &mut CurrentPublishedRidgeParent,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<(), SharedRidgeCellErrorV1> {
        let closure = prepared
            .closure
            .take()
            .ok_or(SharedRidgeCellErrorV1::Binding(
                "continuation sources closed",
            ))?;
        let mut loaded = parent
            .loaded
            .take()
            .ok_or(SharedRidgeCellErrorV1::Binding("published parent closed"))?;
        let summary = &prepared.summary;
        if &summary.parent_artifact_id != parent.artifact_id()
            || summary.parent_manifest_digest != parent.manifest.manifest_digest
            || summary.parent_head_digest != parent.head_digest()
            || summary.row_index_digest != row_index_digest(parent, &closure.rows)
            || summary.delta_snapshot_digest != closure.statistics.snapshot_binding()?.0
        {
            return Err(SharedRidgeCellErrorV1::Binding("continuation parent/index"));
        }
        self.check_ridge_parent_current(parent, &mut loaded, ledger, owner, now)
            .await?;
        for source in closure.sources.values() {
            self.revalidate_ridge_source(source, ledger, now).await?;
        }
        self.check_ridge_parent_current(parent, &mut loaded, ledger, owner, now)
            .await?;
        parent.loaded = Some(loaded);
        prepared.closure = Some(closure);
        Ok(())
    }
}

fn row_index_digest(
    parent: &CurrentPublishedRidgeParent,
    rows: &BTreeMap<RidgeRowInstanceKeyV2, AuthenticatedRidgeRowV1>,
) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(&(rows.len() as u64).to_be_bytes());
    for row in rows.values() {
        let record = row.member.record_id.as_str().as_bytes();
        bytes.extend_from_slice(&(record.len() as u64).to_be_bytes());
        bytes.extend_from_slice(record);
        bytes.extend_from_slice(row.member.event_digest.as_array());
        bytes.extend_from_slice(row.sample_id.as_array());
        for values in [&row.features_q24, &row.targets_q24] {
            bytes.extend_from_slice(&(values.len() as u64).to_be_bytes());
            for value in values {
                bytes.extend_from_slice(&value.to_be_bytes());
            }
        }
    }
    Digest32::of_parts(&[
        b"hepta.shared-ridge.authenticated-row-index.v2",
        parent.ledger.digest().as_array(),
        parent.principal.as_array(),
        parent.source.profile.feature_schema_digest().as_array(),
        parent.source.profile.action_schema_digest().as_array(),
        parent
            .source
            .original
            .consumer()
            .agent_id()
            .as_str()
            .as_bytes(),
        parent
            .source
            .original
            .consumer()
            .workspace_sha256()
            .as_str()
            .as_bytes(),
        &(parent.source.profile.cell_id().as_str().len() as u64).to_be_bytes(),
        parent.source.profile.cell_id().as_str().as_bytes(),
        &bytes,
    ])
}

pub use fixed_anchor::PreparedRidgeG4InputV1;
pub use fixed_anchor::RidgeG4InputOriginV1;
pub use fixed_anchor::RidgeG4InputSummaryV1;

pub use fixed_anchor::LoadedSharedRidgeReadoutCandidateV4;
pub use fixed_anchor::RestoredSharedRidgeReadoutV4;
pub use fixed_anchor::RidgeReadoutRestoreFilesV4;
pub use fixed_anchor::SharedRidgeReadoutRestoreIdentityV4;
pub use fixed_anchor::SharedRidgeReadoutRestoreRecordV4;
pub use fixed_anchor::decode_shared_ridge_readout_restore_v4;
pub use fixed_anchor::encode_shared_ridge_readout_restore_v4;
pub use fixed_anchor::read_shared_ridge_readout_restore_v4;
pub use fixed_anchor::write_shared_ridge_readout_restore_v4;
