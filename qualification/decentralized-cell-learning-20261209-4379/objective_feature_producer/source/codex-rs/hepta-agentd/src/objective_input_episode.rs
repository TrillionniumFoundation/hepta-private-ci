//! Join exact historical objective features to a current sealed Episode.
//!
//! The original Generator must already attest Decision -> Replay source using
//! the existing relation protocol. This does not infer missing state, teacher
//! propensities, live model utility, or a physical pre-action Encoder call.

use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::OwnerLearningEpisodeProjectionV1;
use codex_hepta_learning_ledger::OwnerLearningEpisodeV1;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use super::AgentdObjectiveFeatureWitnessV1;
use super::ObjectiveInputFeatureErrorV1;
use super::ObjectiveSemanticEncoderProfileV1;
use crate::DecisionReplayBindingErrorV1;
use crate::SignedDecisionReplayBindingV1;
use crate::verify_decision_replay_bindings_v1;

#[derive(Debug, thiserror::Error)]
pub enum ObjectiveEpisodeFeatureErrorV1 {
    #[error("objective Episode feature source: {0}")]
    Feature(#[from] ObjectiveInputFeatureErrorV1),
    #[error("objective Episode ledger: {0}")]
    Ledger(#[from] ProductionLedgerError),
    #[error("objective Episode original Generator relation: {0}")]
    Relation(#[from] DecisionReplayBindingErrorV1),
    #[error("objective Episode binding: {0}")]
    Binding(&'static str),
}

/// Borrowed, currently checked input/target pair. The Episode retains missing,
/// pending, censored, corrected and revoked-label semantics from its owner.
/// No public constructor turns a caller-authored row into this view.
pub struct AgentdObjectiveEpisodeFeaturesV1<'a> {
    episode: &'a OwnerLearningEpisodeV1,
    features: &'a SharedFeatureBatchV1,
    binding_digest: Digest32,
    source_relation_digest: Digest32,
}

impl AgentdObjectiveEpisodeFeaturesV1<'_> {
    pub fn episode(&self) -> &OwnerLearningEpisodeV1 {
        self.episode
    }

    pub fn features(&self) -> &SharedFeatureBatchV1 {
        self.features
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
}

impl AgentdObjectiveFeatureWitnessV1 {
    /// Revalidate the real source and exact ledger cut, then verify the complete
    /// original-Generator relation set, then recheck source permission and the
    /// ledger cut. The complete dataset must be related to this Replay source;
    /// arbitrary mixed-source cohorts are not admitted by this interface.
    /// The caller must still interpret the model's parameter scope. No model
    /// update, holdout consumption or tool effect occurs. Cross-owner checks
    /// are not a distributed atomic lease.
    pub async fn join_learning_episode<'a>(
        &'a self,
        store: &CognitiveStore,
        ledger: &LedgerWriter,
        projection: &'a OwnerLearningEpisodeProjectionV1,
        expected_profile: &ObjectiveSemanticEncoderProfileV1,
        decision_event_digest: Digest32,
        bindings: &[SignedDecisionReplayBindingV1],
    ) -> Result<AgentdObjectiveEpisodeFeaturesV1<'a>, ObjectiveEpisodeFeatureErrorV1> {
        let now = crate::authbus_ingress::now_ms()
            .map_err(|_| ObjectiveEpisodeFeatureErrorV1::Binding("host clock"))?;
        projection.revalidate(ledger, now)?;
        self.read_features(store, expected_profile).await?;
        let now = crate::authbus_ingress::now_ms()
            .map_err(|_| ObjectiveEpisodeFeatureErrorV1::Binding("host clock"))?;
        projection.revalidate(ledger, now)?;
        let records = ledger.read_dataset_records(projection.dataset(), now)?;
        let relation = verify_decision_replay_bindings_v1(
            &self.replay.source,
            self.replay.source.consumer(),
            projection.dataset(),
            &records,
            ledger.verifier(),
            bindings,
            now,
        )?;
        let episode = projection
            .episodes()
            .iter()
            .find(|episode| episode.decision_event_digest() == decision_event_digest)
            .ok_or(ObjectiveEpisodeFeatureErrorV1::Binding(
                "exact Decision event",
            ))?;
        if &episode.teacher_decision().episode_id != self.run_id() {
            return Err(ObjectiveEpisodeFeatureErrorV1::Binding(
                "captured run Episode",
            ));
        }
        if episode.input().objective_digest != self.objective_digest() {
            return Err(ObjectiveEpisodeFeatureErrorV1::Binding(
                "captured objective",
            ));
        }
        let binding_digest = Digest32::of_parts(&[
            b"hepta.agentd.objective-episode-feature-input.v1",
            self.witness_digest.as_array(),
            projection.dataset().snapshot.dataset_digest.as_array(),
            episode.decision_event_digest().as_array(),
            relation.as_array(),
        ]);
        let features = self.read_features(store, expected_profile).await?;
        let now = crate::authbus_ingress::now_ms()
            .map_err(|_| ObjectiveEpisodeFeatureErrorV1::Binding("host clock"))?;
        projection.revalidate(ledger, now)?;
        Ok(AgentdObjectiveEpisodeFeaturesV1 {
            episode,
            features,
            binding_digest,
            source_relation_digest: relation,
        })
    }
}
