//! Scalar three-factor credit through the real product update port. No adoption.
use std::time::Instant;

use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ActionWeightV1;
use crate::HeadAdapterError;
use crate::HeadCandidateV1;
use crate::HeadConstructionV1;
use crate::action_mask_digest_v1;
use crate::construct_action_candidate_v1;
use crate::decode_head_v1;

const Q: i64 = 1 << 24;

/// One paired, caller-declared training observation; not an authenticated receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ScalarCreditRowV1 {
    pub action_id: StableId,
    pub action_sequence: u64,
    pub available_sequence: u64,
    pub source_receipt_digest: Digest32,
    pub checkpoint_digest: Digest32,
    pub feedback_receipt_digest: Digest32,
    pub eligibility_q24: i64,
    pub modulator_q24: i64,
}

/// Frozen borrowed inputs. The caller owns source admission and durable replay.
pub struct ScalarCreditInputsV1<'a> {
    pub source_payload: &'a [u8],
    pub source_pin: Digest32,
    pub scope: &'a CellScopeV1,
    pub base_bundle_digest: Digest32,
    pub source_frontier: Digest32,
    pub contract: TemporalCreditContractV1,
    pub parameter: ActionWeightV1,
    pub rows: &'a [ScalarCreditRowV1],
}

/// Original measured attempt; a retry returns its result without recomputation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ScalarCreditAttemptV1 {
    pub request: CellUpdateRequestV1,
    pub credit_calls_attempted: u32,
    pub credit_receipt: Option<FrozenTemporalCreditProposalV1>,
    pub credit_error: Option<TemporalCreditError>,
    pub head_error: Option<HeadAdapterError>,
    pub elapsed_nanos: u128,
    pub result: Result<CellUpdateOutcomeV1, CellExecutionError>,
}

/// Pure input identity. It records no attempt and conveys no permission.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ScalarCreditInputIdentityV1 {
    pub working_bytes_bound: u64,
    pub dataset_digest: Digest32,
    pub dataset_bytes: u64,
    pub credit_profile_digest: Digest32,
}

/// One scalar coordinate, 1..=64 paired rows, one immutable candidate at most.
/// This is an additional credit profile, not a replacement for existing learners.
pub struct ScalarCreditUpdatePortV1<'a> {
    input: ScalarCreditInputsV1<'a>,
    dataset_digest: Digest32,
    dataset_bytes: u64,
    profile_digest: Digest32,
    attempt: Option<ScalarCreditAttemptV1>,
    candidate: Option<HeadCandidateV1>,
}

impl<'a> ScalarCreditUpdatePortV1<'a> {
    /// Inspect canonical source and row identity without constructing a learner
    /// or running credit. Cold readers may validate historical material here.
    pub fn inspect_inputs(
        input: &ScalarCreditInputsV1<'_>,
    ) -> Result<ScalarCreditInputIdentityV1, CellExecutionError> {
        let source = decode_head_v1(input.source_payload, input.source_pin)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let c = input.contract;
        if !(1..=64).contains(&input.rows.len())
            || input.scope.principal_digest.is_zero()
            || input.base_bundle_digest.is_zero()
            || input.source_frontier.is_zero()
            || input.scope.cell_id != *source.cell_id()
            || c.owner_scope_digest != input.scope.digest()
            || c.model_digest != source.head_digest()
            || c.generation != source.generation().get()
            || input.parameter.action >= source.action_width()
            || input.parameter.feature >= source.input_width()
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let parameter = input
            .parameter
            .parameter_id()
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let mut profile = b"hepta.cell.scalar-credit.action-weight.v1".to_vec();
        for digest in [
            input.source_pin,
            c.owner_scope_digest,
            c.model_digest,
            input.base_bundle_digest,
            input.source_frontier,
        ] {
            profile.extend_from_slice(digest.as_array());
        }
        for value in [c.generation, c.cutoff_sequence, c.maximum_feedback_lag] {
            profile.extend_from_slice(&value.to_be_bytes());
        }
        for value in [
            c.decay_q24,
            c.trust_region.learning_rate_q24,
            c.trust_region.maximum_group_delta_q24,
            c.trust_region.maximum_global_l1_q24,
        ] {
            profile.extend_from_slice(&value.to_be_bytes());
        }
        profile.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
        profile.extend_from_slice(parameter.as_str().as_bytes());
        let profile_digest = Digest32::of_bytes(&profile);
        let mut data = b"hepta.cell.scalar-credit.paired-rows.v1".to_vec();
        data.extend_from_slice(profile_digest.as_array());
        data.extend_from_slice(&(input.rows.len() as u32).to_be_bytes());
        for row in input.rows {
            data.extend_from_slice(&(row.action_id.as_str().len() as u32).to_be_bytes());
            data.extend_from_slice(row.action_id.as_str().as_bytes());
            for digest in [
                row.source_receipt_digest,
                row.checkpoint_digest,
                row.feedback_receipt_digest,
            ] {
                data.extend_from_slice(digest.as_array());
            }
            for value in [row.action_sequence, row.available_sequence] {
                data.extend_from_slice(&value.to_be_bytes());
            }
            for value in [row.eligibility_q24, row.modulator_q24] {
                data.extend_from_slice(&value.to_be_bytes());
            }
        }
        Ok(ScalarCreditInputIdentityV1 {
            working_bytes_bound: 262_144 + input.rows.len() as u64 * 4096,
            dataset_digest: Digest32::of_bytes(&data),
            dataset_bytes: data.len() as u64,
            credit_profile_digest: profile_digest,
        })
    }

    pub fn new(input: ScalarCreditInputsV1<'a>) -> Result<Self, CellExecutionError> {
        let identity = Self::inspect_inputs(&input)?;
        Ok(Self {
            input,
            dataset_digest: identity.dataset_digest,
            dataset_bytes: identity.dataset_bytes,
            profile_digest: identity.credit_profile_digest,
            attempt: None,
            candidate: None,
        })
    }

    /// Borrow the exact immutable material; this is neither source permission
    /// nor a durable attempt, and cannot mutate the original inputs.
    pub fn borrowed_inputs(&self) -> &ScalarCreditInputsV1<'a> {
        &self.input
    }

    pub fn dataset_digest(&self) -> Digest32 {
        self.dataset_digest
    }
    pub fn dataset_bytes(&self) -> u64 {
        self.dataset_bytes
    }
    pub fn credit_profile_digest(&self) -> Digest32 {
        self.profile_digest
    }
    /// Conservative internal buffer bound, excluding borrowed inputs/allocator/RSS.
    pub fn working_bytes_bound(&self) -> u64 {
        262_144 + self.input.rows.len() as u64 * 4096
    }
    pub fn attempt(&self) -> Option<&ScalarCreditAttemptV1> {
        self.attempt.as_ref()
    }
    pub fn candidate(&self) -> Option<&HeadCandidateV1> {
        self.candidate.as_ref()
    }
}

impl CellUpdatePortV1 for ScalarCreditUpdatePortV1<'_> {
    fn propose(
        &mut self,
        r: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        if let Some(original) = &self.attempt {
            return if original.request == *r {
                original.result.clone()
            } else {
                Err(CellExecutionError::CommitConflict)
            };
        }
        let started = Instant::now();
        let steps = self.input.rows.len() as u64;
        let working_bytes = self.working_bytes_bound();
        let i = &self.input;
        let id = i
            .parameter
            .parameter_id()
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let mask =
            action_mask_digest_v1(&[i.parameter]).map_err(|_| CellExecutionError::InvalidInput)?;
        if r.scope != *i.scope
            || r.base_bundle_digest != i.base_bundle_digest
            || r.source_frontier != i.source_frontier
            || r.dataset_digest != self.dataset_digest
            || r.dataset_bytes != self.dataset_bytes
            || r.credit_profile_digest != self.profile_digest
            || r.from_generation.get() != i.contract.generation
            || r.from_generation.get().checked_add(1) != Some(r.candidate_generation.get())
            || r.trainable_parameters.as_slice() != std::slice::from_ref(&id)
            || r.trainable_mask_digest != mask
            || r.budget.maximum_dataset_bytes < self.dataset_bytes
            || r.budget.maximum_steps < i.rows.len() as u64
            || r.budget.maximum_working_bytes < self.working_bytes_bound()
            || r.budget.maximum_elapsed_micros == 0
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut credit = None;
        let mut credit_error = None;
        let mut head_error = None;
        let mut credit_calls_attempted = 0;
        let computed = (|| {
            if started.elapsed().as_micros() > u128::from(r.budget.maximum_elapsed_micros) {
                return Err(CellExecutionError::DeadlineExceeded);
            }
            let mut actions = Vec::with_capacity(i.rows.len());
            let mut feedback = Vec::with_capacity(i.rows.len());
            for row in i.rows {
                actions.push(TemporalEligibilityActionV1 {
                    action_id: row.action_id.clone(),
                    owner_scope_digest: i.contract.owner_scope_digest,
                    model_digest: i.contract.model_digest,
                    source_receipt_digest: row.source_receipt_digest,
                    action_checkpoint_digest: row.checkpoint_digest,
                    generation: i.contract.generation,
                    sequence: row.action_sequence,
                    split: TemporalSplitV1::Training,
                    eligibility_q24: vec![row.eligibility_q24],
                });
                feedback.push(TemporalFeedbackV1 {
                    action_id: row.action_id.clone(),
                    owner_scope_digest: i.contract.owner_scope_digest,
                    model_digest: i.contract.model_digest,
                    source_receipt_digest: row.source_receipt_digest,
                    action_checkpoint_digest: row.checkpoint_digest,
                    feedback_receipt_digest: row.feedback_receipt_digest,
                    generation: i.contract.generation,
                    available_sequence: row.available_sequence,
                    split: TemporalSplitV1::Training,
                    modulator_q24: vec![row.modulator_q24],
                });
            }
            let groups = [ParameterGroupMapV1 {
                group_id: id.clone(),
                eligibility_projection_q24: vec![Q],
                modulator_projection_q24: vec![Q],
            }];
            credit_calls_attempted += 1;
            credit = Some(
                accumulate_frozen_temporal_credit_q24(
                    &actions,
                    &feedback,
                    &groups,
                    i.contract,
                    TemporalCreditArmV1::Routed,
                )
                .map_err(|error| {
                    credit_error = Some(error);
                    CellExecutionError::InvalidInput
                })?,
            );
            let receipt = credit.as_ref().ok_or(CellExecutionError::InvalidInput)?;
            if receipt.authority.grants_any()
                || receipt.group_deltas.len() != 1
                || receipt.group_deltas[0].group_id != id
            {
                return Err(CellExecutionError::InvalidInput);
            }
            let source = decode_head_v1(i.source_payload, i.source_pin)
                .map_err(|_| CellExecutionError::InvalidInput)?;
            let index = i.parameter.action * source.input_width() + i.parameter.feature;
            let value = source.weights_q24()[index]
                .checked_add(receipt.group_deltas[0].delta_q24)
                .ok_or(CellExecutionError::InvalidInput)?;
            construct_action_candidate_v1(
                i.source_payload,
                i.source_pin,
                &[i.parameter],
                mask,
                &[value],
            )
            .map_err(|error| {
                head_error = Some(error);
                CellExecutionError::InvalidInput
            })
        })();
        let elapsed = started.elapsed().as_micros();
        let result = if elapsed > u128::from(r.budget.maximum_elapsed_micros) {
            Err(CellExecutionError::DeadlineExceeded)
        } else {
            computed.map(|construction| match construction {
                HeadConstructionV1::NoUpdate { .. } => CellUpdateOutcomeV1::NoUpdate,
                HeadConstructionV1::Candidate(candidate) => {
                    let result = CellUpdateOutcomeV1::Candidate(Box::new(CellUpdateCandidateV1 {
                        proposal_id: r.proposal_id.clone(),
                        base_bundle_digest: r.base_bundle_digest,
                        dataset_digest: self.dataset_digest,
                        credit_profile_digest: self.profile_digest,
                        trainable_mask_digest: mask,
                        candidate_generation: r.candidate_generation,
                        candidate_artifact_digest: candidate.payload_digest(),
                        changed_parameters: candidate.changed_parameters().to_vec(),
                        executed_steps: steps,
                        elapsed_micros: elapsed as u64,
                        peak_working_bytes: working_bytes,
                        authority: AuthorityPosture::DENY_ALL,
                    }));
                    self.candidate = Some(*candidate);
                    result
                }
            })
        };
        self.attempt = Some(ScalarCreditAttemptV1 {
            request: r.clone(),
            credit_calls_attempted,
            credit_receipt: credit,
            credit_error,
            head_error,
            elapsed_nanos: started.elapsed().as_nanos(),
            result: result.clone(),
        });
        result
    }
}
