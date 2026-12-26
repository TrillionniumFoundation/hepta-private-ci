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
