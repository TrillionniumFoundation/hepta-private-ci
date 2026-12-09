//! Research registration and read-only use through the actual artifact owner.
//! Registration/selection do not change the model's ResearchCandidateOnly scope.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::load_selected_candidate;
use codex_hepta_types::Digest32;

use super::artifact_payload::FrozenObservedGoalErrorArtifactV1;
use super::feature::ObservedGoalErrorFeatureV1;
use super::model::ObservedGoalErrorModelV1;
use super::pair::RegisteredObservedGoalErrorPairV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;

impl FrozenObservedGoalErrorArtifactV1 {
    /// Submit exact research bytes to the existing owner. The request must already
    /// carry its real writer/head/withdrawal admission; no signer is created here.
    pub fn publish(
        &self,
        owner: &mut LearningArtifactOwnerService,
        request: LearningArtifactPublishRequestV1,
    ) -> SemanticPredictionResultV1<ArtifactPublicationReceiptV1> {
        self.require_manifest(&request.admission.validated_manifest, request.now)?;
        if request.payload != self.payload() {
            return Err("publication payload differs from the original research import".into());
        }
        Ok(owner.publish(request)?)
    }
}

/// Selected immutable research readout. CURRENT, selection and dataset withdrawal
/// are rechecked before every read. A paired read admits both candidates under
/// the same current view. Any failure closes the reader until an explicit reload.
///
/// The returned features are descriptive. They carry no FinalUse, source-use,
/// calibration, policy, Neuron receipt, witness or Ready authority. In particular,
/// registry eligibility does not renew permissions for a historical Observation.
/// Selector trust is the immutable configuration supplied at loading; the host
/// must drop this reader when replacing that configuration. The owner borrow is
/// local to this synchronous call, not a distributed final-use fence.
pub struct RegisteredObservedGoalErrorResearchV1 {
    artifact: FrozenObservedGoalErrorArtifactV1,
    manifest: ValidatedArtifactManifestV2,
    cache: Option<RevalidatingCandidate>,
    owner_trust: Digest32,
    selection: SignedArtifactSelectionV1,
    selector: Arc<ArtifactSelectionVerifierV1>,
}

impl RegisteredObservedGoalErrorResearchV1 {
    #[allow(clippy::too_many_arguments)]
    pub fn load_selected(
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        manifest: ValidatedArtifactManifestV2,
        selection: SignedArtifactSelectionV1,
        selector: Arc<ArtifactSelectionVerifierV1>,
        now: u64,
    ) -> SemanticPredictionResultV1<Self> {
        let current = owner.current_registry_view(now)?;
        let verified = selector.verify(&selection, &current, now)?;
        let mut cache = load_selected_candidate(snapshot, payload, verified)?;
        let value = &manifest.manifest;
        let expected = ArtifactManifest {
            artifact_id: value.artifact_id.clone(),
            kind: value.kind,
            generation: value.generation,
            predecessor_id: None,
            content_digest: value.bytes_digest,
            objective_digest: value.objective_class_digest,
            support_digest: manifest.manifest_digest,
            producer_id: value.producer_id.clone(),
            compatibility_digest: value.compatibility_digest,
            encoded_size_bytes: value.encoded_size_bytes,
        };
        if cache.spec().manifest != expected {
            return Err("selected registry manifest differs from research V2 closure".into());
        }
        owner
            .withdrawal_registry()
            .admit_manifest(manifest.manifest.clone(), now)?;
        owner.revalidate_current_registry_view(&current, now)?;
        let artifact = cache.with_current(current, FrozenObservedGoalErrorArtifactV1::decode)??;
        artifact.require_manifest(&manifest, now)?;
        Ok(Self {
            artifact,
            manifest,
            cache: Some(cache),
            owner_trust: owner.trust_digest(),
            selection,
            selector,
        })
    }

    /// The host supplies its actual clock after waits, and holds this sole owner
    /// borrow throughout the bounded synchronous read. No cached CURRENT is used.
    /// The resulting feature remains historical data, not a permission token.
    pub fn feature<'a>(
        &'a mut self,
        owner: &LearningArtifactOwnerService,
        observation: &'a SoftwarePredictionObservationV1,
        candidate_id: &str,
        now: u64,
    ) -> SemanticPredictionResultV1<ObservedGoalErrorFeatureV1<'a>> {
        self.read_current(owner, now, |model, _, _| {
            model.semantic_goal_error_feature_v1(observation, candidate_id)
        })
    }

    /// Read both original candidates under the same verified selection and
    /// CURRENT view. The result is descriptive research data at the supplied
    /// owner time, with no source renewal, calibration, or dispatch authority.
    pub fn feature_pair<'a>(
        &'a mut self,
        owner: &LearningArtifactOwnerService,
        observation: &'a SoftwarePredictionObservationV1,
        now: u64,
    ) -> SemanticPredictionResultV1<RegisteredObservedGoalErrorPairV1<'a>> {
        self.read_current(owner, now, |model, head, selection| {
            RegisteredObservedGoalErrorPairV1::from_observation(
                model,
                observation,
                head,
                selection,
                now,
            )
        })
    }

    fn read_current<'a, T>(
        &'a mut self,
        owner: &LearningArtifactOwnerService,
        now: u64,
        read: impl FnOnce(
            &'a ObservedGoalErrorModelV1,
            Digest32,
            Digest32,
        ) -> SemanticPredictionResultV1<T>,
    ) -> SemanticPredictionResultV1<T> {
        let mut cache = self
            .cache
            .take()
            .ok_or("research artifact reader is closed")?;
        if owner.trust_digest() != self.owner_trust {
            return Err("research artifact owner trust changed".into());
        }
        self.artifact.require_manifest(&self.manifest, now)?;
        // Installing a dataset withdrawal need not change the compatibility
        // registry's CURRENT head. Check the actual owner's frontier separately.
        owner
            .withdrawal_registry()
            .admit_manifest(self.manifest.manifest.clone(), now)?;
        let current = owner.current_registry_view(now)?;
        let selected = self.selector.verify(&self.selection, &current, now)?;
        owner.revalidate_current_registry_view(&current, now)?;
        let head = current.receipt().head_digest;
        let feature = cache.with_current(current, |_| {
            read(&self.artifact.model, head, selected.selection_digest())
        })??;
        self.cache = Some(cache);
        Ok(feature)
    }
}
