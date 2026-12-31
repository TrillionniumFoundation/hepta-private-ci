//! L1 full owned initial state and in-process checkpoint/resume for QVI.
//! The complete input cache is retained; no learned compression is claimed.
//! Original Model::step and Euler/FIFO law remain unchanged.
#![forbid(unsafe_code)]

use crate::hcsn_qvi::{Error, Model, Output, State, Step, TraceMode, MAX_SEQUENCE_STEPS};
use std::sync::Arc;

pub const PROFILE_V1: &str =
    "hepta.hcsn.qvi.full-z0.v1.owned-full-cache.cursor.full-output.in-process-resume";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Z0ErrorV1 {
    Native(Error),
    AdvanceExceedsRemaining,
    Incomplete,
    InvalidInvariant,
}
impl std::fmt::Display for Z0ErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "QVI full-Z0 rejected: {self:?}")
    }
}
impl std::error::Error for Z0ErrorV1 {}

struct ContextV1 {
    model: Model,
    inputs: Vec<[f64; 5]>,
    final_sequence_length: usize,
}

/// All mutable fields are private. No public step accepts an external input/model.
pub struct FullZ0V1 {
    context: Arc<ContextV1>,
    cursor: usize,
    ticks: u64,
    step_attempts: u64,
    state: State,
    accumulated: [f64; 4],
    event_count: [f64; 8],
    maximum_mass_error: f64,
    minimum_probability: f64,
    trace_mode: TraceMode,
    trace: Vec<Step>,
    first_native_error: Option<Error>,
}

/// An opaque, complete owned snapshot. It retains its exact model/input context.
/// This is NOT an unauthenticated cross-process checkpoint wire format.
pub struct CheckpointV1 {
    session: FullZ0V1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProgressV1 {
    pub cursor: usize,
    pub ticks: u64,
    pub step_attempts: u64,
    pub final_sequence_length: usize,
    pub remaining: usize,
    pub all_steps_complete: bool,
    pub first_native_error: Option<Error>,
}

/// Borrowed read-only evidence; none of these references permit state mutation.
pub struct InspectionV1<'a> {
    pub model_parameters: &'a [f64; 166],
    pub input_cache: &'a [[f64; 5]],
    pub progress: ProgressV1,
    pub state: &'a State,
    pub accumulated: &'a [f64; 4],
    pub event_count: &'a [f64; 8],
    pub maximum_mass_error: f64,
    pub minimum_probability: f64,
    pub trace_mode: TraceMode,
    pub trace: &'a [Step],
}

impl FullZ0V1 {
    /// Copy the whole caller input once. Invalid nonfinite input is rejected
    /// before initial_state; successful valid-input semantics match forward.
    pub fn begin(
        model: &Model,
        inputs: &[[f64; 5]],
        trace_mode: TraceMode,
    ) -> Result<Self, Z0ErrorV1> {
        if inputs.is_empty()
            || inputs.len() > MAX_SEQUENCE_STEPS
            || inputs.iter().flatten().any(|x| !x.is_finite())
        {
            return Err(Z0ErrorV1::Native(Error::InvalidInput));
        }
        let state = model.initial_state().map_err(Z0ErrorV1::Native)?;
        let context = Arc::new(ContextV1 {
            model: model.clone(),
            inputs: inputs.to_vec(),
            final_sequence_length: inputs.len(),
        });
        Ok(Self {
            context,
            cursor: 0,
            ticks: 0,
            step_attempts: 0,
            state,
            accumulated: [0.0; 4],
            event_count: [0.0; 8],
            maximum_mass_error: 0.0,
            minimum_probability: 1.0,
            trace_mode,
            trace: Vec::new(),
            first_native_error: None,
        })
    }

    fn healthy(&self) -> Result<(), Z0ErrorV1> {
        if let Some(error) = self.first_native_error {
            return Err(Z0ErrorV1::Native(error));
        }
        let n = self.context.final_sequence_length;
        if n == 0 || n > MAX_SEQUENCE_STEPS || self.context.inputs.len() != n
            || self.cursor > n || self.ticks != self.cursor as u64
            || self.step_attempts != self.ticks
            || (self.trace_mode == TraceMode::Omit && !self.trace.is_empty())
            || (self.trace_mode == TraceMode::Retain && self.trace.len() != self.cursor)
        {
            return Err(Z0ErrorV1::InvalidInvariant);
        }
        Ok(())
    }

    pub fn progress(&self) -> ProgressV1 {
        ProgressV1 {
            cursor: self.cursor,
            ticks: self.ticks,
            step_attempts: self.step_attempts,
            final_sequence_length: self.context.final_sequence_length,
            remaining: self.context.final_sequence_length.saturating_sub(self.cursor),
            all_steps_complete: self.first_native_error.is_none()
                && self.cursor == self.context.final_sequence_length,
            first_native_error: self.first_native_error,
        }
    }

    pub fn inspect(&self) -> InspectionV1<'_> {
        InspectionV1 {
            model_parameters: self.context.model.parameters(),
            input_cache: &self.context.inputs,
            progress: self.progress(),
            state: &self.state,
            accumulated: &self.accumulated,
            event_count: &self.event_count,
            maximum_mass_error: self.maximum_mass_error,
            minimum_probability: self.minimum_probability,
            trace_mode: self.trace_mode,
            trace: &self.trace,
        }
    }

    /// One original numerical step, using only this session's owned context.
    /// false means already complete; no step or counter update is performed.
    pub fn advance_one(&mut self) -> Result<bool, Z0ErrorV1> {
        self.healthy()?;
        if self.cursor == self.context.final_sequence_length {
            return Ok(false);
        }
        self.step_attempts += 1;
        let step = match self.context.model.step(
            &self.state, self.context.inputs[self.cursor],
        ) {
            Ok(step) => step,
            Err(error) => {
                self.first_native_error = Some(error);
                return Err(Z0ErrorV1::Native(error));
            }
        };
        // Keep the exact original forward loop order and floating operations.
        for (cell, count) in self.event_count.iter_mut().enumerate() {
            *count += step.events[cell];
            self.maximum_mass_error =
                self.maximum_mass_error.max((step.state.mass(cell) - 1.0).abs());
            for value in step.state.active[cell].iter().chain(step.state.age[cell].iter()) {
                self.minimum_probability = self.minimum_probability.min(*value)
            }
        }
        for (j, value) in self.accumulated.iter_mut().enumerate() {
            *value += 2.0 * (step.state.boundary[4 + j] - crate::hcsn_qvi::LOW)
                / crate::hcsn_qvi::SPAN - 1.0
        }
        self.state = step.state.clone();
        if self.trace_mode == TraceMode::Retain {
            self.trace.push(step)
        }
        self.cursor += 1;
        self.ticks += 1;
        Ok(true)
    }

    /// Exactly count successful steps; an overrun is rejected before any step.
    /// Zero is a permitted no-op. A native error is sticky and keeps its prefix.
    pub fn advance_exact(&mut self, count: usize) -> Result<ProgressV1, Z0ErrorV1> {
        self.healthy()?;
        if count > self.context.final_sequence_length - self.cursor {
            return Err(Z0ErrorV1::AdvanceExceedsRemaining);
        }
        for _ in 0..count {
            self.advance_one()?;
        }
        Ok(self.progress())
    }

    pub fn checkpoint(&self) -> Result<CheckpointV1, Z0ErrorV1> {
        self.healthy()?;
        Ok(CheckpointV1 {
            session: Self {
                context: Arc::clone(&self.context),
                cursor: self.cursor,
                ticks: self.ticks,
                step_attempts: self.step_attempts,
                state: self.state.clone(),
                accumulated: self.accumulated,
                event_count: self.event_count,
                maximum_mass_error: self.maximum_mass_error,
                minimum_probability: self.minimum_probability,
                trace_mode: self.trace_mode,
                trace: self.trace.clone(),
                first_native_error: None,
            },
        })
    }

    /// Consumes the opaque checkpoint; no new initial state or past step runs.
    pub fn resume(checkpoint: CheckpointV1) -> Result<Self, Z0ErrorV1> {
        checkpoint.session.healthy()?;
        Ok(checkpoint.session)
    }

    /// Only the true final length is used, never a segment's length.
    /// Keep bias-first, feature-order multiply then add from original forward.
    pub fn finish(self) -> Result<Output, Z0ErrorV1> {
        self.healthy()?;
        if self.cursor != self.context.final_sequence_length {
            return Err(Z0ErrorV1::Incomplete);
        }
        let mut features = [0.0; 8];
        for j in 0..4 {
            features[j] = self.accumulated[j] / self.context.final_sequence_length as f64;
            features[j + 4] =
                2.0 * (self.state.boundary[4 + j] - crate::hcsn_qvi::LOW)
                    / crate::hcsn_qvi::SPAN - 1.0
        }
        let mut logits = [0.0; 10];
        let values = self.context.model.parameters();
        for (out, value) in logits.iter_mut().enumerate() {
            *value = values[156 + out];
            for (feature, x) in features.iter().enumerate() {
                *value += *x * values[76 + feature * 10 + out]
            }
            if !value.is_finite() {
                return Err(Z0ErrorV1::Native(Error::NumericalFailure));
            }
        }
        Ok(Output {
            state: self.state,
            features,
            logits,
            event_count: self.event_count,
            maximum_mass_error: self.maximum_mass_error,
            minimum_probability: self.minimum_probability,
            trace: self.trace,
        })
    }
}
