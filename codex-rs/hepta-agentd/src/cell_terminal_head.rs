//! Owner-derived selected-action terminal mean rows, for an independent critic.
//!
//! This is eta=0, unit-weight regression of the declared terminal scalar under
//! the recorded behavior distribution. No extra cost subtraction, continuation
//! target, counterfactual supervision, importance weighting or policy improvement
//! is inferred. CellHead action rows are not the gated drive/prediction ABI.

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::AuthenticatedDecisionRecordV2;
use codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDecisionReceiptV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::HeadLearningErrorV1;
use codex_hepta_neuron::MaskedHeadLearningErrorV1;
use codex_hepta_neuron::MaskedHeadRidgeConfigV1;
use codex_hepta_neuron::MaskedHeadRidgeFitV1;
use codex_hepta_neuron::MaskedHeadStatisticsV1;
use codex_hepta_neuron::MaskedHeadTrainingRowV1;
use codex_hepta_neuron::solve_masked_head_ridge_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use std::time::Instant;

use crate::AgentdIntuitionPolicyError;
use crate::AgentdSharedReplayHostV1;
use crate::CellDecisionSourceErrorV1;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalCellError;
use crate::SignedDecisionReplayBindingV1;
use crate::verify_decision_replay_bindings_v1;

#[path = "cell_terminal_cohort.rs"]
mod cohort;
pub use cohort::CellTerminalCohortFitAttemptV1;
pub use cohort::CellTerminalCohortHeadLoadSpecV1;
pub use cohort::CellTerminalCohortPublicationBindingV1;
pub use cohort::CellTerminalCohortPublicationDescriptorV1;
pub use cohort::CellTerminalHeldoutActionMetricV1;
pub use cohort::CellTerminalHeldoutErrorV1;
pub use cohort::CellTerminalHeldoutMetricV1;
pub use cohort::CellTerminalHeldoutRowV1;
pub use cohort::FrozenCellTerminalCohortV1;
pub use cohort::LoadedCellTerminalCohortHeadV1;
pub use cohort::PublishedCellTerminalCohortHeadV1;

#[path = "cell_terminal_head_publication.rs"]
mod publication;
pub use publication::CellTerminalHeadLoadSpecV1;
pub use publication::CellTerminalHeadPublicationBindingV1;
pub use publication::CellTerminalHeadPublicationErrorV1;
pub use publication::CellTerminalPublicationDescriptorV1;
pub use publication::LoadedCellTerminalHeadV1;
pub use publication::PublishedCellTerminalHeadV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTerminalHeadProfileV1 {
    /// Action ID order is the independent critic's row order, including abstain.
    pub contract: HeadLearningContractV1,
    pub behavior_policy_digest: Digest32,
    pub run_snapshot_digest: Digest32,
    pub expected_delay_profile_digest: Digest32,
}

#[derive(Debug, thiserror::Error)]
pub enum CellTerminalHeadErrorV1 {
    #[error("terminal critic binding: {0}")]
    Binding(&'static str),
    #[error("Cell source: {0}")]
    Source(#[from] CellDecisionSourceErrorV1),
    #[error("learning owner: {0}")]
    Learning(#[from] AgentdIntuitionPolicyError),
    #[error("ledger: {0}")]
    Ledger(#[from] ProductionLedgerError),
    #[error("head contract: {0}")]
    Contract(#[from] HeadLearningErrorV1),
    #[error("numerical head fit: {0}")]
    Numerical(#[from] MaskedHeadLearningErrorV1),
}

/// Privately constructed observations, not permanent training authority. The
/// sample ID binds the original Decision event, never dataset or Outcome IDs.
/// Corrections replace this sample; merging old/new rows is rejected by the
/// numerical statistics. This is not a persistent cross-artifact dedup ledger.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FrozenCellTerminalRowV1 {
    row: MaskedHeadTrainingRowV1,
    decision: AuthenticatedDecisionRecordV2,
    outcome: LedgerRecord,
    cell_receipt: CellDecisionReceiptV1,
    source: SharedExperienceUseV1,
    dataset: DatasetSnapshotReceiptV3,
    bindings: Vec<SignedDecisionReplayBindingV1>,
    profile: CellTerminalHeadProfileV1,
    frozen_at: u64,
}

impl FrozenCellTerminalRowV1 {
    pub fn row(&self) -> &MaskedHeadTrainingRowV1 {
        &self.row
    }
    pub fn decision(&self) -> &AuthenticatedDecisionRecordV2 {
        &self.decision
    }
    pub fn outcome(&self) -> &LedgerRecord {
        &self.outcome
    }
    pub fn cell_receipt(&self) -> &CellDecisionReceiptV1 {
        &self.cell_receipt
    }
}

/// An attempted bounded fit. Inspect result(): an attempted or numerically
/// completed fit is not approved if the post-fit owner check failed. Both
/// outcomes are retained; no retry or publication is performed here.
pub struct CellTerminalHeadFitAttemptV1 {
    numerical: Result<MaskedHeadRidgeFitV1, CellTerminalHeadErrorV1>,
    source_after: Result<(), CellTerminalHeadErrorV1>,
    frozen: FrozenCellTerminalRowV1,
    numeric_elapsed_micros: u128,
}

impl CellTerminalHeadFitAttemptV1 {
    pub fn result(&self) -> Result<&MaskedHeadRidgeFitV1, &CellTerminalHeadErrorV1> {
        self.source_after.as_ref()?;
        self.numerical.as_ref()
    }
    /// Diagnostic only: may contain a candidate rejected by the source check.
    pub fn numerical_result(&self) -> Result<&MaskedHeadRidgeFitV1, &CellTerminalHeadErrorV1> {
        self.numerical.as_ref()
    }
    pub fn source_check(&self) -> Result<(), &CellTerminalHeadErrorV1> {
        self.source_after.as_ref().copied()
    }
    pub fn frozen(&self) -> &FrozenCellTerminalRowV1 {
        &self.frozen
    }
    /// Wall elapsed time for statistics and solve only; no CPU/RSS/working-byte
    /// claim or CellUpdate memory admission is made by this measurement.
    pub fn numeric_elapsed_micros(&self) -> u128 {
        self.numeric_elapsed_micros
    }
}

/// Pure naming for an explicit Memory Replay grant, not a grant itself. The
/// complete contract pins the action row order and prior; the canonical prior
/// head digest also binds the critic Cell identity and generation. Outcome
/// values and dataset IDs do not alter the declared parameter target.
pub fn cell_terminal_head_scope_v1(
    profile: &CellTerminalHeadProfileV1,
) -> Result<String, CellTerminalHeadErrorV1> {
    let pins = [
        profile.behavior_policy_digest,
        profile.run_snapshot_digest,
        profile.expected_delay_profile_digest,
    ];
    if pins.iter().copied().any(Digest32::is_zero) {
        return Err(CellTerminalHeadErrorV1::Binding("terminal critic profile"));
    }
    let mut bytes = b"hepta.agentd.cell-terminal.selected-mean-head.v1\0".to_vec();
    bytes.extend_from_slice(profile.contract.digest()?.as_array());
    for pin in pins {
        bytes.extend_from_slice(pin.as_array());
    }
    Ok(format!(
        "cell-terminal.selected-mean-head.v1:{}",
        Digest32::of_bytes(&bytes)
    ))
}

/// Explicit schema for the unmodified Q24 vectors recovered from this Cell
/// encoder context. It is distinct from a critic's generation/head parameters.
pub fn cell_terminal_feature_schema_v1(
    definition: &CellDefinitionV1,
) -> Result<Digest32, CellTerminalHeadErrorV1> {
    definition
        .semantic_digest()
        .map_err(CellDecisionSourceErrorV1::from)?;
    let runtime = &definition.runtime;
    let mut bytes = b"hepta.agentd.cell-terminal.features.q24.v1\0".to_vec();
    for digest in [
        runtime.encoder_digest,
        runtime.tokenizer_digest,
        runtime.preprocessor_digest,
        runtime.quantization_digest,
        runtime.normalization_digest,
        definition.state_schema_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&(runtime.input_feature_dimension as u64).to_be_bytes());
    Ok(Digest32::of_bytes(&bytes))
}

impl AgentdSharedReplayHostV1 {
    /// Read the actual three owners, never a caller-constructed public
    /// Observation. The existing single-Decision source profile remains bounded.
    /// These successive current reads are not a cross-owner atomic snapshot.
    /// Cell monotonic microseconds are never compared with Outcome Unix
    /// milliseconds; no absolute Decision time or causal sufficiency is invented.
    #[allow(clippy::too_many_arguments)]
    pub async fn freeze_cell_terminal_row_v1<W: AnchorWitnessStore>(
        &self,
        policy_id: &Sha256Digest,
        cell: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        learning: &IntuitionPolicyLearningSink,
        dataset: &DatasetSnapshotReceiptV3,
        bindings: &[SignedDecisionReplayBindingV1],
        profile: CellTerminalHeadProfileV1,
    ) -> Result<FrozenCellTerminalRowV1, CellTerminalHeadErrorV1> {
        let contract = &profile.contract;
        let expected_scope = cell_terminal_head_scope_v1(&profile)?;
        if contract.feature_schema_digest != cell_terminal_feature_schema_v1(definition)?
            || contract.normalization_digest != definition.runtime.normalization_digest
        {
            return Err(CellTerminalHeadErrorV1::Binding("terminal critic profile"));
        }
        let observed = self
            .observe_cell_decision_replay_v1(
                policy_id, cell, definition, learning, dataset, bindings,
            )
            .await?;
        let SharedExperiencePurposeV1::Replay {
            parameter_scope, ..
        } = observed.source.purpose()
        else {
            return Err(CellTerminalHeadErrorV1::Binding(
                "terminal critic Replay purpose",
            ));
        };
        if parameter_scope != &expected_scope {
            return Err(CellTerminalHeadErrorV1::Binding(
                "terminal critic parameter scope",
            ));
        }
        let LedgerEvent::AuthenticatedDecisionV2(decision) = &observed.decision.event else {
            return Err(CellTerminalHeadErrorV1::Binding("authenticated Decision"));
        };
        let mut expected_actions = contract.action_ids.clone();
        expected_actions.sort();
        let mut actual_actions = decision.candidate_ids.clone();
        actual_actions.sort();
        let request = &observed.cell.admission_at_commit.model_request;
        if decision.objective_digest != contract.objective_digest
            || decision.policy_digest != profile.behavior_policy_digest
            || decision.run_snapshot_digest != profile.run_snapshot_digest
            || actual_actions != expected_actions
            || request.encoder_digest != contract.encoder_digest
            || request.feature_vector_q24.len() != contract.feature_width
        {
            return Err(CellTerminalHeadErrorV1::Binding(
                "fixed feature/action/behavior profile",
            ));
        }
        let (outcome, target_q24, frozen_at) =
            learning.with_writer(|writer| -> Result<_, CellTerminalHeadErrorV1> {
                let read_at = crate::authbus_ingress::now_ms()
                    .map_err(AgentdIntuitionPolicyError::FinalClock)?;
                let records = writer.read_dataset_records(dataset, read_at)?;
                // The owner read can block. Check all retained credentials against
                // one actual clock after that I/O, including the original producer
                // and Generator evidence in the complete relation verifier below.
                let now = crate::authbus_ingress::now_ms()
                    .map_err(AgentdIntuitionPolicyError::FinalClock)?;
                observed
                    .source
                    .revalidate_time_window(
                        i64::try_from(now / 1000)
                            .map_err(|_| CellTerminalHeadErrorV1::Binding("source clock range"))?,
                    )
                    .map_err(SharedTerminalCellError::from)
                    .map_err(CellDecisionSourceErrorV1::from)?;
                let relation = verify_decision_replay_bindings_v1(
                    &observed.source,
                    observed.source.consumer(),
                    dataset,
                    &records,
                    writer.verifier(),
                    bindings,
                    now,
                )
                .map_err(SharedTerminalCellError::from)
                .map_err(CellDecisionSourceErrorV1::from)?;
                if relation != observed.signed_replay_relations_digest {
                    return Err(CellTerminalHeadErrorV1::Binding("source relation changed"));
                }
                let mut outcome = None;
                for record in records {
                    match &record.event {
                        LedgerEvent::AuthenticatedDecisionV2(_) => {
                            if record != &observed.decision {
                                return Err(CellTerminalHeadErrorV1::Binding("Decision changed"));
                            }
                        }
                        LedgerEvent::AuthenticatedOutcomeV2(value) => {
                            if value.episode_id != decision.episode_id || outcome.is_some() {
                                return Err(CellTerminalHeadErrorV1::Binding(
                                    "unique same-episode active Outcome",
                                ));
                            }
                            outcome = Some(record.clone());
                        }
                        LedgerEvent::Decision(_) | LedgerEvent::Outcome(_) => {
                            return Err(CellTerminalHeadErrorV1::Binding("legacy target records"));
                        }
                        LedgerEvent::RetrievalAssignment(_)
                        | LedgerEvent::Credit(_)
                        | LedgerEvent::PromptDelivery(_)
                        | LedgerEvent::Revocation(_)
                        | LedgerEvent::CreditBatchV2(_)
                        | LedgerEvent::UnlearningLineageV1(_) => {}
                    }
                }
                let outcome =
                    outcome.ok_or(CellTerminalHeadErrorV1::Binding("missing terminal Outcome"))?;
                let LedgerEvent::AuthenticatedOutcomeV2(value) = &outcome.event else {
                    return Err(CellTerminalHeadErrorV1::Binding("terminal Outcome type"));
                };
                let (Some(raw), Some(observed_at), Some(finalized_at)) =
                    (value.value, value.observed_at, value.finalized_at)
                else {
                    return Err(CellTerminalHeadErrorV1::Binding(
                        "missing terminal value/time",
                    ));
                };
                if value.terminality != AuthenticatedOutcomeTerminality::Terminal
                    || value.censoring_reason.is_some()
                    || value.unit_profile_digest != contract.target_units_digest
                    || value.expected_delay_profile_digest != profile.expected_delay_profile_digest
                    || observed_at > value.latest_observable_at
                    || value.latest_observable_at > now
                    || finalized_at < observed_at
                    || finalized_at > now
                {
                    return Err(CellTerminalHeadErrorV1::Binding(
                        "nonterminal/unit/time target",
                    ));
                }
                let target = terminal_q24(raw)?;
                Ok((outcome, target, now))
            })??;
        let row = MaskedHeadTrainingRowV1 {
            sample_id: Digest32::of_parts(&[
                b"hepta.agentd.cell-terminal.decision-sample.v1\0",
                observed.decision.event_digest.as_array(),
            ]),
            action_id: decision.selected_candidate_id.clone(),
            features_q24: request.feature_vector_q24.clone(),
            target_q24,
        };
        // Reuse numerical range/width/action admission; it authenticates no source.
        MaskedHeadStatisticsV1::from_rows(contract.clone(), std::slice::from_ref(&row))?;
        Ok(FrozenCellTerminalRowV1 {
            row,
            decision: decision.clone(),
            outcome,
            cell_receipt: observed.cell.checkpoint.receipt,
            source: observed.source,
            dataset: dataset.clone(),
            bindings: bindings.to_vec(),
            profile,
            frozen_at,
        })
    }

    /// Re-read Memory, the current frozen Ledger projection and exact Cell
    /// history before each fit/publication/use. A cloned frozen row is not a grant.
    pub async fn revalidate_cell_terminal_row_v1<W: AnchorWitnessStore>(
        &self,
        frozen: &FrozenCellTerminalRowV1,
        cell: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        learning: &IntuitionPolicyLearningSink,
    ) -> Result<(), CellTerminalHeadErrorV1> {
        let current = self
            .freeze_cell_terminal_row_v1(
                frozen.source.policy_id(),
                cell,
                definition,
                learning,
                &frozen.dataset,
                &frozen.bindings,
                frozen.profile.clone(),
            )
            .await?;
        if current.frozen_at < frozen.frozen_at
            || current.row != frozen.row
            || current.decision != frozen.decision
            || current.outcome != frozen.outcome
            || current.source != frozen.source
            || current.cell_receipt != frozen.cell_receipt
        {
            return Err(CellTerminalHeadErrorV1::Binding(
                "frozen terminal row changed",
            ));
        }
        Ok(())
    }

    /// A single observed row may update only its selected critic action. All
    /// unobserved rows/value/uncertainty remain as in the original numerical API.
    /// The critic generation/prior is independent of the behavior Cell head.
    #[allow(clippy::too_many_arguments)]
    pub async fn fit_cell_terminal_head_v1<W: AnchorWitnessStore>(
        &self,
        frozen: &FrozenCellTerminalRowV1,
        cell: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        learning: &IntuitionPolicyLearningSink,
        base: &CellHeadV1,
        config: MaskedHeadRidgeConfigV1,
    ) -> Result<CellTerminalHeadFitAttemptV1, CellTerminalHeadErrorV1> {
        frozen.profile.contract.require_head(base)?;
        if base.head_digest() != frozen.profile.contract.prior_digest {
            return Err(CellTerminalHeadErrorV1::Binding("critic prior"));
        }
        self.revalidate_cell_terminal_row_v1(frozen, cell, definition, learning)
            .await?;
        let start = Instant::now();
        let numerical = MaskedHeadStatisticsV1::from_rows(
            frozen.profile.contract.clone(),
            std::slice::from_ref(&frozen.row),
        )
        .and_then(|statistics| solve_masked_head_ridge_v1(&statistics, base, config))
        .map_err(CellTerminalHeadErrorV1::from);
        let numeric_elapsed_micros = start.elapsed().as_micros();
        let source_after = self
            .revalidate_cell_terminal_row_v1(frozen, cell, definition, learning)
            .await;
        Ok(CellTerminalHeadFitAttemptV1 {
            numerical,
            source_after,
            frozen: frozen.clone(),
            numeric_elapsed_micros,
        })
    }
}

// Exact round-to-nearest, ties-to-even from Q32 to Q24. Reject outside the
// declared [-8,8] scalar domain before rounding, including just-outside values.
fn terminal_q24(value: FixedQ32) -> Result<i64, CellTerminalHeadErrorV1> {
    let raw = value.raw();
    if !(-8 * (1_i64 << 32)..=8 * (1_i64 << 32)).contains(&raw) {
        return Err(CellTerminalHeadErrorV1::Binding(
            "terminal scalar outside Q24 profile",
        ));
    }
    let quotient = raw.div_euclid(256);
    let remainder = raw.rem_euclid(256);
    Ok(quotient + i64::from(remainder > 128 || (remainder == 128 && quotient % 2 != 0)))
}

#[cfg(test)]
#[path = "cell_terminal_head_tests.rs"]
mod tests;
