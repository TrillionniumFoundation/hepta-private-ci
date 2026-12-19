//! Linux OS-reported process memory around the actual native terminal fit.
//! This is a separate V2 observation budget, not CellUpdateBudgetV1 working bytes.
//! VmHWM/VmRSS are approximate, shared process observations, never fit-exclusive
//! allocations or a physical upper bound. No process limit or authority is set.

use std::fs::File;
use std::io::Read;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_bellman_operator::TerminalCellFitWorkV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_types::Digest32;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalRuntimeErrorV1 as RuntimeError;
use super::SharedTerminalRuntimeOwnerV1;
use super::SharedTerminalRuntimeReplyV1 as Reply;
use super::SharedTerminalRuntimeRequestV1 as Request;
use crate::AgentdState;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalTrainingAttemptV1;
use crate::SignedDecisionReplayBindingV1;

const STATUS_LIMIT: usize = 65_536;

/// Opt-in limit on the two OS-reported whole-process high-water observations.
/// A caller supplies a resource ceiling, never an observation or an approval.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SharedTerminalProcessBudgetV2 {
    maximum_reported_process_peak_bytes: u64,
}

impl SharedTerminalProcessBudgetV2 {
    pub fn new(maximum_reported_process_peak_bytes: u64) -> Result<Self, ProcessMemoryRefusalV2> {
        if maximum_reported_process_peak_bytes == 0 {
            return Err(ProcessMemoryRefusalV2::InvalidBudget);
        }
        Ok(Self { maximum_reported_process_peak_bytes })
    }

    pub fn maximum_reported_process_peak_bytes(self) -> u64 {
        self.maximum_reported_process_peak_bytes
    }

    pub(super) fn admit(
        self,
        before: &Result<ProcessMemorySampleV2, ProcessMemoryObservationErrorV2>,
        after: &Result<ProcessMemorySampleV2, ProcessMemoryObservationErrorV2>,
    ) -> Result<(), ProcessMemoryRefusalV2> {
        let before = before.as_ref().map_err(|_| ProcessMemoryRefusalV2::Unobserved)?;
        let after = after.as_ref().map_err(|_| ProcessMemoryRefusalV2::Unobserved)?;
        if before.pid != after.pid || after.reported_peak_bytes < before.reported_peak_bytes {
            return Err(ProcessMemoryRefusalV2::IdentityOrHighWaterChanged);
        }
        if before.reported_peak_bytes.max(after.reported_peak_bytes)
            > self.maximum_reported_process_peak_bytes
        {
            return Err(ProcessMemoryRefusalV2::ReportedPeakExceeded);
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProcessMemoryObservationErrorV2 {
    UnsupportedPlatform,
    Io { kind: std::io::ErrorKind, raw_os_error: Option<i32> },
    StatusShape,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProcessMemoryRefusalV2 {
    InvalidBudget,
    Unobserved,
    IdentityOrHighWaterChanged,
    ReportedPeakExceeded,
}

/// Constructed only from the owner's bounded /proc/self/status read.
/// Raw source bytes include the original kB units; reported fields use bytes.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProcessMemorySampleV2 {
    pid: u32,
    reported_peak_bytes: u64,
    reported_resident_bytes: u64,
    raw_status: Box<[u8]>,
    status_digest: Digest32,
}

impl ProcessMemorySampleV2 {
    pub fn pid(&self) -> u32 { self.pid }
    pub fn reported_peak_bytes(&self) -> u64 { self.reported_peak_bytes }
    pub fn reported_resident_bytes(&self) -> u64 { self.reported_resident_bytes }
    pub fn raw_status(&self) -> &[u8] { &self.raw_status }
    pub fn status_digest(&self) -> Digest32 { self.status_digest }

    pub(super) fn observe() -> Result<Self, ProcessMemoryObservationErrorV2> {
        if !cfg!(target_os = "linux") {
            return Err(ProcessMemoryObservationErrorV2::UnsupportedPlatform);
        }
        let read = || -> std::io::Result<Vec<u8>> {
            let mut bytes = Vec::new();
            File::open("/proc/self/status")?
                .take((STATUS_LIMIT + 1) as u64)
                .read_to_end(&mut bytes)?;
            Ok(bytes)
        };
        let bytes = read().map_err(|error| ProcessMemoryObservationErrorV2::Io {
            kind: error.kind(), raw_os_error: error.raw_os_error(),
        })?;
        Self::parse(bytes, std::process::id())
    }

    fn parse(bytes: Vec<u8>, expected_pid: u32) -> Result<Self, ProcessMemoryObservationErrorV2> {
        use ProcessMemoryObservationErrorV2::StatusShape;
        if bytes.len() > STATUS_LIMIT { return Err(StatusShape); }
        let text = std::str::from_utf8(&bytes).map_err(|_| StatusShape)?;
        let mut fields = [None; 3];
        for line in text.lines() {
            let Some((key, value)) = line.split_once(':') else { continue; };
            let index = match key { "Pid" => 0, "VmHWM" => 1, "VmRSS" => 2, _ => continue };
            if fields[index].is_some() { return Err(StatusShape); }
            let mut words = value.split_whitespace();
            let value = words.next().ok_or(StatusShape)?.parse::<u64>().map_err(|_| StatusShape)?;
            let value = if index == 0 {
                value
            } else {
                if words.next() != Some("kB") { return Err(StatusShape); }
                value.checked_mul(1_024).ok_or(StatusShape)?
            };
            if words.next().is_some() || value == 0 { return Err(StatusShape); }
            fields[index] = Some(value);
        }
        let [Some(pid), Some(peak), Some(resident)] = fields else { return Err(StatusShape); };
        if pid != u64::from(expected_pid) || resident > peak { return Err(StatusShape); }
        Ok(Self {
            pid: expected_pid, reported_peak_bytes: peak, reported_resident_bytes: resident,
            status_digest: Digest32::of_bytes(&bytes), raw_status: bytes.into_boxed_slice(),
        })
    }
}

/// Before/after are original process observations, including previous work and
/// concurrent threads. Their difference is deliberately not reported as fit use.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedTerminalProcessWorkV2 {
    budget: SharedTerminalProcessBudgetV2,
    before: Result<ProcessMemorySampleV2, ProcessMemoryObservationErrorV2>,
    after: Result<ProcessMemorySampleV2, ProcessMemoryObservationErrorV2>,
    memory_admission: Result<(), ProcessMemoryRefusalV2>,
    observed_elapsed: Duration,
}

impl SharedTerminalProcessWorkV2 {
    pub(super) fn finish(
        budget: SharedTerminalProcessBudgetV2,
        before: Result<ProcessMemorySampleV2, ProcessMemoryObservationErrorV2>,
        after: Result<ProcessMemorySampleV2, ProcessMemoryObservationErrorV2>,
        started: Instant,
    ) -> Self {
        let memory_admission = budget.admit(&before, &after);
        Self { budget, before, after, memory_admission, observed_elapsed: started.elapsed() }
    }

    pub fn basis(&self) -> &'static str { "linux-proc-self-status-reported-process-hwm.v2" }
    pub fn budget(&self) -> SharedTerminalProcessBudgetV2 { self.budget }
    pub fn before(&self) -> &Result<ProcessMemorySampleV2, ProcessMemoryObservationErrorV2> { &self.before }
    pub fn after(&self) -> &Result<ProcessMemorySampleV2, ProcessMemoryObservationErrorV2> { &self.after }
    pub fn memory_admission(&self) -> Result<(), ProcessMemoryRefusalV2> { self.memory_admission }
    /// Native dispatch through the final observation/control check; excludes
    /// queue wait, reply construction and later final owner-admission checking.
    pub fn observed_elapsed(&self) -> Duration { self.observed_elapsed }
}

#[derive(Debug, thiserror::Error)]
pub enum SharedTerminalProcessTrainingErrorV2 {
    #[error("original terminal fit or source validation: {0}")]
    Fit(SharedTerminalCellError),
    #[error("original native runtime error: {0}")]
    Runtime(Box<RuntimeError>),
    #[error("reported process memory refused: {0:?}")]
    Memory(ProcessMemoryRefusalV2),
    #[error("native owner admission changed after process-observed training")]
    AdmissionChanged,
}

/// Owner-produced attempt. Earlier fit/runtime errors retain priority over a
/// later memory refusal, whose independent result remains in process_work.
#[derive(Debug)]
pub struct SharedTerminalProcessTrainingAttemptV2 {
    outcome: Result<SharedTerminalCandidateV1, SharedTerminalProcessTrainingErrorV2>,
    fit_work: Option<TerminalCellFitWorkV1>,
    process_work: SharedTerminalProcessWorkV2,
}

impl SharedTerminalProcessTrainingAttemptV2 {
    pub fn outcome(&self) -> Result<&SharedTerminalCandidateV1, &SharedTerminalProcessTrainingErrorV2> {
        self.outcome.as_ref()
    }
    pub fn fit_work(&self) -> Option<&TerminalCellFitWorkV1> { self.fit_work.as_ref() }
    pub fn process_work(&self) -> &SharedTerminalProcessWorkV2 { &self.process_work }
    pub fn into_parts(self) -> (
        Result<SharedTerminalCandidateV1, SharedTerminalProcessTrainingErrorV2>,
        Option<TerminalCellFitWorkV1>, SharedTerminalProcessWorkV2,
    ) { (self.outcome, self.fit_work, self.process_work) }

    pub(super) fn reject_for_settlement(&mut self) {
        if self.outcome.is_ok() {
            self.outcome = Err(SharedTerminalProcessTrainingErrorV2::Runtime(Box::new(
                RuntimeError::Binding("durable training settlement unavailable"))));
        }
    }
    pub(super) fn reject_after_admission_change(&mut self) {
        if self.outcome.is_ok() {
            self.outcome = Err(SharedTerminalProcessTrainingErrorV2::AdmissionChanged);
        }
    }
}

/// Same real terminal data and source signatures as V1, with an explicitly new
/// resource basis. No artifact, working-memory number or credit approval input.
pub struct SharedTerminalProcessTrainingRequestV2 {
    pub policy_id: Sha256Digest,
    pub dataset: Box<DatasetSnapshotReceiptV3>,
    pub profile: TerminalCellProfileV1,
    pub source_bindings: Vec<SignedDecisionReplayBindingV1>,
    pub control: WorkControlV1,
    pub process_budget: SharedTerminalProcessBudgetV2,
}

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) async fn train_bound_process_observed_v2(
        &self,
        request: SharedTerminalProcessTrainingRequestV2,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Reply {
        let started = Instant::now();
        let SharedTerminalProcessTrainingRequestV2 {
            policy_id, dataset, profile, source_bindings, control, process_budget,
        } = request;
        let before = ProcessMemorySampleV2::observe();
        let before_admission = process_budget.admit(&before, &before);
        let (mut outcome, fit_work) = match before_admission {
            Err(error) => (Err(SharedTerminalProcessTrainingErrorV2::Memory(error)), None),
            Ok(()) => match self.train_bound_observed(Request::TrainBoundObserved {
                policy_id, dataset, profile, source_bindings, control: control.clone(),
            }, state, cancellation).await {
                Ok(Reply::TrainingAttempt(attempt)) => {
                    let (outcome, work) = attempt.into_parts();
                    (outcome.map_err(SharedTerminalProcessTrainingErrorV2::Fit), work)
                }
                Ok(_) => (Err(SharedTerminalProcessTrainingErrorV2::Runtime(Box::new(
                    RuntimeError::Binding("observed fit reply family"),
                ))), None),
                Err(error) => (Err(SharedTerminalProcessTrainingErrorV2::Runtime(Box::new(error))), None),
            },
        };
        let after = ProcessMemorySampleV2::observe();
        let memory_admission = process_budget.admit(&before, &after);
        if outcome.is_ok() {
            let check = fit_work.as_ref().and_then(TerminalCellFitWorkV1::required_units)
                .ok_or(SharedTerminalCellError::Binding("missing process-observed fit work"))
                .and_then(|units| control.checkpoint(units).map_err(SharedTerminalTrainingAttemptV1::control_error));
            if let Err(error) = check {
                outcome = Err(SharedTerminalProcessTrainingErrorV2::Fit(error));
            } else if let Err(error) = memory_admission {
                outcome = Err(SharedTerminalProcessTrainingErrorV2::Memory(error));
            }
        }
        Reply::ProcessTrainingAttemptV2(Box::new(SharedTerminalProcessTrainingAttemptV2 {
            outcome, fit_work,
            process_work: SharedTerminalProcessWorkV2 {
                budget: process_budget, before, after, memory_admission,
                observed_elapsed: started.elapsed(),
            },
        }))
    }
}

#[cfg(test)]
#[path = "shared_terminal_process_memory_tests.rs"]
mod tests;
