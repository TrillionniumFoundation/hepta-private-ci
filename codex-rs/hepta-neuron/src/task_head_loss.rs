//! Fixed quarter-Brier task objective on the actual native probability words.
//! The anchored real extension holds native arithmetic residuals fixed. Neither
//! this score nor its seed is an environment transition law or effect authority.

use super::LoadedTaskHeadV1;
use super::TaskFeatureIdentityV1;
use super::TaskHeadError;
use super::TaskHeadPullbackErrorV1;
use super::TaskHeadPullbackIntervalV1 as Interval;
use super::TaskHeadPullbackSeedV1;
use super::TaskPredictionV1;
use super::task_head_pullback_feature_digest_v1;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

const Q: f64 = 4_294_967_296.0;
const EXACT_INTEGER: i64 = 1_i64 << 53;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskHeadLossErrorV1 {
    ReusedAttempt,
    Unwound,
    Target,
    Binding,
    UnresolvedRounding,
    Numeric(TaskHeadPullbackErrorV1),
    Native(TaskHeadError),
}

impl fmt::Display for TaskHeadLossErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for TaskHeadLossErrorV1 {}
impl From<TaskHeadPullbackErrorV1> for TaskHeadLossErrorV1 {
    fn from(error: TaskHeadPullbackErrorV1) -> Self {
        Self::Numeric(error)
    }
}

/// Private retained forward and its fixed-target terminal assessment.
/// No detached prediction or caller-supplied cotangent can construct this value.
#[derive(Debug, Default)]
pub struct TaskHeadLossProgressV1 {
    started: bool,
    in_flight: bool,
    completed: bool,
    manifest_digest: Option<Digest32>,
    feature_words_digest: Option<Digest32>,
    target_class: Option<usize>,
    present_mask: Option<u8>,
    native: Option<TaskPredictionV1>,
    loss: Option<Interval>,
    gross_q32: Option<i64>,
    evidence_digest: Option<Digest32>,
    first_error: Option<TaskHeadLossErrorV1>,
}

impl TaskHeadLossProgressV1 {
    pub fn completed(&self) -> bool {
        self.completed
    }
    pub fn native_prediction(&self) -> Option<&TaskPredictionV1> {
        self.native.as_ref()
    }
    pub fn loss(&self) -> Option<Interval> {
        self.loss
    }
    pub fn gross_q32(&self) -> Option<i64> {
        self.gross_q32
    }
    pub fn evidence_digest(&self) -> Option<Digest32> {
        self.evidence_digest
    }
    pub fn feature_words_digest(&self) -> Option<Digest32> {
        self.feature_words_digest
    }
    pub fn target_class(&self) -> Option<usize> {
        self.target_class
    }
    pub fn first_error(&self) -> Option<TaskHeadLossErrorV1> {
        self.first_error
            .or(self.in_flight.then_some(TaskHeadLossErrorV1::Unwound))
    }
}

impl LoadedTaskHeadV1 {
    /// Run the original forward, then assess -sum_k (p_k-one_hot(y)_k)^2 / 4.
    /// A unique outward-certified Q32 RNE is required; no clipping repairs a
    /// failure. All native output obtained before an error remains in progress.
    /// A resource owner must prepay the original Head vector bound before entry.
    pub fn task_loss_v1(
        &self,
        features: &[f32],
        identity: &TaskFeatureIdentityV1,
        present_mask: u8,
        target_class: usize,
        output: &mut TaskHeadLossProgressV1,
    ) -> Result<(), TaskHeadLossErrorV1> {
        use TaskHeadLossErrorV1 as Failure;
        if output.started {
            return Err(Failure::ReusedAttempt);
        }
        output.started = true;
        output.in_flight = true;
        let result = (|| {
            let shape = self.continuous_pullback_shape_v1();
            if target_class >= shape.tasks {
                return Err(Failure::Target);
            }
            let feature_digest = task_head_pullback_feature_digest_v1(features, present_mask)?;
            output.manifest_digest = Some(self.manifest_sha256());
            output.feature_words_digest = Some(feature_digest);
            output.target_class = Some(target_class);
            output.present_mask = Some(present_mask);
            output.native = Some(
                self.predict(features, identity, present_mask)
                    .map_err(Failure::Native)?,
            );
            let native = output.native.as_ref().ok_or(Failure::Binding)?;
            let mut loss = Interval::zero();
            for (class, probability) in native.task_probabilities.iter().enumerate() {
                if !(0.0..=1.0).contains(probability) {
                    return Err(Failure::UnresolvedRounding);
                }
                let target = if class == target_class { 1.0 } else { 0.0 };
                let residual = Interval::point(*probability)?.sub(Interval::point(target)?)?;
                loss = loss.add(residual.square()?.scale(0.25)?)?;
            }
            output.loss = Some(loss);
            if loss.lower < 0.0 || loss.upper > 1.0 {
                return Err(Failure::UnresolvedRounding);
            }
            let ticks = loss.scale(Q)?;
            let lower = ticks.lower.round_ties_even();
            let upper = ticks.upper.round_ties_even();
            if lower != upper || !(0.0..=Q).contains(&lower) {
                return Err(Failure::UnresolvedRounding);
            }
            let gross = -(lower as i64);
            output.gross_q32 = Some(gross);
            let mut evidence = b"hepta.native-task-loss.quarter-brier.v1\0".to_vec();
            evidence.extend_from_slice(self.manifest_sha256().as_array());
            evidence.extend_from_slice(feature_digest.as_array());
            evidence.extend_from_slice(&(target_class as u32).to_be_bytes());
            evidence.extend_from_slice(&gross.to_be_bytes());
            for value in &native.task_logits {
                evidence.extend_from_slice(&value.to_bits().to_be_bytes());
            }
            for value in &native.task_probabilities {
                evidence.extend_from_slice(&value.to_bits().to_be_bytes());
            }
            output.evidence_digest = Some(Digest32::of_bytes(&evidence));
            Ok(())
        })();
        output.in_flight = false;
        match result {
            Ok(()) => output.completed = true,
            Err(error) => output.first_error = Some(error),
        }
        result
    }

    /// Conditional numeric helper used by the strong graph objective bridge.
    /// This method alone does not authenticate the origin of terminal credit.
    /// The strong bridge never exposes an input for arbitrary credit.
    pub fn task_loss_seed_v1(
        &self,
        loss: &TaskHeadLossProgressV1,
        credit_lower_q32: i64,
        credit_upper_q32: i64,
        present_mask: u8,
    ) -> Result<TaskHeadPullbackSeedV1, TaskHeadLossErrorV1> {
        use TaskHeadLossErrorV1 as Failure;
        if !loss.completed
            || loss.first_error().is_some()
            || loss.manifest_digest != Some(self.manifest_sha256())
            || loss.present_mask != Some(present_mask)
            || credit_lower_q32 < 0
            || credit_lower_q32 > credit_upper_q32
            || credit_upper_q32 > EXACT_INTEGER
        {
            return Err(Failure::Binding);
        }
        let native = loss.native.as_ref().ok_or(Failure::Binding)?;
        let target_class = loss.target_class.ok_or(Failure::Binding)?;
        let credit = Interval::checked(credit_lower_q32 as f64 / Q, credit_upper_q32 as f64 / Q)?;
        let mut probabilities = Vec::with_capacity(native.task_probabilities.len());
        for (class, probability) in native.task_probabilities.iter().enumerate() {
            let target = if class == target_class { 1.0 } else { 0.0 };
            let seed = Interval::point(*probability)?
                .sub(Interval::point(target)?)?
                .scale(-0.5)?
                .mul(credit)?;
            if seed.max_abs() > super::TASK_HEAD_PULLBACK_MAX_SEED_V1 {
                return Err(Failure::Numeric(TaskHeadPullbackErrorV1::CotangentRange));
            }
            probabilities.push(seed);
        }
        Ok(TaskHeadPullbackSeedV1 {
            manifest_sha256: self.manifest_sha256(),
            feature_words_digest: loss.feature_words_digest.ok_or(Failure::Binding)?,
            present_mask,
            logits: vec![Interval::zero(); probabilities.len()],
            probabilities,
        })
    }
}
