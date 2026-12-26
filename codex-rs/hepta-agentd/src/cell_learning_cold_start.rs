//! Explicit cold-start composition for a selected learned CellHead.
//! Selection admits exact bytes; a separate host lease admits numerical use.
//! Normal Generator/Evaluator/Observer policy qualification is still mandatory.
//! This module holds no signing key and cannot approve effects or invent labels.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseVerifier;
use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::PolicyGeneration;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_intuition::canonical_policy_profile_digest_v1;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdIdentity;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::CellHeadPublicationSourceV1;
use crate::CellHeadPublishedShadowV1;
use crate::CellHeadShadowAdmissionV1;
use crate::CellHeadShadowAttemptV1;
use crate::IntuitionPolicyLearningSink;
use crate::PublishedCellHeadArtifactV1;
use crate::intuition_risk_rule_digest_v1;

#[path = "cell_learning_cold_score.rs"]
mod scoring;

pub type CellHeadColdStartResultV1<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
pub const CELL_HEAD_COLD_SCORER_CONTRACT_V1: &str =
    "hepta.cell-head.affine-q24.utility-q32.external-calibration.v1";

/// Exact host configuration, separate from publication and independent selection.
/// The administrator issues the returned binding through its actual registry.
pub fn cell_head_cold_start_binding_v1(
    identity: &AgentdIdentity,
    binding: &CellActionHeadBindingV1,
    profile: &CanonicalPolicyProfileV1,
    selection_digest: Digest32,
) -> CellHeadColdStartResultV1<AuthorityLeaseBinding> {
    if profile.scorer.model_digest != binding.spec.artifact_digest
        || profile.scorer.feature_schema_digest != binding.spec.source_profile_digest
        || profile.scorer.scorer_contract_digest
            != Digest32::of_bytes(CELL_HEAD_COLD_SCORER_CONTRACT_V1.as_bytes())
        || profile.generation != binding.head_generation.get()
        || selection_digest.is_zero()
    {
        return Err("cold policy does not describe this actual head and scorer".into());
    }
    let scope = serde_json::to_vec(&(
        CELL_HEAD_COLD_SCORER_CONTRACT_V1,
        identity.agent_id.as_str(),
        identity.spawn_generation,
        binding.binding_digest.into_array(),
        canonical_policy_profile_digest_v1(profile)?.into_array(),
        selection_digest.into_array(),
    ))?;
    Ok(AuthorityLeaseBinding {
        principal_id: identity.agent_id.to_string(),
        operation_class: "cell.head.cold-start.selected-numerical-use.v1".into(),
        destination_id: "hepta.agentd.intuition.policy".into(),
        scope_sha256: Digest32::of_bytes(&scope).into_array(),
        payload_sha256: binding.spec.artifact_digest.into_array(),
    })
}

pub struct CellHeadColdStartAuthorityV1 {
    pub verifier: AuthorityLeaseVerifier,
    pub lease_id: StableId,
    pub revision: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadColdAdmissionV1 {
    pub numerical: CellHeadShadowAdmissionV1,
    pub selection_digest: Digest32,
    pub activation_lease_digest: Digest32,
    pub policy_profile_digest: Digest32,
}

/// The scorer changes only utility. Confidence/OOD/calibration must come from
/// the evaluator's actual frozen measurements and are authenticated downstream.
pub struct CellHeadScoredPolicyInputV1 {
    pub request: CalibratedDecisionRequestV1,
    pub scoring: ScoringCommitmentV2,
    pub assignment: AssignmentCommitmentV2,
}

pub struct CellHeadColdAttemptV1 {
    pub numerical: CellHeadShadowAttemptV1,
    pub activation_postcheck: CellHeadColdStartResultV1<()>,
    pub selection_postcheck: CellHeadColdStartResultV1<()>,
    pub scored: CellHeadColdStartResultV1<CellHeadScoredPolicyInputV1>,
}

/// One immutable restart generation. The caller installs `new_policy_host` in
/// ordinary AgentdConfig and uses these computed inputs in its real invocation
/// provider. Reconfiguration requires a new selection, lease and host instance.
pub struct CellHeadColdStartPolicyV1 {
    identity: AgentdIdentity,
    model: CellHeadPublishedShadowV1,
    profile: CanonicalPolicyProfileV1,
    selection: SignedArtifactSelectionV1,
    selector: Arc<ArtifactSelectionVerifierV1>,
    selection_digest: Digest32,
    activation: CellHeadColdStartAuthorityV1,
    activation_binding: AuthorityLeaseBinding,
}

impl CellHeadColdStartPolicyV1 {
    #[allow(clippy::too_many_arguments)]
    pub fn load<W: AnchorWitnessStore>(
        identity: AgentdIdentity,
        published: PublishedCellHeadArtifactV1,
        source: &mut CellHeadPublicationSourceV1<'_, '_, W>,
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        clock: &dyn AuthorityClock,
        selection: SignedArtifactSelectionV1,
        selector: Arc<ArtifactSelectionVerifierV1>,
        profile: CanonicalPolicyProfileV1,
        activation: CellHeadColdStartAuthorityV1,
    ) -> CellHeadColdStartResultV1<Self> {
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        let verified = selector.verify(&selection, &current, now)?;
        if verified.artifact_id() != published.artifact_id() {
            return Err("selector chose another publication".into());
        }
        let selection_digest = verified.selection_digest();
        let model = published.load_shadow(source, owner, snapshot, payload, clock)?;
        let activation_binding = cell_head_cold_start_binding_v1(
            &identity,
            model.binding(),
            &profile,
            selection_digest,
        )?;
        activation.verifier.verify_use(
            activation.lease_id.as_str(),
            activation.revision,
            &activation_binding,
        )?;
        source.replay.check_current()?;
        Ok(Self {
            identity,
            model,
            profile,
            selection,
            selector,
            selection_digest,
            activation,
            activation_binding,
        })
    }

    pub fn binding(&self) -> &CellActionHeadBindingV1 {
        self.model.binding()
    }
    pub fn profile(&self) -> &CanonicalPolicyProfileV1 {
        &self.profile
    }

    /// Full immutable pins are derived from the selected numerical model.
    /// Trust and the existing ledger remain real owners supplied by the host.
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
                model_artifact_digest: self.model.binding().spec.artifact_digest,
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
