//! Read the selected factual forecast on task C after the owner commits
//! Selection. The base policy still chooses the action. The forecast may
//! inform a consumer, but cannot authorize any replacement action.
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::StableId;

use super::Coordinator;
use super::Digest32;
use super::Error;
use super::INVALID;
use super::Observation;
use super::Snapshot;
use super::Stage;
use super::TerminalCellProfileV1;
use super::require_stage;
use super::selected_forecast_evaluation_v1;
use super::selected_forecast_rule_v1;
use super::selected_success_unit_v1;
use crate::IntuitionPolicyLearningSink;
use crate::PreparedAgentdIntuitionDecisionV3;

pub struct AgentdForecastInputV1<'a> {
    pub prepared: &'a PreparedAgentdIntuitionDecisionV3,
    pub predecessor: Digest32,
    pub signature: &'a SignedLearningEvidenceV1,
    pub sink: &'a IntuitionPolicyLearningSink,
}

/// The pin comes from training, never from the supplied candidate file.
pub struct AgentdForecastPayloadV1<'a> {
    pub bytes: &'a [u8],
    pub training_profile_digest: Digest32,
}

/// A task-local estimate. This is not proof that a downstream consumer
/// accepted the value, or a NextUse receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdForecastReadV1 {
    pub run_id: StableId,
    pub action_id: StableId,
    pub bundle: Digest32,
    pub prediction_q32: u64,
    pub retained: bool,
    pub input_digest: Digest32,
}

pub fn selected_forecast_use_v1(frozen: &Snapshot) -> Result<StableId, Error> {
    require_stage(frozen, Stage::NextUse)?;
    if frozen.request.evaluation_profile != selected_forecast_evaluation_v1() {
        return Err(INVALID);
    }
    let key = Digest32::of_parts(&[
        b"hepta.agentd.selected-forecast.use.v1",
        frozen.request.operation_id.as_str().as_bytes(),
        frozen.head_digest.as_array(),
    ]);
    StableId::new(format!("use.{key}")).map_err(|_| INVALID)
}

impl AgentdForecastReadV1 {
    /// Use a trusted owner snapshot. Reconfirm authority at consumption.
    /// This profile compares an initial authenticated scorer with one
    /// supervised forecast. A retained parent never loads a losing payload.
    pub fn read(
        frozen: &Snapshot,
        profile: &TerminalCellProfileV1,
        input: AgentdForecastInputV1<'_>,
        payload: Option<AgentdForecastPayloadV1<'_>>,
    ) -> Result<Self, Error> {
        let run = selected_forecast_use_v1(frozen)?;
        let request = &frozen.request;
        let coord = Coordinator::from_snapshot(frozen.clone()).map_err(|_| INVALID)?;
        let chosen = coord.next_task_bundle().ok_or(INVALID)?;
        let bundle = chosen.digest().map_err(|_| INVALID)?;
        let trained = coord.candidate().ok_or(INVALID)?;
        let lineage = trained.training_lineage.as_ref().ok_or(INVALID)?;
        let parent = &request.selected_bundle;
        let retained = chosen == parent;
        let record = frozen.receipts.last().ok_or(INVALID)?;
        let Observation::Selection {
            candidate_bundle,
            selection_digest,
        } = &record.observation
        else {
            return Err(INVALID);
        };
        let training = frozen
            .receipts
            .iter()
            .find(|r| r.observation.stage() == Stage::Training)
            .ok_or(INVALID)?;
        let Observation::Training { artifact_bytes, .. } = &training.observation else {
            return Err(INVALID);
        };
        let (heads, reference) = input
            .prepared
            .selected_forecast_reference()
            .ok_or(INVALID)?;
        let original = input.sink.witnessed_native_decision_v1(
            &run,
            input.predecessor,
            input.prepared,
            input.signature,
        )?;
        let decision = &original.decision;
        let action = decision.selected_candidate_id.clone();
        if *candidate_bundle != bundle
            || (!retained && chosen != trained)
            || run == request.source_run_id
            || profile.artifact_id != trained.artifact_id
            || profile.generation != trained.generation
            || profile.producer_id != frozen.owners.trainer
            || lineage.source_bundle != parent.digest().map_err(|_| INVALID)?
            || lineage.update_rule != selected_forecast_rule_v1(profile)?
            || lineage.evaluation_profile != request.evaluation_profile
            || profile.unit_profile_digest != selected_success_unit_v1()
            || profile.objective_digest != request.envelope.objective_digest
            || profile.objective_digest != decision.objective_digest
            || profile.run_snapshot_digest != decision.run_snapshot_digest
            || action.as_str() == "abstain"
            || heads != parent.components.heads
            || reference > 1u64 << 32
        {
            return Err(INVALID);
        }
        let mut observed = decision.candidate_ids.clone();
        observed.sort();
        let mut expected = profile.action_ids.clone();
        expected.sort();
        if observed != expected || !expected.contains(&action) {
            return Err(INVALID);
        }
        let ledger = input
            .sink
            .with_writer(|w| w.snapshot())
            .map_err(|_| INVALID)??;
        let [first] = ledger.records() else {
            return Err(INVALID);
        };
        let LedgerEvent::AuthenticatedDecisionV2(actual) = &first.event else {
            return Err(INVALID);
        };
        if actual.record_id != decision.record_id
            || actual.episode_id != run
            || actual.support_digest != decision.support_digest
            || actual.selected_candidate_id != action
            || actual.objective_digest != profile.objective_digest
            || actual.run_snapshot_digest != profile.run_snapshot_digest
            || actual.candidate_ids != expected
            || actual.policy_digest != decision.policy_digest
        {
            return Err(INVALID);
        }
        let prediction_q32 = match (retained, payload) {
            (true, None) => reference,
            (false, Some(data)) => {
                if data.bytes.len() as u64 != *artifact_bytes {
                    return Err(INVALID);
                }
                let pinned = LoadedTabularOperatorV1::from_pinned_payload(
                    data.bytes,
                    &TabularPayloadPinV1 {
                        payload_digest: chosen.components.heads,
                        artifact_digest: training.evidence_digest,
                        objective_digest: profile.objective_digest,
                        dataset_digest: lineage.dataset,
                        sensor_core_digest: profile.run_snapshot_digest,
                        training_profile_digest: data.training_profile_digest,
                        generation: chosen.generation,
                    },
                )
                .map_err(|_| INVALID)?;
                if pinned.artifact_id() != &chosen.artifact_id {
                    return Err(INVALID);
                }
                let predicted = pinned
                    .predict(&profile.sensor_id, &action)
                    .map_err(|_| INVALID)?
                    .value;
                u64::try_from(predicted.raw()).map_err(|_| INVALID)?
            }
            _ => return Err(INVALID),
        };
        if prediction_q32 > 1u64 << 32 {
            return Err(INVALID);
        }
        let input_digest = Digest32::of_parts(&[
            b"hepta.agentd.selected-forecast.read.v1",
            frozen.head_digest.as_array(),
            selection_digest.as_array(),
            bundle.as_array(),
            input.prepared.prepared_digest().as_array(),
            ledger.head_digest.as_array(),
            first.event_digest.as_array(),
            &prediction_q32.to_be_bytes(),
        ]);
        Ok(Self {
            run_id: run,
            action_id: action,
            bundle,
            prediction_q32,
            retained,
            input_digest,
        })
    }
}
