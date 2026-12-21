use codex_hepta_head_candidate_research::*;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::*;

use crate::FrozenScalarCreditMaterialV1;

/// Original measured facts plus historical HEPTACH1 bytes, never a live permit.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ScalarCreditCompletionV1 {
    pub attempt: ScalarCreditAttemptV1,
    pub candidate_payload: Option<Vec<u8>>,
}
impl ScalarCreditCompletionV1 {
    pub fn to_bytes(&self, material: &FrozenScalarCreditMaterialV1) -> Result<Vec<u8>, E> {
        self.validate(material)?;
        crate::completion_wire::encode_completion(self)
    }
    /// Strict historical decoding: no port, numerical credit, or candidate constructor.
    pub fn from_bytes(bytes: &[u8], material: &FrozenScalarCreditMaterialV1) -> Result<Self, E> {
        let result = crate::completion_wire::decode_completion(bytes)?;
        result.validate(material)?;
        Ok(result)
    }
    pub(crate) fn validate(&self, material: &FrozenScalarCreditMaterialV1) -> Result<(), E> {
        material.validate()?;
        let a = &self.attempt;
        if a.request != material.request || a.credit_calls_attempted > 1 {
            return Err(E::ContextMismatch);
        }
        if a.result == Err(CellExecutionError::DeadlineExceeded)
            && a.elapsed_nanos / 1000 <= u128::from(a.request.budget.maximum_elapsed_micros)
        {
            return Err(E::ContextMismatch);
        }
        if a.credit_calls_attempted == 0 {
            if a.credit_receipt.is_some()
                || a.credit_error.is_some()
                || a.head_error.is_some()
                || a.result != Err(CellExecutionError::DeadlineExceeded)
                || self.candidate_payload.is_some()
            {
                return Err(E::ContextMismatch);
            }
            return Ok(());
        }
        if a.credit_receipt.is_some() == a.credit_error.is_some()
            || (a.head_error.is_some() && a.credit_receipt.is_none())
        {
            return Err(E::ContextMismatch);
        }
        if let Some(credit) = &a.credit_receipt {
            validate_credit(credit, material)?;
        }
        match &a.result {
            Ok(CellUpdateOutcomeV1::Candidate(candidate)) => {
                if a.credit_error.is_some() || a.head_error.is_some() {
                    return Err(E::ContextMismatch);
                }
                self.validate_candidate(material, candidate)
            }
            Ok(CellUpdateOutcomeV1::NoUpdate) => {
                if a.credit_error.is_some()
                    || a.head_error.is_some()
                    || self.candidate_payload.is_some()
                    || a.credit_receipt
                        .as_ref()
                        .map(|x| x.group_deltas[0].delta_q24)
                        != Some(0)
                {
                    return Err(E::ContextMismatch);
                }
                Ok(())
            }
            Err(CellExecutionError::InvalidInput | CellExecutionError::DeadlineExceeded) => {
                if self.candidate_payload.is_some() {
                    return Err(E::ContextMismatch);
                }
                Ok(())
            }
            _ => Err(E::ContextMismatch),
        }
    }
    fn validate_candidate(
        &self,
        m: &FrozenScalarCreditMaterialV1,
        c: &CellUpdateCandidateV1,
    ) -> Result<(), E> {
        let r = &self.attempt.request;
        let input = m.borrowed_inputs();
        let identity = ScalarCreditUpdatePortV1::inspect_inputs(&input)?;
        let payload = self.candidate_payload.as_ref().ok_or(E::ContextMismatch)?;
        let old =
            decode_head_v1(input.source_payload, input.source_pin).map_err(|_| E::InvalidInput)?;
        let new =
            decode_head_v1(payload, c.candidate_artifact_digest).map_err(|_| E::InvalidInput)?;
        let credit = self
            .attempt
            .credit_receipt
            .as_ref()
            .ok_or(E::ContextMismatch)?;
        let delta = credit.group_deltas[0].delta_q24;
        if c.proposal_id != r.proposal_id
            || c.base_bundle_digest != r.base_bundle_digest
            || c.dataset_digest != r.dataset_digest
            || c.credit_profile_digest != r.credit_profile_digest
            || c.trainable_mask_digest != r.trainable_mask_digest
            || c.candidate_generation != r.candidate_generation
            || c.changed_parameters != r.trainable_parameters
            || c.authority.grants_any()
            || c.executed_steps != m.rows.len() as u64
            || c.peak_working_bytes != identity.working_bytes_bound
            || c.elapsed_micros > r.budget.maximum_elapsed_micros
            || u128::from(c.elapsed_micros) > self.attempt.elapsed_nanos / 1000
            || new.generation() != r.candidate_generation
            || new.cell_id() != old.cell_id()
            || new.encoder_digest() != old.encoder_digest()
            || new.input_width() != old.input_width()
            || new.action_width() != old.action_width()
            || new.bias_q24() != old.bias_q24()
            || new.abstain_threshold_q24() != old.abstain_threshold_q24()
            || new.weights_q24().len() != old.weights_q24().len()
            || delta == 0
        {
            return Err(E::ContextMismatch);
        }
        let index = m.parameter.action * old.input_width() + m.parameter.feature;
        for (i, (before, after)) in old.weights_q24().iter().zip(new.weights_q24()).enumerate() {
            let expected = if i == index {
                before.checked_add(delta).ok_or(E::ContextMismatch)?
            } else {
                *before
            };
            if *after != expected {
                return Err(E::ContextMismatch);
            }
        }
        Ok(())
    }
}
fn validate_credit(
    c: &FrozenTemporalCreditProposalV1,
    m: &FrozenScalarCreditMaterialV1,
) -> Result<(), E> {
    let t = m.contract.trust_region;
    let count = u32::try_from(m.rows.len()).map_err(|_| E::InvalidInput)?;
    let id = m.parameter.parameter_id().map_err(|_| E::InvalidInput)?;
    if c.arm != TemporalCreditArmV1::Routed
        || c.authority.grants_any()
        || c.group_deltas.len() != 1
        || c.group_deltas[0].group_id != id
        || c.causal_training_digest.is_zero()
        || c.unobserved_action_count != 0
        || c.matched_feedback_count
            .checked_add(c.expired_feedback_count)
            != Some(count)
        || c.projection_count > 2
        || !(1..=4 * (1 << 24)).contains(&t.maximum_group_delta_q24)
        || !(1..=4 * (1 << 24)).contains(&t.maximum_global_l1_q24)
    {
        return Err(E::ContextMismatch);
    }
    let magnitude = c.group_deltas[0]
        .delta_q24
        .checked_abs()
        .ok_or(E::ContextMismatch)?;
    if magnitude > t.maximum_group_delta_q24 || magnitude > t.maximum_global_l1_q24 {
        return Err(E::ContextMismatch);
    }
    Ok(())
}
