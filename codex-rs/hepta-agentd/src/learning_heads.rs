//! Derive the two declared actions from the frozen heads before evaluation.
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_learning_artifacts::CellCompatibilityBundleV1;
use codex_hepta_types::StableId;

use super::AgentdTerminalFitV1;
use super::AgentdTerminalPairV1;
use super::AgentdTerminalProbeV1;
use super::Digest32;
use super::Error;
use super::INVALID;
use super::Observation;
use super::SharedTerminalRuntimeHandleV1;
use super::Snapshot;
use super::Stage;
use super::TerminalCellProfileV1;
use super::require_stage;
use super::terminal_fit_rule_v1;

/// The existing host supplies the original fit as well as the persisted bytes.
/// The payload can never supply its own admission pin.
pub struct AgentdTerminalHeadV1<'a> {
    pub fitted: &'a AgentdTerminalFitV1,
    pub profile: &'a TerminalCellProfileV1,
    pub payload: &'a [u8],
}

pub enum AgentdTerminalParentV1<'a> {
    /// Explicit genesis only. The original component commits to the UTF-8
    /// bytes of `constant-` followed by the action ID.
    Constant(StableId),
    Learned(AgentdTerminalHeadV1<'a>),
}

impl AgentdTerminalHeadV1<'_> {
    fn action(&self, bundle: &CellCompatibilityBundleV1) -> Result<StableId, Error> {
        let Observation::Training {
            candidate,
            artifact_bytes,
            ..
        } = &self.fitted.observation
        else {
            return Err(INVALID);
        };
        let profile = self.profile;
        let artifact = self.fitted.trained.artifact();
        let lineage = bundle.training_lineage.as_ref().ok_or(INVALID)?;
        if candidate.as_ref() != bundle
            || *artifact_bytes != self.payload.len() as u64
            || terminal_fit_rule_v1(profile)? != lineage.update_rule
            || artifact.dataset_digest != lineage.dataset
            || artifact.artifact_id != bundle.artifact_id
            || artifact.artifact_id != profile.artifact_id
            || artifact.generation != bundle.generation
            || profile.generation != bundle.generation
            || artifact.objective_digest != profile.objective_digest
            || artifact.sensor_core_digest != profile.run_snapshot_digest
        {
            return Err(INVALID);
        }
        let loaded = LoadedTabularOperatorV1::from_pinned_payload(
            self.payload,
            &TabularPayloadPinV1 {
                payload_digest: bundle.components.heads,
                artifact_digest: artifact.artifact_digest,
                objective_digest: profile.objective_digest,
                dataset_digest: lineage.dataset,
                sensor_core_digest: profile.run_snapshot_digest,
                training_profile_digest: artifact.training_profile_digest,
                generation: bundle.generation,
            },
        )
        .map_err(|_| INVALID)?;
        if loaded.artifact_id() != &bundle.artifact_id {
            return Err(INVALID);
        }
        let mut actions = profile.action_ids.iter().collect::<Vec<_>>();
        actions.sort_unstable();
        if actions.windows(2).any(|pair| pair[0] == pair[1]) {
            return Err(INVALID);
        }
        // Keep the lexicographically first ID on a within-head tie.
        let mut best = None;
        for action in actions {
            let value = loaded
                .predict(&profile.sensor_id, action)
                .map_err(|_| INVALID)?
                .value;
            if best.is_none_or(|(score, _)| value > score) {
                best = Some((value, action));
            }
        }
        best.map(|(_, id)| id.clone()).ok_or(INVALID)
    }
}

impl AgentdTerminalPairV1 {
    /// A distinct profile prevents exchanging a pair of host-declared
    /// actions for the model-derived pair in the same frozen request.
    #[must_use]
    pub fn model_evaluation_profile() -> Digest32 {
        Digest32::of_bytes(b"paired-pinned-heads-exact-score-strict-win-v1")
    }

    /// Verify both models before taking the ledger cursor. Both run IDs
    /// are assigned in advance. Task allocation still belongs to the host.
    pub async fn open_models(
        terminal: &SharedTerminalRuntimeHandleV1,
        frozen: &Snapshot,
        proposal: AgentdTerminalHeadV1<'_>,
        incumbent: AgentdTerminalParentV1<'_>,
        runs: [StableId; 2],
    ) -> Result<Self, Error> {
        let profile_id = frozen.request.evaluation_profile;
        if profile_id != Self::model_evaluation_profile()
            && profile_id != Self::priced_model_profile()
        {
            return Err(INVALID);
        }
        let profile = proposal.profile;
        let (decision, baseline) = Self::pinned_actions(frozen, &proposal, incumbent)?;
        let [first, second] = runs;
        Self::bind(
            terminal,
            frozen,
            profile,
            AgentdTerminalProbeV1 {
                run: first,
                action: decision,
            },
            AgentdTerminalProbeV1 {
                run: second,
                action: baseline,
            },
            profile_id,
        )
        .await
    }

    /// Use the same fit, payload and parent checks for single and panel evaluation.
    /// The caller separately binds the frozen request to its evaluation profile.
    pub(super) fn pinned_actions(
        frozen: &Snapshot,
        proposal: &AgentdTerminalHeadV1<'_>,
        incumbent: AgentdTerminalParentV1<'_>,
    ) -> Result<(StableId, StableId), Error> {
        require_stage(frozen, Stage::Evaluation)?;
        let profile = proposal.profile;
        let expected = &frozen.receipts.last().ok_or(INVALID)?.observation;
        let Observation::Training { candidate, .. } = expected else {
            return Err(INVALID);
        };
        if &proposal.fitted.observation != expected {
            return Err(INVALID);
        }
        let decision = proposal.action(candidate)?;
        let parent = &frozen.request.selected_bundle;
        let baseline = match incumbent {
            AgentdTerminalParentV1::Constant(id) => {
                let content = format!("constant-{}", id.as_str());
                if parent.training_lineage.is_some()
                    || parent.rollback_predecessor.is_some()
                    || Digest32::of_bytes(content.as_bytes()) != parent.components.heads
                {
                    return Err(INVALID);
                }
                id
            }
            AgentdTerminalParentV1::Learned(input) => {
                if input.profile.objective_digest != profile.objective_digest
                    || input.profile.sensor_id != profile.sensor_id
                    || input.profile.run_snapshot_digest != profile.run_snapshot_digest
                    || input.profile.unit_profile_digest != profile.unit_profile_digest
                    || input.profile.action_ids != profile.action_ids
                {
                    return Err(INVALID);
                }
                input.action(parent)?
            }
        };
        Ok((decision, baseline))
    }
}
