//! Narrow owner-derived full-mean table updates. No SparseConfig or NDU credit.
//! A Replay grant must opt into the exact canonical full-table parameter scope.

use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TerminalCellFitWorkV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::AgentdSharedReplayHostV1;
use super::PublishedSharedTerminalModelV1;
use super::SharedTerminalCandidateV1;
use super::SharedTerminalCellError as Error;
use crate::SharedTerminalProcessWorkV2;
use crate::SharedTerminalRuntimeModelV1;
use crate::shared_terminal_clock::SharedTerminalClockV1;
use crate::shared_terminal_publication::SharedTerminalPublicationErrorV1;

/// Pure-data naming for the Memory owner's explicit grant. Computing a name
/// grants nothing; the actual source and its signed relations are revalidated.
pub fn terminal_table_full_mean_scope_v2(
    sensor: &StableId, actions: &[StableId],
) -> Result<String, Error> {
    if !(1..=128).contains(&actions.len()) { return Err(Error::Binding("table action bounds")); }
    let mut actions = actions.to_vec();
    actions.sort();
    if actions.windows(2).any(|pair| pair[0] == pair[1]) {
        return Err(Error::Binding("table duplicate action"));
    }
    let mut bytes = b"hepta.terminal-table.full-mean-mask.v2\0".to_vec();
    for id in std::iter::once(sensor).chain(actions.iter()) {
        bytes.extend_from_slice(&(id.as_str().len() as u64).to_be_bytes());
        bytes.extend_from_slice(id.as_str().as_bytes());
    }
    Ok(format!("terminal-table.full-mean.v2:{}", Digest32::of_bytes(&bytes)))
}

#[derive(Clone)]
pub(crate) struct TerminalTableBaseV2 {
    candidate: SharedTerminalCandidateV1,
    manifest_digest: Digest32,
}

impl TerminalTableBaseV2 {
    pub(crate) fn policy_id(&self) -> &Sha256Digest { self.candidate.source.policy_id() }

    pub(crate) fn require_profile(&self, profile: &TerminalCellProfileV1) -> Result<(), Error> {
        let old = &self.candidate.artifact;
        let first = old.cells.first().ok_or(Error::Binding("empty base table"))?;
        let actions: Vec<_> = old.cells.iter().map(|cell| cell.action_id.clone()).collect();
        let expected_scope = terminal_table_full_mean_scope_v2(&first.sensor_id, &actions)?;
        let SharedExperiencePurposeV1::Replay { parameter_scope, .. } = self.candidate.source.purpose()
            else { return Err(Error::Binding("table Replay purpose")); };
        let mut requested_actions = profile.action_ids.clone();
        requested_actions.sort();
        if parameter_scope != &expected_scope
            || old.cells.iter().any(|cell| cell.sensor_id != first.sensor_id)
            || requested_actions != actions
            || profile.sensor_id != first.sensor_id
            || profile.objective_digest != old.objective_digest
            || profile.run_snapshot_digest != old.sensor_core_digest
            || profile.producer_id != old.producer_id
            || profile.artifact_id == old.artifact_id
            || old.generation.get().checked_add(1) != Some(profile.generation.get())
        {
            return Err(Error::Binding("owner table scope or next generation"));
        }
        Ok(())
    }

    pub(crate) fn same_current_base(&self, current: &Self) -> bool {
        self.manifest_digest == current.manifest_digest
            && self.candidate.artifact == current.candidate.artifact
            && self.candidate.source_use_digest() == current.candidate.source_use_digest()
    }
}

/// Owner-derived metadata, not a signature or permission token. The mask names
/// all mean_target cells; diagnostics, sample counts and evidence are not weights.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TerminalTableUpdateBindingV2 {
    base_artifact_id: StableId,
    base_artifact_digest: Digest32,
    base_manifest_digest: Digest32,
    from_generation: Generation,
    candidate_generation: Generation,
    dataset: DatasetSnapshotReceiptV3,
    freeze_plan: DatasetFreezePlanV2,
    freeze_evidence: SignedLearningEvidenceV1,
    full_mean_mask: Vec<(StableId, StableId)>,
    changed_means: Vec<(StableId, StableId)>,
    supervision_digest: Digest32,
    digest: Digest32,
}

impl TerminalTableUpdateBindingV2 {
    pub fn base_artifact_id(&self) -> &StableId { &self.base_artifact_id }
    pub fn base_artifact_digest(&self) -> Digest32 { self.base_artifact_digest }
    pub fn base_manifest_digest(&self) -> Digest32 { self.base_manifest_digest }
    pub fn from_generation(&self) -> Generation { self.from_generation }
    pub fn candidate_generation(&self) -> Generation { self.candidate_generation }
    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 { &self.dataset }
    pub fn freeze_evidence(&self) -> &SignedLearningEvidenceV1 { &self.freeze_evidence }
    pub(crate) fn revalidate_freeze(&self, owner: &LedgerWriter, now: u64) -> Result<(), Error> {
        if owner.freeze_dataset(self.freeze_plan.clone(), &self.freeze_evidence, now)? != self.dataset {
            return Err(Error::Binding("owner update signed freeze changed"));
        }
        Ok(())
    }
    pub fn full_mean_mask(&self) -> &[(StableId, StableId)] { &self.full_mean_mask }
    pub fn changed_means(&self) -> &[(StableId, StableId)] { &self.changed_means }
    pub fn supervision_digest(&self) -> Digest32 { self.supervision_digest }
    pub fn digest(&self) -> Digest32 { self.digest }
}

#[derive(Clone)]
pub struct TerminalTableUpdateCandidateV2 {
    candidate: SharedTerminalCandidateV1,
    base: TerminalTableBaseV2,
    base_handle: SharedTerminalRuntimeModelV1,
    binding: TerminalTableUpdateBindingV2,
}

impl std::fmt::Debug for TerminalTableUpdateCandidateV2 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("TerminalTableUpdateCandidateV2")
            .field("binding", &self.binding).field("artifact", &self.candidate.artifact).finish()
    }
}

impl TerminalTableUpdateCandidateV2 {
    pub fn artifact(&self) -> &TabularOperatorArtifactV1 { &self.candidate.artifact }
    pub fn binding(&self) -> &TerminalTableUpdateBindingV2 { &self.binding }
    pub fn source_use_digest(&self) -> Digest32 { self.candidate.source_use_digest() }
    pub(crate) fn base_handle(&self) -> &SharedTerminalRuntimeModelV1 { &self.base_handle }
    pub(crate) fn matches_base(&self, current: &TerminalTableBaseV2) -> bool {
        self.base.same_current_base(current)
    }

    pub(crate) fn from_owner_fit(
        base: TerminalTableBaseV2,
        base_handle: SharedTerminalRuntimeModelV1,
        candidate: SharedTerminalCandidateV1,
        fit_work: &TerminalCellFitWorkV1,
        fit_process: &SharedTerminalProcessWorkV2,
        update_process: &SharedTerminalProcessWorkV2,
        freeze: (DatasetFreezePlanV2, SignedLearningEvidenceV1),
    ) -> Result<Self, Error> {
        let (freeze_plan, freeze_evidence) = freeze;
        let old = &base.candidate.artifact;
        let new = &candidate.artifact;
        let previous = &base.candidate.dataset.snapshot;
        let dataset = &candidate.dataset;
        let completed = fit_work.completed_sample_units()
            .checked_add(fit_work.completed_cell_units());
        if old.cells.len() != new.cells.len()
            || old.training_profile_digest != new.training_profile_digest
            || old.objective_digest != new.objective_digest
            || old.sensor_core_digest != new.sensor_core_digest
            || old.producer_id != new.producer_id
            || old.artifact_id == new.artifact_id
            || old.generation.get().checked_add(1) != Some(new.generation.get())
            || old.authority != AuthorityPosture::DENY_ALL
            || new.authority != AuthorityPosture::DENY_ALL
            || base.candidate.source != candidate.source
            || dataset.snapshot.eligible_frontier < previous.eligible_frontier
            || dataset.snapshot.outcome_watermark < previous.outcome_watermark
            || fit_work.artifact_id() != &new.artifact_id
            || fit_work.dataset_digest() != new.dataset_digest
            || fit_work.generation() != new.generation
            || completed.is_none() || completed != fit_work.required_units()
            || fit_work.completed_cell_units() != new.cells.len() as u64
        { return Err(Error::Binding("owner update identity or completed work")); }
        let mut full_mean_mask = Vec::new();
        let mut changed_means = Vec::new();
        let mut supervision = b"hepta.terminal-table.owner-mean-supervision.v2\0".to_vec();
        supervision.extend_from_slice(new.training_profile_digest.as_array());
        supervision.extend_from_slice(new.dataset_digest.as_array());
        let mut samples = 0_u64;
        for (old, new) in old.cells.iter().zip(&new.cells) {
            if old.sensor_id != new.sensor_id || old.action_id != new.action_id {
                return Err(Error::Binding("owner update cell mask"));
            }
            let key = (new.sensor_id.clone(), new.action_id.clone());
            if old.mean_target != new.mean_target { changed_means.push(key.clone()); }
            full_mean_mask.push(key);
            samples = samples.checked_add(u64::from(new.sample_count))
                .ok_or(Error::Binding("owner update sample count"))?;
            supervision.extend_from_slice(&new.sample_count.to_be_bytes());
            supervision.extend_from_slice(new.evidence_digest.as_array());
        }
        if samples != fit_work.completed_sample_units() {
            return Err(Error::Binding("owner update sample work"));
        }
        let supervision_digest = Digest32::of_bytes(&supervision);
        let mut bytes = b"hepta.terminal-table.owner-update-binding.v2\0".to_vec();
        for digest in [
            base.manifest_digest, old.artifact_digest, old.dataset_digest,
            new.artifact_digest, new.dataset_digest, candidate.source_use_digest(),
            dataset.snapshot.ledger_head_digest, dataset.correction_cut_digest,
            dataset.revocation_cut_digest, dataset.inclusion_policy_digest, supervision_digest,
        ] { bytes.extend_from_slice(digest.as_array()); }
        for value in [
            old.generation.get(), new.generation.get(),
            previous.eligible_frontier, previous.outcome_watermark,
            dataset.snapshot.eligible_frontier, dataset.snapshot.outcome_watermark,
            fit_work.completed_sample_units(), fit_work.completed_cell_units(),
        ] { bytes.extend_from_slice(&value.to_be_bytes()); }
        bytes.extend_from_slice(&fit_work.elapsed().as_nanos().to_be_bytes());
        for work in [fit_process, update_process] {
            work.memory_admission().map_err(|_| Error::Binding("owner update process admission"))?;
            bytes.extend_from_slice(&work.budget().maximum_reported_process_peak_bytes().to_be_bytes());
            bytes.extend_from_slice(&work.observed_elapsed().as_nanos().to_be_bytes());
            for sample in [work.before(), work.after()] {
                bytes.extend_from_slice(sample.as_ref()
                    .map_err(|_| Error::Binding("owner update process observation"))?
                    .status_digest().as_array());
            }
        }
        bytes.extend_from_slice(Digest32::of_bytes(&freeze_evidence.signing_bytes()).as_array());
        bytes.extend_from_slice(&freeze_evidence.signature);
        let binding = TerminalTableUpdateBindingV2 {
            base_artifact_id: old.artifact_id.clone(), base_artifact_digest: old.artifact_digest,
            base_manifest_digest: base.manifest_digest, from_generation: old.generation,
            candidate_generation: new.generation, dataset: dataset.clone(), full_mean_mask,
            changed_means, supervision_digest, freeze_plan, freeze_evidence,
            digest: Digest32::of_bytes(&bytes),
        };
        Ok(Self { candidate, base, base_handle, binding })
    }

    /// Only the native owner can extract the candidate, after requiring this
    /// update's actual base and binding in the separately authorized publication.
    pub(crate) fn into_bound_publication(
        self, request: &LearningArtifactPublishRequestV1,
    ) -> Result<SharedTerminalCandidateV1, Error> {
        let value = &request.admission.validated_manifest.manifest;
        if value.predecessor_ids != [self.binding.base_artifact_id.clone()]
            || value.rollback_predecessor.as_ref() != Some(&self.binding.base_artifact_id)
            || !value.lineage_digests.contains(&self.binding.digest)
            || !value.lineage_digests.contains(&self.binding.base_manifest_digest)
        { return Err(Error::Binding("owner update publication lineage")); }
        Ok(self.candidate)
    }
}

impl AgentdSharedReplayHostV1 {
    pub(crate) async fn current_terminal_update_base<F>(
        &self, model: &mut PublishedSharedTerminalModelV1,
        owner: &LearningArtifactOwnerService, clock: SharedTerminalClockV1,
        mut check_ledger: F,
    ) -> Result<TerminalTableBaseV2, Error>
    where F: FnMut(&SharedTerminalCandidateV1, u64) -> Result<(), Error>,
    {
        let result = async {
            self.revalidate_with_ledger_check(&model.candidate, clock, &mut check_ledger).await?;
            let now = clock.now()?;
            let current = owner.current_registry_view(now)
                .map_err(SharedTerminalPublicationErrorV1::from)?;
            let manifest_digest = model.loaded.require_current_for_update(current, now)?;
            Ok(TerminalTableBaseV2 { candidate: model.candidate.clone(), manifest_digest })
        }.await;
        if result.is_err() { model.loaded.close(); }
        result
    }
}
