//! Cold policy composition for an explicitly installed current-source adapter.
//! This is a trusted host extension point, not a sealed training attestation.
//! Actual source implementations keep their own private provenance construction;
//! the existing Memory-specific publication and cold policy are unchanged.

use std::sync::Arc;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::PolicyGeneration;
use codex_hepta_intuition::canonical_policy_profile_digest_v1;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_neuron::CellActionHeadAttemptV1;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_neuron::CellActionHeadRequestV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdIdentity;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::CellHeadColdStartAuthorityV1;
use crate::CellHeadColdStartResultV1;
use crate::CellHeadScoredPolicyInputV1;
use crate::CellHeadShadowAdmissionV1;
use crate::IntuitionPolicyLearningSink;
use crate::cell_head_cold_start_binding_v1;
use crate::intuition_risk_rule_digest_v1;

#[path = "cell_learning_source_score.rs"]
mod scoring;

/// Preserve real numerical work and each independently observed current check.
pub struct CellHeadCurrentSourceAttemptV1 {
    pub admission: CellHeadShadowAdmissionV1,
    pub numerical: CellActionHeadAttemptV1,
    pub source_postcheck: CellHeadColdStartResultV1<()>,
    pub artifact_postcheck: CellHeadColdStartResultV1<()>,
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
}

/// Host-owned bridge from an actual privately constructed source consumer.
/// Implementations must validate their original training/source journal, live
/// source authorization, exact published payload and current artifact lineage
/// before and after numerical use. They must persist admission before executing
/// and fail closed after a failed check. A fabricated implementation violates
/// this host trust boundary; implementing this trait is not certification.
///
/// The policy independently verifies selector signatures and activation leases;
/// this port cannot issue either, qualify model quality, or dispatch an effect.
pub trait CurrentCellHeadPolicySourceV1 {
    fn artifact_id(&self) -> &StableId;
    fn binding(&self) -> &CellActionHeadBindingV1;
    fn source_use_digest(&self) -> Digest32;
    fn check_current(
        &mut self,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
    ) -> CellHeadColdStartResultV1<()>;
    fn execute_current(
        &mut self,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &CellActionHeadRequestV1,
        persist_admission: impl FnOnce(&CellHeadShadowAdmissionV1) -> CellHeadColdStartResultV1<()>,
    ) -> CellHeadColdStartResultV1<CellHeadCurrentSourceAttemptV1>;
}

pub struct CellHeadSourceColdAttemptV1 {
    pub numerical: CellHeadCurrentSourceAttemptV1,
    pub activation_postcheck: CellHeadColdStartResultV1<()>,
    pub selection_postcheck: CellHeadColdStartResultV1<()>,
    pub scored: CellHeadColdStartResultV1<CellHeadScoredPolicyInputV1>,
}

/// Immutable selection and activation for one actual source binding. The host
/// still requires independent normal policy qualification before a decision.
/// Constructing this object does not install a policy in AgentdConfig.
pub struct CellHeadSourceColdPolicyV1 {
    identity: AgentdIdentity,
    artifact_id: StableId,
    binding: CellActionHeadBindingV1,
    source_use_digest: Digest32,
    profile: CanonicalPolicyProfileV1,
    selection: SignedArtifactSelectionV1,
    selector: Arc<ArtifactSelectionVerifierV1>,
    selection_digest: Digest32,
    activation: CellHeadColdStartAuthorityV1,
    activation_binding: AuthorityLeaseBinding,
}

impl CellHeadSourceColdPolicyV1 {
    #[allow(clippy::too_many_arguments)]
    pub fn load<S: CurrentCellHeadPolicySourceV1>(
        identity: AgentdIdentity,
        source: &mut S,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        selection: SignedArtifactSelectionV1,
        selector: Arc<ArtifactSelectionVerifierV1>,
        profile: CanonicalPolicyProfileV1,
        activation: CellHeadColdStartAuthorityV1,
    ) -> CellHeadColdStartResultV1<Self> {
        source.check_current(owner, clock)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        let verified = selector.verify(&selection, &current, now)?;
        let manifest = current
            .registry()
            .manifest(source.artifact_id())
            .ok_or("selected source artifact is absent")?;
        if verified.artifact_id() != source.artifact_id()
            || manifest.content_digest != source.binding().spec.artifact_digest
            || manifest.compatibility_digest != source.binding().binding_digest
            || manifest.generation != source.binding().head_generation
            || manifest.objective_digest != profile.objective_class_digest
            || source.source_use_digest().is_zero()
        {
            return Err("selector, published manifest and actual source differ".into());
        }
        let selection_digest = verified.selection_digest();
        let activation_binding = cell_head_cold_start_binding_v1(
            &identity,
            source.binding(),
            &profile,
            selection_digest,
        )?;
        activation.verifier.verify_use(
            activation.lease_id.as_str(),
            activation.revision,
            &activation_binding,
        )?;
        source.check_current(owner, clock)?;
        Ok(Self {
            identity,
            artifact_id: source.artifact_id().clone(),
            binding: source.binding().clone(),
            source_use_digest: source.source_use_digest(),
            profile,
            selection,
            selector,
            selection_digest,
            activation,
            activation_binding,
        })
    }

    pub fn binding(&self) -> &CellActionHeadBindingV1 {
        &self.binding
    }
    pub fn profile(&self) -> &CanonicalPolicyProfileV1 {
        &self.profile
    }

    fn require_source<S: CurrentCellHeadPolicySourceV1>(
        &self,
        source: &S,
    ) -> CellHeadColdStartResultV1<()> {
        if source.artifact_id() != &self.artifact_id
            || source.binding() != &self.binding
            || source.source_use_digest() != self.source_use_digest
        {
            return Err("cold policy source was replaced".into());
        }
        Ok(())
    }

    pub fn new_policy_host(
        &self,
        verifier: Arc<LearningEvidenceVerifierV1>,
        learning: Arc<IntuitionPolicyLearningSink>,
    ) -> CellHeadColdStartResultV1<AgentdIntuitionPolicyHostV1> {
        self.activation.verifier.verify_use(
            self.activation.lease_id.as_str(),
            self.activation.revision,
            &self.activation_binding,
        )?;
        let profile = &self.profile;
        Ok(AgentdIntuitionPolicyHostV1::new_product(
            self.identity.agent_id.clone(),
            self.identity.spawn_generation,
            verifier,
            AgentdIntuitionPolicyPinsV2 {
                policy_profile_digest: canonical_policy_profile_digest_v1(profile)?,
                policy_digest: profile.policy_digest,
                policy_generation: PolicyGeneration::new(profile.generation)?,
                objective_class_digest: profile.objective_class_digest,
                model_artifact_digest: self.binding.spec.artifact_digest,
                scorer_contract_digest: profile.scorer.scorer_contract_digest,
                calibration_artifact_digest: profile.calibration_artifact_digest,
                ood_artifact_digest: profile.ood_artifact_digest,
                risk_rule_digest: intuition_risk_rule_digest_v1(profile.risk_rule),
                rng_owner_digest: None,
            },
            learning,
        )?)
    }
}
