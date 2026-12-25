//! Evidence and partial-work receipts; no algorithmic selection.
use crate::data::Data;
use crate::data::Result;
use crate::data::{self};
use crate::network::Forward;
use crate::network::Network;
use crate::network::TraceMode;
use std::fs::File;
use std::fs::{self};
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::time::Instant;

pub fn quote(value: &str) -> String {
    let mut out = String::from("\"");
    for ch in value.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if c < ' ' => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}
pub fn number(value: f64) -> String {
    if value.is_finite() {
        format!("{value:.17e}")
    } else {
        "null".to_owned()
    }
}
pub fn object(fields: &[(&str, String)]) -> String {
    format!(
        "{{{}}}",
        fields
            .iter()
            .map(|(key, value)| format!("{}:{value}", quote(key)))
            .collect::<Vec<_>>()
            .join(",")
    )
}
pub fn numbers(values: impl IntoIterator<Item = f64>) -> String {
    format!(
        "[{}]",
        values.into_iter().map(number).collect::<Vec<_>>().join(",")
    )
}
pub fn save_json(path: &Path, text: &str) -> Result<()> {
    fs::write(path, format!("{text}\n"))?;
    Ok(())
}

#[derive(Default)]
pub struct Work {
    pub retained_attempts: usize,
    pub retained_successes: usize,
    pub retained_steps: usize,
    pub omitted_attempts: usize,
    pub omitted_successes: usize,
    pub omitted_steps: usize,
    pub vjp_attempts: usize,
    pub vjp_successes: usize,
    pub reverse_steps: usize,
    pub candidate_attempts: usize,
    pub candidate_evaluated: usize,
    pub candidate_rejected: usize,
    pub direct_attempts: usize,
    pub direct_returns: usize,
    pub direct_unusable: usize,
    pub plain_update_attempts: usize,
    pub plain_update_applied: usize,
    pub completed_rounds: usize,
    pub selected_updates: usize,
}
impl Work {
    pub fn json(&self) -> String {
        object(&[
            (
                "retained_forward_attempts",
                self.retained_attempts.to_string(),
            ),
            (
                "retained_forward_successes",
                self.retained_successes.to_string(),
            ),
            ("retained_forward_steps", self.retained_steps.to_string()),
            (
                "omitted_forward_attempts",
                self.omitted_attempts.to_string(),
            ),
            (
                "omitted_forward_successes",
                self.omitted_successes.to_string(),
            ),
            ("omitted_forward_steps", self.omitted_steps.to_string()),
            ("vjp_attempts", self.vjp_attempts.to_string()),
            ("vjp_successes", self.vjp_successes.to_string()),
            ("reverse_steps", self.reverse_steps.to_string()),
            ("candidate_attempts", self.candidate_attempts.to_string()),
            ("candidate_evaluated", self.candidate_evaluated.to_string()),
            ("candidate_rejected", self.candidate_rejected.to_string()),
            ("direct_attempts", self.direct_attempts.to_string()),
            ("direct_returns", self.direct_returns.to_string()),
            ("direct_unusable", self.direct_unusable.to_string()),
            (
                "plain_update_attempts",
                self.plain_update_attempts.to_string(),
            ),
            (
                "plain_update_applied",
                self.plain_update_applied.to_string(),
            ),
            ("completed_rounds", self.completed_rounds.to_string()),
            ("selected_updates", self.selected_updates.to_string()),
        ])
    }
}

pub struct Ledger {
    pub directory: PathBuf,
    pub stage: String,
    pub work: Work,
    pub in_flight: Option<String>,
    pub started: Instant,
}
impl Ledger {
    pub fn new(directory: &Path, stage: &str) -> Result<Self> {
        fs::create_dir(directory)?;
        let result = Self {
            directory: directory.to_path_buf(),
            stage: stage.to_owned(),
            work: Work::default(),
            in_flight: None,
            started: Instant::now(),
        };
        result.snapshot()?;
        Ok(result)
    }
    pub fn snapshot(&self) -> Result<()> {
        let text = object(&[
            ("stage", quote(&self.stage)),
            ("work", self.work.json()),
            (
                "in_flight",
                self.in_flight
                    .as_deref()
                    .map(quote)
                    .unwrap_or_else(|| "null".to_owned()),
            ),
            (
                "elapsed_seconds_before_receipt_write",
                number(self.started.elapsed().as_secs_f64()),
            ),
        ]);
        let temp = self.directory.join("WORK.json.tmp");
        save_json(&temp, &text)?;
        fs::rename(temp, self.directory.join("WORK.json"))?;
        Ok(())
    }
    pub fn begin(&mut self, name: &str) -> Result<()> {
        self.in_flight = Some(name.to_owned());
        self.snapshot()
    }
    pub fn end(&mut self) -> Result<()> {
        self.in_flight = None;
        self.snapshot()
    }
    pub fn forward(
        &mut self,
        net: &Network,
        inputs: &[[f64; 5]],
        mode: TraceMode,
    ) -> Result<Forward> {
        match mode {
            TraceMode::Retain => self.work.retained_attempts += 1,
            TraceMode::Omit => self.work.omitted_attempts += 1,
        }
        self.begin("network_forward")?;
        let output = net.forward(inputs, mode)?;
        match mode {
            TraceMode::Retain => {
                self.work.retained_successes += 1;
                self.work.retained_steps += inputs.len();
            }
            TraceMode::Omit => {
                self.work.omitted_successes += 1;
                self.work.omitted_steps += inputs.len();
            }
        }
        self.end()?;
        Ok(output)
    }
}

#[derive(Clone, Default)]
pub struct Metric {
    pub sum_ce: f64,
    pub correct: usize,
    pub examples: usize,
    pub maximum_mass_error: f64,
}
impl Metric {
    pub fn mean(&self) -> f64 {
        self.sum_ce / self.examples as f64
    }
    pub fn json(&self) -> String {
        object(&[
            ("mean_ce", number(self.mean())),
            ("correct", self.correct.to_string()),
            ("examples", self.examples.to_string()),
            ("maximum_mass_error", number(self.maximum_mass_error)),
        ])
    }
}
pub fn prediction_writer(path: &Path) -> Result<BufWriter<File>> {
    let mut writer = BufWriter::new(File::create(path)?);
    write!(
        writer,
        "sample,label,ce,prediction,maximum_mass_error,minimum_probability"
    )?;
    for j in 0..8 {
        write!(writer, ",f{j}")?;
    }
    for j in 0..10 {
        write!(writer, ",l{j}")?;
    }
    writeln!(writer)?;
    Ok(writer)
}
pub fn record_prediction(
    writer: &mut BufWriter<File>,
    metric: &mut Metric,
    sample: usize,
    label: usize,
    output: &Forward,
) -> Result<()> {
    let ce = data::cross_entropy(&output.logits, label).0;
    if !ce.is_finite()
        || !output.maximum_mass_error.is_finite()
        || !output.minimum_probability.is_finite()
        || output
            .features
            .iter()
            .chain(output.logits.iter())
            .any(|value| !value.is_finite())
        || output.maximum_mass_error > 1e-10
        || output.minimum_probability < -1e-14
        || output.state.escape.iter().any(|value| *value != 0.0)
    {
        return Err("invalid loss or reflected probability law in recorded prediction".into());
    }
    let prediction = data::argmax(&output.logits);
    metric.sum_ce += ce;
    metric.correct += usize::from(prediction == label);
    metric.examples += 1;
    metric.maximum_mass_error = metric.maximum_mass_error.max(output.maximum_mass_error);
    write!(
        writer,
        "{sample},{label},{ce:.17e},{prediction},{:.17e},{:.17e}",
        output.maximum_mass_error, output.minimum_probability
    )?;
    for value in output.features.iter().chain(output.logits.iter()) {
        write!(writer, ",{value:.17e}")?;
    }
    writeln!(writer)?;
    Ok(())
}
pub fn evaluate(
    net: &Network,
    data: &Data,
    indices: &[usize],
    path: &Path,
    ledger: &mut Ledger,
) -> Result<Metric> {
    let mut writer = prediction_writer(path)?;
    let mut metric = Metric::default();
    for &sample in indices {
        let (inputs, label) = data.sample(sample)?;
        let output = ledger.forward(net, &inputs, TraceMode::Omit)?;
        record_prediction(&mut writer, &mut metric, sample, label, &output)?;
    }
    writer.flush()?;
    Ok(metric)
}

pub const PASS_MARKER: &str = "hepta.reflected.effective32.preflight.v1:64:passed\n";
pub fn require_preflight(directory: &Path, initializer: &Path) -> Result<()> {
    if fs::read_to_string(directory.join("PASSED"))? != PASS_MARKER
        || fs::read(directory.join("INITIALIZER.f64le"))? != fs::read(initializer)?
        || !directory.join("SUMMARY.json").is_file()
    {
        return Err("preflight marker/initializer/summary mismatch".into());
    }
    Ok(())
}
pub fn finish(ledger: &mut Ledger, result: Result<(String, bool)>) -> Result<()> {
    let (complete, passed, details, failure) = match result {
        Ok((details, passed)) => (true, passed, details, "null".to_owned()),
        Err(error) => (false, false, "null".to_owned(), quote(&error.to_string())),
    };
    ledger.snapshot()?;
    let summary = object(&[
        ("schema", quote("hepta.reflected.comparison.stage.v1")),
        ("stage", quote(&ledger.stage)),
        (
            "status",
            quote(if complete { "completed" } else { "incomplete" }),
        ),
        ("complete", complete.to_string()),
        ("passed", passed.to_string()),
        ("work", ledger.work.json()),
        ("failure", failure),
        ("details", details),
        (
            "elapsed_seconds_before_summary_write",
            number(ledger.started.elapsed().as_secs_f64()),
        ),
    ]);
    save_json(&ledger.directory.join("SUMMARY.json"), &summary)?;
    save_json(&ledger.directory.join("TIMING.json"), &object(&[
        ("elapsed_seconds_after_summary_write", number(ledger.started.elapsed().as_secs_f64())),
        ("scope", quote("through summary write; outer process wall includes this final receipt and exit"))]))?;
    if ledger.stage == "preflight" && complete && passed && ledger.in_flight.is_none() {
        fs::write(ledger.directory.join("PASSED"), PASS_MARKER)?;
    }
    println!("stage={} complete={complete} passed={passed}", ledger.stage);
    if !complete || !passed {
        return Err("comparison stage failed; preserved its evidence".into());
    }
    Ok(())
}
