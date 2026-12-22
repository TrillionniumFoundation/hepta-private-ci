//! Shared original-fixture loading, CE and evaluation for the fixed pilot.
use crate::hcsn_qvi::Model;
use crate::hcsn_qvi::TraceMode;
use crate::Basis;
use crate::Result;
use crate::BODY;
use crate::EXAMPLES;
use crate::K;
use std::path::Path;

#[derive(Default)]
pub(super) struct Counters {
    pub(super) retained: usize,
    pub(super) omitted: usize,
    pub(super) vjp: usize,
    pub(super) jvp: usize,
    pub(super) fd: usize,
    pub(super) training: usize,
    pub(super) evaluation: usize,
    pub(super) updates: usize,
}
impl Counters {
    pub(super) fn json(&self) -> String {
        format!(
            "{{\"retained_forward_examples\":{},\"omitted_forward_examples\":{},\"vjp_examples\":{},\"jvp_directions\":{},\"fd_forward_examples\":{},\"training_examples\":{},\"evaluation_examples\":{},\"updates\":{}}}",
            self.retained,
            self.omitted,
            self.vjp,
            self.jvp,
            self.fd,
            self.training,
            self.evaluation,
            self.updates
        )
    }
}
pub(super) struct Data {
    pub(super) inputs: Vec<Vec<[f64; 5]>>,
    pub(super) labels: Vec<usize>,
}
pub(super) fn load_data(path: &Path, expected_examples: usize) -> Result<Data> {
    let bytes = std::fs::read(path)?;
    if bytes.len() < 20 || &bytes[..8] != b"HCSNI01\0" {
        return Err("invalid input header".into());
    }
    let u32be = |start| u32::from_be_bytes(bytes[start..start + 4].try_into().unwrap()) as usize;
    let (batch, unique, repeats) = (u32be(8), u32be(12), u32be(16));
    if (batch, unique, repeats) != (expected_examples, 8, 10)
        || bytes.len() != 20 + batch * unique * 5 * 4 + batch
    {
        return Err("input fixture shape disagrees with protocol".into());
    }
    let labels: Vec<_> = bytes[20 + batch * unique * 5 * 4..]
        .iter()
        .map(|x| usize::from(*x))
        .collect();
    if labels.iter().any(|x| *x >= 10) {
        return Err("invalid label".into());
    }
    let inputs: Vec<Vec<[f64; 5]>> = (0..batch)
        .map(|sample| {
            (0..unique * repeats)
                .map(|tick| {
                    std::array::from_fn(|feature| {
                        let start = 20 + ((sample * unique + tick / repeats) * 5 + feature) * 4;
                        f32::from_le_bytes(bytes[start..start + 4].try_into().unwrap()) as f64
                    })
                })
                .collect()
        })
        .collect();
    if inputs.iter().flatten().flatten().any(|x| !x.is_finite()) {
        return Err("nonfinite input".into());
    }
    Ok(Data { inputs, labels })
}
pub(super) fn projected_model(raw: &Model, basis: &Basis, z: &[f64; K]) -> Result<Model> {
    let mut p = *raw.parameters();
    for (i, value) in p.iter_mut().enumerate().take(BODY) {
        for k in 0..K {
            *value += basis[k][i] * z[k];
        }
    }
    Ok(Model::from_parameters(p)?)
}
pub(super) fn argmax(logits: &[f64; 10]) -> usize {
    let mut best = 0;
    for i in 1..10 {
        if logits[i] > logits[best] {
            best = i;
        }
    }
    best
}
pub(super) fn cross_entropy(logits: &[f64; 10], label: usize) -> (f64, [f64; 10]) {
    let maximum = logits.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let mut probabilities = logits.map(|x| (x - maximum).exp());
    let total = probabilities.iter().sum::<f64>();
    for value in &mut probabilities {
        *value /= total;
    }
    probabilities[label] -= 1.0;
    (total.ln() - (logits[label] - maximum), probabilities)
}
pub(super) fn scaled_error(a: f64, b: f64) -> f64 {
    (a - b).abs() / (1.0 + a.abs() + b.abs())
}

#[derive(Default, Clone)]
struct Metric {
    loss: f64,
    correct: usize,
    count: usize,
}
impl Metric {
    fn json(&self) -> String {
        let mean = self.loss / self.count as f64;
        let accuracy = self.correct as f64 / self.count as f64;
        format!(
            "{{\"examples\":{},\"mean_ce\":{mean},\"correct\":{},\"accuracy\":{accuracy}}}",
            self.count, self.correct
        )
    }
}
pub(super) struct Evaluation {
    metric: Metric,
    pub(super) logits: Vec<[f64; 10]>,
}
impl Evaluation {
    pub(super) fn json(&self) -> String {
        format!("{{\"development_probe\":{}}}", self.metric.json())
    }
}
pub(super) fn evaluate(model: &Model, data: &Data, counters: &mut Counters) -> Result<Evaluation> {
    let mut result = Evaluation {
        metric: Metric::default(),
        logits: Vec::with_capacity(EXAMPLES),
    };
    for (input, &label) in data.inputs.iter().zip(&data.labels) {
        let output = model.forward(input, TraceMode::Omit)?;
        counters.omitted += 1;
        counters.evaluation += 1;
        let loss = cross_entropy(&output.logits, label).0;
        let correct = usize::from(argmax(&output.logits) == label);
        result.metric.loss += loss;
        result.metric.correct += correct;
        result.metric.count += 1;
        result.logits.push(output.logits);
    }
    Ok(result)
}
