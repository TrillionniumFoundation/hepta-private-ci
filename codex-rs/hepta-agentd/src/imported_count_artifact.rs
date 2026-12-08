//! Complete research checkpoint material after actual admission and execution.
//! Preparing this material publishes nothing and confers no adoption authority.
use super::update::CapturedImportedCountAttemptV1;
use super::*;
use crate::EventMemoryProcessConfigV1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_types::Generation;

const PROFILE: &str = "hepta.native-imported-event-count-artifact.v1";
pub(crate) struct ImportedCountArtifactMaterialV1 {
    manifest: LearningArtifactManifestV2,
    payload: Vec<u8>,
    original_proof: Vec<u8>,
    dataset: Digest32,
    journal: PathBuf,
}
impl ImportedCountArtifactMaterialV1 {
    pub(crate) fn manifest(&self) -> &LearningArtifactManifestV2 {
        &self.manifest
    }
    pub(crate) fn payload(&self) -> &[u8] {
        &self.payload
    }
    pub(crate) fn original_proof(&self) -> &[u8] {
        &self.original_proof
    }
}

impl ImportedObservationOwnerV1 {
    pub(crate) async fn prepare_count_artifact(
        &self,
        captured: &CapturedImportedCountAttemptV1,
        dataset: &ImportedObservationDatasetV1,
        config: &EventMemoryProcessConfigV1,
        artifact_id: StableId,
        producer_id: StableId,
        budget: SharedReplayConsumerBudgetV1,
    ) -> ImportResult<ImportedCountArtifactMaterialV1> {
        for (name, result) in [
            ("model", &captured.model_postcheck),
            ("provenance", &captured.provenance_postcheck),
            ("Memory", &captured.memory_postcheck),
        ] {
            if let Err(error) = result {
                return Err(format!("original {name} postcheck failed; retained output cannot become a candidate: {error}").into());
            }
        }
        let process = captured.original_process()?;
        let completed = process.completed(config)?;
        if captured.dataset_digest != dataset.digest()
            || completed.request_digest() != captured.request_digest
        {
            return Err("actual completed update differs from its admitted Dataset/request".into());
        }
        let descriptor = dataset.original_descriptor()?;
        let proof = serde_json::to_vec(
            &serde_json::json!({"schema":"hepta.imported-count-original-execution-proof.v1","profile":PROFILE,
            "dataset_utf8":std::str::from_utf8(&descriptor)?,"request_utf8":std::str::from_utf8(&process.request)?,
            "preparation_utf8":std::str::from_utf8(&process.preparation)?,"terminal_utf8":std::str::from_utf8(&process.terminal)?,
            "stdout_utf8":std::str::from_utf8(&process.stdout)?,"stderr_original_bytes":process.stderr,
            "admitted_utf8":std::str::from_utf8(&captured.admitted)?,"actual_model_lease":captured.lease,
            "dataset_sha256":dataset.digest().to_string(),"checkpoint_sha256":completed.checkpoint_digest().to_string(),
            "native_execution_custody_of_external_sources":false,"native_dataset_v3":false,"independent_science_n":0,"adoption_status":"NO_ADOPTION"}),
        )?;
        let result = self
            .with_current_dataset(dataset, budget, |entry| -> ImportResult<_> {
                entry.check_current()?;
                // Completion is a past fact. The original update's expiry does not
                // erase it; publishing below requires a new live Artifact writer.
                let now = self.memory.authority.current_unix_milliseconds()? / 1000;
                let manifest = LearningArtifactManifestV2 {
                    artifact_id,
                    kind: ArtifactKind::Model,
                    generation: Generation::new(1)?,
                    provenance_mode: ProvenanceModeV1::DatasetDerived,
                    source_dataset_digests: vec![dataset.digest()],
                    lineage_digests: vec![Digest32::of_bytes(&proof)],
                    predecessor_ids: vec![],
                    rollback_predecessor: None,
                    bytes_digest: completed.checkpoint_digest(),
                    encoded_size_bytes: completed.checkpoint().len() as u64,
                    training_code_digest: Digest32::of_bytes(&config.manifest_bytes()?),
                    runtime_tuple_digest: config.runtime_sha256,
                    device_profile_digest: config.runtime_sha256,
                    objective_class_digest: Digest32::of_bytes(
                        b"imported-external-count-state-research",
                    ),
                    compatibility_digest: Digest32::of_bytes(captured.parameter_scope.as_bytes()),
                    schema_profile_digest: Digest32::of_bytes(PROFILE.as_bytes()),
                    normalization_digest: Digest32::of_bytes(captured.parameter_scope.as_bytes()),
                    producer_id,
                    created_at: now,
                    expires_at: now
                        .checked_add(180)
                        .ok_or("count research artifact expiry overflow")?,
                };
                validate_artifact_manifest_v2(manifest.clone(), now)?;
                entry.check_current()?;
                Ok(ImportedCountArtifactMaterialV1 {
                    manifest,
                    payload: completed.checkpoint().to_vec(),
                    original_proof: proof,
                    dataset: dataset.digest(),
                    journal: captured.directory.join("artifact-publication"),
                })
            })
            .await?;
        result.provenance_postcheck?;
        result.memory_postcheck?;
        result.outcome
    }

    /// A separate Artifact writer supplies the signed publication request.
    /// The original ModelUpdate grant is not reused as publication authority.
    /// Original owner results survive any later source postcheck failure.
    pub(crate) async fn publish_count_artifact(
        &self,
        material: &ImportedCountArtifactMaterialV1,
        dataset: &ImportedObservationDatasetV1,
        owner: &mut LearningArtifactOwnerService,
        mut request: LearningArtifactPublishRequestV1,
        budget: SharedReplayConsumerBudgetV1,
    ) -> ImportResult<
        dataset::ImportedObservationDatasetOutcomeV1<ImportResult<ArtifactPublicationReceiptV1>>,
    > {
        if material.dataset != dataset.digest()
            || request.admission.validated_manifest.manifest != material.manifest
            || request.payload != material.payload
        {
            return Err("publication differs from the actual completed count material".into());
        }
        self.with_current_dataset(dataset, budget, |entry| -> ImportResult<_> {
            entry.check_current()?;
            std::fs::DirBuilder::new()
                .mode(0o700)
                .create(&material.journal)?;
            crate::cell_semantic_process::write_new(
                &material.journal.join("ORIGINAL-PROOF.json"),
                &material.original_proof,
            )?;
            File::open(&material.journal)?.sync_all()?;
            File::open(
                material
                    .journal
                    .parent()
                    .ok_or("publication journal parent absent")?,
            )?
            .sync_all()?;
            request.now = self.memory.authority.current_unix_milliseconds()? / 1000;
            entry.check_current()?;
            // The real sole writer checks its lease, full V2 profile, Dataset
            // withdrawal frontier and signed CURRENT around durable publication.
            Ok(owner.publish(request)?)
        })
        .await
    }
}
