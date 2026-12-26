//! Opt-in pointwise PEN execution. Operation-vector limits are not physical prices.
//! No owner authority, checkpoint restore, label access or general NDU solver.
use super::{CLASSES, FEATURE_COUNT, HcsnPenPhaseErrorV1, HcsnPenPhaseV1,
    HcsnPenPredictionV1, KNOTS, STEPS, WIDTH, sigmoid};

pub const HCSN_PEN_POINT_WORK_LABELS_V1: [&str; 15] = [
    "normalized_coordinates", "decay_f64_exp", "projection_fma", "table_fma",
    "sigmoid_exp", "shape_exp", "hit_ln", "hit_exp", "hit_expm1",
    "readout_fma", "feature_divisions", "cells_started", "cells_completed",
    "points_completed", "boundary_state_finite_words",
];

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct HcsnPenPointWorkV1 {
    pub units: [u64; 15],
}

const BEGIN: HcsnPenPointWorkV1 =
    HcsnPenPointWorkV1 { units: [0,1,0,0,0,0,0,0,0,0,0,0,0,0,0] };
const POINT: HcsnPenPointWorkV1 =
    HcsnPenPointWorkV1 { units: [2,0,24,48,48,24,24,24,24,0,0,24,24,1,96] };
const EMIT: HcsnPenPointWorkV1 =
    HcsnPenPointWorkV1 { units: [0,0,0,0,0,0,0,0,0,480,24,0,0,0,0] };

impl HcsnPenPointWorkV1 {
    /// Exact selected-operator upper bound for begin + eight points + one Emit.
    /// Loading, checks, copies, control, I/O and full physical cost are additional.
    pub const fn full_pass_limit() -> Self {
        Self { units: [16,1,192,384,384,192,192,192,192,480,24,192,192,8,768] }
    }

    fn covers_sum(&self, a: Self, b: Self) -> bool {
        (0..15).all(|i| a.units[i].checked_add(b.units[i])
            .is_some_and(|v| self.units[i] >= v))
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnPenPointModeV1 { Ready, Emitted, Failed }

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnPenPointStageV1 { Ready, Projection, Signal, Boundary, Readout, Emitted }

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnPenPointErrorV1 {
    Native(HcsnPenPhaseErrorV1),
    OperationBudget,
    Closed,
    Horizon,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct HcsnPenPointEventV1 {
    pub point: u8,
    pub cell: u8,
    pub remainder_word: u32,
}

/// Observation only: this cannot be supplied back to restore or mutate a session.
/// Every floating value is an exact u32 word, including a failed prefix.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnPenPointViewV1 {
    pub raw_points: [u8; 2 * STEPS],
    pub completed_points: u8,
    pub mode: HcsnPenPointModeV1,
    pub stage: HcsnPenPointStageV1,
    pub active_cell: Option<u8>,
    pub voltage: [u32; WIDTH],
    pub filtered: [u32; WIDTH],
    pub sum: [u32; WIDTH],
    pub last: [u32; WIDTH],
    pub decay_word: u32,
    pub model_delta_word: u32,
    pub spike_count: u16,
    pub used: HcsnPenPointWorkV1,
    pub remaining: HcsnPenPointWorkV1,
    pub attempted_logits: Option<[u32; CLASSES]>,
    pub last_error: Option<HcsnPenPointErrorV1>,
}

/// One model borrow, one complete input, one non-cloneable budget account.
/// Only the original model loader creates the private model arrays. A caller
/// must retain its independent model/input identities and external Owner budget.
pub struct HcsnPenPointSessionV1<'m> {
    model: &'m HcsnPenPhaseV1,
    points: [u8; 2 * STEPS],
    voltage: [f32; WIDTH],
    filtered: [f32; WIDTH],
    sum: [f32; WIDTH],
    output: [f32; WIDTH],
    decay: f32,
    completed_points: u8,
    spike_count: u16,
    events: [HcsnPenPointEventV1; STEPS * WIDTH],
    mode: HcsnPenPointModeV1,
    stage: HcsnPenPointStageV1,
    active_cell: Option<u8>,
    used: HcsnPenPointWorkV1,
    remaining: HcsnPenPointWorkV1,
    attempted_logits: Option<[f32; CLASSES]>,
    last_error: Option<HcsnPenPointErrorV1>,
}

impl HcsnPenPhaseV1 {
    /// Validates all sixteen input bytes before numerical work. The full input is
    /// already known; this API does not implement a streaming revelation law.
    pub fn start_point_session_v1(
        &self,
        points: &[u8],
        limit: HcsnPenPointWorkV1,
    ) -> Result<HcsnPenPointSessionV1<'_>, HcsnPenPointErrorV1> {
        if points.len() != 2 * STEPS {
            return Err(HcsnPenPointErrorV1::Native(HcsnPenPhaseErrorV1::InputLength));
        }
        if points.iter().any(|&p| p > 100) {
            return Err(HcsnPenPointErrorV1::Native(HcsnPenPhaseErrorV1::Coordinate));
        }
        if !limit.covers_sum(BEGIN, EMIT) {
            return Err(HcsnPenPointErrorV1::OperationBudget);
        }
        let mut input = [0_u8; 2 * STEPS];
        input.copy_from_slice(points);
        let mut state = HcsnPenPointSessionV1 {
            model: self, points: input, voltage: [0.0; WIDTH],
            filtered: [0.0; WIDTH], sum: [0.0; WIDTH], output: [0.0; WIDTH],
            decay: 0.0, completed_points: 0, spike_count: 0,
            events: [HcsnPenPointEventV1::default(); STEPS * WIDTH],
            mode: HcsnPenPointModeV1::Ready, stage: HcsnPenPointStageV1::Ready,
            active_cell: None, used: HcsnPenPointWorkV1::default(),
            remaining: limit, attempted_logits: None, last_error: None,
        };
        state.debit(1, 1)?;
        state.decay = (-0.2_f64).exp() as f32;
        Ok(state)
    }
}

impl HcsnPenPointSessionV1<'_> {
    fn debit(&mut self, slot: usize, amount: u64) -> Result<(), HcsnPenPointErrorV1> {
        if self.remaining.units[slot] < amount {
            return Err(HcsnPenPointErrorV1::OperationBudget);
        }
        self.remaining.units[slot] -= amount;
        // Each accepted action is bounded by POINT/EMIT and there are at most eight points.
        self.used.units[slot] += amount;
        Ok(())
    }

    fn require_ready(&self) -> Result<(), HcsnPenPointErrorV1> {
        if self.mode == HcsnPenPointModeV1::Ready { Ok(()) }
        else { Err(HcsnPenPointErrorV1::Closed) }
    }

    pub fn view(&self) -> HcsnPenPointViewV1 {
        HcsnPenPointViewV1 {
            raw_points: self.points, completed_points: self.completed_points, mode: self.mode, stage: self.stage,
            active_cell: self.active_cell, voltage: self.voltage.map(f32::to_bits),
            filtered: self.filtered.map(f32::to_bits), sum: self.sum.map(f32::to_bits),
            last: self.output.map(f32::to_bits), decay_word: self.decay.to_bits(),
            model_delta_word: 0.2_f32.to_bits(), spike_count: self.spike_count,
            used: self.used, remaining: self.remaining,
            attempted_logits: self.attempted_logits.map(|a| a.map(f32::to_bits)),
            last_error: self.last_error,
        }
    }

    pub fn events(&self) -> &[HcsnPenPointEventV1] {
        &self.events[..usize::from(self.spike_count)]
    }

    /// Computes only the next point. Preflight reserves all 24 possible hits
    /// AND one later Emit before normalization or any cell operation.
    pub fn refine(&mut self) -> Result<(), HcsnPenPointErrorV1> {
        self.require_ready()?;
        if usize::from(self.completed_points) == STEPS {
            return Err(HcsnPenPointErrorV1::Horizon);
        }
        if !self.remaining.covers_sum(POINT, EMIT) {
            return Err(HcsnPenPointErrorV1::OperationBudget);
        }
        let result = self.refine_inner();
        if let Err(error) = result {
            self.mode = HcsnPenPointModeV1::Failed;
            self.last_error = Some(error);
        }
        result
    }

    fn refine_inner(&mut self) -> Result<(), HcsnPenPointErrorV1> {
        let i = 2 * usize::from(self.completed_points);
        let point = [self.points[i], self.points[i + 1]];
        self.debit(0, 2)?;
        let x = (f32::from(point[0]) - self.model.mean[0]) / self.model.sd[0];
        let y = (f32::from(point[1]) - self.model.mean[1]) / self.model.sd[1];
        for j in 0..WIDTH {
            self.active_cell = Some(j as u8);
            self.stage = HcsnPenPointStageV1::Projection;
            self.debit(11, 1)?;
            let w = self.model.embedding[j];
            self.debit(2, 1)?;
            let p = w[0].mul_add(x, w[1] * y) + self.model.bias[j];
            if !p.is_finite() {
                return Err(HcsnPenPointErrorV1::Native(HcsnPenPhaseErrorV1::Arithmetic));
            }
            self.debit(4, 1)?;
            let location = sigmoid(p) * (KNOTS - 1) as f32;
            let ix = (location as usize).min(KNOTS - 2);
            let t = location - ix as f32;
            let [left, right] = [self.model.table[ix], self.model.table[ix + 1]];
            let interp = |k: usize| {
                let step = right[k] - left[k];
                if t < 0.5 { t.mul_add(step, left[k]) }
                else { (t - 1.0).mul_add(step, right[k]) }
            };
            self.stage = HcsnPenPointStageV1::Signal;
            self.debit(3, 2)?;
            let signal = self.model.gains[1][j] * interp(1) - self.model.gains[0][j] * interp(0);
            if !signal.is_finite() {
                return Err(HcsnPenPointErrorV1::Native(HcsnPenPhaseErrorV1::Arithmetic));
            }
            self.debit(4, 1)?;
            let drive = 0.15 + 1.7 * sigmoid(signal);
            let free = drive + (self.voltage[j] - drive) * self.decay;
            self.filtered[j] *= self.decay;
            if free >= 0.5 {
                self.debit(6, 1)?;
                let remainder = 0.2 - ((drive - self.voltage[j]) / (drive - 0.5)).ln();
                self.debit(8, 1)?;
                self.voltage[j] = -drive * (-remainder).exp_m1();
                self.debit(7, 1)?;
                self.filtered[j] += (-remainder).exp();
                self.events[usize::from(self.spike_count)] = HcsnPenPointEventV1 {
                    point: self.completed_points, cell: j as u8,
                    remainder_word: remainder.to_bits(),
                };
                self.spike_count += 1;
            } else {
                self.voltage[j] = free;
            }
            let phase = (2.0 * self.voltage[j]).clamp(0.0, 1.0);
            self.debit(5, 1)?;
            let shape = (4.0 - 1.0 / (phase * (1.0 - phase)).max(1e-7)).exp();
            self.output[j] = self.filtered[j] + phase + 0.2 * shape;
            self.sum[j] += self.output[j];
            self.debit(12, 1)?;
        }
        // A conditional-control boundary must have finite visible state.
        // This new guard can fail earlier than whole predict, while retaining the prefix.
        self.active_cell = None;
        self.stage = HcsnPenPointStageV1::Boundary;
        for j in 0..WIDTH {
            for value in [self.voltage[j], self.filtered[j], self.sum[j], self.output[j]] {
                self.debit(14, 1)?;
                if !value.is_finite() {
                    return Err(HcsnPenPointErrorV1::Native(HcsnPenPhaseErrorV1::Arithmetic));
                }
            }
        }
        self.debit(13, 1)?;
        self.completed_points += 1;
        self.stage = HcsnPenPointStageV1::Ready;
        Ok(())
    }

    /// Pays for the original 48 -> 10 readout, then permanently closes this session.
    /// At k < 8, mean features remain sum / 8, not sum / k. Last is the latest
    /// completed point (zero at k=0). This prefix decoder is a new declared profile.
    pub fn emit(&mut self) -> Result<HcsnPenPredictionV1, HcsnPenPointErrorV1> {
        self.require_ready()?;
        if !self.remaining.covers_sum(EMIT, HcsnPenPointWorkV1::default()) {
            return Err(HcsnPenPointErrorV1::OperationBudget);
        }
        self.stage = HcsnPenPointStageV1::Readout;
        let result = self.emit_inner();
        match result {
            Ok(_) => {
                self.mode = HcsnPenPointModeV1::Emitted;
                self.stage = HcsnPenPointStageV1::Emitted;
            }
            Err(error) => {
                self.mode = HcsnPenPointModeV1::Failed;
                self.last_error = Some(error);
            }
        }
        result
    }

    fn emit_inner(&mut self) -> Result<HcsnPenPredictionV1, HcsnPenPointErrorV1> {
        let mut features = [0.0; FEATURE_COUNT];
        for j in 0..WIDTH {
            self.debit(10, 1)?;
            features[j] = self.sum[j] / STEPS as f32;
            features[j + WIDTH] = self.output[j];
        }
        let mut logits = self.model.intercept;
        for k in 0..CLASSES {
            let row = self.model.readout[k];
            let mut dot = 0_f32;
            for (w, h) in row.iter().zip(features.iter()) {
                self.debit(9, 1)?;
                dot = w.mul_add(*h, dot);
            }
            logits[k] += dot;
        }
        self.attempted_logits = Some(logits);
        if !logits.iter().all(|v| v.is_finite()) {
            return Err(HcsnPenPointErrorV1::Native(HcsnPenPhaseErrorV1::Arithmetic));
        }
        Ok(HcsnPenPredictionV1 { logits, spike_count: self.spike_count })
    }
}

impl std::fmt::Display for HcsnPenPointErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for HcsnPenPointErrorV1 {}
