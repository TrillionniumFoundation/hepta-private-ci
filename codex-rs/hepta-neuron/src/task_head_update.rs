//! One immutable f32 parameter proposal from retained completed Head pullbacks.
//! The midpoint chooses a proposal only. It is not a descent certificate for the
//! discrete forward. Acceptance evaluates the reloaded candidate separately.

use super::LoadedTaskHeadV1;
use super::TaskHeadError;
use super::TaskHeadPullbackErrorV1;
use super::TaskHeadPullbackIntervalV1 as Interval;
use super::TaskHeadPullbackProgressV1;
use super::check;
use super::valid_native_word;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

pub const TASK_HEAD_UPDATE_MAX_ROWS_V1: usize = 16;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskHeadTrainableV1 {
    /// Gate, down/up adapter and task tensors; zero-state coefficients stay fixed.
    AllLive,
    TaskOutput,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct TaskHeadStepV1 {
    pub learning_rate: f64,
    pub maximum_coordinate_delta: f64,
    pub maximum_squared_l2_delta: f64,
    pub trainable: TaskHeadTrainableV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskHeadUpdateErrorV1 {
    ReusedAttempt,
    Unwound,
    Contract,
    Binding,
    Capacity,
    StepBounds,
    Numeric(TaskHeadPullbackErrorV1),
    Native(TaskHeadError),
}
impl fmt::Display for TaskHeadUpdateErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for TaskHeadUpdateErrorV1 {}
impl From<TaskHeadPullbackErrorV1> for TaskHeadUpdateErrorV1 {
    fn from(error: TaskHeadPullbackErrorV1) -> Self {
        Self::Numeric(error)
    }
}

/// Candidate bytes have no publication or mutation capability. Feature identity
/// stays frozen; Head lineage changes without relabeling the encoder generation.
#[derive(Debug)]
pub struct TaskHeadCandidateArtifactV1 {
    base_manifest_digest: Digest32,
    manifest_digest: Digest32,
    weights_digest: Digest32,
    mask_digest: Digest32,
    manifest: Vec<u8>,
    weights: Vec<u8>,
    changed_words: Vec<u32>,
    squared_l2_delta: Interval,
}

impl TaskHeadCandidateArtifactV1 {
    pub fn base_manifest_digest(&self) -> Digest32 {
        self.base_manifest_digest
    }
    pub fn manifest_digest(&self) -> Digest32 {
        self.manifest_digest
    }
    pub fn weights_digest(&self) -> Digest32 {
        self.weights_digest
    }
    pub fn mask_digest(&self) -> Digest32 {
        self.mask_digest
    }
    pub fn manifest_bytes(&self) -> &[u8] {
        &self.manifest
    }
    pub fn weights_le(&self) -> &[u8] {
        &self.weights
    }
    pub fn changed_words(&self) -> &[u32] {
        &self.changed_words
    }
    pub fn squared_l2_delta(&self) -> Interval {
        self.squared_l2_delta
    }
    pub fn load(&self) -> Result<LoadedTaskHeadV1, TaskHeadError> {
        LoadedTaskHeadV1::from_artifact(&self.manifest, &self.weights, self.manifest_digest)
    }
}

/// Private one-shot progress, including an artifact built before a later error.
#[derive(Debug, Default)]
pub struct TaskHeadUpdateProgressV1 {
    started: bool,
    in_flight: bool,
    completed: bool,
    gradient: Vec<Interval>,
    candidate: Option<TaskHeadCandidateArtifactV1>,
    first_error: Option<TaskHeadUpdateErrorV1>,
}
impl TaskHeadUpdateProgressV1 {
    pub fn completed(&self) -> bool {
        self.completed
    }
    pub fn gradient(&self) -> &[Interval] {
        &self.gradient
    }
    /// None after successful completion means no stored f32 parameter changed.
    pub fn candidate(&self) -> Option<&TaskHeadCandidateArtifactV1> {
        self.candidate.as_ref()
    }
    pub fn first_error(&self) -> Option<TaskHeadUpdateErrorV1> {
        self.first_error
            .or(self.in_flight.then_some(TaskHeadUpdateErrorV1::Unwound))
    }
}

impl LoadedTaskHeadV1 {
    /// Original native and continuous numeric profiles remain unchanged.
    /// The caller prepays bounded copies and aggregation and retains all errors.
    /// The strong task-loss owner supplies only its internally derived pullbacks.
    pub fn propose_parameter_step_v1(
        &self,
        pullbacks: &[&TaskHeadPullbackProgressV1],
        step: TaskHeadStepV1,
        output: &mut TaskHeadUpdateProgressV1,
        checkpoint: &mut dyn FnMut() -> bool,
    ) -> Result<(), TaskHeadUpdateErrorV1> {
        use TaskHeadUpdateErrorV1 as Failure;
        if output.started {
            return Err(Failure::ReusedAttempt);
        }
        output.started = true;
        output.in_flight = true;
        let result = (|| {
            check(checkpoint)?;
            if pullbacks.is_empty()
                || pullbacks.len() > TASK_HEAD_UPDATE_MAX_ROWS_V1
                || !step.learning_rate.is_finite()
                || step.learning_rate <= 0.0
                || step.learning_rate > 1.0
                || !step.maximum_coordinate_delta.is_finite()
                || step.maximum_coordinate_delta <= 0.0
                || step.maximum_coordinate_delta > 8.0
                || !step.maximum_squared_l2_delta.is_finite()
                || step.maximum_squared_l2_delta <= 0.0
                || step.maximum_squared_l2_delta > 64.0
            {
                return Err(Failure::Contract);
            }
            let shape = self.continuous_pullback_shape_v1();
            output.gradient = vec![Interval::zero(); shape.parameters];
            for pullback in pullbacks {
                check(checkpoint)?;
                let binding = pullback.binding().ok_or(Failure::Binding)?;
                if !pullback.completed()
                    || pullback.first_error().is_some()
                    || binding.manifest_sha256 != self.manifest_sha256()
                    || &binding.feature_identity != self.feature_identity()
                    || binding.shape != shape
                    || pullback.parameter_cotangents().len() != shape.parameters
                {
                    return Err(Failure::Binding);
                }
                for (index, (total, incoming)) in output
                    .gradient
                    .iter_mut()
                    .zip(pullback.parameter_cotangents())
                    .enumerate()
                {
                    if index.is_multiple_of(256) {
                        check(checkpoint)?;
                    }
                    *total = total.add(Interval::checked(incoming.lower, incoming.upper)?)?;
                }
            }
            let mut weights = self.weights.clone();
            let mut changed = Vec::new();
            let mut squared_delta = Interval::zero();
            let mut mask = b"hepta.native-task-head.trainable-mask.v1\0".to_vec();
            mask.extend_from_slice(self.manifest_sha256().as_array());
            mask.push(match step.trainable {
                TaskHeadTrainableV1::AllLive => 0,
                TaskHeadTrainableV1::TaskOutput => 1,
            });
            mask.extend_from_slice(&(shape.parameters as u64).to_be_bytes());
            for (index, value) in weights.iter_mut().enumerate() {
                if index.is_multiple_of(256) {
                    check(checkpoint)?;
                }
                let allowed = match step.trainable {
                    TaskHeadTrainableV1::AllLive => index < shape.width || index >= shape.gate_bias,
                    TaskHeadTrainableV1::TaskOutput => index >= shape.task_start,
                };
                if !allowed {
                    continue;
                }
                let gradient = output.gradient[index];
                let midpoint = gradient.lower / 2.0 + gradient.upper / 2.0;
                let proposed = f64::from(*value) + step.learning_rate * midpoint;
                let stored = proposed as f32;
                if !proposed.is_finite() {
                    return Err(Failure::StepBounds);
                }
                valid_native_word(stored)?;
                // Two exact f32 words need not have an exactly representable
                // f64 difference when their exponents are far apart.
                let delta =
                    Interval::point(f64::from(stored))?.sub(Interval::point(f64::from(*value))?)?;
                if delta.max_abs() > step.maximum_coordinate_delta {
                    return Err(Failure::StepBounds);
                }
                if stored != *value {
                    squared_delta = squared_delta.add(delta.square()?)?;
                    changed.push(u32::try_from(index).map_err(|_| Failure::Capacity)?);
                    *value = stored;
                }
            }
            if squared_delta.upper > step.maximum_squared_l2_delta {
                return Err(Failure::StepBounds);
            }
            if changed.is_empty() {
                check(checkpoint)?;
                return Ok(());
            }
            let payload: Vec<u8> = weights.iter().flat_map(|word| word.to_le_bytes()).collect();
            let weights_digest = Digest32::of_bytes(&payload);
            let mut manifest = serde_json::to_value(&self.manifest)
                .map_err(|_| Failure::Native(TaskHeadError::ManifestEncoding))?;
            let fields = manifest.as_object_mut().ok_or(Failure::Binding)?;
            fields.insert(
                "source_head_manifest_sha256".into(),
                self.manifest_sha256().to_string().into(),
            );
            fields.insert(
                "source_head_weights_sha256".into(),
                self.manifest.weights_sha256.clone().into(),
            );
            fields.insert("weights_sha256".into(), weights_digest.to_string().into());
            fields.insert("weights_bytes".into(), (payload.len() as u64).into());
            let manifest = serde_json::to_vec(&manifest)
                .map_err(|_| Failure::Native(TaskHeadError::ManifestEncoding))?;
            let manifest_digest = Digest32::of_bytes(&manifest);
            output.candidate = Some(TaskHeadCandidateArtifactV1 {
                base_manifest_digest: self.manifest_sha256(),
                manifest_digest,
                weights_digest,
                mask_digest: Digest32::of_bytes(&mask),
                manifest,
                weights: payload,
                changed_words: changed,
                squared_l2_delta: squared_delta,
            });
            let candidate = output.candidate.as_ref().ok_or(Failure::Binding)?;
            let loaded = candidate.load().map_err(Failure::Native)?;
            if loaded.feature_identity() != self.feature_identity() {
                return Err(Failure::Binding);
            }
            check(checkpoint)?;
            Ok(())
        })();
        output.in_flight = false;
        match result {
            Ok(()) => output.completed = true,
            Err(error) => output.first_error = Some(error),
        }
        result
    }
}
