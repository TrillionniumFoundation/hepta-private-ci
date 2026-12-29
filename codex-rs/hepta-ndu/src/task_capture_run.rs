//! Fixed captured-feature pilot. No tuning, encoder forward, or deployment grant.
//! One private account includes input admission, materialization and output work.

use crate::EpisodeWorkAccountV1;
use crate::EpisodeWorkFailureV1;
use crate::EpisodeWorkSnapshotV1;
use crate::TaskLossTrainingContractV1;
use crate::TaskLossTrainingErrorV1;
use crate::TaskLossTrainingOwnerV1;
use crate::episode_work::EpisodeCounter;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_neuron::CapturedTaskHeadInitialArtifactV1;
use codex_hepta_neuron::TaskFeatureCaptureErrorV1;
use codex_hepta_neuron::TaskFeatureCaptureV1;
use codex_hepta_neuron::TaskHeadError;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;
use std::path::PathBuf;

#[path = "task_capture_build.rs"]
mod build;
#[path = "task_capture_cli.rs"]
mod cli;
pub use cli::run_task_loss_capture_cli_v1;
#[path = "task_capture_io.rs"]
mod io;
#[path = "task_capture_report.rs"]
mod report;

const MAX_FILE_BYTES: usize = 512_000;
const MAX_REPORT_BYTES: usize = 128_000;
const OUTPUT_UNITS: u64 = 1024 + 32 * MAX_FILE_BYTES as u64;
const MATERIALIZE_UNITS: u64 = 4_194_304;
const INITIALIZE_UNITS: u64 = 3 * 1024 + 32 * (65_536 + 40_996 + 16_384);
const ACCOUNT_CAP: u64 = 200_000_000;

/// Paths and whole JSON pins are frozen by the caller before this run.
#[derive(Debug)]
pub struct TaskCaptureRunRequestV1 {
    pub training_json: PathBuf,
    pub training_sha256: Digest32,
    pub validation_json: PathBuf,
    pub validation_sha256: Digest32,
    pub output_directory: PathBuf,
}

#[derive(Debug)]
pub enum TaskCaptureRunErrorV1 {
    Arguments,
    Platform,
    Bounds,
    Binding,
    Split,
    Layout,
    Io(&'static str, std::io::ErrorKind),
    Feature(TaskFeatureCaptureErrorV1),
    Head(TaskHeadError),
    Model(codex_hepta_bellman_operator::WorldModelError),
    Training(TaskLossTrainingErrorV1),
    Work(EpisodeWorkFailureV1),
    Unwound,
}
impl fmt::Display for TaskCaptureRunErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for TaskCaptureRunErrorV1 {}

/// This records completed work, not a publication or deployment permission.
#[derive(Debug)]
pub struct TaskCaptureRunReceiptV1 {
    pub completed: bool,
    pub first_error: Option<TaskCaptureRunErrorV1>,
    pub account: Option<EpisodeWorkSnapshotV1>,
    pub report_sha256: Option<Digest32>,
    pub report_bytes: usize,
    pub output_files: usize,
    pub input_bytes_read: u64,
    pub output_bytes_written: u64,
}
impl TaskCaptureRunReceiptV1 {
    pub fn json_line(&self) -> String {
        format!(
            "{{\"schema\":\"hepta.native-task-loss.capture-receipt.v1\",\"completed\":{},\
\"first_error\":{},\"spent_units\":{},\"report_sha256\":{},\"report_bytes\":{},\
\"output_files\":{},\"input_bytes_read\":{},\"output_bytes_written\":{}}}\n",
            self.completed,
            self.first_error.as_ref().map_or_else(
                || "null".into(),
                |value| report::quote(&format!("{value:?}"))
            ),
            self.account
                .map_or_else(|| "null".into(), |value| value.spent_units.to_string()),
            self.report_sha256
                .map_or_else(|| "null".into(), |value| report::quote(&value.to_string())),
            self.report_bytes,
            self.output_files,
            self.input_bytes_read,
            self.output_bytes_written,
        )
    }
}

struct OutputPin {
    name: &'static str,
    bytes: usize,
    digest: Digest32,
    written: usize,
    completed: bool,
}
struct Run {
    account: EpisodeWorkAccountV1,
    counter: EpisodeCounter,
    quote: Option<build::WorkQuote>,
    stage: &'static str,
    output_ready: bool,
    input_bytes_read: u64,
    output_bytes_written: u64,
    output_reserved: bool,
    output_total: usize,
    outputs: Vec<OutputPin>,
    input_summaries: Vec<String>,
    initial: Option<CapturedTaskHeadInitialArtifactV1>,
    owner: Option<TaskLossTrainingOwnerV1>,
    first_error: Option<TaskCaptureRunErrorV1>,
    completed: bool,
}
impl Run {
    fn charge(&mut self, units: u64) -> Result<(), TaskCaptureRunErrorV1> {
        self.counter
            .charge(units)
            .map_err(TaskCaptureRunErrorV1::Work)
    }
    fn checkpoint(&self) -> Result<(), TaskCaptureRunErrorV1> {
        self.counter
            .checkpoint()
            .map_err(TaskCaptureRunErrorV1::Work)
    }
    fn fail(&mut self, error: TaskCaptureRunErrorV1) {
        self.first_error.get_or_insert(error);
        self.completed = false;
        self.account
            .reject(EpisodeWorkFailureV1::Consumer("task capture run"));
    }
}

/// The fixed profile is part of this version, not a runtime-selectable shortcut.
/// Error/panic prefixes remain owned until bounded report finalization finishes.
pub fn run_task_loss_capture_v1(request: TaskCaptureRunRequestV1) -> TaskCaptureRunReceiptV1 {
    let control = match WorkControlV1::new(10_000, ACCOUNT_CAP) {
        Ok((control, _)) => control,
        Err(_) => return failed(TaskCaptureRunErrorV1::Bounds, None),
    };
    let account = EpisodeWorkAccountV1::new_with_trusted_joint_shape_v2(control);
    run_with_account(request, account)
}

fn run_with_account(
    request: TaskCaptureRunRequestV1,
    account: EpisodeWorkAccountV1,
) -> TaskCaptureRunReceiptV1 {
    let counter = match account.counter() {
        Ok(counter) => counter,
        Err(error) => return failed(TaskCaptureRunErrorV1::Work(error), Some(account.snapshot())),
    };
    let mut run = Run {
        account,
        counter,
        quote: None,
        stage: "admission",
        output_ready: false,
        input_bytes_read: 0,
        output_bytes_written: 0,
        output_reserved: false,
        output_total: 0,
        outputs: Vec::new(),
        input_summaries: Vec::new(),
        initial: None,
        owner: None,
        first_error: None,
        completed: false,
    };
    let result =
        std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| execute(&mut run, &request)));
    match result {
        Ok(Ok(())) => run.completed = true,
        Ok(Err(error)) => run.fail(error),
        Err(_) => run.fail(TaskCaptureRunErrorV1::Unwound),
    }
    // Output has a separate, already-admitted bounded reservation. Reporting a
    // rejected account does not clear it or start a new computational episode.
    report::finish(run, &request)
}

fn failed(
    error: TaskCaptureRunErrorV1,
    account: Option<EpisodeWorkSnapshotV1>,
) -> TaskCaptureRunReceiptV1 {
    TaskCaptureRunReceiptV1 {
        completed: false,
        first_error: Some(error),
        account,
        report_sha256: None,
        report_bytes: 0,
        output_files: 0,
        input_bytes_read: 0,
        output_bytes_written: 0,
    }
}

fn execute(run: &mut Run, request: &TaskCaptureRunRequestV1) -> Result<(), TaskCaptureRunErrorV1> {
    use TaskCaptureRunErrorV1 as Failure;
    if [
        &request.training_json,
        &request.validation_json,
        &request.output_directory,
    ]
    .iter()
    .any(|path| {
        path.to_str()
            .is_none_or(|text| text.is_empty() || text.len() > 4096)
    }) || request.training_sha256.is_zero()
        || request.validation_sha256.is_zero()
        || request.training_sha256 == request.validation_sha256
        || request.training_json == request.validation_json
    {
        return Err(Failure::Arguments);
    }
    run.charge(OUTPUT_UNITS)?;
    run.output_reserved = true;
    let quote = build::work_quote()?;
    if quote.whole_upper > ACCOUNT_CAP {
        return Err(Failure::Layout);
    }
    run.quote = Some(quote);
    io::create_output(run, request)?;
    run.stage = "training-input";
    let bytes = io::read_input(run, &request.training_json, request.training_sha256)?;
    let training = TaskFeatureCaptureV1::from_json(&bytes, request.training_sha256)
        .map_err(Failure::Feature)?;
    drop(bytes);
    run.checkpoint()?;
    run.stage = "validation-input";
    let bytes = io::read_input(run, &request.validation_json, request.validation_sha256)?;
    let heldout = TaskFeatureCaptureV1::from_json(&bytes, request.validation_sha256)
        .map_err(Failure::Feature)?;
    drop(bytes);
    run.checkpoint()?;
    build::check_pair(&training, &heldout)?;
    run.input_summaries.push(report::input_summary(&training));
    run.input_summaries.push(report::input_summary(&heldout));
    run.stage = "fixed-initialization";
    run.charge(INITIALIZE_UNITS)?;
    run.initial = Some(
        CapturedTaskHeadInitialArtifactV1::zero_v1(training.feature_identity())
            .map_err(Failure::Head)?,
    );
    let base = run
        .initial
        .as_ref()
        .ok_or(Failure::Binding)?
        .load()
        .map_err(Failure::Head)?;
    run.checkpoint()?;
    let shape = base.continuous_pullback_shape_v1();
    if shape.width != 2049
        || shape.state_width != 1
        || shape.rank != 1
        || shape.tasks != 2
        || shape.parameters != 10_249
    {
        return Err(Failure::Layout);
    }
    run.stage = "fixed-empirical-graphs";
    run.charge(MATERIALIZE_UNITS)?;
    let (training_model, training) = build::dataset(run, training)?;
    let (heldout_model, heldout) = build::dataset(run, heldout)?;
    let contract = TaskLossTrainingContractV1 {
        base_manifest_digest: base.manifest_sha256(),
        objective_digest: build::context()
            .objective_digest()
            .map_err(Failure::Training)?,
        training_binding_digest: training.binding_digest(),
        heldout_binding_digest: heldout.binding_digest(),
        step: build::fixed_step(),
    };
    run.checkpoint()?;
    run.stage = "native-training-and-validation";
    run.owner = Some(TaskLossTrainingOwnerV1::new(&run.account).map_err(Failure::Training)?);
    run.owner
        .as_mut()
        .ok_or(Failure::Binding)?
        .propose(
            &base,
            &training_model,
            &heldout_model,
            training,
            heldout,
            contract,
        )
        .map_err(Failure::Training)?;
    run.checkpoint()?;
    run.stage = "native-owner-completed";
    Ok(())
}

#[cfg(test)]
#[path = "task_capture_run_tests.rs"]
mod tests;
