//! Bounded two-Cell filtering of explicitly supplied numeric feedback.
//!
//! Heads and Gaussian/Markov semantics stay immutable. This local f64 predictor
//! is not consensus arithmetic, source permission or a model installation owner.
//! The host validates current rights and supplies actual ordered observations.

use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::CellHeadError;
use crate::CellHeadOutputV1;
use crate::CellHeadV1;
use crate::HeadLearningContractV1;
use crate::HeadLearningErrorV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::SharedFeatureBatchV1;

const SCALE: i64 = 1 << 24;
const MAX_OBSERVATIONS: u64 = 1_000_000;

/// Equal initial context probabilities, isotropic Gaussian emissions and one
/// symmetric transition per event. Action rows represent means in pinned target
/// units; they are not automatically categorical probabilities. Visible features
/// are exogenous and add no context evidence beyond the supplied target model.
#[derive(Clone, Debug)]
pub struct TwoCellFilterProfileV1 {
    pub semantics: HeadLearningContractV1,
    pub switch_probability_q24: u32,
    pub observation_sigma_q24: i64,
    pub maximum_observations: u64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct TwoCellFilterStateV1 {
    pub profile_digest: Digest32,
    pub observations: u64,
    pub last_event_digest: Option<Digest32>,
    pub posterior_log_odds_first: f64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct TwoCellPredictionV1 {
    pub profile_digest: Digest32,
    pub feature_digest: Digest32,
    pub for_sequence: u64,
    pub probability_first: f64,
    pub mean: Vec<f64>,
}

impl TwoCellPredictionV1 {
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum TwoCellFilterErrorV1 {
    InvalidProfile,
    InvalidFeedback,
    Sequence,
    ChangedReplay,
    Capacity,
    Abstained,
    Numerical,
    Contract(HeadLearningErrorV1),
    Head(CellHeadError),
}

impl fmt::Display for TwoCellFilterErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for TwoCellFilterErrorV1 {}

/// Two real head evaluations per new observation or prediction and constant
/// additional recurrent state. Last-event retries are idempotent. Older event
/// deduplication remains the original source owner's responsibility.
pub struct TwoCellContextFilterV1 {
    heads: [CellHeadV1; 2],
    profile: TwoCellFilterProfileV1,
    state: TwoCellFilterStateV1,
}

impl TwoCellContextFilterV1 {
    pub fn new(
        heads: [CellHeadV1; 2],
        profile: TwoCellFilterProfileV1,
    ) -> Result<Self, TwoCellFilterErrorV1> {
        if heads[0].cell_id() == heads[1].cell_id()
            || profile.switch_probability_q24 > (SCALE / 2) as u32
            || !(SCALE / 4096..=MAX_CELL_HEAD_Q24_V1).contains(&profile.observation_sigma_q24)
            || !(1..=MAX_OBSERVATIONS).contains(&profile.maximum_observations)
        {
            return Err(TwoCellFilterErrorV1::InvalidProfile);
        }
        for head in &heads {
            profile
                .semantics
                .require_head(head)
                .map_err(TwoCellFilterErrorV1::Contract)?;
        }
        let semantics = profile
            .semantics
            .digest()
            .map_err(TwoCellFilterErrorV1::Contract)?;
        let profile_digest = Digest32::of_parts(&[
            b"hepta.two-cell-context-filter.gaussian-markov.v1",
            semantics.as_array(),
            heads[0].head_digest().as_array(),
            heads[1].head_digest().as_array(),
            &profile.switch_probability_q24.to_be_bytes(),
            &profile.observation_sigma_q24.to_be_bytes(),
            &profile.maximum_observations.to_be_bytes(),
        ]);
        Ok(Self {
            heads,
            profile,
            state: TwoCellFilterStateV1 {
                profile_digest,
                observations: 0,
                last_event_digest: None,
                posterior_log_odds_first: 0.0,
            },
        })
    }

    /// There is no setter or wire restore that can transplant a posterior into
    /// another head, normalization, noise or hazard version.
    pub fn state(&self) -> TwoCellFilterStateV1 {
        self.state.clone()
    }

    pub fn observe(
        &mut self,
        sequence: u64,
        batch: &SharedFeatureBatchV1,
        target_q24: &[i64],
    ) -> Result<TwoCellFilterStateV1, TwoCellFilterErrorV1> {
        self.validate_batch(batch)?;
        if target_q24.len() != self.heads[0].action_width()
            || target_q24
                .iter()
                .any(|v| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(v))
        {
            return Err(TwoCellFilterErrorV1::InvalidFeedback);
        }
        let event = self.event_digest(sequence, batch, target_q24);
        if sequence == self.state.observations {
            return if self.state.last_event_digest == Some(event) {
                Ok(self.state())
            } else {
                Err(TwoCellFilterErrorV1::ChangedReplay)
            };
        }
        if sequence != self.state.observations + 1 {
            return Err(TwoCellFilterErrorV1::Sequence);
        }
        if self.state.observations == self.profile.maximum_observations {
            return Err(TwoCellFilterErrorV1::Capacity);
        }
        let [first, second] = self.emissions(batch)?;
        let mut difference_q48 = 0_i128;
        for ((target, first), second) in target_q24
            .iter()
            .zip(first.action_logits_q24.iter())
            .zip(second.action_logits_q24.iter())
        {
            let e0 = i128::from(*target) - i128::from(*first);
            let e1 = i128::from(*target) - i128::from(*second);
            difference_q48 += e1 * e1 - e0 * e0;
        }
        // At most 16 coordinates in [-8,8]: exact i128 sums are bounded.
        // Q24 scaling cancels between squared errors and variance.
        let sigma = i128::from(self.profile.observation_sigma_q24);
        let likelihood = difference_q48 as f64 / (2 * sigma * sigma) as f64;
        let next = self.transition(self.state.posterior_log_odds_first) + likelihood;
        if !next.is_finite() {
            return Err(TwoCellFilterErrorV1::Numerical);
        }
        self.state.observations = sequence;
        self.state.last_event_digest = Some(event);
        self.state.posterior_log_odds_first = next;
        Ok(self.state())
    }

    /// Include the unobserved transition after the last feedback. Prediction
    /// does not consume an observation or mutate the recurrent state.
    pub fn predict_next(
        &self,
        batch: &SharedFeatureBatchV1,
    ) -> Result<TwoCellPredictionV1, TwoCellFilterErrorV1> {
        let [first, second] = self.emissions(batch)?;
        let probability = sigmoid(self.transition(self.state.posterior_log_odds_first));
        let mean = first
            .action_logits_q24
            .iter()
            .zip(second.action_logits_q24.iter())
            .map(|(a, b)| {
                (probability * *a as f64 + (1.0 - probability) * *b as f64) / SCALE as f64
            })
            .collect();
        Ok(TwoCellPredictionV1 {
            profile_digest: self.state.profile_digest,
            feature_digest: batch.feature_digest(),
            for_sequence: self.state.observations + 1,
            probability_first: probability,
            mean,
        })
    }

    fn validate_batch(&self, batch: &SharedFeatureBatchV1) -> Result<(), TwoCellFilterErrorV1> {
        let semantics = &self.profile.semantics;
        if batch.encoder_digest() != semantics.encoder_digest {
            return Err(TwoCellFilterErrorV1::Head(
                CellHeadError::EncoderBindingMismatch,
            ));
        }
        if batch.generation() != semantics.generation {
            return Err(TwoCellFilterErrorV1::Head(
                CellHeadError::GenerationMismatch,
            ));
        }
        if batch.feature_vector_q24().len() != semantics.feature_width {
            return Err(TwoCellFilterErrorV1::Head(
                CellHeadError::FeatureWidthMismatch,
            ));
        }
        if self
            .heads
            .iter()
            .any(|head| batch.features_for_cell(head.cell_id()).is_none())
        {
            return Err(TwoCellFilterErrorV1::Head(CellHeadError::CellNotInBatch));
        }
        Ok(())
    }

    fn emissions(
        &self,
        batch: &SharedFeatureBatchV1,
    ) -> Result<[CellHeadOutputV1; 2], TwoCellFilterErrorV1> {
        let first = self.heads[0]
            .evaluate(batch)
            .map_err(TwoCellFilterErrorV1::Head)?;
        let second = self.heads[1]
            .evaluate(batch)
            .map_err(TwoCellFilterErrorV1::Head)?;
        if first.abstain || second.abstain {
            return Err(TwoCellFilterErrorV1::Abstained);
        }
        Ok([first, second])
    }

    fn transition(&self, log_odds: f64) -> f64 {
        if self.profile.switch_probability_q24 == 0 {
            return log_odds;
        }
        let q = f64::from(self.profile.switch_probability_q24) / SCALE as f64;
        let prior = q + (1.0 - 2.0 * q) * sigmoid(log_odds);
        prior.ln() - (-prior).ln_1p()
    }

    fn event_digest(
        &self,
        sequence: u64,
        batch: &SharedFeatureBatchV1,
        target: &[i64],
    ) -> Digest32 {
        let mut bytes = b"hepta.two-cell-context-filter.observation.v1".to_vec();
        bytes.extend_from_slice(self.state.profile_digest.as_array());
        bytes.extend_from_slice(&sequence.to_be_bytes());
        let request = batch.request_id().as_str().as_bytes();
        bytes.extend_from_slice(&(request.len() as u64).to_be_bytes());
        bytes.extend_from_slice(request);
        bytes.extend_from_slice(&batch.generation().get().to_be_bytes());
        for digest in [
            batch.encoder_digest(),
            batch.input_digest(),
            batch.feature_digest(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in target {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

fn sigmoid(value: f64) -> f64 {
    if value >= 0.0 {
        1.0 / (1.0 + (-value).exp())
    } else {
        let exponent = value.exp();
        exponent / (1.0 + exponent)
    }
}

#[cfg(test)]
#[path = "context_filter_tests.rs"]
mod tests;
