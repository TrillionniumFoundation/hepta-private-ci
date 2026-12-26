//! Bounded scalar HCSN phase inference on raw eight-point PenDigits traces.
//! Migrated from the frozen pen_phase_reader; scalar float32 results may differ
//! from ATen near class ties. No dispatch, publication or owner authority is granted.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::Digest32;

const STEPS: usize = 8;
const WIDTH: usize = 24;
const CLASSES: usize = 10;
const KNOTS: usize = 1025;
const FEATURE_COUNT: usize = 2 * WIDTH;
const MAGIC: &[u8; 8] = b"HCSNPD01";
const VALUES: usize =
    4 + KNOTS * 2 + WIDTH * 2 + WIDTH + WIDTH * 2 + CLASSES * FEATURE_COUNT + CLASSES;
const MODEL_BYTES: usize = 8 + 4 * VALUES;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnPenPhaseErrorV1 {
    ModelSize,
    Identity,
    Format,
    NonFinite,
    Normalization,
    PriceTable,
    InputLength,
    Coordinate,
    Arithmetic,
}

/// Ten class logits and the actual number of threshold crossings after resets.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct HcsnPenPredictionV1 {
    pub logits: [f32; CLASSES],
    pub spike_count: u16,
}

impl fmt::Display for HcsnPenPhaseErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for HcsnPenPhaseErrorV1 {}

impl HcsnPenPredictionV1 {
    pub fn class(&self) -> u8 {
        let mut best = 0;
        for i in 1..CLASSES {
            if self.logits[i] > self.logits[best] {
                best = i;
            }
        }
        best as u8
    }
}

/// Read-only 24-cell HCSNPD01 model; each prediction starts from zero state.
pub struct HcsnPenPhaseV1 {
    mean: [f32; 2],
    sd: [f32; 2],
    table: [[f32; 2]; KNOTS],
    embedding: [[f32; 2]; WIDTH],
    bias: [f32; WIDTH],
    gains: [[f32; WIDTH]; 2],
    readout: [[f32; FEATURE_COUNT]; CLASSES],
    intercept: [f32; CLASSES],
}

fn sigmoid(x: f32) -> f32 {
    1.0 / (1.0 + (-x).exp())
}

fn softplus(x: f32) -> f32 {
    if x > 20.0 { x } else { x.exp().ln_1p() }
}

impl HcsnPenPhaseV1 {
    /// Decode exactly 10,664 bytes using an independently retained artifact pin.
    pub fn load(bytes: &[u8], expected: Digest32) -> Result<Self, HcsnPenPhaseErrorV1> {
        if bytes.len() != MODEL_BYTES {
            return Err(HcsnPenPhaseErrorV1::ModelSize);
        }
        if expected.is_zero() || Digest32::of_bytes(bytes) != expected {
            return Err(HcsnPenPhaseErrorV1::Identity);
        }
        if &bytes[..8] != MAGIC {
            return Err(HcsnPenPhaseErrorV1::Format);
        }
        let values: [f32; VALUES] = std::array::from_fn(|i| {
            let p = 8 + 4 * i;
            f32::from_le_bytes([bytes[p], bytes[p + 1], bytes[p + 2], bytes[p + 3]])
        });
        if !values.iter().all(|v| v.is_finite()) {
            return Err(HcsnPenPhaseErrorV1::NonFinite);
        }
        // VALUES is the sum of every fixed field below; MODEL_BYTES was checked.
        let mut offset = 0;
        let mut take = || {
            let value = values[offset];
            offset += 1;
            value
        };
        let mean = std::array::from_fn(|_| take());
        let sd = std::array::from_fn(|_| take());
        if mean.iter().any(|&v| !(0.0..=100.0).contains(&v))
            || sd.iter().any(|&v| v <= 0.0 || v > 100.0)
        {
            return Err(HcsnPenPhaseErrorV1::Normalization);
        }
        let table: [[f32; 2]; KNOTS] = std::array::from_fn(|_| [take(), take()]);
        if table[0] != [0.0, 1.0]
            || table[KNOTS - 1] != [1.0, 0.0]
            || table
                .windows(2)
                .any(|t| t[1][0] < t[0][0] || t[1][1] > t[0][1])
        {
            return Err(HcsnPenPhaseErrorV1::PriceTable);
        }
        let embedding = std::array::from_fn(|_| [take(), take()]);
        let bias = std::array::from_fn(|_| take());
        let gains = std::array::from_fn(|_| std::array::from_fn(|_| softplus(take())));
        let readout = std::array::from_fn(|_| std::array::from_fn(|_| take()));
        let intercept = std::array::from_fn(|_| take());
        Ok(Self {
            mean,
            sd,
            table,
            embedding,
            bias,
            gains,
            readout,
            intercept,
        })
    }

    /// Evaluate one raw sequence of eight x/y coordinate pairs in 0..=100.
    pub fn predict(&self, points: &[u8]) -> Result<HcsnPenPredictionV1, HcsnPenPhaseErrorV1> {
        if points.len() != 2 * STEPS {
            return Err(HcsnPenPhaseErrorV1::InputLength);
        }
        if points.iter().any(|&p| p > 100) {
            return Err(HcsnPenPhaseErrorV1::Coordinate);
        }
        let mut voltage = [0_f32; WIDTH];
        let mut filtered = [0_f32; WIDTH];
        let mut sum = [0_f32; WIDTH];
        let mut output = [0_f32; WIDTH];
        let mut spike_count = 0;
        let decay = (-0.2_f64).exp() as f32;
        for point in points.chunks_exact(2) {
            let x = (f32::from(point[0]) - self.mean[0]) / self.sd[0];
            let y = (f32::from(point[1]) - self.mean[1]) / self.sd[1];
            for j in 0..WIDTH {
                let w = self.embedding[j];
                let p = w[0].mul_add(x, w[1] * y) + self.bias[j];
                if !p.is_finite() {
                    return Err(HcsnPenPhaseErrorV1::Arithmetic);
                }
                let location = sigmoid(p) * (KNOTS - 1) as f32;
                let ix = (location as usize).min(KNOTS - 2);
                let t = location - ix as f32;
                let [left, right] = [self.table[ix], self.table[ix + 1]];
                let interp = |k: usize| {
                    let step = right[k] - left[k];
                    if t < 0.5 {
                        t.mul_add(step, left[k])
                    } else {
                        (t - 1.0).mul_add(step, right[k])
                    }
                };
                let signal = self.gains[1][j] * interp(1) - self.gains[0][j] * interp(0);
                if !signal.is_finite() {
                    return Err(HcsnPenPhaseErrorV1::Arithmetic);
                }
                let drive = 0.15 + 1.7 * sigmoid(signal);
                let free = drive + (voltage[j] - drive) * decay;
                filtered[j] *= decay;
                if free >= 0.5 {
                    // Solve the hit analytically, then advance the reset over the remainder.
                    // Drive <= 1.85 gives a reset-to-hit time ln(1.85/1.35) > 0.2,
                    // so another hit cannot occur within this bounded step.
                    let remainder = 0.2 - ((drive - voltage[j]) / (drive - 0.5)).ln();
                    voltage[j] = -drive * (-remainder).exp_m1();
                    filtered[j] += (-remainder).exp();
                    spike_count += 1;
                } else {
                    voltage[j] = free;
                }
                let phase = (2.0 * voltage[j]).clamp(0.0, 1.0);
                let shape = (4.0 - 1.0 / (phase * (1.0 - phase)).max(1e-7)).exp();
                output[j] = filtered[j] + phase + 0.2 * shape;
                sum[j] += output[j];
            }
        }
        let mut features = [0.0; FEATURE_COUNT];
        for j in 0..WIDTH {
            features[j] = sum[j] / STEPS as f32;
            features[j + WIDTH] = output[j];
        }
        let mut logits = self.intercept;
        for (k, row) in self.readout.iter().enumerate() {
            let mut dot = 0_f32;
            for (w, h) in row.iter().zip(features.iter()) {
                dot = w.mul_add(*h, dot);
            }
            logits[k] += dot;
        }
        if !logits.iter().all(|v| v.is_finite()) {
            return Err(HcsnPenPhaseErrorV1::Arithmetic);
        }
        Ok(HcsnPenPredictionV1 {
            logits,
            spike_count,
        })
    }
}

/// Optional observations of the existing scalar path; these are not a price or authority.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnPenTraceStageV1 {
    Input,
    Projection,
    Signal,
    Readout,
    Complete,
}

/// Selected operator counts only. Scalar, memory, I/O and physical prices are not zero.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct HcsnPenTraceWorkV1 {
    pub normalized_coordinates: u16,
    pub cells_started: u16,
    pub cells_completed: u16,
    pub decay_f64_exp: u16,
    pub projection_fma: u16,
    pub table_fma: u16,
    pub readout_fma: u16,
    pub sigmoid_exp: u16,
    pub shape_exp: u16,
    pub hit_ln: u16,
    pub hit_exp: u16,
    pub hit_expm1: u16,
}

/// before/after order is voltage, filtered event trace, sum, latest output.
/// Remainder is the original f32 word, not a certified continuous hit time.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct HcsnPenCellTraceV1 {
    pub point: u8,
    pub cell: u8,
    pub before: [f32; 4],
    pub drive: f32,
    pub free: f32,
    pub remainder: Option<f32>,
    pub after: [f32; 4],
    pub phase: f32,
    pub shape: f32,
}

#[derive(Clone, Debug, PartialEq)]
pub struct HcsnPenTraceV1 {
    pub raw_points: Option<[u8; 16]>,
    pub normalized: Vec<[f32; 2]>,
    pub decay: Option<f32>,
    pub cells: Vec<HcsnPenCellTraceV1>,
    pub features: Option<[f32; 48]>,
    pub attempted_logits: Option<[f32; 10]>,
    pub stage: HcsnPenTraceStageV1,
    pub active_cell: Option<(u8, u8)>,
    pub work: HcsnPenTraceWorkV1,
}

impl Default for HcsnPenTraceV1 {
    fn default() -> Self {
        Self {
            raw_points: None,
            normalized: Vec::new(),
            decay: None,
            cells: Vec::new(),
            features: None,
            attempted_logits: None,
            stage: HcsnPenTraceStageV1::Input,
            active_cell: None,
            work: HcsnPenTraceWorkV1::default(),
        }
    }
}

/// Failed runs retain completed cells, attempted arithmetic counts and last stage.
#[derive(Clone, Debug, PartialEq)]
pub struct HcsnPenTraceRunV1 {
    pub result: Result<HcsnPenPredictionV1, HcsnPenPhaseErrorV1>,
    pub trace: HcsnPenTraceV1,
}

impl HcsnPenPhaseV1 {
    /// Opt-in one-pass observation. Does not call predict or run a second forward.
    /// The existing predict method and its operation graph remain unchanged.
    pub fn predict_with_trace_v1(&self, points: &[u8]) -> HcsnPenTraceRunV1 {
        let mut trace = HcsnPenTraceV1::default();
        let result = self.predict_traced_internal_v1(points, &mut trace);
        HcsnPenTraceRunV1 { result, trace }
    }

    fn predict_traced_internal_v1(
        &self,
        points: &[u8],
        trace: &mut HcsnPenTraceV1,
    ) -> Result<HcsnPenPredictionV1, HcsnPenPhaseErrorV1> {
        if points.len() != 2 * STEPS {
            return Err(HcsnPenPhaseErrorV1::InputLength);
        }
        if points.iter().any(|&p| p > 100) {
            return Err(HcsnPenPhaseErrorV1::Coordinate);
        }
        // TRACE-BEGIN
        trace.raw_points = Some(std::array::from_fn(|i| points[i]));
        trace.cells.reserve_exact(STEPS * WIDTH);
        trace.normalized.reserve_exact(STEPS);
        // TRACE-END
        let mut voltage = [0_f32; WIDTH];
        let mut filtered = [0_f32; WIDTH];
        let mut sum = [0_f32; WIDTH];
        let mut output = [0_f32; WIDTH];
        let mut spike_count = 0;
        // TRACE-BEGIN
        trace.work.decay_f64_exp += 1;
        // TRACE-END
        let decay = (-0.2_f64).exp() as f32;
        // TRACE-BEGIN
        trace.decay = Some(decay);
        // TRACE-END
        for point in points.chunks_exact(2) {
            // TRACE-BEGIN
            trace.work.normalized_coordinates += 2;
            // TRACE-END
            let x = (f32::from(point[0]) - self.mean[0]) / self.sd[0];
            let y = (f32::from(point[1]) - self.mean[1]) / self.sd[1];
            // TRACE-BEGIN
            trace.normalized.push([x, y]);
            // TRACE-END
            for j in 0..WIDTH {
                // TRACE-BEGIN
                let before = [voltage[j], filtered[j], sum[j], output[j]];
                let mut observed_remainder = None;
                trace.work.cells_started += 1;
                trace.stage = HcsnPenTraceStageV1::Projection;
                trace.active_cell = Some(((trace.normalized.len() - 1) as u8, j as u8));
                // TRACE-END
                let w = self.embedding[j];
                // TRACE-BEGIN
                trace.work.projection_fma += 1;
                // TRACE-END
                let p = w[0].mul_add(x, w[1] * y) + self.bias[j];
                if !p.is_finite() {
                    return Err(HcsnPenPhaseErrorV1::Arithmetic);
                }
                // TRACE-BEGIN
                trace.work.sigmoid_exp += 1;
                // TRACE-END
                let location = sigmoid(p) * (KNOTS - 1) as f32;
                let ix = (location as usize).min(KNOTS - 2);
                let t = location - ix as f32;
                let [left, right] = [self.table[ix], self.table[ix + 1]];
                let interp = |k: usize| {
                    let step = right[k] - left[k];
                    if t < 0.5 {
                        t.mul_add(step, left[k])
                    } else {
                        (t - 1.0).mul_add(step, right[k])
                    }
                };
                // TRACE-BEGIN
                trace.stage = HcsnPenTraceStageV1::Signal;
                trace.work.table_fma += 2;
                // TRACE-END
                let signal = self.gains[1][j] * interp(1) - self.gains[0][j] * interp(0);
                if !signal.is_finite() {
                    return Err(HcsnPenPhaseErrorV1::Arithmetic);
                }
                // TRACE-BEGIN
                trace.work.sigmoid_exp += 1;
                // TRACE-END
                let drive = 0.15 + 1.7 * sigmoid(signal);
                let free = drive + (voltage[j] - drive) * decay;
                filtered[j] *= decay;
                if free >= 0.5 {
                    // Solve the hit analytically, then advance the reset over the remainder.
                    // Drive <= 1.85 gives a reset-to-hit time ln(1.85/1.35) > 0.2,
                    // so another hit cannot occur within this bounded step.
                    // TRACE-BEGIN
                    trace.work.hit_ln += 1;
                    // TRACE-END
                    let remainder = 0.2 - ((drive - voltage[j]) / (drive - 0.5)).ln();
                    // TRACE-BEGIN
                    observed_remainder = Some(remainder);
                    trace.work.hit_expm1 += 1;
                    // TRACE-END
                    voltage[j] = -drive * (-remainder).exp_m1();
                    // TRACE-BEGIN
                    trace.work.hit_exp += 1;
                    // TRACE-END
                    filtered[j] += (-remainder).exp();
                    spike_count += 1;
                } else {
                    voltage[j] = free;
                }
                let phase = (2.0 * voltage[j]).clamp(0.0, 1.0);
                // TRACE-BEGIN
                trace.work.shape_exp += 1;
                // TRACE-END
                let shape = (4.0 - 1.0 / (phase * (1.0 - phase)).max(1e-7)).exp();
                output[j] = filtered[j] + phase + 0.2 * shape;
                sum[j] += output[j];
                // TRACE-BEGIN
                trace.cells.push(HcsnPenCellTraceV1 {
                    point: (trace.normalized.len() - 1) as u8,
                    cell: j as u8,
                    before,
                    drive,
                    free,
                    remainder: observed_remainder,
                    after: [voltage[j], filtered[j], sum[j], output[j]],
                    phase,
                    shape,
                });
                trace.work.cells_completed += 1;
                // TRACE-END
            }
        }
        let mut features = [0.0; FEATURE_COUNT];
        for j in 0..WIDTH {
            features[j] = sum[j] / STEPS as f32;
            features[j + WIDTH] = output[j];
        }
        // TRACE-BEGIN
        trace.features = Some(features);
        trace.stage = HcsnPenTraceStageV1::Readout;
        trace.active_cell = None;
        // TRACE-END
        let mut logits = self.intercept;
        for (k, row) in self.readout.iter().enumerate() {
            let mut dot = 0_f32;
            for (w, h) in row.iter().zip(features.iter()) {
                // TRACE-BEGIN
                trace.work.readout_fma += 1;
                // TRACE-END
                dot = w.mul_add(*h, dot);
            }
            logits[k] += dot;
        }
        // TRACE-BEGIN
        trace.attempted_logits = Some(logits);
        // TRACE-END
        if !logits.iter().all(|v| v.is_finite()) {
            return Err(HcsnPenPhaseErrorV1::Arithmetic);
        }
        // TRACE-BEGIN
        trace.stage = HcsnPenTraceStageV1::Complete;
        // TRACE-END
        Ok(HcsnPenPredictionV1 {
            logits,
            spike_count,
        })
    }
}

#[path = "hcsn_pen_point.rs"]
pub(crate) mod point;

#[path = "hcsn_pen_portfolio.rs"]
pub(crate) mod portfolio;
