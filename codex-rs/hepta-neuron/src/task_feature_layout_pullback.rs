//! Fixed stored 2049-word layout: text, image, product, absolute difference, dot.
//! This is the anchored real extension of retained f32 words, not differentiation
//! of rounding, a normalization backward, a recorded Encoder tape, or authority.

use super::TaskHeadPullbackBindingV1;
use super::TaskHeadPullbackErrorV1 as Error;
use super::TaskHeadPullbackIntervalV1 as Interval;
use super::TaskHeadPullbackProgressV1;
use super::check;
use super::task_head_pullback_feature_digest_v1;
use codex_hepta_types::Digest32;

#[path = "task_feature_layout_numeric.rs"]
mod numeric;

pub const TASK_FEATURE_LAYOUT_WIDTH_V1: usize = 2049;
pub const TASK_FEATURE_LAYOUT_EMBEDDING_WIDTH_V1: usize = 512;
/// Fixed structural prepayment; it is not a wall-time or instruction bound.
pub const TASK_FEATURE_LAYOUT_PULLBACK_UNITS_V1: u64 = 1_048_576;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskFeatureLayoutSplitV1 {
    Training,
    Validation,
}

/// Source/split/row identities are declared upstream custody, not authentication.
/// Equal embedding words or sample labels never establish a shared body tape.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TaskFeatureLayoutRequestV1 {
    pub producer_receipt_digest: Digest32,
    pub source_split_digest: Digest32,
    pub pair_digest: Digest32,
    pub text_record_digest: Digest32,
    pub image_record_digest: Digest32,
    pub split: TaskFeatureLayoutSplitV1,
    pub head_manifest_digest: Digest32,
    pub head_seed_digest: Digest32,
    pub feature_words_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskFeatureLayoutAbsBranchV1 {
    Positive,
    Negative,
    /// The actual stored absolute anchor is zero and its seed is exactly zero.
    ZeroInactive,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct TaskFeatureLayoutAnchorV1 {
    pub column: u16,
    pub text: f32,
    pub image: f32,
    pub product: f32,
    pub absolute_difference: f32,
    pub branch: TaskFeatureLayoutAbsBranchV1,
    pub product_residual: Interval,
    pub signed_difference_residual: Interval,
}

const _: () = assert!(std::mem::size_of::<TaskFeatureLayoutAnchorV1>() <= 128);

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TaskFeatureLayoutBindingV1 {
    pub profile: &'static str,
    pub parent: TaskHeadPullbackBindingV1,
    pub request: TaskFeatureLayoutRequestV1,
    pub text_words_digest: Digest32,
    pub image_words_digest: Digest32,
    pub mode: &'static str,
    pub authority: &'static str,
}

/// Incomplete arrays are inspection-only. A panic keeps in_flight and all prefix
/// words/anchors; only the completed numeric result has both 512 coordinates.
#[derive(Debug, Default)]
pub struct TaskFeatureLayoutPullbackProgressV1 {
    started: bool,
    in_flight: bool,
    completed: bool,
    binding: Option<TaskFeatureLayoutBindingV1>,
    input_words: Vec<f32>,
    input_cotangents: Vec<Interval>,
    anchors: Vec<TaskFeatureLayoutAnchorV1>,
    dot_anchor: Option<f32>,
    dot_residual: Option<Interval>,
    text: Vec<Interval>,
    image: Vec<Interval>,
    first_error: Option<Error>,
}

impl TaskFeatureLayoutPullbackProgressV1 {
    pub fn started(&self) -> bool {
        self.started
    }
    pub fn completed(&self) -> bool {
        self.completed
    }
    pub fn binding(&self) -> Option<&TaskFeatureLayoutBindingV1> {
        self.binding.as_ref()
    }
    pub fn input_words(&self) -> &[f32] {
        &self.input_words
    }
    pub fn input_cotangents(&self) -> &[Interval] {
        &self.input_cotangents
    }
    pub fn anchors(&self) -> &[TaskFeatureLayoutAnchorV1] {
        &self.anchors
    }
    pub fn dot_anchor(&self) -> Option<f32> {
        self.dot_anchor
    }
    pub fn dot_residual(&self) -> Option<Interval> {
        self.dot_residual
    }
    pub fn text_cotangents(&self) -> &[Interval] {
        &self.text
    }
    pub fn image_cotangents(&self) -> &[Interval] {
        &self.image
    }
    pub fn first_error(&self) -> Option<Error> {
        self.first_error
            .or(self.in_flight.then_some(Error::Unwound))
    }
}

impl TaskHeadPullbackProgressV1 {
    /// Consume no model operations: only inspect this completed private Head
    /// progress. The public numeric API has no account/adoption authority. Its
    /// owner must prepay and retain the request's actual source/split custody.
    pub fn feature_layout_pullback_v1(
        &self,
        request: &TaskFeatureLayoutRequestV1,
        output: &mut TaskFeatureLayoutPullbackProgressV1,
        checkpoint: &mut dyn FnMut() -> bool,
    ) -> Result<(), Error> {
        if output.started {
            return Err(Error::ReusedAttempt);
        }
        output.started = true;
        output.in_flight = true;
        let result = (|| {
            check(checkpoint)?;
            if !self.completed() || self.first_error().is_some() {
                return Err(Error::Binding);
            }
            let parent = self.binding().ok_or(Error::Binding)?;
            if parent.shape.width != TASK_FEATURE_LAYOUT_WIDTH_V1
                || self.input_words().len() != TASK_FEATURE_LAYOUT_WIDTH_V1
                || self.input_cotangents().len() != TASK_FEATURE_LAYOUT_WIDTH_V1
                || parent.present_mask != 3
            {
                return Err(Error::Shape);
            }
            if request.head_manifest_digest != parent.manifest_sha256
                || request.head_seed_digest != parent.seed_digest
                || request.feature_words_digest != parent.feature_words_digest
                || [
                    request.producer_receipt_digest,
                    request.source_split_digest,
                    request.pair_digest,
                    request.text_record_digest,
                    request.image_record_digest,
                ]
                .iter()
                .any(|digest| digest.is_zero())
            {
                return Err(Error::Binding);
            }
            output
                .input_words
                .try_reserve_exact(TASK_FEATURE_LAYOUT_WIDTH_V1)
                .map_err(|_| Error::Capacity)?;
            output.input_words.extend_from_slice(self.input_words());
            output
                .input_cotangents
                .try_reserve_exact(TASK_FEATURE_LAYOUT_WIDTH_V1)
                .map_err(|_| Error::Capacity)?;
            output
                .input_cotangents
                .extend_from_slice(self.input_cotangents());
            if task_head_pullback_feature_digest_v1(&output.input_words, parent.present_mask)?
                != parent.feature_words_digest
            {
                return Err(Error::ReplayMismatch);
            }
            output.binding = Some(TaskFeatureLayoutBindingV1 {
                profile: "stored-clip2049-anchored-normal64-v1",
                parent: parent.clone(),
                request: request.clone(),
                text_words_digest: embedding_digest(&output.input_words[..512], /*role*/ 0)?,
                image_words_digest: embedding_digest(
                    &output.input_words[512..1024],
                    /*role*/ 1,
                )?,
                mode: "SHADOW_ONLY",
                authority: "DENY_ALL",
            });
            check(checkpoint)?;
            numeric::run(output, checkpoint)?;
            check(checkpoint)
        })();
        output.in_flight = false;
        match result {
            Ok(()) => output.completed = true,
            Err(error) => output.first_error = Some(error),
        }
        result
    }
}

fn embedding_digest(words: &[f32], role: u8) -> Result<Digest32, Error> {
    if words.len() != TASK_FEATURE_LAYOUT_EMBEDDING_WIDTH_V1 {
        return Err(Error::Shape);
    }
    let prefix = b"hepta.neuron.stored-layout.normalized-words.v1\0";
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(prefix.len() + 1 + 4 * words.len())
        .map_err(|_| Error::Capacity)?;
    bytes.extend_from_slice(prefix);
    bytes.push(role);
    for word in words {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
}

#[cfg(test)]
#[path = "task_feature_layout_pullback_tests.rs"]
mod tests;
