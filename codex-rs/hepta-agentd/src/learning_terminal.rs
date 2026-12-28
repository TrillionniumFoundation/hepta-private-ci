//! Bridge the existing terminal dataset and bound fitting owners to the
//! learning journal. The host still owns evidence, budgets and permissions.
//! The byte counts below distinguish the signed freeze descriptor (a list of
//! references) from the materialized encoded model.
use std::time::Instant;

use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::CellTrainingLineageV1;
use codex_hepta_learning_artifacts::LearningIterationCoordinatorV1 as Coordinator;
use codex_hepta_learning_artifacts::LearningIterationObservationV1 as Observation;
use codex_hepta_learning_artifacts::LearningIterationSnapshotV1 as Snapshot;
use codex_hepta_learning_artifacts::LearningIterationStageV1 as Stage;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_types::Digest32;

use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeHandleV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedDecisionReplayBindingV1;

const INVALID: Error = Error::Binding("terminal learning operation");

#[path = "learning_forecast_read.rs"]
mod forecast_read;
pub use forecast_read::AgentdForecastInputV1;
pub use forecast_read::AgentdForecastPayloadV1;
pub use forecast_read::AgentdForecastReadV1;
pub use forecast_read::selected_forecast_use_v1;

#[path = "learning_forecast.rs"]
mod forecast;
pub use forecast::AgentdForecastBankReadV1;
pub use forecast::AgentdForecastBankV1;
pub use forecast::AgentdForecastTrialV1;
pub use forecast::selected_forecast_probe_v1;
pub use forecast::selected_forecast_replica_v1;
pub use forecast::selected_success_unit_v1;

#[path = "learning_heads.rs"]
mod heads;
pub use heads::AgentdTerminalHeadV1;
pub use heads::AgentdTerminalParentV1;
#[path = "learning_pair.rs"]
mod pair;
#[path = "learning_price.rs"]
mod price;
pub use pair::AgentdTerminalComparisonV1;
pub use pair::AgentdTerminalPairV1;
pub use pair::AgentdTerminalPanelV1;
pub use pair::AgentdTerminalProbeV1;
pub use pair::AgentdTerminalUseV1;

/// An immutable, owner-returned snapshot. The caller supplies the signed
/// freeze plan. The next stage requires a separate Generator attestation.
pub struct AgentdTerminalDatasetV1 {
    receipt: Box<DatasetSnapshotReceiptV3>,
    observation: Observation,
    predecessor: Digest32,
}

impl AgentdTerminalDatasetV1 {
    pub fn observation(&self) -> &Observation {
        &self.observation
    }

    pub fn receipt(&self) -> &DatasetSnapshotReceiptV3 {
        &self.receipt
    }

    /// Call once, after the Dataset reservation. Verify the descriptor before
    /// using it for accounting. The signed plan must still match the owner's
    /// ledger at freeze time. No permission to copy the records is implied.
    pub async fn freeze(
        terminal: &SharedTerminalRuntimeHandleV1,
        frozen: &Snapshot,
        plan: DatasetFreezePlanV2,
        evidence: SignedLearningEvidenceV1,
    ) -> Result<Self, Error> {
        require_stage(frozen, Stage::Dataset)?;
        let request = &frozen.request;
        let Observation::Experience { episode_digest, .. } = frozen.receipts[0].observation else {
            return Err(INVALID);
        };
        if plan.objective_digest != request.envelope.objective_digest
            || evidence.trust_digest != frozen.owners.evidence_trust_digest
        {
            return Err(INVALID);
        }
        let Reply::Snapshot(ledger) = terminal.call(Request::Snapshot).await? else {
            return Err(INVALID);
        };
        let bytes = dataset_freeze_signing_payload_v2(&ledger, &plan)?.len() as u64;
        if bytes > request.budget.maximum_dataset_bytes {
            return Err(INVALID);
        }
        let Reply::Dataset(receipt) = terminal
            .call(Request::Freeze {
                plan,
                evidence: Box::new(evidence),
            })
            .await?
        else {
            return Err(INVALID);
        };
        let snapshot = &receipt.snapshot;
        let rows = u32::try_from(snapshot.source_record_digests.len()).map_err(|_| INVALID)?;
        if snapshot.ledger_head_digest != ledger.head_digest
            || snapshot.objective_digest != request.envelope.objective_digest
            || rows > request.budget.maximum_dataset_rows
            || !snapshot
                .source_record_digests
                .contains(&request.completed_task_receipt)
        {
            return Err(INVALID);
        }
        let observation = Observation::Dataset {
            snapshot_digest: snapshot.dataset_digest,
            episode_digest,
            withdrawal_frontier: receipt.revocation_cut_digest,
            rows,
            bytes,
        };
        Ok(Self {
            receipt,
            observation,
            predecessor: frozen.head_digest,
        })
    }

    fn check_fit(
        &self,
        frozen: &Snapshot,
        profile: &TerminalCellProfileV1,
        bindings: usize,
    ) -> Result<Digest32, Error> {
        require_stage(frozen, Stage::Training)?;
        let parent = &frozen.request.selected_bundle;
        let acknowledged = &frozen.receipts[1];
        if acknowledged.predecessor != self.predecessor
            || acknowledged.observation != self.observation
            || profile.objective_digest != frozen.request.envelope.objective_digest
            || profile.generation != parent.generation.next().map_err(|_| INVALID)?
            || profile.artifact_id == parent.artifact_id
            || bindings > self.receipt.snapshot.source_record_digests.len()
        {
            return Err(INVALID);
        }

        Ok(self.receipt.snapshot.dataset_digest)
    }

    /// Only a new Training reservation can initiate this call. A lost
    /// response requires external reconciliation. This method never retries.
    pub async fn fit(
        self,
        terminal: &SharedTerminalRuntimeHandleV1,
        frozen: &Snapshot,
        policy_id: Sha256Digest,
        profile: TerminalCellProfileV1,
        source_bindings: Vec<SignedDecisionReplayBindingV1>,
    ) -> Result<AgentdTerminalFitV1, Error> {
        let dataset = self.check_fit(frozen, &profile, source_bindings.len())?;
        let rule = terminal_fit_rule_v1(&profile)?;
        let start = Instant::now();
        let Reply::Candidate(trained) = terminal
            .call(Request::TrainBound {
                policy_id,
                dataset: self.receipt,
                profile,
                source_bindings,
            })
            .await?
        else {
            return Err(INVALID);
        };

        let observation = training_observation(frozen, trained.artifact(), dataset, rule, start)?;
        Ok(AgentdTerminalFitV1 {
            trained,
            observation,
        })
    }

    /// Request a factual prediction head only. The owner verifies the entire
    /// signed choice set before fitting all non-reserved actions. This path
    /// does not estimate the value of an alternative or yield a Publish token.
    pub async fn fit_selected_forecast(
        self,
        terminal: &SharedTerminalRuntimeHandleV1,
        frozen: &Snapshot,
        policy_id: Sha256Digest,
        profile: TerminalCellProfileV1,
        source_bindings: Vec<SignedDecisionReplayBindingV1>,
    ) -> Result<AgentdSelectedForecastV1, Error> {
        let dataset = self.check_fit(frozen, &profile, source_bindings.len())?;
        if profile.producer_id != frozen.owners.trainer
            || frozen.request.evaluation_profile != selected_forecast_evaluation_v1()
        {
            return Err(INVALID);
        }
        let rule = selected_forecast_rule_v1(&profile)?;
        let start = Instant::now();
        let Reply::Forecast(artifact) = terminal
            .call(Request::TrainForecast {
                policy_id,
                dataset: self.receipt,
                profile,
                source_bindings,
            })
            .await?
        else {
            return Err(INVALID);
        };
        let observation = training_observation(frozen, &artifact, dataset, rule, start)?;
        Ok(AgentdSelectedForecastV1 {
            artifact,
            observation,
        })
    }
}

fn training_observation(
    frozen: &Snapshot,
    artifact: &TabularOperatorArtifactV1,
    dataset: Digest32,
    rule: Digest32,
    start: Instant,
) -> Result<Observation, Error> {
    let parent = &frozen.request.selected_bundle;
    let bytes = encode_tabular_payload_v1(artifact).map_err(|_| INVALID)?;
    let milliseconds = u64::try_from(start.elapsed().as_nanos().div_ceil(1_000_000))
        .map_err(|_| INVALID)?
        .max(1);
    if artifact.dataset_digest != dataset
        || bytes.len() as u64 > frozen.request.budget.maximum_artifact_bytes
        || milliseconds > frozen.request.budget.maximum_training_milliseconds
    {
        return Err(INVALID);
    }
    let source_bundle = parent.digest().map_err(|_| INVALID)?;
    let mut candidate = parent.clone();
    candidate.generation = artifact.generation;
    candidate.artifact_id = artifact.artifact_id.clone();
    candidate.components.heads = Digest32::of_bytes(&bytes);
    candidate.rollback_predecessor = Some(source_bundle);
    candidate.training_lineage = Some(CellTrainingLineageV1 {
        source_bundle,
        dataset,
        update_rule: rule,
        evaluation_profile: frozen.request.evaluation_profile,
    });
    let observation = Observation::Training {
        candidate: Box::new(candidate),
        steps: 1,
        milliseconds,
        artifact_bytes: bytes.len() as u64,
    };

    Ok(observation)
}

pub struct AgentdSelectedForecastV1 {
    pub artifact: Box<TabularOperatorArtifactV1>,
    pub observation: Observation,
}

/// A held-out prediction error profile, separate from model action choice.
pub fn selected_forecast_evaluation_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.agentd.selected-forecast.absolute-error.v1\0")
}

/// Freeze the complete candidate universe and an explicit, separate training rule.
pub fn selected_forecast_rule_v1(profile: &TerminalCellProfileV1) -> Result<Digest32, Error> {
    let strict = terminal_fit_rule_v1(profile)?;
    let ids = profile
        .action_ids
        .iter()
        .collect::<std::collections::BTreeSet<_>>();
    if ids.len() != profile.action_ids.len()
        || ids.len() < 2
        || !ids.iter().any(|id| id.as_str() == "abstain")
        || !(1..=4096).contains(&profile.minimum_samples_per_action)
    {
        return Err(INVALID);
    }
    let mut material = b"hepta.agentd.selected-forecast.v1\0".to_vec();
    material.extend_from_slice(strict.as_array());
    Ok(Digest32::of_bytes(&material))
}

fn require_stage(frozen: &Snapshot, expected: Stage) -> Result<(), Error> {
    let state = Coordinator::from_snapshot(frozen.clone()).map_err(|_| INVALID)?;
    if state.next_stage() != Some(expected)
        || super::learning_runtime::now_seconds().map_err(|_| INVALID)?
            >= frozen.request.envelope.expiry_unix_seconds
    {
        return Err(INVALID);
    }
    Ok(())
}

/// Freeze the full terminal fit profile before requesting the first stage.
/// The source and signed bindings are subsequently checked by TrainBound.
pub fn terminal_fit_rule_v1(profile: &TerminalCellProfileV1) -> Result<Digest32, Error> {
    if profile.action_ids.is_empty() || profile.action_ids.len() > 128 {
        return Err(INVALID);
    }
    let mut material = b"hepta.agentd.terminal-fit.strict.v1\0".to_vec();
    material.extend_from_slice(profile.objective_digest.as_array());
    material.extend_from_slice(profile.run_snapshot_digest.as_array());
    material.extend_from_slice(profile.unit_profile_digest.as_array());
    material.extend_from_slice(&profile.generation.get().to_be_bytes());
    material.extend_from_slice(&(profile.minimum_samples_per_action as u64).to_be_bytes());
    for id in [
        &profile.artifact_id,
        &profile.producer_id,
        &profile.sensor_id,
    ]
    .into_iter()
    .chain(profile.action_ids.iter())
    {
        let value = id.as_str().as_bytes();
        material.extend_from_slice(&(value.len() as u64).to_be_bytes());
        material.extend_from_slice(value);
    }
    Ok(Digest32::of_bytes(&material))
}

/// A candidate and its measured observation. Neither is an adoption grant.
pub struct AgentdTerminalFitV1 {
    pub trained: Box<SharedTerminalCandidateV1>,
    pub observation: Observation,
}
