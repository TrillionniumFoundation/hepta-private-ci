//! Read-only evaluator for the bounded gpu_pen phase artifact and raw eight-point traces.
use sha2::Digest;
use sha2::Sha256;

#[cfg(feature = "aten")]
mod aten;

pub const STEPS: usize = 8;
pub const WIDTH: usize = 24;
pub const CLASSES: usize = 10;
pub const KNOTS: usize = 1025;
pub const FEATURE_COUNT: usize = 2 * WIDTH;
const MAGIC: &[u8; 8] = b"HCSNPD01";
const VALUES: usize =
    4 + KNOTS * 2 + WIDTH * 2 + WIDTH + WIDTH * 2 + CLASSES * FEATURE_COUNT + CLASSES;
pub const MODEL_BYTES: usize = 8 + 4 * VALUES;

#[derive(Debug, PartialEq)]
pub enum Error {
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

#[derive(Debug)]
pub struct Prediction {
    pub logits: [f32; CLASSES],
    pub spike_count: u16,
}

impl Prediction {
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

pub struct PenPhase {
    #[cfg(feature = "aten")]
    original_values: Vec<f32>,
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
    if x > 20.0 {
        x
    } else {
        x.exp().ln_1p()
    }
}

impl PenPhase {
    /// The caller retains and supplies the expected SHA-256 independently.
    pub fn load(bytes: &[u8], expected: &[u8; 32]) -> Result<Self, Error> {
        if bytes.len() != MODEL_BYTES {
            return Err(Error::ModelSize);
        }
        if Sha256::digest(bytes)[..] != expected[..] {
            return Err(Error::Identity);
        }
        if &bytes[..8] != MAGIC {
            return Err(Error::Format);
        }
        let mut values = bytes[8..]
            .chunks_exact(4)
            .map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]]));
        if !values.clone().all(f32::is_finite) {
            return Err(Error::NonFinite);
        }
        // The exact wire length above covers every fixed-size field below.
        #[cfg(feature = "aten")]
        let original_values = values.clone().collect();
        let mut take = || values.next().expect("fixed-size model geometry");
        let mean = std::array::from_fn(|_| take());
        let sd = std::array::from_fn(|_| take());
        if mean.iter().any(|&v| !(0.0..=100.0).contains(&v))
            || sd.iter().any(|&v| v <= 0.0 || v > 100.0)
        {
            return Err(Error::Normalization);
        }
        let table: [[f32; 2]; KNOTS] = std::array::from_fn(|_| [take(), take()]);
        if table[0] != [0.0, 1.0]
            || table[KNOTS - 1] != [1.0, 0.0]
            || table
                .windows(2)
                .any(|t| t[1][0] < t[0][0] || t[1][1] > t[0][1])
        {
            return Err(Error::PriceTable);
        }
        let embedding = std::array::from_fn(|_| [take(), take()]);
        let bias = std::array::from_fn(|_| take());
        let gains = std::array::from_fn(|_| std::array::from_fn(|_| softplus(take())));
        let readout = std::array::from_fn(|_| std::array::from_fn(|_| take()));
        let intercept = std::array::from_fn(|_| take());
        Ok(Self {
            #[cfg(feature = "aten")]
            original_values,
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

    /// Execute the unchanged physical encoder and expose its stored f32 features.
    pub fn features(&self, points: &[u8]) -> Result<([f32; FEATURE_COUNT], u16), Error> {
        if points.len() != 2 * STEPS {
            return Err(Error::InputLength);
        }
        if points.iter().any(|&p| p > 100) {
            return Err(Error::Coordinate);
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
                    return Err(Error::Arithmetic);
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
                    return Err(Error::Arithmetic);
                }
                let drive = 0.15 + 1.7 * sigmoid(signal);
                let free = drive + (voltage[j] - drive) * decay;
                filtered[j] *= decay;
                if free >= 0.5 {
                    // Solve the hit analytically, then advance the reset over the remainder.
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
        if !features.iter().all(|v| v.is_finite()) {
            return Err(Error::Arithmetic);
        }
        Ok((features, spike_count))
    }

    pub fn predict(&self, points: &[u8]) -> Result<Prediction, Error> {
        let (features, spike_count) = self.features(points)?;
        let mut logits = self.intercept;
        for (k, row) in self.readout.iter().enumerate() {
            let mut dot = 0_f32;
            for (w, h) in row.iter().zip(features.iter()) {
                dot = w.mul_add(*h, dot);
            }
            logits[k] += dot;
        }
        if !logits.iter().all(|v| v.is_finite()) {
            return Err(Error::Arithmetic);
        }
        Ok(Prediction {
            logits,
            spike_count,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn constant_unit_drive() -> PenPhase {
        // The midpoint has equal prices; zero embedding/log-gains gives drive exactly one.
        let mut model_values = vec![0_f32; VALUES];
        model_values[2..4].copy_from_slice(&[1., 1.]);
        for i in 0..KNOTS {
            let t = i as f32 / (KNOTS - 1) as f32;
            model_values[4 + i * 2..6 + i * 2].copy_from_slice(&[t, 1. - t]);
        }
        let head = 4 + 2 * KNOTS + 2 * WIDTH + WIDTH + 2 * WIDTH;
        model_values[head] = 1.;
        model_values[head + FEATURE_COUNT + WIDTH] = 1.;
        let mut bytes = MAGIC.to_vec();
        for value in model_values {
            bytes.extend(value.to_le_bytes());
        }
        let pin = Sha256::digest(&bytes).into();
        PenPhase::load(&bytes, &pin).unwrap()
    }

    #[test]
    fn constant_drive_has_analytic_events_and_reset_phase() {
        let model = constant_unit_drive();
        let prediction = model.predict(&[0; 16]).unwrap();
        // A unit drive starting from zero crosses 0.5 every ln(2).
        let period = 2_f64.ln();
        let mut total = 0.;
        let mut last = 0.;
        for step in 1..=STEPS {
            let t = step as f64 * 0.2;
            let completed = (t / period).floor() as usize;
            let since = t - completed as f64 * period;
            let voltage = 1. - (-since).exp();
            let z: f64 = (1..=completed).map(|k| (k as f64 * period - t).exp()).sum();
            let phase = 2. * voltage;
            let bump = (4. - 1. / (phase * (1. - phase))).exp();
            last = z + phase + 0.2 * bump;
            total += last;
        }
        assert_eq!(prediction.spike_count, 2 * WIDTH as u16);
        assert!((prediction.logits[0] as f64 - total / STEPS as f64).abs() < 2e-6);
        assert!((prediction.logits[1] as f64 - last).abs() < 2e-6);
        #[cfg(feature = "aten")]
        {
            let batch = model.predict_batch_aten(&[0; 16]).unwrap();
            assert_eq!(batch[0].spike_count, prediction.spike_count);
            assert!((batch[0].logits[1] as f64 - last).abs() < 2e-6);
        }
    }

    #[test]
    fn length_and_coordinate_domain_are_checked_on_the_public_api() {
        let model = constant_unit_drive();
        assert_eq!(model.predict(&[10; 15]).unwrap_err(), Error::InputLength);
        assert_eq!(model.predict(&[101; 16]).unwrap_err(), Error::Coordinate);
    }

    #[test]
    fn ties_use_the_first_class() {
        let row = Prediction {
            logits: [1.; CLASSES],
            spike_count: 0,
        };
        assert_eq!(row.class(), 0);
    }
}
