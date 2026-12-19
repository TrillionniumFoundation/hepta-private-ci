//! Complete-owner, unit-weight terminal mean cohorts for an independent critic.
//! All rows must qualify. No mature-row filtering, CE target, publication or
//! behavior-head adoption is inferred from a complete source observation.

use super::CellTerminalHeadErrorV1 as Error;
use super::CellTerminalHeadProfileV1;
use super::cell_terminal_feature_schema_v1;
use super::cell_terminal_head_scope_v1;
use super::terminal_q24;
use crate::AgentdIntuitionPolicyError;
use crate::AgentdSharedReplayHostV1;
use crate::CellDecisionReplayCohortV1;
use crate::CellDecisionSourceErrorV1;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalCellError;
use crate::SignedDecisionReplayBindingV1;
use crate::verify_keyed_decision_replay_bindings_v1;
use codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::MaskedHeadRidgeConfigV1;
use codex_hepta_neuron::MaskedHeadRidgeFitV1;
use codex_hepta_neuron::MaskedHeadStatisticsV1;
use codex_hepta_neuron::MaskedHeadTrainingRowV1;
use codex_hepta_neuron::solve_masked_head_ridge_v1;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::sync::Arc;
use std::time::Instant;

#[path = "cell_terminal_cohort_publication.rs"]
mod publication;
pub use publication::CellTerminalCohortHeadLoadSpecV1;
pub use publication::CellTerminalCohortPublicationBindingV1;
pub use publication::CellTerminalCohortPublicationDescriptorV1;
pub use publication::CellTerminalHeldoutActionMetricV1;
pub use publication::CellTerminalHeldoutErrorV1;
pub use publication::CellTerminalHeldoutMetricV1;
pub use publication::CellTerminalHeldoutRowV1;
pub use publication::LoadedCellTerminalCohortHeadV1;
pub use publication::PublishedCellTerminalCohortHeadV1;

struct FrozenData {
    observed: CellDecisionReplayCohortV1,
    profile: CellTerminalHeadProfileV1,
    rows: Vec<MaskedHeadTrainingRowV1>,
    outcomes: Vec<usize>,
    frozen_at: u64,
}

/// Private owner-derived data shared without duplicating retained history.
/// Clones and borrowed observations are not continuing training authority.
#[derive(Clone)]
pub struct FrozenCellTerminalCohortV1 {
    data: Arc<FrozenData>,
}

impl FrozenCellTerminalCohortV1 {
    pub fn rows(&self) -> &[MaskedHeadTrainingRowV1] {
        &self.data.rows
    }
    pub fn observed(&self) -> &CellDecisionReplayCohortV1 {
        &self.data.observed
    }
    /// Original Q32 Outcome records, in the same order as rows().
    pub fn outcomes(&self) -> impl ExactSizeIterator<Item = &LedgerRecord> {
        self.data
            .outcomes
            .iter()
            .map(|index| &self.data.observed.records()[*index])
    }
}

/// Numeric work and the subsequent complete-owner check are retained separately.
/// A numeric candidate may exist after source denial; inspect result() before use
/// and revalidate again at any later boundary. This is not the single-row F ABI.
pub struct CellTerminalCohortFitAttemptV1 {
    frozen: FrozenCellTerminalCohortV1,
    numerical: Result<MaskedHeadRidgeFitV1, Error>,
    source_after: Result<(), Error>,
    numeric_elapsed_micros: u128,
}

impl CellTerminalCohortFitAttemptV1 {
    pub fn result(&self) -> Result<&MaskedHeadRidgeFitV1, &Error> {
        self.source_after.as_ref()?;
        self.numerical.as_ref()
    }
    pub fn numerical_result(&self) -> Result<&MaskedHeadRidgeFitV1, &Error> {
        self.numerical.as_ref()
    }
    pub fn source_check(&self) -> Result<(), &Error> {
        self.source_after.as_ref().copied()
    }
    pub fn frozen(&self) -> &FrozenCellTerminalCohortV1 {
        &self.frozen
    }
    /// Statistics and solve wall time only; not CPU, RSS or CellUpdate admission.
    pub fn numeric_elapsed_micros(&self) -> u128 {
        self.numeric_elapsed_micros
    }
}

impl AgentdSharedReplayHostV1 {
    /// Resolve the complete original Dataset through J, then join every Decision
    /// to its unique currently active terminal Outcome under one common profile.
    /// Pending/censored/missing/ambiguous rows reject the entire cohort. The exact
    /// source scope remains eta=0, unit weight and selected-action terminal mean.
    #[allow(clippy::too_many_arguments)]
    pub async fn freeze_cell_terminal_cohort_v1<W: AnchorWitnessStore>(
        &self,
        cell: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        learning: &IntuitionPolicyLearningSink,
        dataset: &DatasetSnapshotReceiptV3,
        bindings: &[SignedDecisionReplayBindingV1],
        profile: CellTerminalHeadProfileV1,
    ) -> Result<FrozenCellTerminalCohortV1, Error> {
        let contract = &profile.contract;
        let expected_scope = cell_terminal_head_scope_v1(&profile)?;
        if contract.feature_schema_digest != cell_terminal_feature_schema_v1(definition)?
            || contract.normalization_digest != definition.runtime.normalization_digest
        {
            return Err(Error::Binding("terminal cohort profile"));
        }
        let observed = self
            .observe_cell_decision_cohort_v1(cell, definition, learning, dataset, bindings)
            .await?;
        let mut expected_actions = contract.action_ids.clone();
        expected_actions.sort();
        let mut episodes = BTreeSet::new();
        for entry in observed.entries() {
            let SharedExperiencePurposeV1::Replay {
                parameter_scope, ..
            } = entry.source.purpose()
            else {
                return Err(Error::Binding("terminal cohort Replay purpose"));
            };
            if parameter_scope != &expected_scope {
                return Err(Error::Binding("terminal cohort parameter scope"));
            }
            let LedgerEvent::AuthenticatedDecisionV2(decision) = &entry.decision.event else {
                return Err(Error::Binding("authenticated cohort Decision"));
            };
            let mut actions = decision.candidate_ids.clone();
            actions.sort();
            let request = &entry.cell.admission_at_commit.model_request;
            if decision.objective_digest != contract.objective_digest
                || decision.policy_digest != profile.behavior_policy_digest
                || decision.run_snapshot_digest != profile.run_snapshot_digest
                || actions != expected_actions
                || request.encoder_digest != contract.encoder_digest
                || request.feature_vector_q24.len() != contract.feature_width
                || !episodes.insert(decision.episode_id.clone())
            {
                return Err(Error::Binding(
                    "cohort feature/action/behavior/episode profile",
                ));
            }
        }
        let (rows, outcomes, frozen_at) =
            learning.with_writer(|writer| -> Result<_, Error> {
                let read_at = crate::authbus_ingress::now_ms()
                    .map_err(AgentdIntuitionPolicyError::FinalClock)?;
                let records = writer.read_dataset_records(dataset, read_at)?;
                let now = crate::authbus_ingress::now_ms()
                    .map_err(AgentdIntuitionPolicyError::FinalClock)?;
                validate_final_sources(&observed, &records, writer.verifier(), now)?;
                let mut by_episode = BTreeMap::new();
                for (index, record) in records.iter().enumerate() {
                    match &record.event {
                        LedgerEvent::AuthenticatedOutcomeV2(value) => {
                            if !episodes.contains(&value.episode_id)
                                || by_episode.insert(&value.episode_id, index).is_some()
                            {
                                return Err(Error::Binding("unique same-episode cohort Outcome"));
                            }
                        }
                        LedgerEvent::Decision(_) | LedgerEvent::Outcome(_) => {
                            return Err(Error::Binding("legacy cohort target records"));
                        }
                        LedgerEvent::AuthenticatedDecisionV2(_)
                        | LedgerEvent::RetrievalAssignment(_)
                        | LedgerEvent::Credit(_)
                        | LedgerEvent::PromptDelivery(_)
                        | LedgerEvent::Revocation(_)
                        | LedgerEvent::CreditBatchV2(_)
                        | LedgerEvent::UnlearningLineageV1(_) => {}
                    }
                }
                let mut rows = Vec::new();
                let mut outcomes = Vec::new();
                for entry in observed.entries() {
                    let LedgerEvent::AuthenticatedDecisionV2(decision) = &entry.decision.event
                    else {
                        return Err(Error::Binding("authenticated cohort Decision"));
                    };
                    let index = *by_episode
                        .get(&decision.episode_id)
                        .ok_or(Error::Binding("missing cohort terminal Outcome"))?;
                    let LedgerEvent::AuthenticatedOutcomeV2(value) = &records[index].event else {
                        return Err(Error::Binding("cohort terminal Outcome type"));
                    };
                    let (Some(raw), Some(observed_at), Some(finalized_at)) =
                        (value.value, value.observed_at, value.finalized_at)
                    else {
                        return Err(Error::Binding("missing cohort terminal value/time"));
                    };
                    if value.terminality != AuthenticatedOutcomeTerminality::Terminal
                        || value.censoring_reason.is_some()
                        || value.unit_profile_digest != contract.target_units_digest
                        || value.expected_delay_profile_digest
                            != profile.expected_delay_profile_digest
                        || observed_at > value.latest_observable_at
                        || value.latest_observable_at > now
                        || finalized_at < observed_at
                        || finalized_at > now
                    {
                        return Err(Error::Binding("nonterminal/unit/time cohort target"));
                    }
                    rows.push(MaskedHeadTrainingRowV1 {
                        sample_id: Digest32::of_parts(&[
                            b"hepta.agentd.cell-terminal.decision-sample.v1\0",
                            entry.decision.event_digest.as_array(),
                        ]),
                        action_id: decision.selected_candidate_id.clone(),
                        features_q24: entry
                            .cell
                            .admission_at_commit
                            .model_request
                            .feature_vector_q24
                            .clone(),
                        target_q24: terminal_q24(raw)?,
                    });
                    outcomes.push(index);
                }
                Ok((rows, outcomes, now))
            })??;
        MaskedHeadStatisticsV1::from_rows(contract.clone(), &rows)?;
        Ok(FrozenCellTerminalCohortV1 {
            data: Arc::new(FrozenData {
                observed,
                profile,
                rows,
                outcomes,
                frozen_at,
            }),
        })
    }

    /// Repeat current reads, comparing stable original records/source/history.
    /// Unrelated legitimate Cell tail advancement is not a change to these rows.
    pub async fn revalidate_cell_terminal_cohort_v1<W: AnchorWitnessStore>(
        &self,
        frozen: &FrozenCellTerminalCohortV1,
        cell: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        learning: &IntuitionPolicyLearningSink,
    ) -> Result<(), Error> {
        let before = &frozen.data;
        let current = self
            .freeze_cell_terminal_cohort_v1(
                cell,
                definition,
                learning,
                before.observed.dataset(),
                before.observed.bindings(),
                before.profile.clone(),
            )
            .await?;
        let after = &current.data;
        if after.frozen_at < before.frozen_at
            || after.rows != before.rows
            || after.outcomes != before.outcomes
            || after.observed.dataset() != before.observed.dataset()
            || after.observed.bindings() != before.observed.bindings()
            || after.observed.records() != before.observed.records()
            || after.observed.signed_replay_relations_digest()
                != before.observed.signed_replay_relations_digest()
            || after
                .observed
                .entries()
                .zip(before.observed.entries())
                .any(|(a, b)| a.decision != b.decision || a.cell != b.cell || a.source != b.source)
        {
            return Err(Error::Binding("frozen terminal cohort changed"));
        }
        Ok(())
    }

    /// A bounded numerical candidate only, with the same per-action normalization,
    /// exact prior and untouched auxiliary rows as the original masked solver.
    #[allow(clippy::too_many_arguments)]
    pub async fn fit_cell_terminal_cohort_v1<W: AnchorWitnessStore>(
        &self,
        frozen: &FrozenCellTerminalCohortV1,
        cell: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        learning: &IntuitionPolicyLearningSink,
        base: &CellHeadV1,
        config: MaskedHeadRidgeConfigV1,
    ) -> Result<CellTerminalCohortFitAttemptV1, Error> {
        frozen.data.profile.contract.require_head(base)?;
        if base.head_digest() != frozen.data.profile.contract.prior_digest {
            return Err(Error::Binding("cohort critic prior"));
        }
        self.revalidate_cell_terminal_cohort_v1(frozen, cell, definition, learning)
            .await?;
        let start = Instant::now();
        let numerical = MaskedHeadStatisticsV1::from_rows(
            frozen.data.profile.contract.clone(),
            &frozen.data.rows,
        )
        .and_then(|statistics| solve_masked_head_ridge_v1(&statistics, base, config))
        .map_err(Error::from);
        let numeric_elapsed_micros = start.elapsed().as_micros();
        let source_after = self
            .revalidate_cell_terminal_cohort_v1(frozen, cell, definition, learning)
            .await;
        Ok(CellTerminalCohortFitAttemptV1 {
            frozen: frozen.clone(),
            numerical,
            source_after,
            numeric_elapsed_micros,
        })
    }
}

// No I/O or injected clock authority. Production calls this only after its last
// complete Ledger read, with actual authbus time; tests reuse the original windows.
fn validate_final_sources(
    observed: &CellDecisionReplayCohortV1,
    records: &[&LedgerRecord],
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
) -> Result<(), Error> {
    if records.len() != observed.records().len()
        || records.iter().zip(observed.records()).any(|(a, b)| *a != b)
    {
        return Err(Error::Binding("cohort owner records changed"));
    }
    let seconds = i64::try_from(now / 1000).map_err(|_| Error::Binding("source clock range"))?;
    let mut sources = BTreeMap::new();
    for entry in observed.entries() {
        entry
            .source
            .revalidate_time_window(seconds)
            .map_err(SharedTerminalCellError::from)
            .map_err(CellDecisionSourceErrorV1::from)?;
        sources.insert(entry.decision.event.record_id().clone(), entry.source);
    }
    let source = sources
        .values()
        .next()
        .ok_or(Error::Binding("empty terminal cohort"))?;
    let relation = verify_keyed_decision_replay_bindings_v1(
        &sources,
        source.consumer(),
        observed.dataset(),
        records,
        verifier,
        observed.bindings(),
        now,
    )
    .map_err(SharedTerminalCellError::from)
    .map_err(CellDecisionSourceErrorV1::from)?;
    if relation != observed.signed_replay_relations_digest() {
        return Err(Error::Binding("cohort source relation changed"));
    }
    Ok(())
}

#[cfg(test)]
#[path = "cell_terminal_cohort_tests.rs"]
mod tests;
