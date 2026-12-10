//! Original-Generator relation for an owner-read Decision without an Outcome.
//!
//! This separate domain is not a reward dataset receipt. It joins one exact
//! Decision to its authorized historical Objective source. It does not infer
//! missing behavior probabilities, a full action-state trace, or utility.

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::OwnerLearningDecisionProjectionV1;
use codex_hepta_learning_ledger::OwnerLearningDecisionV1;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::AgentdObjectiveReplayInputV1;
use super::ObjectiveInputReplayErrorV1;

#[path = "objective_input_decision_statistics.rs"]
mod statistics;
pub use statistics::ObjectiveDecisionStatisticsErrorV1;
pub use statistics::ObjectiveDecisionStatisticsV1;

/// Material for the existing original Generator to sign. Public fields are
/// claims; only the checked private joined view binds an active owner record.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DecisionSupervisionReplayBindingV1 {
    pub ledger_binding_digest: Digest32,
    pub projection_digest: Digest32,
    pub decision_record_id: StableId,
    pub decision_event_digest: Digest32,
    pub decision_support_digest: Digest32,
    pub source_owner: AgentId,
    pub source_policy_id: Digest32,
    pub source_policy_revision: u64,
    pub source_support_digest: Digest32,
    pub consumer: AgentId,
    pub consumer_workspace_digest: Digest32,
    pub parameter_scope: String,
    pub artifact_consumer: AgentId,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SignedDecisionSupervisionReplayBindingV1 {
    pub binding: DecisionSupervisionReplayBindingV1,
    pub evidence: SignedLearningEvidenceV1,
}

#[derive(Debug, thiserror::Error)]
pub enum ObjectiveDecisionFeatureErrorV1 {
    #[error("objective Decision binding: {0}")]
    Binding(&'static str),
    #[error("objective Decision current source: {0}")]
    Source(#[from] ObjectiveInputReplayErrorV1),
    #[error("objective Decision current ledger: {0}")]
    Ledger(#[from] ProductionLedgerError),
    #[error("objective Decision original Generator evidence: {0}")]
    Evidence(#[from] SignedEvidenceError),
    #[error("objective Decision semantic feature: {0}")]
    SemanticFeature(#[from] super::ObjectiveInputFeatureErrorV1),
    #[error("objective Decision JSON feature: {0}")]
    JsonFeature(#[from] super::ObjectiveJsonFeatureErrorV1),
}

/// A single source-authenticated supervised row, not a complete training cohort.
/// The source identity is stable across requests; the current binding is not.
/// Exported feature copies cannot be recalled. Revalidate before each later use.
pub struct AgentdObjectiveDecisionFeaturesV1<'a> {
    replay: &'a AgentdObjectiveReplayInputV1,
    projection: &'a OwnerLearningDecisionProjectionV1,
    decision: &'a OwnerLearningDecisionV1,
    features: &'a SharedFeatureBatchV1,
    signed: &'a SignedDecisionSupervisionReplayBindingV1,
    profile_digest: Digest32,
    source_member_digest: Digest32,
    binding_digest: Digest32,
    source_relation_digest: Digest32,
}

impl AgentdObjectiveDecisionFeaturesV1<'_> {
    pub fn decision(&self) -> &OwnerLearningDecisionV1 {
        self.decision
    }

    pub fn features(&self) -> &SharedFeatureBatchV1 {
        self.features
    }

    /// Logical ledger plus exact original Decision event. Request ids, current
    /// cut, source-policy revisions and Encoder invocations are not sample ids.
    pub fn source_member_digest(&self) -> Digest32 {
        self.source_member_digest
    }

    pub fn profile_digest(&self) -> Digest32 {
        self.profile_digest
    }

    pub fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }

    pub fn source_relation_digest(&self) -> Digest32 {
        self.source_relation_digest
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// Memory and ledger currentness are checked again, including live signer
    /// expiry. These checks do not create a cross-owner transaction or lease.
    pub async fn revalidate(
        &self,
        store: &CognitiveStore,
        ledger: &LedgerWriter,
    ) -> Result<(), ObjectiveDecisionFeatureErrorV1> {
        validate_join_source(
            self.replay,
            store,
            ledger,
            self.projection,
            self.decision.decision_event_digest(),
            self.signed,
        )
        .await?;
        Ok(())
    }
}

/// Independent domain; an old reward-dataset relation signature cannot be
/// reinterpreted as a Decision-supervision relation or vice versa.
pub fn decision_supervision_replay_binding_payload_v1(
    binding: &DecisionSupervisionReplayBindingV1,
) -> Result<Vec<u8>, ObjectiveDecisionFeatureErrorV1> {
    let digests = [
        binding.ledger_binding_digest,
        binding.projection_digest,
        binding.decision_event_digest,
        binding.decision_support_digest,
        binding.source_policy_id,
        binding.source_support_digest,
        binding.consumer_workspace_digest,
    ];
    if digests.iter().copied().any(Digest32::is_zero)
        || binding.source_policy_revision == 0
        || binding.parameter_scope.trim().is_empty()
        || binding.parameter_scope.len() > 128
        || binding.parameter_scope.as_bytes().contains(&0)
        || binding.consumer != binding.artifact_consumer
    {
        return Err(ObjectiveDecisionFeatureErrorV1::Binding("relation fields"));
    }
    let mut bytes = b"hepta.agentd.decision-supervision-replay-binding.v1\0".to_vec();
    for value in [
        binding.decision_record_id.as_str(),
        binding.source_owner.as_str(),
        binding.consumer.as_str(),
        binding.artifact_consumer.as_str(),
        binding.parameter_scope.as_str(),
    ] {
        bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
        bytes.extend_from_slice(value.as_bytes());
    }
    for digest in digests {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&binding.source_policy_revision.to_be_bytes());
    Ok(bytes)
}

fn derive_relation(
    source: &SharedExperienceUseV1,
    projection: &OwnerLearningDecisionProjectionV1,
    decision: &OwnerLearningDecisionV1,
) -> Result<DecisionSupervisionReplayBindingV1, ObjectiveDecisionFeatureErrorV1> {
    let SharedExperiencePurposeV1::Replay {
        parameter_scope,
        artifact_consumer,
    } = source.purpose()
    else {
        return Err(ObjectiveDecisionFeatureErrorV1::Binding("Replay purpose"));
    };
    let parse = |value: &str| {
        value
            .parse()
            .map_err(|_| ObjectiveDecisionFeatureErrorV1::Binding("source digest"))
    };
    let binding = DecisionSupervisionReplayBindingV1 {
        ledger_binding_digest: projection.ledger_binding_digest(),
        projection_digest: projection.binding_digest(),
        decision_record_id: decision.teacher_decision().record_id.clone(),
        decision_event_digest: decision.decision_event_digest(),
        decision_support_digest: decision.teacher_decision().support_digest,
        source_owner: source.owner_id().clone(),
        source_policy_id: parse(source.policy_id().as_str())?,
        source_policy_revision: source.policy_revision(),
        source_support_digest: parse(source.source_support_digest().as_str())?,
        consumer: source.consumer().agent_id().clone(),
        consumer_workspace_digest: parse(source.consumer().workspace_sha256().as_str())?,
        parameter_scope: parameter_scope.clone(),
        artifact_consumer: artifact_consumer.clone(),
    };
    decision_supervision_replay_binding_payload_v1(&binding)?;
    Ok(binding)
}

fn select_decision<'a>(
    replay: &AgentdObjectiveReplayInputV1,
    projection: &'a OwnerLearningDecisionProjectionV1,
    event: Digest32,
) -> Result<&'a OwnerLearningDecisionV1, ObjectiveDecisionFeatureErrorV1> {
    let decision = projection
        .decisions()
        .iter()
        .find(|decision| decision.decision_event_digest() == event)
        .ok_or(ObjectiveDecisionFeatureErrorV1::Binding(
            "exact Decision event",
        ))?;
    if decision.teacher_decision().episode_id != replay.observation.record().snapshot.run_id {
        return Err(ObjectiveDecisionFeatureErrorV1::Binding(
            "captured run Decision",
        ));
    }
    if decision.input().objective_digest != replay.observation.record().snapshot.objective_digest {
        return Err(ObjectiveDecisionFeatureErrorV1::Binding(
            "captured objective",
        ));
    }
    Ok(decision)
}

impl AgentdObjectiveReplayInputV1 {
    /// Read actual current owners to prepare a claim for the existing Generator.
    /// No signature is generated, no Decision is appended, and no label filled.
    pub async fn prepare_decision_supervision_relation(
        &self,
        store: &CognitiveStore,
        ledger: &LedgerWriter,
        projection: &OwnerLearningDecisionProjectionV1,
        decision_event: Digest32,
    ) -> Result<DecisionSupervisionReplayBindingV1, ObjectiveDecisionFeatureErrorV1> {
        projection.revalidate(ledger)?;
        self.read_observation(store).await?;
        let decision = select_decision(self, projection, decision_event)?;
        let binding = derive_relation(&self.source, projection, decision)?;
        self.read_observation(store).await?;
        projection.revalidate(ledger)?;
        Ok(binding)
    }
}

async fn validate_join_source<'a>(
    replay: &AgentdObjectiveReplayInputV1,
    store: &CognitiveStore,
    ledger: &LedgerWriter,
    projection: &'a OwnerLearningDecisionProjectionV1,
    event: Digest32,
    signed: &SignedDecisionSupervisionReplayBindingV1,
) -> Result<(&'a OwnerLearningDecisionV1, Digest32), ObjectiveDecisionFeatureErrorV1> {
    projection.revalidate(ledger)?;
    replay.read_observation(store).await?;
    let decision = select_decision(replay, projection, event)?;
    let expected = derive_relation(&replay.source, projection, decision)?;
    if signed.binding != expected {
        return Err(ObjectiveDecisionFeatureErrorV1::Binding(
            "Decision/source relation",
        ));
    }
    let payload = decision_supervision_replay_binding_payload_v1(&signed.binding)?;
    let now = crate::authbus_ingress::now_ms()
        .map_err(|_| ObjectiveDecisionFeatureErrorV1::Binding("host clock"))?;
    let verified = ledger.verifier().verify(
        LearningEvidenceRoleV1::Generator,
        &signed.evidence,
        &payload,
        now,
    )?;
    let principal = verified.principal();
    let original = decision.teacher_decision();
    if principal.principal_id != original.generator_id
        || verified.controller_id() != &original.generator_controller_id
        || principal.credential_chain_digest != original.generator_credential_chain_digest
        || principal.signing_key_digest != original.generator_signing_key_digest
        || principal.scope_digest != original.generator_scope_digest
        || principal.authority_epoch != original.generator_authority_epoch
    {
        return Err(ObjectiveDecisionFeatureErrorV1::Binding(
            "original Generator identity",
        ));
    }
    let mut receipt = payload;
    receipt.extend_from_slice(Digest32::of_bytes(&signed.evidence.signing_bytes()).as_array());
    receipt.extend_from_slice(&signed.evidence.signature);
    let relation = Digest32::of_bytes(&receipt);
    replay.read_observation(store).await?;
    projection.revalidate(ledger)?;
    // A source I/O wait may outlive a signer. Check live trust/expiry once more.
    let now = crate::authbus_ingress::now_ms()
        .map_err(|_| ObjectiveDecisionFeatureErrorV1::Binding("host clock"))?;
    ledger.verifier().verify(
        LearningEvidenceRoleV1::Generator,
        &signed.evidence,
        &decision_supervision_replay_binding_payload_v1(&signed.binding)?,
        now,
    )?;
    Ok((decision, relation))
}

/// Restricted helper called only after a private feature witness checks its own
/// exact expected profile and returns its own batch. Never a public row decoder.
pub(super) async fn join_decision_features<'a>(
    replay: &'a AgentdObjectiveReplayInputV1,
    features: &'a SharedFeatureBatchV1,
    witness_digest: Digest32,
    profile_digest: Digest32,
    store: &CognitiveStore,
    ledger: &LedgerWriter,
    projection: &'a OwnerLearningDecisionProjectionV1,
    event: Digest32,
    signed: &'a SignedDecisionSupervisionReplayBindingV1,
) -> Result<AgentdObjectiveDecisionFeaturesV1<'a>, ObjectiveDecisionFeatureErrorV1> {
    if witness_digest.is_zero() || profile_digest.is_zero() {
        return Err(ObjectiveDecisionFeatureErrorV1::Binding("feature identity"));
    }
    let (decision, relation) =
        validate_join_source(replay, store, ledger, projection, event, signed).await?;
    let source_member_digest = Digest32::of_parts(&[
        b"hepta.agentd.learning-decision-source-member.v1",
        projection.ledger_binding_digest().as_array(),
        decision.decision_event_digest().as_array(),
    ]);
    let binding_digest = Digest32::of_parts(&[
        b"hepta.agentd.objective-decision-features.v1",
        witness_digest.as_array(),
        profile_digest.as_array(),
        projection.binding_digest().as_array(),
        source_member_digest.as_array(),
        features.input_digest().as_array(),
        features.feature_digest().as_array(),
        relation.as_array(),
    ]);
    Ok(AgentdObjectiveDecisionFeaturesV1 {
        replay,
        projection,
        decision,
        features,
        signed,
        profile_digest,
        source_member_digest,
        binding_digest,
        source_relation_digest: relation,
    })
}
