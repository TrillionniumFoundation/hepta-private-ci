//! Opt-in, bounded continuous pullback of the actual frozen task Head.
//! Native f32 prediction is retained and replayed without changing predict().
//! Seeds are conditional numeric claims, never an environment law, an NDU
//! terminal assessor, an Encoder backward, or parameter-adoption authority.

use super::LoadedTaskHeadV1;
use super::TaskFeatureIdentityV1;
use super::TaskHeadError;
use super::TaskPredictionV1;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

#[path = "task_feature_layout_pullback.rs"]
pub mod feature_layout;

#[path = "task_head_pullback_interval.rs"]
mod interval;
#[path = "task_head_pullback_nonlinear.rs"]
mod nonlinear;
#[path = "task_head_pullback_reverse.rs"]
mod reverse;
#[path = "task_head_pullback_trace.rs"]
mod trace;

#[path = "task_head_loss.rs"]
mod loss;
pub use loss::TaskHeadLossErrorV1;
pub use loss::TaskHeadLossProgressV1;
#[path = "task_head_update.rs"]
mod update;
pub use update::TASK_HEAD_UPDATE_MAX_ROWS_V1;
pub use update::TaskHeadCandidateArtifactV1;
pub use update::TaskHeadStepV1;
pub use update::TaskHeadTrainableV1;
pub use update::TaskHeadUpdateErrorV1;
pub use update::TaskHeadUpdateProgressV1;

#[cfg(test)]
#[path = "task_head_training_tests.rs"]
mod training_tests;

pub const TASK_HEAD_PULLBACK_METADATA_UNITS_V1: u64 = 131_072;
pub const TASK_HEAD_PULLBACK_MAX_SEED_V1: f64 = 65_536.0;
pub const TASK_HEAD_PULLBACK_MAX_PAYLOAD_V1: usize = 10 * 1024 * 1024;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct TaskHeadPullbackIntervalV1 {
    pub lower: f64,
    pub upper: f64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskHeadPullbackBranchV1 {
    Sigmoid,
    ErfSeries80,
    ErfFraction64,
    ErfConstantTail,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskHeadPullbackErrorV1 {
    ReusedAttempt,
    Binding,
    Shape,
    CotangentRange,
    UnresolvedArithmetic,
    UnresolvedBranch,
    ReplayMismatch,
    Capacity,
    Interrupted,
    Unwound,
    Native(TaskHeadError),
}
impl fmt::Display for TaskHeadPullbackErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for TaskHeadPullbackErrorV1 {}

/// Exact original payload offsets, in f32 WORDS, never Q24 or byte offsets.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct TaskHeadPullbackShapeV1 {
    pub width: usize,
    pub state_width: usize,
    pub rank: usize,
    pub tasks: usize,
    pub gate_bias: usize,
    pub down_start: usize,
    pub up_start: usize,
    pub task_start: usize,
    pub task_bias: usize,
    pub parameters: usize,
}

#[derive(Clone, Debug, PartialEq)]
pub struct TaskHeadPullbackSeedV1 {
    pub manifest_sha256: Digest32,
    pub feature_words_digest: Digest32,
    pub present_mask: u8,
    pub logits: Vec<TaskHeadPullbackIntervalV1>,
    pub probabilities: Vec<TaskHeadPullbackIntervalV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TaskHeadPullbackBindingV1 {
    pub profile: &'static str,
    pub manifest_sha256: Digest32,
    pub feature_identity: TaskFeatureIdentityV1,
    pub feature_words_digest: Digest32,
    pub present_mask: u8,
    pub seed_digest: Digest32,
    pub shape: TaskHeadPullbackShapeV1,
    pub mode: &'static str,
    pub authority: &'static str,
}

/// Actual intermediate f32 words of the original operation sequence.
#[derive(Debug, Default)]
pub struct TaskHeadPullbackTapeV1 {
    gate_pre: Option<f32>,
    gate: Option<f32>,
    down: Vec<f32>,
    hidden: Vec<f32>,
    residual: Vec<f32>,
    adapted: Vec<f32>,
    logits: Vec<f32>,
}
impl TaskHeadPullbackTapeV1 {
    pub fn gate_pre(&self) -> Option<f32> {
        self.gate_pre
    }
    pub fn gate(&self) -> Option<f32> {
        self.gate
    }
    pub fn down(&self) -> &[f32] {
        &self.down
    }
    pub fn hidden(&self) -> &[f32] {
        &self.hidden
    }
    pub fn residual(&self) -> &[f32] {
        &self.residual
    }
    pub fn adapted(&self) -> &[f32] {
        &self.adapted
    }
    pub fn logits(&self) -> &[f32] {
        &self.logits
    }
}

/// The exact real branch value and derivative are enclosed separately from the
/// native rounded anchor. The residual is defined as native-real_base_value.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct TaskHeadPullbackActivationV1 {
    pub branch: TaskHeadPullbackBranchV1,
    pub native_anchor: f32,
    pub real_value: TaskHeadPullbackIntervalV1,
    pub derivative: TaskHeadPullbackIntervalV1,
    pub frozen_residual: TaskHeadPullbackIntervalV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskHeadPullbackAnchorKindV1 {
    GateAffine,
    DownAffine,
    UpAffine,
    FusionBilinear,
    TaskAffine,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct TaskHeadPullbackAnchorV1 {
    pub kind: TaskHeadPullbackAnchorKindV1,
    pub row: u16,
    pub native_anchor: f32,
    pub real_value: TaskHeadPullbackIntervalV1,
    pub frozen_residual: TaskHeadPullbackIntervalV1,
}

/// One private, non-Clone attempt; incomplete arrays remain inspection-only.
#[derive(Debug, Default)]
pub struct TaskHeadPullbackProgressV1 {
    started: bool,
    in_flight: bool,
    completed: bool,
    binding: Option<TaskHeadPullbackBindingV1>,
    native: Option<TaskPredictionV1>,
    input_words: Vec<f32>,
    tape: TaskHeadPullbackTapeV1,
    anchors: Vec<TaskHeadPullbackAnchorV1>,
    activations: Vec<TaskHeadPullbackActivationV1>,
    real_probabilities: Vec<TaskHeadPullbackIntervalV1>,
    probability_residuals: Vec<TaskHeadPullbackIntervalV1>,
    effective_logit_seeds: Vec<TaskHeadPullbackIntervalV1>,
    parameters: Vec<TaskHeadPullbackIntervalV1>,
    inputs: Vec<TaskHeadPullbackIntervalV1>,
    first_error: Option<TaskHeadPullbackErrorV1>,
}
impl TaskHeadPullbackProgressV1 {
    pub fn started(&self) -> bool {
        self.started
    }
    pub fn completed(&self) -> bool {
        self.completed
    }
    pub fn binding(&self) -> Option<&TaskHeadPullbackBindingV1> {
        self.binding.as_ref()
    }
    pub fn native_prediction(&self) -> Option<&TaskPredictionV1> {
        self.native.as_ref()
    }
    pub fn input_words(&self) -> &[f32] {
        &self.input_words
    }
    pub fn tape(&self) -> &TaskHeadPullbackTapeV1 {
        &self.tape
    }
    pub fn anchors(&self) -> &[TaskHeadPullbackAnchorV1] {
        &self.anchors
    }
    pub fn activations(&self) -> &[TaskHeadPullbackActivationV1] {
        &self.activations
    }
    pub fn real_probabilities(&self) -> &[TaskHeadPullbackIntervalV1] {
        &self.real_probabilities
    }
    pub fn probability_residuals(&self) -> &[TaskHeadPullbackIntervalV1] {
        &self.probability_residuals
    }
    pub fn effective_logit_seeds(&self) -> &[TaskHeadPullbackIntervalV1] {
        &self.effective_logit_seeds
    }
    pub fn parameter_cotangents(&self) -> &[TaskHeadPullbackIntervalV1] {
        &self.parameters
    }
    pub fn input_cotangents(&self) -> &[TaskHeadPullbackIntervalV1] {
        &self.inputs
    }
    /// An exclusive attempt cannot be observed externally while running. A
    /// retained in-flight flag therefore records an unwind that escaped it.
    pub fn first_error(&self) -> Option<TaskHeadPullbackErrorV1> {
        self.first_error
            .or(self.in_flight.then_some(TaskHeadPullbackErrorV1::Unwound))
    }
}

/// This only pins provided words. It authenticates neither a producer nor law.
pub fn task_head_pullback_feature_digest_v1(
    features: &[f32],
    present_mask: u8,
) -> Result<Digest32, TaskHeadPullbackErrorV1> {
    if features.len() > 4096 {
        return Err(TaskHeadPullbackErrorV1::Shape);
    }
    let prefix = b"hepta.neuron.task-head.pullback.features.v1\0";
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(prefix.len() + 9 + 4 * features.len())
        .map_err(|_| TaskHeadPullbackErrorV1::Capacity)?;
    bytes.extend_from_slice(prefix);
    bytes.push(present_mask);
    bytes.extend_from_slice(&(features.len() as u64).to_be_bytes());
    for value in features {
        bytes.extend_from_slice(&value.to_bits().to_be_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
}

pub(super) fn valid_native_word(value: f32) -> Result<(), TaskHeadPullbackErrorV1> {
    let bits = value.to_bits() & 0x7fff_ffff;
    if bits >= 0x7f80_0000 {
        return Err(TaskHeadPullbackErrorV1::Native(TaskHeadError::NonFinite));
    }
    if bits != 0 && bits < 0x0080_0000 {
        return Err(TaskHeadPullbackErrorV1::UnresolvedArithmetic);
    }
    Ok(())
}
pub(super) fn zero_vector(
    count: usize,
) -> Result<Vec<TaskHeadPullbackIntervalV1>, TaskHeadPullbackErrorV1> {
    let mut values = Vec::new();
    values
        .try_reserve_exact(count)
        .map_err(|_| TaskHeadPullbackErrorV1::Capacity)?;
    values.resize(count, TaskHeadPullbackIntervalV1::zero());
    Ok(values)
}
pub(super) fn check(checkpoint: &mut dyn FnMut() -> bool) -> Result<(), TaskHeadPullbackErrorV1> {
    if checkpoint() {
        Ok(())
    } else {
        Err(TaskHeadPullbackErrorV1::Interrupted)
    }
}

impl LoadedTaskHeadV1 {
    /// Read only the existing validated metadata; no detached shape is admitted.
    pub fn continuous_pullback_shape_v1(&self) -> TaskHeadPullbackShapeV1 {
        let m = &self.manifest;
        let gate_bias = m.width + m.state_width;
        let down_start = gate_bias + 1;
        let up_start = down_start + m.adapter_rank * m.width;
        let task_start = up_start + m.width * m.adapter_rank;
        TaskHeadPullbackShapeV1 {
            width: m.width,
            state_width: m.state_width,
            rank: m.adapter_rank,
            tasks: m.task_count,
            gate_bias,
            down_start,
            up_start,
            task_start,
            task_bias: task_start + m.task_count * m.width,
            parameters: self.weights.len(),
        }
    }

    /// Fixed structural reservation, not physical fees, CPU time or authority.
    /// The NDU wrapper prepays this plus the metadata reservation in its SAME
    /// private account before calling the pure numeric routine.
    pub fn continuous_pullback_vector_units_v1(&self) -> u64 {
        let s = self.continuous_pullback_shape_v1();
        256 * (s.parameters + s.width + s.tasks + s.rank) as u64
            + 8192 * (2 * s.rank + s.tasks + 2) as u64
    }

    /// Standalone numerical mechanism. The checkpoint callback is only a
    /// cooperative interruption mechanism, not an authority/work-account proof.
    /// The original predict and all artifact/JSONL ABI bytes remain unchanged.
    pub fn continuous_pullback_v1(
        &self,
        features: &[f32],
        identity: &TaskFeatureIdentityV1,
        present_mask: u8,
        seed: &TaskHeadPullbackSeedV1,
        output: &mut TaskHeadPullbackProgressV1,
        checkpoint: &mut dyn FnMut() -> bool,
    ) -> Result<(), TaskHeadPullbackErrorV1> {
        use TaskHeadPullbackErrorV1 as Failure;
        if output.started {
            return Err(Failure::ReusedAttempt);
        }
        output.started = true;
        output.in_flight = true;
        let result = (|| {
            check(checkpoint)?;
            let shape = self.continuous_pullback_shape_v1();
            let payload_bound = 16 * shape.parameters
                + 256 * shape.width
                + 256 * shape.tasks
                + 512 * shape.rank
                + 262_144;
            if payload_bound > TASK_HEAD_PULLBACK_MAX_PAYLOAD_V1 {
                return Err(Failure::Capacity);
            }
            if seed.manifest_sha256 != self.manifest_sha256 || seed.present_mask != present_mask {
                return Err(Failure::Binding);
            }
            if features.len() != shape.width
                || seed.logits.len() != shape.tasks
                || seed.probabilities.len() != shape.tasks
            {
                return Err(Failure::Shape);
            }
            if seed.feature_words_digest
                != task_head_pullback_feature_digest_v1(features, present_mask)?
            {
                return Err(Failure::Binding);
            }
            for value in features.iter().chain(&self.weights) {
                valid_native_word(*value)?;
            }
            TaskHeadPullbackIntervalV1::point(self.manifest.temperature)?;
            for value in seed.logits.iter().chain(&seed.probabilities) {
                TaskHeadPullbackIntervalV1::checked(value.lower, value.upper)
                    .map_err(|_| Failure::CotangentRange)?;
                if value.max_abs() > TASK_HEAD_PULLBACK_MAX_SEED_V1 {
                    return Err(Failure::CotangentRange);
                }
            }
            let mut seed_bytes = b"hepta.neuron.task-head.pullback.seed.v1\0".to_vec();
            seed_bytes.extend_from_slice(seed.manifest_sha256.as_array());
            seed_bytes.extend_from_slice(seed.feature_words_digest.as_array());
            seed_bytes.push(present_mask);
            for value in seed.logits.iter().chain(&seed.probabilities) {
                seed_bytes.extend_from_slice(&value.lower.to_bits().to_be_bytes());
                seed_bytes.extend_from_slice(&value.upper.to_bits().to_be_bytes());
            }
            output.binding = Some(TaskHeadPullbackBindingV1 {
                profile: "node-anchored-finite-erf80-cf64-normal64-v1",
                manifest_sha256: self.manifest_sha256,
                feature_identity: self.manifest.feature_identity.clone(),
                feature_words_digest: seed.feature_words_digest,
                present_mask,
                seed_digest: Digest32::of_bytes(&seed_bytes),
                shape,
                mode: "SHADOW_ONLY",
                authority: "DENY_ALL",
            });
            output
                .input_words
                .try_reserve_exact(features.len())
                .map_err(|_| Failure::Capacity)?;
            output.input_words.extend_from_slice(features);
            output.native = Some(
                self.predict(features, identity, present_mask)
                    .map_err(Failure::Native)?,
            );
            check(checkpoint)?;
            trace::capture(self, features, output, checkpoint)?;
            reverse::pullback(self, features, seed, output, checkpoint)?;
            check(checkpoint)
        })();
        output.in_flight = false;
        match result {
            Ok(()) => {
                output.completed = true;
                Ok(())
            }
            Err(error) => {
                output.first_error = Some(error);
                Err(error)
            }
        }
    }
}

#[cfg(test)]
#[path = "task_head_pullback_tests.rs"]
mod tests;
