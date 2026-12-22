//! Explicit research initializer and original PenDigits fixture decoding.
use std::path::Path;

pub type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

pub fn read_initializer(path: &Path) -> Result<[f64; 166]> {
    let bytes = std::fs::read(path)?;
    if bytes.len() != 166 * 8 {
        return Err("initializer must contain exactly166 little-endian f64 values".into());
    }
    let values =
        std::array::from_fn(|i| f64::from_le_bytes(bytes[8 * i..8 * i + 8].try_into().unwrap()));
    if values.iter().any(|value| !value.is_finite()) {
        return Err("nonfinite initializer".into());
    }
    Ok(values)
}

pub fn write_parameters(path: &Path, values: &[f64; 166]) -> Result<()> {
    let bytes: Vec<_> = values
        .iter()
        .flat_map(|value| value.to_le_bytes())
        .collect();
    std::fs::write(path, bytes)?;
    Ok(())
}

pub struct Data {
    bytes: Vec<u8>,
    pub count: usize,
}
impl Data {
    pub fn load(path: &Path, expected: usize) -> Result<Self> {
        let bytes = std::fs::read(path)?;
        if bytes.len() < 20 || &bytes[..8] != b"HCSNI01\0" {
            return Err("invalid original fixture header".into());
        }
        let read = |i| u32::from_be_bytes(bytes[i..i + 4].try_into().unwrap()) as usize;
        let count = read(8);
        if (count, read(12), read(16)) != (expected, 8, 10)
            || bytes.len() != 20 + count * 8 * 5 * 4 + count
            || bytes[20 + count * 8 * 5 * 4..]
                .iter()
                .any(|label| *label >= 10)
        {
            return Err("original fixture shape or labels disagree".into());
        }
        Ok(Self { bytes, count })
    }
    pub fn sample(&self, index: usize) -> Result<(Vec<[f64; 5]>, usize)> {
        if index >= self.count {
            return Err("sample out of bounds".into());
        }
        let input: Vec<[f64; 5]> = (0..80)
            .map(|time| {
                std::array::from_fn(|feature| {
                    let start = 20 + ((index * 8 + time / 10) * 5 + feature) * 4;
                    f32::from_le_bytes(self.bytes[start..start + 4].try_into().unwrap()) as f64
                })
            })
            .collect();
        if input.iter().flatten().any(|value| !value.is_finite()) {
            return Err("nonfinite fixture input".into());
        }
        Ok((
            input,
            usize::from(self.bytes[20 + self.count * 8 * 5 * 4 + index]),
        ))
    }
}

pub fn cross_entropy(logits: &[f64; 10], label: usize) -> (f64, [f64; 10]) {
    let maximum = logits.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let mut probability = logits.map(|value| (value - maximum).exp());
    let sum = probability.iter().sum::<f64>();
    for value in &mut probability {
        *value /= sum;
    }
    probability[label] -= 1.0;
    // Keep the loss in shifted coordinates so common offsets cancel first.
    (sum.ln() - (logits[label] - maximum), probability)
}

pub fn argmax(logits: &[f64; 10]) -> usize {
    let mut best = 0;
    for index in 1..10 {
        if logits[index] > logits[best] {
            best = index;
        }
    }
    best
}
