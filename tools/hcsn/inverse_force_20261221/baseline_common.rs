//! Evaluation and artifact helpers for the fixed upper-32 reverse-SGD baseline.
use crate::hcsn_qvi::Model;
use crate::hcsn_qvi::TraceMode;
use crate::training_common::argmax;
use crate::training_common::cross_entropy;
use crate::training_common::Counters;
use crate::training_common::Data;
use crate::Result;
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;
use std::process::Command;

pub(super) struct Evaluation {
    pub(super) loss: f64,
    pub(super) correct: usize,
    pub(super) logits: Vec<[f64; 10]>,
}
impl Evaluation {
    pub(super) fn json(&self) -> String {
        let examples = self.logits.len();
        let mean_ce = self.loss / examples as f64;
        let accuracy = self.correct as f64 / examples as f64;
        let correct = self.correct;
        format!("{{\"examples\":{examples},\"mean_ce\":{mean_ce},\"correct\":{correct},\"accuracy\":{accuracy}}}")
    }
}

pub(super) fn evaluate_indices(
    model: &Model,
    data: &Data,
    indices: &[usize],
    counters: &mut Counters,
) -> Result<Evaluation> {
    let mut result = Evaluation {
        loss: 0.0,
        correct: 0,
        logits: Vec::with_capacity(indices.len()),
    };
    for &sample in indices {
        let output = model.forward(&data.inputs[sample], TraceMode::Omit)?;
        counters.omitted += 1;
        counters.evaluation += 1;
        let loss = cross_entropy(&output.logits, data.labels[sample]).0;
        if !loss.is_finite() || output.logits.iter().any(|x| !x.is_finite()) {
            return Err("nonfinite evaluation result".into());
        }
        result.loss += loss;
        result.correct += usize::from(argmax(&output.logits) == data.labels[sample]);
        result.logits.push(output.logits);
    }
    Ok(result)
}

pub(super) fn write_predictions(
    path: &Path,
    partition: &str,
    data: &Data,
    indices: &[usize],
    evaluation: &Evaluation,
) -> Result<()> {
    let mut file = BufWriter::new(std::fs::File::create(path)?);
    writeln!(
        file,
        "position,source_sample,partition,label,prediction,ce,l0,l1,l2,l3,l4,l5,l6,l7,l8,l9"
    )?;
    for (position, (&sample, logits)) in indices.iter().zip(&evaluation.logits).enumerate() {
        let label = data.labels[sample];
        write!(
            file,
            "{position},{sample},{partition},{label},{},{}",
            argmax(logits),
            cross_entropy(logits, label).0
        )?;
        for value in logits {
            write!(file, ",{value}")?;
        }
        writeln!(file)?;
    }
    file.flush()?;
    Ok(())
}

/// Uses established platform hash utilities only to verify fixture integrity.
pub(super) fn sha256(path: &Path) -> Result<String> {
    let output = match Command::new("sha256sum").arg(path).output() {
        Ok(output) => output,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Command::new("shasum")
            .args(["-a", "256"])
            .arg(path)
            .output()?,
        Err(error) => return Err(error.into()),
    };
    if !output.status.success() {
        return Err("fixture hash command failed".into());
    }
    let text = std::str::from_utf8(&output.stdout)?;
    let digest = text
        .split_whitespace()
        .next()
        .ok_or("missing SHA256 output")?;
    if digest.len() != 64 || !digest.bytes().all(|x| x.is_ascii_hexdigit()) {
        return Err("invalid SHA256 output".into());
    }
    Ok(digest.to_ascii_lowercase())
}

pub(super) fn verify_file(path: &Path, expected: &str) -> Result<()> {
    if sha256(path)? != expected {
        return Err(format!("fixture SHA256 mismatch: {}", path.display()).into());
    }
    Ok(())
}
