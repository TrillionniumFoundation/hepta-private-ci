//! Current-source prediction errors on complete, disjoint terminal-mean datasets.
//! This is a descriptive selected-action eta=0 metric, not a policy value,
//! independence proof, calibration, adoption or permission to reuse data later.

use super::super::super::validate_final_sources;
use super::super::frozen_binding;
use super::LoadedCellTerminalCohortHeadV1;
use super::now_ms;
use crate::AgentdSharedReplayHostV1;
use crate::CellTerminalHeadErrorV1;
use crate::CellTerminalHeadPublicationErrorV1 as PublicationError;
use crate::FrozenCellTerminalCohortV1;
use crate::IntuitionPolicyLearningSink;
use codex_hepta_learning_artifacts as artifacts;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellHeadHistoricalErrorV1;
use codex_hepta_neuron::CellHeadPayloadPinV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::encode_cell_head_payload_v1;
use codex_hepta_neuron::load_pinned_cell_head_payload_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::collections::BTreeSet;

#[derive(Debug, thiserror::Error)]
pub enum CellTerminalHeldoutErrorV1 {
    #[error("heldout metric binding: {0}")]
    Binding(&'static str),
    #[error("current terminal source: {0}")]
    Source(#[from] CellTerminalHeadErrorV1),
    #[error("current published head: {0}")]
    Publication(#[from] PublicationError),
    #[error("historical numerical prediction: {0}")]
    Prediction(#[from] CellHeadHistoricalErrorV1),
    #[error("heldout integer metric overflow")]
    Arithmetic,
}
use CellTerminalHeldoutErrorV1 as Error;

/// Sums use exact squared Q24 words, hence Q48. For count > 0 the real MSE is
/// SSE / (count * 2^48). Count zero means no label and no defined MSE, not zero MSE.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTerminalHeldoutActionMetricV1 {
    pub action_id: StableId,
    pub count: u32,
    pub candidate_sse_q48: u128,
    pub prior_sse_q48: u128,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTerminalHeldoutRowV1 {
    pub decision_id: StableId,
    pub sample_id: Digest32,
    pub outcome_event_digest: Digest32,
    pub outcome_chain_digest: Digest32,
    pub action_id: StableId,
    pub feature_digest: Digest32,
    pub candidate_prediction_digest: Digest32,
    pub prior_prediction_digest: Digest32,
    pub target_q24: i64,
    pub candidate_q24: i64,
    pub prior_q24: i64,
}

/// Public numerical observations are not an authorization or an evaluation gate.
/// Labels are K's rounded Q24 targets; the private cohort retains original Q32
/// Outcomes. Micro sums weight rows equally; per-action entries follow contract
/// order. No behavior propensity is inferred or used as an importance weight.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTerminalHeldoutMetricV1 {
    pub training_dataset_digest: Digest32,
    pub heldout_dataset_digest: Digest32,
    pub training_source_digest: Digest32,
    pub heldout_source_digest: Digest32,
    pub profile_digest: Digest32,
    pub candidate_pin: CellHeadPayloadPinV1,
    pub prior_pin: CellHeadPayloadPinV1,
    pub rows: Vec<CellTerminalHeldoutRowV1>,
    pub count: u32,
    pub candidate_sse_q48: u128,
    pub prior_sse_q48: u128,
    pub per_action: Vec<CellTerminalHeldoutActionMetricV1>,
    pub metric_digest: Digest32,
    pub authority: AuthorityPosture,
}

struct CurrentDataset {
    records: Vec<LedgerRecord>,
    verifier: LearningEvidenceVerifierV1,
}

fn current_dataset(
    learning: &IntuitionPolicyLearningSink,
    frozen: &FrozenCellTerminalCohortV1,
) -> Result<CurrentDataset, Error> {
    learning
        .with_writer(|writer| -> Result<_, Error> {
            let records = writer
                .read_dataset_records(frozen.observed().dataset(), now_ms()?)
                .map_err(CellTerminalHeadErrorV1::from)?
                .into_iter()
                .cloned()
                .collect();
            Ok(CurrentDataset {
                records,
                verifier: writer.verifier().clone(),
            })
        })
        .map_err(CellTerminalHeadErrorV1::from)?
}

// Only the production caller samples actual time, after both independent writer
// locks and all owner I/O. Tests may inspect original windows, never supply a
// public replacement clock or verifier to the consuming API.
fn validate_final_datasets_at(
    training: &FrozenCellTerminalCohortV1,
    heldout: &FrozenCellTerminalCohortV1,
    train_current: &CurrentDataset,
    held_current: &CurrentDataset,
    now: u64,
) -> Result<(), Error> {
    for (frozen, current) in [(training, train_current), (heldout, held_current)] {
        if now < frozen.data.frozen_at {
            return Err(Error::Binding("final clock precedes frozen cohort"));
        }
        let records: Vec<_> = current.records.iter().collect();
        validate_final_sources(frozen.observed(), &records, &current.verifier, now)?;
    }
    Ok(())
}

impl AgentdSharedReplayHostV1 {
    /// Compare a real file-loaded candidate with its exact original prior on a
    /// separate complete owner cohort. Reads are successive observations, not a
    /// cross-owner atomic snapshot. Every call repeats source and registry checks.
    /// No fitting, Encoder execution, Cell transition or policy selection occurs.
    /// Only pure prediction/arithmetic failures may retain a fully revalidated
    /// cache. Source, binding and publication failures close this handle.
    #[allow(clippy::too_many_arguments)]
    pub async fn evaluate_cell_terminal_cohort_holdout_v1<W: AnchorWitnessStore>(
        &self,
        model: &mut LoadedCellTerminalCohortHeadV1,
        prior: &CellHeadV1,
        heldout: &FrozenCellTerminalCohortV1,
        cell: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        training_learning: &IntuitionPolicyLearningSink,
        heldout_learning: &IntuitionPolicyLearningSink,
        owner: &artifacts::LearningArtifactOwnerService,
    ) -> Result<CellTerminalHeldoutMetricV1, Error> {
        let mut cache = model.cache.take().ok_or(PublicationError::Closed)?;
        self.revalidate_cell_terminal_cohort_v1(&model.frozen, cell, definition, training_learning)
            .await?;
        self.revalidate_cell_terminal_cohort_v1(heldout, cell, definition, heldout_learning)
            .await?;
        model.spec.binding.require_frozen(&model.frozen)?;
        let training = &model.frozen;
        if training.data.profile != heldout.data.profile {
            return Err(Error::Binding("same complete terminal-mean profile"));
        }
        let mut decisions = BTreeSet::new();
        let mut samples = BTreeSet::new();
        let mut episodes = BTreeSet::new();
        let mut commits = BTreeSet::new();
        for entry in training.observed().entries() {
            let LedgerEvent::AuthenticatedDecisionV2(decision) = &entry.decision.event else {
                return Err(Error::Binding("authenticated training Decision"));
            };
            decisions.insert(decision.record_id.clone());
            samples.insert(entry.decision.event_digest);
            episodes.insert(decision.episode_id.clone());
            let anchor = entry.cell.checkpoint.commit_frame_anchor;
            commits.insert((anchor.sequence, anchor.checkpoint_digest));
        }
        for entry in heldout.observed().entries() {
            let LedgerEvent::AuthenticatedDecisionV2(decision) = &entry.decision.event else {
                return Err(Error::Binding("authenticated heldout Decision"));
            };
            let anchor = entry.cell.checkpoint.commit_frame_anchor;
            if decisions.contains(&decision.record_id)
                || samples.contains(&entry.decision.event_digest)
                || episodes.contains(&decision.episode_id)
                || commits.contains(&(anchor.sequence, anchor.checkpoint_digest))
            {
                return Err(Error::Binding(
                    "training/heldout Decision episode or physical Cell overlap",
                ));
            }
        }
        let contract = &training.data.profile.contract;
        contract
            .require_head(prior)
            .map_err(CellTerminalHeadErrorV1::from)?;
        if prior.head_digest() != contract.prior_digest || prior.cell_id() != model.head.cell_id() {
            return Err(Error::Binding(
                "original prior parameters and critic identity",
            ));
        }
        let bytes = encode_cell_head_payload_v1(prior).map_err(PublicationError::from)?;
        let prior_pin = CellHeadPayloadPinV1 {
            payload_digest: Digest32::of_bytes(&bytes),
            cell_id: prior.cell_id().clone(),
            generation: contract.generation,
            encoder_digest: contract.encoder_digest,
            head_digest: contract.prior_digest,
            input_width: contract.feature_width,
            action_width: contract.action_ids.len(),
        };
        // This generation belongs to the original prior, never the next candidate.
        let prior =
            load_pinned_cell_head_payload_v1(&bytes, &prior_pin).map_err(PublicationError::from)?;
        let now = now_ms()?;
        model.spec.require_owner(owner, now)?;
        if owner
            .withdrawal_registry()
            .is_withdrawn(heldout.observed().dataset().snapshot.dataset_digest)
        {
            return Err(Error::Binding("withdrawn heldout Dataset"));
        }
        let current = owner
            .current_registry_view(now)
            .map_err(PublicationError::from)?;
        model.spec.require_view(&current)?;
        cache
            .with_current(current, |_| ())
            .map_err(PublicationError::from)?;
        let numerical = match metric_values(model, heldout, &prior, prior_pin) {
            Ok(value) => Ok(value),
            Err(error @ (Error::Prediction(_) | Error::Arithmetic)) => Err(error),
            Err(error) => return Err(error),
        };
        self.revalidate_cell_terminal_cohort_v1(training, cell, definition, training_learning)
            .await?;
        self.revalidate_cell_terminal_cohort_v1(heldout, cell, definition, heldout_learning)
            .await?;
        let now = now_ms()?;
        model.spec.require_owner(owner, now)?;
        let current = owner
            .current_registry_view(now)
            .map_err(PublicationError::from)?;
        model.spec.require_view(&current)?;
        // Never nest the two learning locks, even when callers alias a sink.
        let train_current = current_dataset(training_learning, training)?;
        let held_current = current_dataset(heldout_learning, heldout)?;
        let final_now = now_ms()?;
        validate_final_datasets_at(training, heldout, &train_current, &held_current, final_now)?;
        model.spec.require_owner(owner, final_now)?;
        if owner
            .withdrawal_registry()
            .is_withdrawn(heldout.observed().dataset().snapshot.dataset_digest)
        {
            return Err(Error::Binding("withdrawn heldout Dataset"));
        }
        owner
            .revalidate_current_registry_view(&current, final_now)
            .map_err(PublicationError::from)?;
        let result = cache
            .with_current(current, |_| numerical)
            .map_err(PublicationError::from)?;
        model.cache = Some(cache);
        result
    }
}

fn square_error(prediction: i64, target: i64) -> Result<u128, Error> {
    let difference = i128::from(prediction)
        .checked_sub(i128::from(target))
        .ok_or(Error::Arithmetic)?;
    u128::try_from(
        difference
            .checked_mul(difference)
            .ok_or(Error::Arithmetic)?,
    )
    .map_err(|_| Error::Arithmetic)
}

fn metric_values(
    model: &LoadedCellTerminalCohortHeadV1,
    heldout: &FrozenCellTerminalCohortV1,
    prior: &CellHeadV1,
    prior_pin: CellHeadPayloadPinV1,
) -> Result<CellTerminalHeldoutMetricV1, Error> {
    let training = &model.frozen;
    let contract = &training.data.profile.contract;
    let mut per_action: Vec<_> = contract
        .action_ids
        .iter()
        .cloned()
        .map(|action_id| CellTerminalHeldoutActionMetricV1 {
            action_id,
            count: 0,
            candidate_sse_q48: 0,
            prior_sse_q48: 0,
        })
        .collect();
    let mut rows = Vec::with_capacity(heldout.rows().len());
    let (mut candidate_sse_q48, mut prior_sse_q48) = (0_u128, 0_u128);
    for ((entry, row), outcome) in heldout
        .observed()
        .entries()
        .zip(heldout.rows())
        .zip(heldout.outcomes())
    {
        let index = contract
            .action_ids
            .iter()
            .position(|id| id == &row.action_id)
            .ok_or(Error::Binding("selected action index"))?;
        let action = &mut per_action[index];
        let candidate = model
            .head
            .predict_historical_features_q24_v1(contract.encoder_digest, &row.features_q24)?;
        let baseline =
            prior.predict_historical_features_q24_v1(contract.encoder_digest, &row.features_q24)?;
        let (prediction, previous) = (
            candidate.action_predictions_q24[index],
            baseline.action_predictions_q24[index],
        );
        let (error, prior_error) = (
            square_error(prediction, row.target_q24)?,
            square_error(previous, row.target_q24)?,
        );
        action.count = action.count.checked_add(1).ok_or(Error::Arithmetic)?;
        action.candidate_sse_q48 = action
            .candidate_sse_q48
            .checked_add(error)
            .ok_or(Error::Arithmetic)?;
        action.prior_sse_q48 = action
            .prior_sse_q48
            .checked_add(prior_error)
            .ok_or(Error::Arithmetic)?;
        candidate_sse_q48 = candidate_sse_q48
            .checked_add(error)
            .ok_or(Error::Arithmetic)?;
        prior_sse_q48 = prior_sse_q48
            .checked_add(prior_error)
            .ok_or(Error::Arithmetic)?;
        rows.push(CellTerminalHeldoutRowV1 {
            decision_id: entry.decision.event.record_id().clone(),
            sample_id: row.sample_id,
            outcome_event_digest: outcome.event_digest,
            outcome_chain_digest: outcome.chain_digest,
            action_id: row.action_id.clone(),
            feature_digest: candidate.feature_digest,
            candidate_prediction_digest: candidate.prediction_digest,
            prior_prediction_digest: baseline.prediction_digest,
            target_q24: row.target_q24,
            candidate_q24: prediction,
            prior_q24: previous,
        });
    }
    if rows.is_empty()
        || rows.len() != heldout.rows().len()
        || rows.len() != heldout.observed().entries().len()
        || rows.len() != heldout.outcomes().len()
    {
        return Err(Error::Binding("complete heldout rows and targets"));
    }
    let mut metric = CellTerminalHeldoutMetricV1 {
        training_dataset_digest: training.observed().dataset().snapshot.dataset_digest,
        heldout_dataset_digest: heldout.observed().dataset().snapshot.dataset_digest,
        training_source_digest: frozen_binding(training)?.source,
        heldout_source_digest: frozen_binding(heldout)?.source,
        profile_digest: model.spec.binding.profile_digest,
        candidate_pin: model.spec.binding.head_pin.clone(),
        prior_pin,
        count: u32::try_from(rows.len()).map_err(|_| Error::Arithmetic)?,
        rows,
        candidate_sse_q48,
        prior_sse_q48,
        per_action,
        metric_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    let mut bytes =
        b"hepta.agentd.cell-terminal-cohort.selected-prediction-metric.q24.v1\0".to_vec();
    for digest in [
        metric.training_dataset_digest,
        metric.heldout_dataset_digest,
        metric.training_source_digest,
        metric.heldout_source_digest,
        metric.profile_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for pin in [&metric.candidate_pin, &metric.prior_pin] {
        push_id(&mut bytes, &pin.cell_id);
        bytes.extend_from_slice(&pin.generation.get().to_be_bytes());
        for digest in [pin.payload_digest, pin.encoder_digest, pin.head_digest] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&(pin.input_width as u64).to_be_bytes());
        bytes.extend_from_slice(&(pin.action_width as u64).to_be_bytes());
    }
    bytes.extend_from_slice(&(metric.rows.len() as u64).to_be_bytes());
    for row in &metric.rows {
        push_id(&mut bytes, &row.decision_id);
        push_id(&mut bytes, &row.action_id);
        for digest in [
            row.sample_id,
            row.outcome_event_digest,
            row.outcome_chain_digest,
            row.feature_digest,
            row.candidate_prediction_digest,
            row.prior_prediction_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [row.target_q24, row.candidate_q24, row.prior_q24] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
    }
    push_totals(
        &mut bytes,
        metric.count,
        metric.candidate_sse_q48,
        metric.prior_sse_q48,
    );
    bytes.extend_from_slice(&(metric.per_action.len() as u64).to_be_bytes());
    for action in &metric.per_action {
        push_id(&mut bytes, &action.action_id);
        push_totals(
            &mut bytes,
            action.count,
            action.candidate_sse_q48,
            action.prior_sse_q48,
        );
    }
    metric.metric_digest = Digest32::of_bytes(&bytes);
    Ok(metric)
}

fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    bytes.extend_from_slice(&(id.as_str().len() as u64).to_be_bytes());
    bytes.extend_from_slice(id.as_str().as_bytes());
}
fn push_totals(bytes: &mut Vec<u8>, count: u32, candidate: u128, prior: u128) {
    bytes.extend_from_slice(&count.to_be_bytes());
    bytes.extend_from_slice(&candidate.to_be_bytes());
    bytes.extend_from_slice(&prior.to_be_bytes());
}

#[cfg(test)]
#[path = "cell_terminal_cohort_metric_tests.rs"]
mod tests;
