//! Publication of a completed research model, through the original Artifact
//! writer and CURRENT owner. No selector, activation or effect is issued here.

use super::ObservedGoalErrorCandidateV1;
use super::ObservedGoalErrorModelV1;
use super::ObservedGoalErrorReplayV1;
use super::artifact_lineage::Lineage;
use super::artifact_payload;
use crate::SemanticPredictionResultV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::path::PathBuf;
use std::sync::Arc;

#[derive(Clone)]
pub struct ObservedGoalErrorPublicationPinsV1 {
    pub artifact_id: StableId,
    pub parent_artifact_id: StableId,
    pub predecessor_closure: Vec<ValidatedArtifactManifestV2>,
    pub objective_class_digest: Digest32,
    pub runtime_tuple_digest: Digest32,
    pub device_profile_digest: Digest32,
    pub producer_id: StableId,
}

pub struct ObservedGoalErrorPublicationV1 {
    pub(super) candidate: ObservedGoalErrorCandidateV1,
    pub(super) parent: ObservedGoalErrorModelV1,
    pub(super) source: Arc<ObservedGoalErrorReplayV1>,
    pub(super) pins: ObservedGoalErrorPublicationPinsV1,
    pub(super) lineage: Lineage,
    directory: PathBuf,
    pub(super) payload: Vec<u8>,
    training_code: Digest32,
    intent: Digest32,
}

impl ObservedGoalErrorPublicationV1 {
    pub async fn read_completed(
        directory: PathBuf,
        completion: Digest32,
        source: Arc<ObservedGoalErrorReplayV1>,
        pins: ObservedGoalErrorPublicationPinsV1,
    ) -> SemanticPredictionResultV1<Self> {
        let result = source
            .with_current(|check| {
                check()?;
                let candidate =
                    super::recover_observed_goal_error_candidate_v1(&directory, completion)?;
                if candidate.dataset_digest() != source.dataset.digest
                    || candidate.parent_digest() != source.dataset.parent_digest
                {
                    return Err(
                        "completed GoalError differs from the current original source".into(),
                    );
                }
                let bytes = crate::cell_semantic_process::read_bounded(
                    &directory.join("parent.json"),
                    1024 * 1024,
                )?;
                let parameters = crate::cell_semantic_process::read_bounded(
                    &directory.join("parent-parameters.f64le"),
                    65536,
                )?;
                let mut parent: ObservedGoalErrorModelV1 = serde_json::from_slice(&bytes)?;
                parent.restore_parameters(&parameters)?;
                if parent.digest()? != candidate.parent_digest() {
                    return Err("exact research parent differs".into());
                }
                let intent = crate::cell_semantic_process::read_bounded(
                    &directory.join("intent.json"),
                    65536,
                )?;
                let value: serde_json::Value = serde_json::from_slice(&intent)?;
                let training_code: Digest32 = value["training_code_sha256"]
                    .as_str()
                    .ok_or("original fit implementation not pinned")?
                    .parse()?;
                check()?;
                Ok((
                    candidate,
                    parent,
                    Digest32::of_bytes(&intent),
                    training_code,
                ))
            })
            .await?;
        let (candidate, parent, intent, training_code) = result;
        if pins.artifact_id == pins.parent_artifact_id
            || training_code.is_zero()
            || [
                pins.objective_class_digest,
                pins.runtime_tuple_digest,
                pins.device_profile_digest,
            ]
            .into_iter()
            .any(Digest32::is_zero)
        {
            return Err("exact GoalError publication pins required".into());
        }
        let lineage = Lineage::bind(&pins, &parent, source.dataset.digest)?;
        let payload = artifact_payload::observed_goal_error_artifact_bytes_v1(candidate.model())?;
        Ok(Self {
            candidate,
            parent,
            source,
            pins,
            lineage,
            directory,
            payload,
            training_code,
            intent,
        })
    }

    pub fn payload(&self) -> &[u8] {
        &self.payload
    }

    pub fn manifest(
        &self,
        created_at: u64,
        expires_at: u64,
    ) -> SemanticPredictionResultV1<LearningArtifactManifestV2> {
        let model = self.candidate.model();
        let mut lineage_digests = self.lineage.digests.clone();
        lineage_digests.extend([
            self.candidate.completion_digest(),
            self.intent,
            Digest32::of_bytes(self.source.dataset.recovery_descriptor()),
            model.numerical_digest(),
            self.source.dataset.frozen.snapshot.dataset_digest,
        ]);
        let manifest = LearningArtifactManifestV2 {
            artifact_id: self.pins.artifact_id.clone(),
            kind: ArtifactKind::Model,
            generation: Generation::new(model.generation())?,
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: self.lineage.datasets.clone(),
            lineage_digests,
            predecessor_ids: vec![self.pins.parent_artifact_id.clone()],
            rollback_predecessor: Some(self.pins.parent_artifact_id.clone()),
            bytes_digest: Digest32::of_bytes(&self.payload),
            encoded_size_bytes: self.payload.len() as u64,
            training_code_digest: self.training_code,
            runtime_tuple_digest: self.pins.runtime_tuple_digest,
            device_profile_digest: self.pins.device_profile_digest,
            objective_class_digest: self.pins.objective_class_digest,
            compatibility_digest: artifact_payload::compatibility(model)?,
            schema_profile_digest: Digest32::of_bytes(
                artifact_payload::OBSERVED_GOAL_ERROR_ARTIFACT_PROFILE_V1.as_bytes(),
            ),
            normalization_digest: artifact_payload::normalization(model),
            producer_id: self.pins.producer_id.clone(),
            created_at,
            expires_at,
        };
        Ok(validate_artifact_manifest_v2(manifest, created_at)?.manifest)
    }

    pub(super) fn require_completion(&self) -> SemanticPredictionResultV1<()> {
        let candidate = super::recover_observed_goal_error_candidate_v1(
            &self.directory,
            self.candidate.completion_digest(),
        )?;
        if candidate.model() != self.candidate.model()
            || candidate.dataset_digest() != self.source.dataset.digest
        {
            return Err("original research completion changed".into());
        }
        Ok(())
    }

    pub async fn publish(
        &self,
        owner: &mut LearningArtifactOwnerService,
        mut request: LearningArtifactPublishRequestV1,
    ) -> SemanticPredictionResultV1<ArtifactPublicationReceiptV1> {
        let manifest = request.admission.validated_manifest.clone();
        if manifest.manifest
            != self.manifest(manifest.manifest.created_at, manifest.manifest.expires_at)?
            || request.payload != self.payload
        {
            return Err(
                "signed publication does not describe this exact observed research model".into(),
            );
        }
        self.source
            .with_current(|check| {
                check()?;
                self.require_completion()?;
                let now = self.source.dataset.owner.clock.now_unix_ms()? / 1000;
                let current = owner.current_registry_view(now)?;
                self.lineage.require_current(owner, &current, now)?;
                request.now = now;
                check()?;
                let receipt = owner.publish(request)?;
                // The owner's durable ACK is retained even if a later check fails;
                // callers reconcile that operation, never repeat the fit.
                check()?;
                let now = self.source.dataset.owner.clock.now_unix_ms()? / 1000;
                let current = owner.current_registry_view(now)?;
                super::artifact_lineage::require_manifest(owner, &current, &manifest, now)?;
                self.lineage.require_current(owner, &current, now)?;
                Ok(receipt)
            })
            .await
    }
}

/// Import an externally trained frozen readout as a declared dataset-derived
/// native lineage root. Its original training-data/adapter/plan pins are kept;
/// this does not invent a native ledger for that earlier external experiment.
pub fn observed_goal_error_imported_parent_manifest_v1(
    parent: &ObservedGoalErrorModelV1,
    checkpoint: &[u8],
    pins: &ObservedGoalErrorPublicationPinsV1,
    created_at: u64,
    expires_at: u64,
) -> SemanticPredictionResultV1<LearningArtifactManifestV2> {
    let restored = ObservedGoalErrorModelV1::from_frozen_readout(
        checkpoint,
        parent.original_checkpoint()?,
        parent.original_readout()?,
    )?;
    if &restored != parent || parent.generation() != 1 {
        return Err("exact imported generation-one readout required".into());
    }
    let value: serde_json::Value = serde_json::from_slice(checkpoint)?;
    let heads = value["heads"]
        .as_array()
        .ok_or("original readout declarations missing")?;
    let head = heads
        .iter()
        .find(|head| {
            head["parameters_sha256"]
                == parent
                    .original_readout()
                    .map(|d| d.to_string())
                    .unwrap_or_default()
        })
        .ok_or("original declared readout missing")?;
    let parse = |v: &serde_json::Value| -> SemanticPredictionResultV1<Digest32> {
        Ok(v.as_str()
            .ok_or("original external provenance pin missing")?
            .parse()?)
    };
    let payload = artifact_payload::observed_goal_error_artifact_bytes_v1(parent)?;
    let manifest = LearningArtifactManifestV2 {
        artifact_id: pins.parent_artifact_id.clone(),
        kind: ArtifactKind::Model,
        generation: Generation::new(1)?,
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![parse(&head["training_data_sha256"])?],
        lineage_digests: vec![
            parent.original_checkpoint()?,
            parent.original_readout()?,
            parse(&value["source_plan_sha256"])?,
            parent.numerical_digest(),
        ],
        predecessor_ids: vec![],
        rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(&payload),
        encoded_size_bytes: payload.len() as u64,
        training_code_digest: parse(&head["adapter_sha256"])?,
        runtime_tuple_digest: pins.runtime_tuple_digest,
        device_profile_digest: pins.device_profile_digest,
        objective_class_digest: pins.objective_class_digest,
        compatibility_digest: artifact_payload::compatibility(parent)?,
        schema_profile_digest: Digest32::of_bytes(
            artifact_payload::OBSERVED_GOAL_ERROR_ARTIFACT_PROFILE_V1.as_bytes(),
        ),
        normalization_digest: artifact_payload::normalization(parent),
        producer_id: pins.producer_id.clone(),
        created_at,
        expires_at,
    };
    Ok(validate_artifact_manifest_v2(manifest, created_at)?.manifest)
}
