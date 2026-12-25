//! Failure-only control diagnostics. No request content or authority enters this state.

use std::future::Future;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU8;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Instant;

use crate::AgentdError;

tokio::task_local! {
    static OBSERVATION: Arc<ConnectionObservation>;
}

#[derive(Clone, Copy)]
#[repr(u8)]
pub(crate) enum ControlPhase {
    ReadFrame,
    DecodeFrame,
    GenerationBefore,
    Dispatch,
    CognitiveRead,
    CognitiveRevalidate,
    GenerationAfter,
    EncodeResponse,
    WriteResponse,
    Shutdown,
}

pub(super) struct ConnectionObservation {
    started: Instant,
    phase: AtomicU8,
    phase_started_ms: AtomicU64,
    timed_out: AtomicBool,
}

impl Default for ConnectionObservation {
    fn default() -> Self {
        Self {
            started: Instant::now(),
            phase: AtomicU8::new(ControlPhase::ReadFrame as u8),
            phase_started_ms: AtomicU64::default(),
            timed_out: AtomicBool::default(),
        }
    }
}

impl ConnectionObservation {
    pub(super) fn timed_out(&self) -> bool {
        self.timed_out.load(Ordering::Relaxed)
    }

    fn record(&self, phase: ControlPhase) {
        let elapsed = self.elapsed_ms();
        self.phase_started_ms.store(elapsed, Ordering::Relaxed);
        self.phase.store(phase as u8, Ordering::Relaxed);
    }

    fn elapsed_ms(&self) -> u64 {
        u64::try_from(self.started.elapsed().as_millis()).unwrap_or(u64::MAX)
    }

    pub(super) fn failure(&self, outcome: &'static str) -> String {
        let elapsed_ms = self.elapsed_ms();
        let phase_elapsed_ms =
            elapsed_ms.saturating_sub(self.phase_started_ms.load(Ordering::Relaxed));
        let phase = match self.phase.load(Ordering::Relaxed) {
            value if value == ControlPhase::ReadFrame as u8 => "read_frame",
            value if value == ControlPhase::DecodeFrame as u8 => "decode_frame",
            value if value == ControlPhase::GenerationBefore as u8 => "generation_before",
            value if value == ControlPhase::Dispatch as u8 => "dispatch",
            value if value == ControlPhase::CognitiveRead as u8 => "cognitive_read",
            value if value == ControlPhase::CognitiveRevalidate as u8 => "cognitive_revalidate",
            value if value == ControlPhase::GenerationAfter as u8 => "generation_after",
            value if value == ControlPhase::EncodeResponse as u8 => "encode_response",
            value if value == ControlPhase::WriteResponse as u8 => "write_response",
            value if value == ControlPhase::Shutdown as u8 => "shutdown",
            _ => "unknown",
        };
        format!(
            "agentd control failure: outcome={outcome} phase={phase} \
             elapsed_ms={elapsed_ms} phase_elapsed_ms={phase_elapsed_ms}"
        )
    }
}

pub(super) async fn observe<F: Future>(
    observation: Arc<ConnectionObservation>,
    future: F,
) -> F::Output {
    OBSERVATION.scope(observation, future).await
}

pub(crate) fn record_phase(phase: ControlPhase) {
    // Direct in-process callers have no socket observation. This is diagnostic
    // state only; it neither grants authority nor changes their dispatch.
    let _ = OBSERVATION.try_with(|observation| observation.record(phase));
}

pub(super) fn record_timeout() {
    // Phase-local transport deadlines retain the same timeout classification
    // after Circuit completion stops using a whole-connection timer.
    let _ = OBSERVATION.try_with(|observation| {
        observation.timed_out.store(true, Ordering::Relaxed);
    });
}

pub(super) fn handler_error_class(error: &AgentdError) -> &'static str {
    match error {
        AgentdError::Invalid(_) => "invalid",
        AgentdError::GenerationFenced(_) => "generation_fenced",
        AgentdError::CognitiveWriteRuntimeUnavailable => "cognitive_unavailable",
        AgentdError::Protocol(_) => "protocol",
        AgentdError::Compaction(_) | AgentdError::CompactionSourceUse(_) => "compaction",
        AgentdError::IntuitionPolicy(_) => "intuition_policy",
        AgentdError::Overloaded { .. } => "overloaded",
        AgentdError::Fleet(_) => "fleet",
        AgentdError::Automation(_) => "automation",
        AgentdError::Io(_) => "io",
        AgentdError::Json(_) => "json",
        AgentdError::ProductionWriter(_) => "production_writer",
        AgentdError::ProductionCognitiveMutation(_) => "production_cognitive",
        AgentdError::CognitiveStore(_) => "cognitive_store",
    }
}

#[cfg(test)]
#[path = "control_diagnostics_tests.rs"]
mod tests;
