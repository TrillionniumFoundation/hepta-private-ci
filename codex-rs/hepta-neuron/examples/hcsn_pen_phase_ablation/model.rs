//! Experimental derivative of the fixed production HCSNPD01 implementation.
//! Original logits are checked against the real production API for every row.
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
#[derive(Clone, Debug, PartialEq)]
pub struct AblationPrediction {
    pub logits: [f32; CLASSES],
    pub spike_count: u16,
    pub base_logits: [[f32; CLASSES]; 2],
    pub features: [[f32; FEATURE_COUNT]; 3],
    pub trace: Vec<[f32; 7]>,
    pub phase_clamps: usize,
}

impl fmt::Display for HcsnPenPhaseErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for HcsnPenPhaseErrorV1 {}

impl AblationPrediction {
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
pub struct AblationModel {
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

impl AblationModel {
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
    pub fn predict(&self, points: &[u8]) -> Result<AblationPrediction, HcsnPenPhaseErrorV1> {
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
        let mut base_sum = [[0.0_f32; WIDTH]; 2];
        let mut base_output = [[0.0_f32; WIDTH]; 2];
        let mut reduced = [0.0_f32; WIDTH];
        let mut trace = Vec::with_capacity(STEPS * WIDTH);
        let mut phase_clamps = 0;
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
                phase_clamps += usize::from(phase != 2.0 * voltage[j]);
                base_output[0][j] = filtered[j] + phase;
                let twice_drive = 2.0 * drive;
                reduced[j] = twice_drive + (reduced[j] - twice_drive) * decay;
                base_output[1][j] = reduced[j];
                for variant in 0..2 {
                    base_sum[variant][j] += base_output[variant][j];
                }
                trace.push([
                    drive,
                    voltage[j],
                    filtered[j],
                    filtered[j] + 2.0 * voltage[j],
                    reduced[j],
                    0.2 * shape,
                    output[j],
                ]);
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
        let mut all_features = [features, [0.0; FEATURE_COUNT], [0.0; FEATURE_COUNT]];
        let mut base_logits = [self.intercept; 2];
        for variant in 0..2 {
            for j in 0..WIDTH {
                all_features[variant + 1][j] = base_sum[variant][j] / STEPS as f32;
                all_features[variant + 1][j + WIDTH] = base_output[variant][j];
            }
            for (k, row) in self.readout.iter().enumerate() {
                let mut dot = 0_f32;
                for (w, h) in row.iter().zip(all_features[variant + 1].iter()) {
                    dot = w.mul_add(*h, dot);
                }
                base_logits[variant][k] += dot;
            }
        }
        if !logits.iter().all(|v| v.is_finite())
            || !base_logits.iter().flatten().all(|v| v.is_finite())
            || !trace.iter().flatten().all(|v| v.is_finite())
        {
            return Err(HcsnPenPhaseErrorV1::Arithmetic);
        }
        Ok(AblationPrediction {
            logits,
            spike_count,
            base_logits,
            features: all_features,
            trace,
            phase_clamps,
        })
    }
}
