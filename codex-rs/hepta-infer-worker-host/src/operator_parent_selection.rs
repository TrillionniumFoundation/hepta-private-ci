//! Explicit parent selection from actual original owners, never a JSON capability.
use super::operator_action_sample::OperatorResult;
use super::operator_artifact_cli::ArtifactCommandContextV1;
use super::operator_artifact_cli::ArtifactCommandV1;
use super::operator_artifact_cli::write_value;
use super::operator_artifact_owner::OperatorArtifactOwnerV1;
use super::operator_artifact_record::PublicationRecordV1;
use super::operator_original_training::OriginalOperatorTrainingV1;
use super::operator_runtime_config::OperatorConfigV1;
use codex_hepta_agentd::CalibratedCellActivationProfileV1;
use codex_hepta_agentd::CellHeadCurrentReplayRequestV1;
use codex_hepta_agentd::CellHeadMemoryReplayEntryV1;
use codex_hepta_agentd::CellHeadParentReadAttemptV1;
use codex_hepta_agentd::CellHeadParentReadRequestV1;
use codex_hepta_agentd::CellHeadPublicationErrorV1;
use codex_hepta_agentd::CellHeadPublicationSourceV1;
use codex_hepta_agentd::CompletedCellHeadPublicationV1;
use codex_hepta_agentd::CurrentCellHeadParentV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use serde_json::json;
use std::path::Path;
use std::path::PathBuf;

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct OperatorParentSelectionV1 {
    pub original_run_root: PathBuf,
    pub expected_original_config_sha256: String,
    pub expected_parent_sha256: String,
    pub expected_publication_record_sha256: String,
    pub required_current_head: String,
    pub selected_artifact_id: String,
    pub selected_cell_id: String,
    pub selected_generation: u64,
}
impl OperatorParentSelectionV1 {
    fn command(&self, output_root: &Path, work: Digest32) -> ArtifactCommandV1 {
        ArtifactCommandV1 {
            schema: "hepta.operator.read-current-parent.v1".into(),
            original_run_root: self.original_run_root.clone(),
            output_root: output_root.into(),
            expected_original_config_sha256: self.expected_original_config_sha256.clone(),
            expected_candidate_sha256: self.expected_parent_sha256.clone(),
            training_code_sha256: None,
            runtime_tuple_sha256: None,
            device_profile_sha256: None,
            expected_publication_record_sha256: Some(
                self.expected_publication_record_sha256.clone(),
            ),
            required_current_head: Some(self.required_current_head.clone()),
            selected_artifact_id: Some(self.selected_artifact_id.clone()),
            selected_cell_id: Some(self.selected_cell_id.clone()),
            selected_generation: Some(self.selected_generation),
            successor_work_sha256: Some(work.to_string()),
        }
    }
    pub(crate) fn current_pin(&self) -> OperatorResult<Digest32> {
        super::operator_artifact_cli::pin(Some(&self.required_current_head))
    }
}
/// Descriptive copies from a checked callback. Later fit still needs a live join.
#[derive(Debug)]
pub(crate) struct OperatorParentSnapshotV1 {
    pub artifact: CellHeadArtifactV1,
    pub binding: CellActionHeadBindingV1,
    pub producer_id: StableId,
}
pub(crate) struct BorrowedOperatorParentV1<'a> {
    pub context: &'a ArtifactCommandContextV1,
    pub record: &'a PublicationRecordV1,
    pub artifact: &'a mut OperatorArtifactOwnerV1,
    journal: &'a mut codex_hepta_neuron::CellHeadSourceSetTrainingJournalV1<
        codex_hepta_neuron::FileAnchorWitnessStore,
    >,
    request: &'a codex_hepta_neuron::CellUpdateRequestV1,
    candidate: &'a CellHeadArtifactV1,
    pub clock: &'a dyn codex_hepta_contracts::AuthorityClock,
}
pub(crate) struct SelectedOperatorParentV1 {
    pub context: ArtifactCommandContextV1,
    pub selection: OperatorParentSelectionV1,
    pub training: OriginalOperatorTrainingV1,
    pub artifact: OperatorArtifactOwnerV1,
    pub record: PublicationRecordV1,
}
impl SelectedOperatorParentV1 {
    pub(crate) async fn open(
        selection: &OperatorParentSelectionV1,
        output: &Path,
        work: Digest32,
    ) -> OperatorResult<Self> {
        if work.is_zero() {
            return Err("missing frozen successor work".into());
        }
        let command = selection.command(output, work);
        let context = ArtifactCommandContextV1::open(&command, &serde_json::to_vec(&command)?)?;
        let record_bytes = context
            .data
            .read_file("original-publication.json", 1_048_576)?;
        if Digest32::of_bytes(&record_bytes)
            != selection.expected_publication_record_sha256.parse()?
        {
            return Err("selected original publication descriptor differs".into());
        }
        let record: PublicationRecordV1 = serde_json::from_slice(&record_bytes)?;
        let training = OriginalOperatorTrainingV1::open(
            &context.config,
            &context.original,
            &context.data,
            &context.custody,
            context.candidate_digest,
        )
        .await?;
        let manifest = record.manifest.decode()?.manifest;
        if record.original_config_sha256 != context.config_digest.to_string()
            || record.original_candidate_sha256 != context.candidate_digest.to_string()
            || manifest.artifact_id.as_str() != selection.selected_artifact_id
            || training.candidate.head().cell_id().as_str() != selection.selected_cell_id
            || training.candidate.head().generation().get() != selection.selected_generation
        {
            training.owners.close().await;
            return Err("explicit selected parent identity differs".into());
        }
        let artifact = OperatorArtifactOwnerV1::reopen(
            &context.data,
            &context.custody,
            context.config_digest,
            training.clock.now_unix_ms()? / 1000,
        )?;
        if artifact.authority.producer_id != training.route.owners.training_owner_id.as_str()
            || manifest.producer_id != training.route.owners.training_owner_id
        {
            training.owners.close().await;
            return Err("original Artifact authority and strict training producer differ".into());
        }
        Ok(Self {
            context,
            selection: selection.clone(),
            training,
            artifact,
            record,
        })
    }
    pub(crate) fn require_successor(&self, next: &OperatorConfigV1) -> OperatorResult<()> {
        let old = &self.context.config;
        if next.control_id != old.control_id
            || next.agent_id != old.agent_id
            || next.workspace != old.workspace
            || next.cell_id != old.cell_id
            || next.run_id == old.run_id
            || CalibratedCellActivationProfileV1::new(next.profile()?)?.source_profile_digest()
                != CalibratedCellActivationProfileV1::new(old.profile()?)?.source_profile_digest()
        {
            return Err("continuation must retain actual control, consumer, cell and ordered source profile".into());
        }
        for new_root in [&next.run_root, &next.custody_root] {
            for old_root in [&old.run_root, &old.custody_root] {
                if new_root.starts_with(old_root) || old_root.starts_with(new_root) {
                    return Err("fresh continuation roots overlap original parent custody".into());
                }
            }
        }
        Ok(())
    }
    pub(crate) async fn actual_uses(&self) -> OperatorResult<Vec<SharedExperienceUseV1>> {
        Ok(self
            .training
            .owners
            .memory
            .read_current_replay_uses(
                &self.training.owners.consumer,
                &self.training.target,
                &self.training.policy_ids,
            )
            .await?)
    }
    pub(crate) fn parts<'a>(
        &'a mut self,
        uses: &'a [SharedExperienceUseV1],
    ) -> (
        CellHeadCurrentReplayRequestV1<'a>,
        BorrowedOperatorParentV1<'a>,
    ) {
        (
            CellHeadCurrentReplayRequestV1 {
                owner: &self.training.owners.memory,
                target: &self.training.target,
                rows: &self.training.rows,
                expected: uses,
            },
            BorrowedOperatorParentV1 {
                context: &self.context,
                record: &self.record,
                artifact: &mut self.artifact,
                journal: &mut self.training.journal,
                request: &self.training.route.request,
                candidate: &self.training.candidate,
                clock: self.training.clock.as_ref(),
            },
        )
    }
    pub(crate) async fn snapshot(
        &mut self,
        work: Digest32,
    ) -> OperatorResult<OperatorParentSnapshotV1> {
        let uses = self.actual_uses().await?;
        let producer = StableId::new(&self.artifact.authority.producer_id)?;
        let current_pin = self.selection.current_pin()?;
        let consumer = self.training.owners.consumer.clone();
        let (old, mut parent) = self.parts(&uses);
        let result = old
            .owner
            .with_replay(
                &consumer,
                old.target,
                old.rows,
                old.expected,
                SharedReplayConsumerBudgetV1 {
                    maximum_content_bytes: 4 * 1_048_576,
                    maximum_elapsed_micros: 10_000_000,
                },
                |entry| {
                    Ok::<_, CellHeadTrainingErrorV1>(parent.with_parent(
                        entry,
                        current_pin,
                        work,
                        "descriptive",
                        |current| OperatorParentSnapshotV1 {
                            artifact: current.artifact().clone(),
                            binding: current.binding().clone(),
                            producer_id: producer,
                        },
                    ))
                },
            )
            .await?;
        write_value(
            &parent.context.output,
            "descriptive-parent-boundary.json",
            &json!({
                "actual":format!("{:?}",result.outcome),"memory_postcheck":format!("{:?}",result.source_postcheck),
                "scope":"descriptive copy only; new fit must reenter actual original owners"
            }),
        )?;
        let attempt = result.outcome??;
        result.source_postcheck?;
        attempt.source_postcheck?;
        attempt.artifact_postcheck?;
        parent.artifact.check()?;
        Ok(attempt.outcome)
    }
    pub(crate) async fn close(self) {
        self.training.owners.close().await;
    }
}
impl BorrowedOperatorParentV1<'_> {
    pub(crate) fn with_parent<T>(
        &mut self,
        entry: &CellHeadMemoryReplayEntryV1<'_>,
        current_pin: Digest32,
        work: Digest32,
        label: &str,
        consume: impl FnOnce(CurrentCellHeadParentV1<'_>) -> T,
    ) -> Result<CellHeadParentReadAttemptV1<T>, CellHeadPublicationErrorV1> {
        let pins = super::operator_artifact_parent::pins(self.record).map_err(host_error)?;
        let original = self
            .record
            .decode(
                &self.artifact.authority,
                self.candidate
                    .to_bytes()
                    .map_err(|_| CellHeadPublicationErrorV1::Binding("parent bytes"))?,
            )
            .map_err(host_error)?;
        let selected = pins.artifact_id.clone();
        let mut source = CellHeadPublicationSourceV1 {
            journal: self.journal,
            request: self.request,
            replay: entry,
        };
        let completed = CompletedCellHeadPublicationV1::read_completed(&mut source, pins)?;
        let binding = completed.binding().clone();
        let published = completed.read_current_publication(
            &mut source,
            &self.artifact.owner,
            &original,
            current_pin,
            self.clock,
        )?;
        let (snapshot, payload) = self
            .artifact
            .files(
                &selected,
                self.context.candidate_digest,
                self.clock.now_unix_ms()? / 1000,
            )
            .map_err(host_error)?;
        let mut loaded = published.load_shadow(
            &mut source,
            &self.artifact.owner,
            snapshot,
            payload,
            self.clock,
        )?;
        loaded.with_current_parent(
            &mut source,
            &self.artifact.owner,
            self.clock,
            &CellHeadParentReadRequestV1 {
                artifact_digest: self.context.candidate_digest,
                binding_digest: binding.binding_digest,
                successor_work_digest: work,
            },
            |admission| {
                write_value(
                    &self.context.output,
                    &format!("{label}-parent-admission.json"),
                    &json!({
                        "admission":format!("{admission:?}"),"fsync_before_callback":true
                    }),
                )
                .map_err(host_error)
            },
            consume,
        )
    }
}
fn host_error(error: Box<dyn std::error::Error + Send + Sync>) -> CellHeadPublicationErrorV1 {
    CellHeadPublicationErrorV1::HostIo(std::io::Error::other(error.to_string()))
}
