//! Read-only HCSN dual-contact driver for the existing shared Encoder owner.
//! Each request is one complete standardized window. Deployment, training and
//! artifact trust remain with the caller. No state is shared between requests.
#![forbid(unsafe_code)]

pub mod memory;
pub mod relay;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderRequestV1;
use crate::SharedFeatureBatchV1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;

const Q24: i64 = 1 << 24;
const WIDTH: usize = 24;
const FEATURES: usize = 3 * WIDTH;
const INTERVALS: usize = 4096;
const TABLE: usize = 8 * INTERVALS;
const HEADER: usize = 16;
const MAX_WEIGHT: f64 = 1024.;
type Frame = [f64; WIDTH];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    Format,
    Size,
    Digest,
    Table,
    Parameter,
    Input,
    State,
    Binding,
}

impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for Error {}

/// The input order follows the stem: one frame-major slice for each
/// modality, then one missing-mask Q24 entry per slice.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Window {
    AudioVideo,
    Motion,
}

impl Window {
    fn shape(self) -> (usize, usize, usize, usize) {
        match self {
            Self::AudioVideo => (2, 12, 10, 4),
            Self::Motion => (1, 8, 12, 6),
        }
    }
}

fn header(buf: &[u8], magic: [u8; 8]) -> Result<Window, Error> {
    if buf.len() < HEADER || buf[..8] != magic || buf[9..HEADER] != [0; 7] {
        return Err(Error::Format);
    }
    match buf[8] {
        0 => Ok(Window::AudioVideo),
        1 => Ok(Window::Motion),
        _ => Err(Error::Format),
    }
}

fn decode(buf: &[u8], expected: Digest32, offset: usize, count: usize) -> Result<Vec<f64>, Error> {
    if buf.len() != offset + 8 * count {
        return Err(Error::Size);
    }
    if expected.is_zero() || Digest32::of_bytes(buf) != expected {
        return Err(Error::Digest);
    }
    buf[offset..]
        .chunks_exact(8)
        .map(|chunk| {
            let bytes = chunk.try_into().map_err(|_| Error::Size)?;
            let v = f64::from_le_bytes(bytes);
            if v.abs() <= MAX_WEIGHT {
                Ok(v)
            } else {
                Err(Error::Parameter)
            }
        })
        .collect()
}

/// Immutable table and two driven layers. Pin the digest independently of
/// the supplied bytes. Table coefficients are part of the pinned model.
pub struct RolloverEncoder {
    window: Window,
    digest: Digest32,
    generation: Generation,
    values: Vec<f64>,
}

impl RolloverEncoder {
    pub fn load(buf: &[u8], expected: Digest32, generation: Generation) -> Result<Self, Error> {
        let window = header(buf, *b"HXRFL001")?;
        let (slots, _, channels, _) = window.shape();
        let count = TABLE + (2 * slots * channels + 1) * WIDTH + (2 * WIDTH + 1) * WIDTH;
        let values = decode(buf, expected, HEADER, count)?;
        for row in values[..TABLE].chunks_exact(8) {
            if !(0.999999..=1.700001).contains(&row[0])
                || !(-0.000001..=1.000001).contains(&row[4])
                || row[1..4].iter().chain(&row[5..]).any(|x| x.abs() > 0.01)
            {
                return Err(Error::Table);
            }
        }
        Ok(Self {
            window,
            digest: expected,
            generation,
            values,
        })
    }
    #[must_use]
    pub fn window(&self) -> Window {
        self.window
    }

    fn features(&self, inputs: &[i64]) -> Result<Vec<i64>, Error> {
        let (slots, steps, channels, _) = self.window.shape();
        let stride = steps * channels;
        if inputs.len() != slots * (stride + 1) {
            return Err(Error::Input);
        }
        let (data, mask) = inputs.split_at(slots * stride);
        if !mask.contains(&0) || data.iter().any(|v| !(-8 * Q24..=8 * Q24).contains(v)) {
            return Err(Error::Input);
        }
        for (m, part) in mask.iter().zip(data.chunks_exact(stride)) {
            if *m != 0 && (*m != Q24 || part.iter().any(|a| *a != 0)) {
                return Err(Error::Input);
            }
        }
        let (table, weights) = self.values.split_at(TABLE);
        let dim = channels * slots;
        let (a, b) = weights.split_at((2 * dim + 1) * WIDTH);
        let mut lower = Layer::new(a, table)?;
        let mut upper = Layer::new(b, table)?;
        let mut mean = [0.; WIDTH];
        let mut m2 = [0.; WIDTH];
        let mut frame = [0.; WIDTH];
        for step in 0..steps {
            for slot in 0..slots {
                for j in 0..channels {
                    frame[slot * channels + j] =
                        data[slot * stride + step * channels + j] as f64 / Q24 as f64;
                }
            }
            lower.advance(&frame[..dim])?;
            upper.advance(&lower.fast)?;
            for j in 0..WIDTH {
                let delta = upper.fast[j] - mean[j];
                mean[j] += delta / (step + 1) as f64;
                m2[j] += delta * (upper.fast[j] - mean[j]);
            }
        }
        let sd = m2.map(|v| (1.0e-6 + v / steps as f64).sqrt());
        mean.into_iter()
            .chain(sd)
            .chain(upper.fast)
            .map(|v| {
                if v.abs() <= 8. {
                    Ok((v * Q24 as f64).round_ties_even() as i64)
                } else {
                    Err(Error::State)
                }
            })
            .collect()
    }
}

impl SharedEncoderDriver for RolloverEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        if request.encoder_digest != self.digest
            || request.generation != self.generation
            || request.input_features_q24.len() > 242
            || request.input_digest
                != canonical_shared_encoder_input_digest_v1(&request.input_features_q24)
        {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let features = self
            .features(&request.input_features_q24)
            .map_err(|_| SharedEncoderDriverError::Rejected)?;
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: self.generation,
            encoder_digest: self.digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&features),
            feature_vector_q24: features,
        })
    }
}

fn channels(table: &[f64], s: f64) -> Result<(f64, f64), Error> {
    let z = (s + 0.1 + 8.) * 256.;
    if !(0.0..INTERVALS as f64).contains(&z) {
        return Err(Error::State);
    }
    let n = z.floor() as usize;
    let t = z - n as f64;
    let eval = |offset: usize| {
        let i = n * 8 + offset;
        table[i] + t * (table[i + 1] + t * (table[i + 2] + t * table[i + 3]))
    };
    let k = eval(0);
    let r = eval(4);
    if !(0.999999..=1.700001).contains(&k) || !(-0.000001..=1.000001).contains(&r) {
        return Err(Error::Table);
    }
    Ok((k, 1.5 * r))
}

struct Layer<'a> {
    weights: &'a [f64],
    table: &'a [f64],
    fast: Frame,
    slow: Frame,
    lag: Frame,
}

impl<'a> Layer<'a> {
    fn new(weights: &'a [f64], table: &'a [f64]) -> Result<Self, Error> {
        Ok(Self {
            weights,
            table,
            fast: [0.; WIDTH],
            slow: [channels(table, 0.)?.1; WIDTH],
            lag: [0.; WIDTH],
        })
    }
    fn advance(&mut self, x: &[f64]) -> Result<(), Error> {
        let mut drive = [0.; WIDTH];
        let inputs = x.iter().chain(&self.lag[..x.len()]).chain([&1.]);
        for (row, v) in self.weights.chunks_exact(WIDTH).zip(inputs) {
            for (y, w) in drive.iter_mut().zip(row) {
                *y += w * v;
            }
        }
        self.lag[..x.len()].copy_from_slice(x);
        for (j, u) in drive.iter().enumerate() {
            let s = self.fast[j];
            let h = self.slow[j];
            let (k, r) = channels(self.table, s)?;
            let next = s + 0.45 * (-k * s - r + h + u);
            if (next + 0.1).abs() >= 8. || !next.is_finite() {
                return Err(Error::State);
            }
            self.fast[j] = next;
            self.slow[j] = h + 0.054 * (r - h);
        }
        Ok(())
    }
}

/// Separately replaceable affine readout. Only accepts a feature batch
/// produced for its pinned encoder and bound runtime generation.
pub struct RolloverHead {
    generation: Generation,
    encoder: Digest32,
    weights: Vec<f64>,
    classes: usize,
}

impl RolloverHead {
    pub fn load(buf: &[u8], expected: Digest32, driver: &RolloverEncoder) -> Result<Self, Error> {
        let window = header(buf, *b"HXRHD001")?;
        let (_, _, _, classes) = window.shape();
        let weights = decode(buf, expected, HEADER + 32, (FEATURES + 1) * classes)?;
        if window != driver.window || &buf[HEADER..HEADER + 32] != driver.digest.as_array() {
            return Err(Error::Binding);
        }
        Ok(Self {
            generation: driver.generation,
            encoder: driver.digest,
            weights,
            classes,
        })
    }

    pub fn predict(&self, batch: &SharedFeatureBatchV1) -> Result<Vec<f64>, Error> {
        if batch.generation() != self.generation
            || batch.encoder_digest() != self.encoder
            || batch.feature_vector_q24().len() != FEATURES
        {
            return Err(Error::Binding);
        }
        let mut logits = self.weights[FEATURES * self.classes..].to_vec();
        let rows = self.weights.chunks_exact(self.classes);
        for (x, row) in batch.feature_vector_q24().iter().zip(rows) {
            for (l, w) in logits.iter_mut().zip(row) {
                *l += (*x as f64 / Q24 as f64) * w;
            }
        }
        Ok(logits)
    }
}
