//! Frozen preview for a two-coefficient residual readout. The next consumed
//! register is an internal prediction target, never an independent effect.
//! Callers choose the training interval, but do not supply labels or features.

use super::temporal_readout::Observation;
use super::temporal_readout::choose;
use super::*;
use crate::CellTemporalForecastNativeV1;
use crate::FrozenTemporalCreditProposalV1;
use crate::ParameterGroupMapV1;
use crate::PlasticityTrustRegionV1;
use crate::TemporalCreditArmV1;
use crate::TemporalCreditContractV1;
use crate::TemporalEligibilityActionV1;
use crate::TemporalFeedbackV1;
use crate::TemporalSplitV1;
use crate::TemporalTraceConfigV1;
use crate::accumulate_frozen_temporal_credit_q24;

const Q: i64 = 1 << 24;

/// Both endpoints are exact inference commit frames, inclusive. Decay and
/// expiry use journal frames, not wall time or counts of model calls.
/// The host remains responsible for a disjoint training interval.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellTemporalForecastPlanV1 {
    pub first: JournalAnchor,
    pub cutoff: JournalAnchor,
    pub split: TemporalSplitV1,
    pub maximum_feedback_frames: u64,
    pub decay_per_frame_q24: i64,
    pub trust_region: PlasticityTrustRegionV1,
}

fn group(name: &str, projection: [i64; 2]) -> Result<ParameterGroupMapV1, CellExecutionError> {
    Ok(ParameterGroupMapV1 {
        group_id: StableId::new(name).map_err(|_| CellExecutionError::InvalidDefinition)?,
        eligibility_projection_q24: projection.to_vec(),
        modulator_projection_q24: vec![Q],
    })
}

// A valid pair has no intervening MEM operation or other trace commit.
// A write admitted while the old inference was pending
// is already visible at commit and must not be credited as a new outcome.
fn following(
    prior: &CellTemporalMemLineageV1,
    next: &CellTemporalMemLineageV1,
) -> Result<(), CellExecutionError> {
    if next.write_admission_anchor.sequence <= prior.commit_anchor.sequence
        || next.write.before != prior.evidence.source.memory.partition_snapshot
        || next.evidence.source.trace.receipt != prior.evidence.receipt
        || next.evidence.source.trace.partition_snapshot.writer_epoch
            != prior.evidence.source.trace.partition_snapshot.writer_epoch
    {
        return Err(CellExecutionError::OperationConflict);
    }
    Ok(())
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, TemporalTraceConfigV1> {
    /// Use a contiguous series of 2..=64 committed latest-slot observations.
    /// The final prediction is left unmatched. Later events beyond cutoff
    /// cannot supply a label to this preview. A full replay still validates
    /// storage and the current witness. No parameters or authority are issued.
    pub fn preview_temporal_forecast(
        &mut self,
        inputs: &[&CellStepInputV1],
        plan: CellTemporalForecastPlanV1,
        arm: TemporalCreditArmV1,
    ) -> Result<FrozenTemporalCreditProposalV1, CellExecutionError> {
        self.forecast_rows(inputs, plan, arm, /*native*/ None)
            .map(|(credit, _)| credit)
    }

    /// Additionally check all eligible contributions and the final projection
    /// using the host's HIA port. Any error aborts the preview. No fallback.
    pub fn preview_temporal_forecast_native(
        &mut self,
        inputs: &[&CellStepInputV1],
        plan: CellTemporalForecastPlanV1,
        arm: TemporalCreditArmV1,
        port: &mut impl CellTemporalForecastNativeV1,
    ) -> Result<FrozenTemporalCreditProposalV1, CellExecutionError> {
        self.forecast_rows(inputs, plan, arm, Some(port))
            .map(|(credit, _)| credit)
    }

    /// Fit the correction magnitude on the eligible training rows only.
    /// This does not certify the choice of interval or authorize adoption.
    pub fn fit_temporal_readout(
        &mut self,
        inputs: &[&CellStepInputV1],
        plan: CellTemporalForecastPlanV1,
    ) -> Result<CellTemporalReadoutV1, CellExecutionError> {
        let (proposal, rows) = self.forecast_rows(
            inputs,
            plan,
            TemporalCreditArmV1::Routed,
            /*native*/ None,
        )?;
        choose(proposal, &rows, /*port*/ None)
    }

    /// Also require native agreement for credit, final projection, and
    /// every position scored by the discrete search. Never silently retry.
    pub fn fit_temporal_readout_native(
        &mut self,
        inputs: &[&CellStepInputV1],
        plan: CellTemporalForecastPlanV1,
        port: &mut (impl CellTemporalForecastNativeV1 + CellTemporalReadoutNativeV1),
    ) -> Result<CellTemporalReadoutV1, CellExecutionError> {
        let (proposal, rows) =
            self.forecast_rows(inputs, plan, TemporalCreditArmV1::Routed, Some(port))?;
        choose(proposal, &rows, Some(port))
    }

    fn forecast_rows(
        &mut self,
        inputs: &[&CellStepInputV1],
        plan: CellTemporalForecastPlanV1,
        arm: TemporalCreditArmV1,
        native: Option<&mut dyn CellTemporalForecastNativeV1>,
    ) -> Result<(FrozenTemporalCreditProposalV1, Vec<Observation>), CellExecutionError> {
        self.require_healthy()?;
        if inputs.len() > 64 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        if inputs.len() < 2
            || plan.split != TemporalSplitV1::Training
            || plan.first.sequence >= plan.cutoff.sequence
            || !matches!(
                arm,
                TemporalCreditArmV1::Routed | TemporalCreditArmV1::NoEligibility
            )
            || inputs
                .iter()
                .any(|v| v.objective_digest != inputs[0].objective_digest)
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let queries: Vec<_> = inputs
            .iter()
            .map(|&v| (v, CellTemporalMemSlotV1::Latest))
            .collect();
        let history = self.witnessed_temporal_mem_uses(&queries)?;
        if history[0].commit_anchor != plan.first
            || history[history.len() - 1].commit_anchor != plan.cutoff
        {
            return Err(CellExecutionError::OperationConflict);
        }
        let trace = &self.specs[0];
        let contract = TemporalCreditContractV1 {
            owner_scope_digest: trace.scope.digest(),
            model_digest: trace.definition.native.model_digest,
            generation: trace.definition.native.generation.get(),
            cutoff_sequence: plan.cutoff.sequence,
            maximum_feedback_lag: plan.maximum_feedback_frames,
            decay_q24: plan.decay_per_frame_q24,
            trust_region: plan.trust_region,
        };
        let mut rows = Vec::with_capacity(history.len() - 1);
        let mut actions = Vec::with_capacity(history.len());
        let mut feedback = Vec::with_capacity(history.len() - 1);
        for (i, current) in history.iter().enumerate() {
            let inference = &current.evidence;
            if current.write != inference.source.memory.receipt
                || inference.receipt.deadline_exceeded
            {
                return Err(CellExecutionError::OperationConflict);
            }
            let [register, trace] = inference
                .admission
                .model_request
                .feature_vector_q24
                .as_slice()
            else {
                return Err(CellExecutionError::ModelBindingMismatch);
            };
            let predicted = *inference
                .receipt
                .representation
                .prediction_q24
                .first()
                .ok_or(CellExecutionError::ModelBindingMismatch)?;
            let action = TemporalEligibilityActionV1 {
                action_id: inference.receipt.operation_id.clone(),
                owner_scope_digest: contract.owner_scope_digest,
                model_digest: contract.model_digest,
                source_receipt_digest: current.commit_anchor.checkpoint_digest,
                action_checkpoint_digest: inference.receipt.checkpoint_after,
                generation: contract.generation,
                sequence: current.commit_anchor.sequence,
                split: plan.split,
                eligibility_q24: vec![register / 8, trace / 8],
            };
            if let Some(next) = history.get(i + 1) {
                following(current, next)?;
                let target = next.write.after.checkpoint.registers()?[1];
                let residual = i64::from(target.value_q24)
                    .checked_sub(predicted)
                    .ok_or(CellExecutionError::InvalidInput)?;
                let lag = next
                    .commit_anchor
                    .sequence
                    .checked_sub(action.sequence)
                    .ok_or(CellExecutionError::OperationConflict)?;
                if lag <= contract.maximum_feedback_lag {
                    rows.push(Observation {
                        features: [register / 8, trace / 8],
                        residual,
                    });
                }
                // Negative gradient at zero of half the squared residual
                // (prediction/16 + beta.dot(features/8) - next_value/16).
                // Both projections truncate toward zero in Q24 before credit.
                feedback.push(TemporalFeedbackV1 {
                    action_id: action.action_id.clone(),
                    owner_scope_digest: contract.owner_scope_digest,
                    model_digest: contract.model_digest,
                    source_receipt_digest: action.source_receipt_digest,
                    action_checkpoint_digest: action.action_checkpoint_digest,
                    feedback_receipt_digest: next.commit_anchor.checkpoint_digest,
                    generation: contract.generation,
                    available_sequence: next.commit_anchor.sequence,
                    split: plan.split,
                    modulator_q24: vec![residual / 16],
                });
            }
            actions.push(action);
        }
        let groups = [
            group("forecast-memory", [Q, 0])?,
            group("forecast-trace", [0, Q])?,
        ];
        let proposal =
            accumulate_frozen_temporal_credit_q24(&actions, &feedback, &groups, contract, arm)
                .map_err(|_| CellExecutionError::InvalidInput)?;
        if let Some(port) = native {
            crate::plasticity::forecast_native::verify(
                port, &actions, &feedback, contract, &proposal,
            )?;
        }
        Ok((proposal, rows))
    }
}
