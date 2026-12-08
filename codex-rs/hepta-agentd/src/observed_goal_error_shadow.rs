//! Selected research numerical use. This consumes original authority; it never
//! supplies canonical confidence, candidate ordering, adoption or effect rights.

use super::artifact::ObservedGoalErrorPublicationV1;
use super::artifact_payload;
use crate::AgentdIdentity;
use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseVerifier;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;

#[path = "observed_goal_error_prospective.rs"]
mod prospective;
pub use prospective::ProspectiveGoalErrorPoliciesV1;

pub struct ObservedGoalErrorShadowAuthorityV1 {
    pub verifier: AuthorityLeaseVerifier,
    pub lease_id: String,
    pub revision: u64,
}

/// A new research-only destination. It cannot match a ModelUpdate, canonical
/// policy or FinalUse binding, even for identical model or dataset bytes.
pub fn observed_goal_error_shadow_binding_v1(
    identity: &AgentdIdentity,
    publication: &ObservedGoalErrorPublicationV1,
    selection: Digest32,
) -> SemanticPredictionResultV1<AuthorityLeaseBinding> {
    if selection.is_zero() {
        return Err("exact independently verified selection required".into());
    }
    let scope = serde_json::to_vec(&(
        artifact_payload::OBSERVED_GOAL_ERROR_ARTIFACT_PROFILE_V1,
        "research-shadow-only",
        identity.agent_id.as_str(),
        identity.spawn_generation,
        selection.to_string(),
        publication.candidate.dataset_digest().to_string(),
        publication.pins.objective_class_digest.to_string(),
    ))?;
    Ok(AuthorityLeaseBinding {
        principal_id: identity.agent_id.to_string(),
        operation_class: "cell.observed-goal-error.research-shadow-numerical-use.v1".into(),
        destination_id: "hepta.agentd.perception.research-sidecar.v1".into(),
        scope_sha256: Digest32::of_bytes(&scope).into_array(),
        payload_sha256: Digest32::of_bytes(&publication.payload).into_array(),
    })
}

pub struct ObservedGoalErrorShadowV1 {
    publication: ObservedGoalErrorPublicationV1,
    manifest: ValidatedArtifactManifestV2,
    identity: AgentdIdentity,
    owner: Arc<Mutex<LearningArtifactOwnerService>>,
    selector: Arc<ArtifactSelectionVerifierV1>,
    selection: SignedArtifactSelectionV1,
    selection_digest: Digest32,
    activation: ObservedGoalErrorShadowAuthorityV1,
    binding: AuthorityLeaseBinding,
    cache: Option<RevalidatingCandidate>,
}

impl ObservedGoalErrorShadowV1 {
    #[allow(clippy::too_many_arguments)]
    pub async fn load(
        identity: AgentdIdentity,
        publication: ObservedGoalErrorPublicationV1,
        manifest: ValidatedArtifactManifestV2,
        owner: Arc<Mutex<LearningArtifactOwnerService>>,
        snapshot: File,
        payload: File,
        selector: Arc<ArtifactSelectionVerifierV1>,
        selection: SignedArtifactSelectionV1,
        activation: ObservedGoalErrorShadowAuthorityV1,
    ) -> SemanticPredictionResultV1<Self> {
        if manifest.manifest
            != publication.manifest(manifest.manifest.created_at, manifest.manifest.expires_at)?
            || identity.agent_id != *publication.source.dataset.owner.memory.owner_agent_id()
        {
            return Err("exact research publication and source owner required".into());
        }
        let (cache, selection_digest, binding) = publication
            .source
            .with_current(|check| {
                check()?;
                publication.require_completion()?;
                let owner = owner.lock().map_err(|_| "Artifact owner poisoned")?;
                let now = publication.source.dataset.owner.clock.now_unix_ms()? / 1000;
                let current = owner.current_registry_view(now)?;
                publication.lineage.require_current(&owner, &current, now)?;
                super::artifact_lineage::require_manifest(&owner, &current, &manifest, now)?;
                let verified = selector.verify(&selection, &current, now)?;
                if verified.artifact_id() != &manifest.manifest.artifact_id {
                    return Err("selector chose another research model".into());
                }
                let selection_digest = verified.selection_digest();
                let binding = observed_goal_error_shadow_binding_v1(
                    &identity,
                    &publication,
                    selection_digest,
                )?;
                activation.verifier.verify_use(
                    &activation.lease_id,
                    activation.revision,
                    &binding,
                )?;
                let mut cache = load_selected_candidate(snapshot, payload, verified)?;
                let model = cache.with_current(current, artifact_payload::decode)??;
                if &model != publication.candidate.model() {
                    return Err("selected research numerical bytes differ".into());
                }
                check()?;
                activation.verifier.verify_use(
                    &activation.lease_id,
                    activation.revision,
                    &binding,
                )?;
                Ok((cache, selection_digest, binding))
            })
            .await?;
        Ok(Self {
            publication,
            manifest,
            identity,
            owner,
            selector,
            selection,
            selection_digest,
            activation,
            binding,
            cache: Some(cache),
        })
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
    pub fn candidate_adopted(&self) -> bool {
        false
    }

    /// Read eligibility of an already recorded policy source. This authenticates
    /// the same source, artifact and selection against their CURRENT owners.
    /// It performs no score/forward/cache load and grants no new numerical use;
    /// the separate activation lease remains mandatory in `preflight`.
    pub(crate) async fn require_recorded_source_current(
        &self,
        identity: &AgentdIdentity,
        objective: Digest32,
    ) -> SemanticPredictionResultV1<()> {
        if identity != &self.identity || objective.is_zero() {
            return Err("historical source belongs to another host generation or objective".into());
        }
        self.publication
            .source
            .with_current(|check| {
                check()?;
                self.publication.require_completion()?;
                let owner = self.owner.lock().map_err(|_| "Artifact owner poisoned")?;
                let now = self.publication.source.dataset.owner.clock.now_unix_ms()? / 1000;
                let current = owner.current_registry_view(now)?;
                self.publication
                    .lineage
                    .require_current(&owner, &current, now)?;
                super::artifact_lineage::require_manifest(&owner, &current, &self.manifest, now)?;
                if self
                    .selector
                    .verify(&self.selection, &current, now)?
                    .selection_digest()
                    != self.selection_digest
                {
                    return Err("current recorded selection changed".into());
                }
                owner.revalidate_current_registry_view(&current, now)?;
                check()?;
                Ok(())
            })
            .await
    }

    /// Run before a new backend forward, and again with the original features.
    /// A failed current check closes this host instance; reload is explicit.
    pub async fn preflight(
        &mut self,
        identity: &AgentdIdentity,
        objective: Digest32,
    ) -> SemanticPredictionResultV1<()> {
        let mut cache = self.cache.take().ok_or("research shadow is closed")?;
        if identity != &self.identity || objective.is_zero() {
            return Err(
                "research activation belongs to another host generation or lacks an objective"
                    .into(),
            );
        }
        // The manifest's objective *class* describes the binary research target.
        // The provider separately checks the exact registered task objective;
        // those per-run digests are recorded, not equated with the class digest.
        self.publication
            .source
            .with_current(|check| {
                check()?;
                self.publication.require_completion()?;
                let owner = self.owner.lock().map_err(|_| "Artifact owner poisoned")?;
                let now = self.publication.source.dataset.owner.clock.now_unix_ms()? / 1000;
                let current = owner.current_registry_view(now)?;
                self.publication
                    .lineage
                    .require_current(&owner, &current, now)?;
                super::artifact_lineage::require_manifest(&owner, &current, &self.manifest, now)?;
                if self
                    .selector
                    .verify(&self.selection, &current, now)?
                    .selection_digest()
                    != self.selection_digest
                {
                    return Err("current research selection changed".into());
                }
                self.activation.verifier.verify_use(
                    &self.activation.lease_id,
                    self.activation.revision,
                    &self.binding,
                )?;
                cache.with_current(current, |_| ())?;
                check()?;
                self.activation.verifier.verify_use(
                    &self.activation.lease_id,
                    self.activation.revision,
                    &self.binding,
                )?;
                Ok(())
            })
            .await?;
        self.cache = Some(cache);
        Ok(())
    }

    /// Durable bounded score sidecar for this exact perception attempt. The
    /// original predictor response and journal are never changed or replaced.
    pub async fn score_original(
        &mut self,
        identity: &AgentdIdentity,
        objective: Digest32,
        observation: &SoftwarePredictionObservationV1,
        directory: &Path,
    ) -> SemanticPredictionResultV1<serde_json::Value> {
        let started = std::time::Instant::now();
        self.preflight(identity, objective).await?;
        let mut cache = self.cache.take().ok_or("research shadow is closed")?;
        let model = self.publication.candidate.model();
        if model.encoder() != observation.encoder()
            || model.original_checkpoint()? != observation.checkpoint_digest()
            || self
                .publication
                .source
                .dataset
                .rows
                .iter()
                .any(|row| row.semantic_source_sha256 == observation.source_digest().to_string())
        {
            return Err(
                "research scoring needs a separately recorded compatible perception source".into(),
            );
        }
        if !directory.is_absolute() {
            return Err("absolute research attempt required".into());
        }
        std::fs::create_dir(directory)?;
        File::open(directory.parent().ok_or("research attempt parent")?)?.sync_all()?;
        let result = self.publication.source.with_current(|check| {
            check()?;
            let owner = self.owner.lock().map_err(|_| "Artifact owner poisoned")?;
            let now = self.publication.source.dataset.owner.clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            self.publication.lineage.require_current(&owner, &current, now)?;
            super::artifact_lineage::require_manifest(&owner, &current, &self.manifest, now)?;
            self.selector.verify(&self.selection, &current, now)?;
            let token = self.activation.verifier.verify_use(&self.activation.lease_id, self.activation.revision, &self.binding)?;
            let admission = serde_json::json!({"schema":"hepta.observed-goal-error-shadow-admission.v1",
                "authority":"DENY_ALL", "candidate_adopted":false, "artifact_id":self.manifest.manifest.artifact_id.to_string(),
                "artifact_sha256":self.manifest.manifest.bytes_digest.to_string(), "manifest_sha256":self.manifest.manifest_digest.to_string(),
                "completion_sha256":self.publication.candidate.completion_digest().to_string(), "source_dataset_sha256":self.publication.source.dataset.digest.to_string(),
                "source_recovery_sha256":Digest32::of_bytes(self.publication.source.dataset.recovery_descriptor()).to_string(),
                "selection_sha256":self.selection_digest.to_string(), "activation_lease_id":self.activation.lease_id, "activation_revision":self.activation.revision,
                "activation_binding":self.binding, "registry_head_sha256":current.receipt().head_digest.to_string(),
                "current_witness_sha256":current.witness_digest().to_string(), "semantic_source_sha256":observation.source_digest().to_string(),
                "request_id":observation.request().request_id, "objective_sha256":objective.to_string()});
            crate::cell_semantic_process::write_new(&directory.join("admission.json"), &serde_json::to_vec(&admission)?)?;
            File::open(directory)?.sync_all()?;
            let predictions = self.activation.verifier.with_verified_use(token, &self.binding, || -> SemanticPredictionResultV1<_> {
                check()?;
                let now = self.publication.source.dataset.owner.clock.now_unix_ms()? / 1000;
                let next = owner.current_registry_view(now)?;
                self.publication.lineage.require_current(&owner, &next, now)?;
                super::artifact_lineage::require_manifest(&owner, &next, &self.manifest, now)?;
                self.selector.verify(&self.selection, &next, now)?;
                cache.with_current(next, |_| {
                    observation.activations().iter().map(|activation| {
                        let before = self.publication.parent.estimate_goal_error(activation.values())?;
                        let after = model.estimate_goal_error(activation.values())?;
                        Ok(serde_json::json!({"candidate_id":activation.candidate_id(), "feature_operation_id":activation.feature_operation_id(),
                            "feature_f32le_sha256":activation.tensor_digest().to_string(), "parent_uncalibrated_goal_error":before,
                            "candidate_uncalibrated_goal_error":after, "parent_f64_bits":format!("{:016x}",before.to_bits()),
                            "candidate_f64_bits":format!("{:016x}",after.to_bits())}))
                    }).collect::<SemanticPredictionResultV1<Vec<_>>>()
                })?
            })??;
            let receipt = serde_json::json!({"schema":"hepta.observed-goal-error-shadow-numerical.v1", "admission":admission,
                "candidate_adopted":false, "authority":"DENY_ALL", "scope":"uncalibrated research estimates only",
                "canonical_input_modified":false, "predictions":predictions, "extra_model_forwards":0,
                "original_perception_forwards":observation.cost().forward_passes, "original_perception_tokens":observation.cost().input_tokens,
                "original_process_elapsed_nanos":observation.process_elapsed_nanos(), "actual_shadow_elapsed_nanos":started.elapsed().as_nanos(),
                "feature_multiply_accumulates":4*1024, "independent_evaluation_cases":0});
            // Numerical evidence survives a later revocation or postcheck error.
            crate::cell_semantic_process::write_new(&directory.join("numerical.json"), &serde_json::to_vec(&receipt)?)?;
            File::open(directory)?.sync_all()?;
            check()?;
            self.activation.verifier.verify_use(&self.activation.lease_id, self.activation.revision, &self.binding)?;
            let now = self.publication.source.dataset.owner.clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            self.publication.lineage.require_current(&owner, &current, now)?;
            super::artifact_lineage::require_manifest(&owner, &current, &self.manifest, now)?;
            self.selector.verify(&self.selection, &current, now)?;
            cache.with_current(current, |_| ())?;
            Ok(receipt)
        }).await;
        match &result {
            Ok(receipt) => {
                crate::cell_semantic_process::write_new(
                    &directory.join("completed.json"),
                    &serde_json::to_vec(receipt)?,
                )?;
                self.cache = Some(cache);
            }
            Err(error) => crate::cell_semantic_process::write_new(
                &directory.join("refused.json"),
                &serde_json::to_vec(&serde_json::json!({
                "authority":"DENY_ALL", "candidate_adopted":false, "reason":error.to_string(), "historical_numerical_receipt_may_exist":true}))?,
            )?,
        }
        File::open(directory)?.sync_all()?;
        result
    }
}
