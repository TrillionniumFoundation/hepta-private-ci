//! One recorded current-batch primal per example; BP reuses that exact primal.
use crate::coordinates::Effective;
use crate::coordinates::{self};
use crate::data::Data;
use crate::data::Result;
use crate::data::{self};
use crate::network::Forward;
use crate::network::Network;
use crate::network::TraceMode;
use crate::records::Ledger;
use crate::records::Metric;
use crate::records::{self};
use crate::reverse::Linearization;
use std::io::Write;
use std::path::Path;

pub const BATCH_SIZE: usize = 32;
pub const ROUNDS: usize = 24;
pub const STEP: f64 = 0.01;

#[derive(Clone, Copy, Eq, PartialEq)]
pub enum Arm {
    BpSearch,
    DirectSearch,
    PlainBp,
}
impl Arm {
    pub fn parse(name: &str) -> Result<Self> {
        match name {
            "bp_search" => Ok(Self::BpSearch),
            "direct_search" => Ok(Self::DirectSearch),
            "plain_bp" => Ok(Self::PlainBp),
            _ => Err("unknown comparison arm".into()),
        }
    }
    pub fn name(self) -> &'static str {
        match self {
            Self::BpSearch => "bp_search",
            Self::DirectSearch => "direct_search",
            Self::PlainBp => "plain_bp",
        }
    }
}
pub struct Sample {
    pub index: usize,
    pub label: usize,
    pub inputs: Vec<[f64; 5]>,
}
pub fn fit_panel() -> Vec<usize> {
    (0..256).map(|i| (37 * i + 17) % 1000).collect()
}
pub fn load_batch(data: &Data, round: usize) -> Result<Vec<Sample>> {
    (0..BATCH_SIZE)
        .map(|j| {
            let index = (37 * (BATCH_SIZE * round + j) + 17) % 1000;
            let (inputs, label) = data.sample(index)?;
            Ok(Sample {
                index,
                label,
                inputs,
            })
        })
        .collect()
}
pub fn effective_json(values: &Effective) -> String {
    format!(
        "[{}]",
        values
            .iter()
            .map(|row| records::numbers(*row))
            .collect::<Vec<_>>()
            .join(",")
    )
}
pub struct Baseline {
    pub metric: Metric,
    pub primals: Vec<Forward>,
    pub effective_gradient: Option<Effective>,
}
pub fn baseline(
    net: &Network,
    samples: &[Sample],
    arm: Arm,
    directory: &Path,
    ledger: &mut Ledger,
) -> Result<Baseline> {
    let mut writer = records::prediction_writer(&directory.join("BASELINE.csv"))?;
    let mut metric = Metric::default();
    let mut primals = Vec::new();
    let mut raw_gradient = [0.0_f64; 166];
    for sample in samples {
        if arm == Arm::DirectSearch {
            let primal = ledger.forward(net, &sample.inputs, TraceMode::Retain)?;
            records::record_prediction(
                &mut writer,
                &mut metric,
                sample.index,
                sample.label,
                &primal,
            )?;
            primals.push(primal);
        } else {
            ledger.work.retained_attempts += 1;
            ledger.begin("linearization_forward")?;
            let linearization = Linearization::new(net, &sample.inputs)?;
            ledger.work.retained_successes += 1;
            ledger.work.retained_steps += sample.inputs.len();
            ledger.end()?;
            let primal = linearization.primal();
            records::record_prediction(
                &mut writer,
                &mut metric,
                sample.index,
                sample.label,
                primal,
            )?;
            let seed = data::cross_entropy(&primal.logits, sample.label).1;
            ledger.work.vjp_attempts += 1;
            ledger.begin("full166_and_input_vjp")?;
            let gradient = linearization.pullback(&seed)?;
            ledger.work.vjp_successes += 1;
            ledger.work.reverse_steps += gradient.reverse_steps;
            ledger.end()?;
            for (total, value) in raw_gradient.iter_mut().zip(gradient.parameters) {
                *total += value;
            }
        }
    }
    writer.flush()?;
    let effective_gradient = if arm == Arm::DirectSearch {
        None
    } else {
        for value in &mut raw_gradient {
            *value /= samples.len() as f64;
        }
        let effective = coordinates::effective_gradient(net.parameters(), &raw_gradient)?;
        records::save_json(
            &directory.join("GRADIENT.json"),
            &records::object(&[
                ("raw_mean_all166", records::numbers(raw_gradient)),
                ("effective_mean32", effective_json(&effective)),
                (
                    "scope",
                    records::quote(
                        "Full166 and all input VJP computed; only effective upper32 used",
                    ),
                ),
            ]),
        )?;
        Some(effective)
    };
    Ok(Baseline {
        metric,
        primals,
        effective_gradient,
    })
}
pub fn evaluate_samples(
    net: &Network,
    samples: &[Sample],
    path: &Path,
    ledger: &mut Ledger,
) -> Result<Metric> {
    let mut writer = records::prediction_writer(path)?;
    let mut metric = Metric::default();
    for sample in samples {
        let primal = ledger.forward(net, &sample.inputs, TraceMode::Omit)?;
        records::record_prediction(
            &mut writer,
            &mut metric,
            sample.index,
            sample.label,
            &primal,
        )?;
    }
    writer.flush()?;
    Ok(metric)
}
