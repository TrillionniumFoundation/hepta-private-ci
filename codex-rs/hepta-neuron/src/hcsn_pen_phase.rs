//! Bounded scalar HCSN phase inference on raw eight-point PenDigits traces.
//! Migrated from the frozen pen_phase_reader; scalar float32 results may differ
//! from ATen near class ties. No dispatch, publication or owner authority is granted.

use std::error::Error as StdError;
use std::fmt;
use std::fs::File;
use std::io;
use std::io::Read;
use std::io::Seek;

use codex_hepta_types::Digest32;

use crate::JournalError;
use crate::journal_lock::LockedFile;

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

/// Failure while reading a complete fixed-profile model from a host-owned file.
/// Storage errors retain the existing nonblocking lock and I/O error semantics.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum HcsnPenPhaseFileErrorV1 {
    Storage(JournalError),
    Model(HcsnPenPhaseErrorV1),
}

impl fmt::Display for HcsnPenPhaseFileErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for HcsnPenPhaseFileErrorV1 {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Storage(error) => Some(error),
            Self::Model(error) => Some(error),
        }
    }
}

impl From<JournalError> for HcsnPenPhaseFileErrorV1 {
    fn from(error: JournalError) -> Self {
        Self::Storage(error)
    }
}

impl From<io::Error> for HcsnPenPhaseFileErrorV1 {
    fn from(error: io::Error) -> Self {
        Self::Storage(error.into())
    }
}

impl From<HcsnPenPhaseErrorV1> for HcsnPenPhaseFileErrorV1 {
    fn from(error: HcsnPenPhaseErrorV1) -> Self {
        Self::Model(error)
    }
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
    head: Readout,
}

struct Readout {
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
    /// Read and decode one complete HCSNPD01 image from a fresh readable handle.
    ///
    /// The host opens the file and supplies an independently retained digest.
    /// The existing shared nonblocking lock remains held through full decoding;
    /// cloned/inherited handles and non-cooperating writers are not supported.
    /// The fixed 10,664-byte length is checked before reading, followed by an
    /// EOF probe and a second length check. No path, manifest or model is inferred.
    /// All parameters, normalization and the table are owned on success, so the
    /// file lock/handle can close before any prediction. No partial model escapes.
    ///
    /// This proves a local byte/codec binding, not current selection, training
    /// quality or serving authority. Ordinary kernel I/O is not user-interruptible;
    /// the caller owns its external execution budget and storage authorization.
    pub fn load_file(file: File, expected: Digest32) -> Result<Self, HcsnPenPhaseFileErrorV1> {
        let mut file = LockedFile::acquire_shared(file)?;
        if file.metadata()?.len() != MODEL_BYTES as u64 {
            return Err(HcsnPenPhaseErrorV1::ModelSize.into());
        }
        let mut bytes = [0_u8; MODEL_BYTES];
        file.rewind()?;
        file.read_exact(&mut bytes)?;
        let mut beyond_end = [0_u8; 1];
        if file.read(&mut beyond_end)? != 0 || file.metadata()?.len() != MODEL_BYTES as u64 {
            return Err(HcsnPenPhaseErrorV1::ModelSize.into());
        }
        Ok(Self::load(&bytes, expected)?)
    }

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
            head: Readout { readout, intercept },
        })
    }

    /// Evaluate one raw sequence of eight x/y coordinate pairs in 0..=100.
    pub fn predict(&self, points: &[u8]) -> Result<HcsnPenPredictionV1, HcsnPenPhaseErrorV1> {
        let (features, spikes) = self.encode(points)?;
        self.head.predict(&features, spikes)
    }

    fn encode(&self, points: &[u8]) -> Result<([f32; FEATURE_COUNT], u16), HcsnPenPhaseErrorV1> {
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
        for point in points.as_chunks::<2>().0 {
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
        Ok((features, spike_count))
    }
}

impl Readout {
    fn predict(
        &self,
        features: &[f32; FEATURE_COUNT],
        spike_count: u16,
    ) -> Result<HcsnPenPredictionV1, HcsnPenPhaseErrorV1> {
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

/// Two independently loaded versions with an identical, immutable phase encoder.
/// Callers must authorize the pair and retain the mapping from pins to positions.
pub struct HcsnPenReadoutPairV1 {
    first: HcsnPenPhaseV1,
    second: Readout,
}

impl HcsnPenReadoutPairV1 {
    /// Require two complete, independently pinned HCSNPD01 files. Return Format
    /// when the bytes preceding the readout weights and intercepts differ.
    pub fn load(
        first: &[u8],
        first_pin: Digest32,
        second: &[u8],
        second_pin: Digest32,
    ) -> Result<Self, HcsnPenPhaseErrorV1> {
        const PREFIX: usize = MODEL_BYTES - 4 * CLASSES * (FEATURE_COUNT + 1);
        let model = HcsnPenPhaseV1::load(first, first_pin)?;
        let other = HcsnPenPhaseV1::load(second, second_pin)?;
        if first[..PREFIX] != second[..PREFIX] {
            return Err(HcsnPenPhaseErrorV1::Format);
        }
        Ok(Self {
            first: model,
            second: other.head,
        })
    }

    /// Start from zero state once and return both predictions in load order.
    /// If either readout fails, no partial result is returned.
    pub fn predict(&self, points: &[u8]) -> Result<[HcsnPenPredictionV1; 2], HcsnPenPhaseErrorV1> {
        let (features, spikes) = self.first.encode(points)?;
        Ok([
            self.first.head.predict(&features, spikes)?,
            self.second.predict(&features, spikes)?,
        ])
    }
}
