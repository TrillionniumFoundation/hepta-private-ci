//! Current original/g3/g4 source obligations, with a fixed g1 numerical anchor.
//! This child can move numerical state without exposing a loaded model capability.
use super::super::super::row_index_digest;
use super::FixedAnchorRidgeSnapshotV1;
use super::FixedAnchorRidgeStateV1;
use super::FixedAnchorStateInnerV1;
use super::MAX_ROWS;
use super::MAX_SOURCES;
use crate::AgentdSharedReplayHostV1;
use crate::CurrentPublishedRidgeParent;
use crate::DescendantRidgeReplayHostV2;
use crate::FixedAnchorRidgeTargetV3;
use crate::LoadedSharedRidgeReadoutCandidateV3;
use crate::RegisteredRidgeReadoutVersionV1;
use crate::SharedRidgeCellErrorV1 as Error;
use crate::SharedRidgeSourceBatchV2;
use crate::shared_ridge_rows::compile_rows;
use crate::verify_decision_replay_bindings_v1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::sync::Arc;

/// Numerical input choice. Pending data is reread, never a copied runtime owner.
pub enum RidgeG4InputOriginV1 {
    CurrentG3Members,
    Pending(Box<FixedAnchorRidgeStateV1>),
}

/// Historical metadata; neither a grant nor a runtime checkpoint.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RidgeG4InputSummaryV1 {
    pub target_digest: Digest32,
    pub inherited_g3_training_closure: Digest32,
    pub original_member_index_digest: Digest32,
    pub numerical_snapshot_digest: Digest32,
    pub training_closure_frontier: Digest32,
    pub member_count: usize,
    pub additional_members_vs_g3: usize,
    pub new_authorization_count: usize,
    pub source_dataset_digests: Vec<Digest32>,
}
struct G4SourceInner {
    memory: Arc<CognitiveStore>,
    original: FixedAnchorRidgeStateV1,
    batches: Vec<SharedRidgeSourceBatchV2>,
}

/// Current admission at capture time only. Revalidation errors close this input.
/// No g4 numerical fit, publication or runtime installation occurs here.
pub struct PreparedRidgeG4InputV1 {
    version: RegisteredRidgeReadoutVersionV1,
    evidence: CurrentG4SourceEvidenceV1,
}

/// Current source reconstruction, never an installed model or a captured epoch.
/// This private type also serves cold restoration without inventing a Version.
pub(crate) struct CurrentG4SourceEvidenceV1 {
    summary: RidgeG4InputSummaryV1,
    target: FixedAnchorRidgeTargetV3,
    inner: Option<G4SourceInner>,
}
impl PreparedRidgeG4InputV1 {
    pub fn summary(&self) -> &RidgeG4InputSummaryV1 {
        &self.evidence.summary
    }
    pub fn snapshot(&self) -> Result<&FixedAnchorRidgeSnapshotV1, Error> {
        self.evidence.snapshot()
    }
    /// Transfer numerical members only. Every later use must recheck owners.
    pub fn into_fixed_anchor_state(self) -> Result<FixedAnchorRidgeStateV1, Error> {
        self.evidence.into_fixed_anchor_state()
    }
    pub(crate) fn take_revalidation(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        memory: &Arc<CognitiveStore>,
    ) -> Result<(FixedAnchorRidgeTargetV3, Box<FixedAnchorRidgeStateV1>, Vec<SharedRidgeSourceBatchV2>), Error> {
        // Consume before any binding check, including a stale epoch.
        let claims = self.evidence.take_reconstruction(memory)?;
        if &self.version != expected {
            return Err(Error::Binding("g4 request epoch/Memory"));
        }
        Ok(claims)
    }
    pub(crate) fn retained_g4_claims(&self) -> Result<(Vec<u8>, Vec<SharedRidgeSourceBatchV2>), Error> {
        self.evidence.retained_claims()
    }
    #[allow(clippy::too_many_arguments, reason = "actual g3 and independently authorized inputs")]
    pub(crate) async fn collect(
        model: &mut LoadedSharedRidgeReadoutCandidateV3,
        host: &DescendantRidgeReplayHostV2,
        version: &RegisteredRidgeReadoutVersionV1,
        target: &FixedAnchorRidgeTargetV3,
        origin: RidgeG4InputOriginV1,
        new_original: &[SharedRidgeSourceBatchV2],
        g4_batches: &[SharedRidgeSourceBatchV2],
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<Self, Error> {
        let evidence = CurrentG4SourceEvidenceV1::collect(
            model, host, target, origin, new_original, g4_batches, ledger, owner, now,
        ).await?;
        Ok(Self { version: version.clone(), evidence })
    }
}
impl CurrentG4SourceEvidenceV1 {
    fn snapshot(&self) -> Result<&FixedAnchorRidgeSnapshotV1, Error> {
        self.inner.as_ref().ok_or(Error::Binding("g4 input closed"))?.original.snapshot()
    }
    fn into_fixed_anchor_state(mut self) -> Result<FixedAnchorRidgeStateV1, Error> {
        Ok(self.inner.take().ok_or(Error::Binding("g4 input closed"))?.original)
    }
    fn take_reconstruction(
        &mut self, memory: &Arc<CognitiveStore>,
    ) -> Result<(FixedAnchorRidgeTargetV3, Box<FixedAnchorRidgeStateV1>, Vec<SharedRidgeSourceBatchV2>), Error> {
        let previous = self.inner.take().ok_or(Error::Binding("g4 input closed"))?;
        if !Arc::ptr_eq(&previous.memory, memory) {
            return Err(Error::Binding("g4 request epoch/Memory"));
        }
        Ok((
            self.target.clone(),
            Box::new(previous.original),
            previous.batches,
        ))
    }
    fn retained_claims(&self) -> Result<(Vec<u8>, Vec<SharedRidgeSourceBatchV2>), Error> {
        let inner = self.inner.as_ref().ok_or(Error::Binding("g4 input closed"))?;
        let original = inner.original.inner.as_ref().ok_or(Error::Binding("fixed-anchor state closed"))?;
        Ok((super::super::codec::encode(original)?, inner.batches.clone()))
    }
    #[allow(clippy::too_many_arguments, reason = "actual g3 and separately authorized numerical inputs")]
    pub(crate) async fn collect(
        model: &mut LoadedSharedRidgeReadoutCandidateV3,
        host: &DescendantRidgeReplayHostV2,
        target: &FixedAnchorRidgeTargetV3,
        origin: RidgeG4InputOriginV1,
        new_original: &[SharedRidgeSourceBatchV2],
        g4_batches: &[SharedRidgeSourceBatchV2],
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<Self, Error> {
        let inherited = model
            .prepared
            .inner
            .as_ref()
            .ok_or(Error::Binding("g3 input closed"))?;
        if !Arc::ptr_eq(&inherited.memory_owner, host.original.ridge_memory_owner()) {
            return Err(Error::Binding("g4 inherited Memory"));
        }
        let base = &inherited.original;
        let previous = match origin {
            RidgeG4InputOriginV1::CurrentG3Members => FixedAnchorStateInnerV1 {
                snapshot: base.snapshot.clone(),
                rows: base.rows.clone(),
                batches: base.batches.clone(),
            },
            RidgeG4InputOriginV1::Pending(mut state) => state
                .inner
                .take()
                .ok_or(Error::Binding("fixed-anchor state closed"))?,
        };
        let parent = model
            .parent
            .as_mut()
            .ok_or(Error::Binding("g3 parent closed"))?;
        if previous.snapshot.parent_artifact_id != base.snapshot.parent_artifact_id
            || previous.snapshot.parent_manifest_digest != base.snapshot.parent_manifest_digest
            || previous.snapshot.parent_head_digest != base.snapshot.parent_head_digest
            || previous.snapshot.anchor != base.snapshot.anchor
            || previous.snapshot.member_index_digest != row_index_digest(parent, &previous.rows)
            || base
                .rows
                .iter()
                .any(|(key, row)| previous.rows.get(key) != Some(row))
        {
            return Err(Error::Binding("g4 inherited original members"));
        }
        // Retained declarations across all layers, including overlap. Each
        // actual compiler separately enforces its one-MiB source bound.
        let groups: [&[SharedRidgeSourceBatchV2]; 5] = [
            &base.batches,
            &inherited.batches,
            &previous.batches,
            new_original,
            g4_batches,
        ];
        let count = groups
            .iter()
            .try_fold(2_usize, |n, group| n.checked_add(group.len()));
        if g4_batches.is_empty() || count.is_none_or(|n| n > MAX_SOURCES) {
            return Err(Error::Binding("g4 total source requests"));
        }
        let mut record_count = 2 * parent.source.dataset.snapshot.source_record_digests.len();
        for batch in groups.into_iter().flatten() {
            if !(1..=4096).contains(&batch.relations.len())
                || !(1..=4096).contains(&batch.dataset.snapshot.source_record_digests.len())
            {
                return Err(Error::Binding("g4 source record/relation bound"));
            }
            record_count = record_count
                .checked_add(batch.dataset.snapshot.source_record_digests.len())
                .ok_or(Error::Binding("g4 total record bound"))?;
            if record_count > MAX_ROWS {
                return Err(Error::Binding("g4 total record bound"));
            }
        }
        let inherited_count = base.rows.len();
        let inherited_frontier = model.prepared.summary.training_closure_frontier;
        let mut dependencies: BTreeSet<_> = model
            .loaded
            .as_ref()
            .ok_or(Error::Binding("g3 model closed"))?
            .manifest()
            .manifest
            .source_dataset_digests
            .iter()
            .copied()
            .collect();
        let mut state = FixedAnchorRidgeStateV1 {
            inner: Some(previous),
        };
        host.original
            .extend_fixed_anchor_ridge_state_v1(
                &mut state,
                parent,
                ledger,
                owner,
                new_original,
                now,
            )
            .await?;
        let g4_host = host
            .original
            .ridge_host_with_scope(target.parameter_scope().to_owned())?;
        let before = authorized(&g4_host, target, parent, &state, g4_batches, ledger, now).await?;
        host.original
            .extend_fixed_anchor_ridge_state_v1(&mut state, parent, ledger, owner, &[], now)
            .await?;
        let after = authorized(&g4_host, target, parent, &state, g4_batches, ledger, now).await?;
        if after != before {
            return Err(Error::Binding("g4 current grant changed"));
        }
        let snapshot = state.snapshot()?;
        dependencies.extend(snapshot.source_dataset_digests.iter().copied());
        dependencies.extend(before.dependencies);
        if dependencies.len() > MAX_SOURCES {
            return Err(Error::Binding("g4 inherited 64-source union"));
        }
        let numerical_snapshot_digest = snapshot.statistics.snapshot_binding()?.0;
        let mut closure = Vec::new();
        for values in [
            &snapshot.source_entry_digests,
            &before.entries.iter().copied().collect::<Vec<_>>(),
            &dependencies.iter().copied().collect::<Vec<_>>(),
        ] {
            closure.extend_from_slice(&(values.len() as u64).to_be_bytes());
            for value in values {
                closure.extend_from_slice(value.as_array());
            }
        }
        let summary = RidgeG4InputSummaryV1 {
            target_digest: target.digest(),
            inherited_g3_training_closure: inherited_frontier,
            original_member_index_digest: snapshot.member_index_digest,
            numerical_snapshot_digest,
            training_closure_frontier: Digest32::of_parts(&[
                b"hepta.shared-ridge.original-g3-g4-source-closure.v1",
                target.digest().as_array(),
                inherited_frontier.as_array(),
                snapshot.member_index_digest.as_array(),
                numerical_snapshot_digest.as_array(),
                &closure,
            ]),
            member_count: snapshot.members.len(),
            additional_members_vs_g3: snapshot.members.len() - inherited_count,
            new_authorization_count: before.entries.len(),
            source_dataset_digests: dependencies.into_iter().collect(),
        };
        Ok(Self {
            summary,
            target: target.clone(),
            inner: Some(G4SourceInner {
                memory: Arc::clone(host.original.ridge_memory_owner()),
                original: state,
                batches: g4_batches.to_vec(),
            }),
        })
    }
}

#[derive(PartialEq)]
struct Observed {
    uses: Vec<SharedExperienceUseV1>,
    entries: BTreeSet<Digest32>,
    dependencies: BTreeSet<Digest32>,
}

#[tracing::instrument(name = "hepta.ridge.g4.authorized_sources", skip_all)]
async fn authorized(
    host: &AgentdSharedReplayHostV1,
    target: &FixedAnchorRidgeTargetV3,
    parent: &CurrentPublishedRidgeParent,
    state: &FixedAnchorRidgeStateV1,
    batches: &[SharedRidgeSourceBatchV2],
    ledger: &LedgerWriter,
    now: u64,
) -> Result<Observed, Error> {
    let original = state
        .inner
        .as_ref()
        .ok_or(Error::Binding("g4 input closed"))?;
    let mut rows = BTreeMap::new();
    let mut observed = Observed {
        uses: Vec::new(),
        entries: BTreeSet::new(),
        dependencies: BTreeSet::new(),
    };
    for batch in batches {
        let current = host.read_source(&batch.policy_id).await?;
        let SharedExperiencePurposeV1::Replay {
            parameter_scope, ..
        } = current.purpose()
        else {
            return Err(Error::Binding("g4 Replay purpose"));
        };
        if parameter_scope != target.parameter_scope()
            || current.consumer() != parent.source.original.consumer()
            || current.memory().content.len() > 1 << 20
        {
            return Err(Error::Binding("g4 exact Replay target"));
        }
        let records = ledger.read_dataset_records(&batch.dataset, now)?;
        let relation = verify_decision_replay_bindings_v1(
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
            relation,
        )?;
        for row in compiled.rows {
            if let Some(old) = rows.get(&row.member)
                && old != &row
            {
                return Err(Error::Binding("conflicting g4 Decision row"));
            }
            rows.insert(row.member.clone(), row);
        }
        observed.entries.insert(compiled.row_sources.digest());
        observed
            .dependencies
            .extend(compiled.row_sources.source_dataset_digests());
        observed.uses.push(current);
    }
    if rows != original.rows {
        return Err(Error::Binding("g4 exact member coverage"));
    }
    let numerical: Vec<_> = rows
        .values()
        .map(crate::shared_ridge_rows::AuthenticatedRidgeRowV1::training_row)
        .collect();
    if HeadStatisticsV1::from_rows(parent.source.profile.contract()?, &numerical)?
        != original.snapshot.statistics
    {
        return Err(Error::Binding("g4 fixed-anchor moments"));
    }
    Ok(observed)
}

#[path = "shared_ridge_readout_g4_cold.rs"]
mod cold_v4;
#[path = "shared_ridge_readout_g4_restore.rs"]
mod restore_v4;
pub use cold_v4::LoadedSharedRidgeReadoutCandidateV4;
pub use restore_v4::RestoredSharedRidgeReadoutV4;
pub use restore_v4::RidgeReadoutRestoreFilesV4;
pub use restore_v4::SharedRidgeReadoutRestoreIdentityV4;
pub use restore_v4::SharedRidgeReadoutRestoreRecordV4;
pub use restore_v4::decode_shared_ridge_readout_restore_v4;
pub use restore_v4::encode_shared_ridge_readout_restore_v4;
pub use restore_v4::read_shared_ridge_readout_restore_v4;
pub use restore_v4::write_shared_ridge_readout_restore_v4;
