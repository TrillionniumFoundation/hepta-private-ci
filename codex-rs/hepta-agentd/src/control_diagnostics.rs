//! Failure-only control observations. Request content and authority are never retained.
//! Owner entry and internal generation failure control joined-handler failure retention.

use std::future::Future;
use std::sync::Arc;
use std::sync::atomic::AtomicU8;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Instant;

use crate::AgentdError;
use crate::AgentdMethod;

const REQUEST_UNDECODED: u8 = 0;
const SNAPSHOT_METHOD: u8 = 1;
const OWNER_PENDING: u8 = 2;
const OWNER_ENTERED: u8 = 3;
const GENERATION_FAILED: u8 = 4;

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
    dispatch: AtomicU8,
}

impl Default for ConnectionObservation {
    fn default() -> Self {
        Self {
            started: Instant::now(),
            phase: AtomicU8::new(ControlPhase::ReadFrame as u8),
            phase_started_ms: AtomicU64::default(),
            dispatch: AtomicU8::new(REQUEST_UNDECODED),
        }
    }
}

impl ConnectionObservation {
    fn record(&self, phase: ControlPhase) {
        if matches!(phase, ControlPhase::Dispatch) {
            // Non-snapshot methods cross their owner boundary here. Generation
            // reconciliation can already have entered an owner change or failed;
            // this later phase must never erase that stronger observation.
            let _ = self.dispatch.compare_exchange(
                OWNER_PENDING,
                OWNER_ENTERED,
                Ordering::Relaxed,
                Ordering::Relaxed,
            );
        }
        let elapsed = self.elapsed_ms();
        self.phase_started_ms.store(elapsed, Ordering::Relaxed);
        self.phase.store(phase as u8, Ordering::Relaxed);
    }

    fn request(&self, method: &AgentdMethod) {
        // These exact dispatch branches return local observations, but their
        // preceding generation refresh can still mutate owner state. That real
        // boundary is recorded separately. Other/future methods stay owner-bound.
        // This is not authorization, admission, or proof of effect absence.
        let next = if matches!(
            method,
            AgentdMethod::Capabilities
                | AgentdMethod::Health
                | AgentdMethod::Lifecycle
                | AgentdMethod::Readiness
                | AgentdMethod::SessionIngress
                | AgentdMethod::Events { .. }
        ) {
            SNAPSHOT_METHOD
        } else {
            OWNER_PENDING
        };
        // One bounded frame per connection. Do not let a later observation
        // overwrite an entered owner boundary, even if a caller is changed.
        let _ = self.dispatch.compare_exchange(
            REQUEST_UNDECODED,
            next,
            Ordering::Relaxed,
            Ordering::Relaxed,
        );
    }

    fn owner_entry(&self) {
        self.dispatch.fetch_max(OWNER_ENTERED, Ordering::Relaxed);
    }

    fn generation_failure(&self) {
        self.dispatch
            .fetch_max(GENERATION_FAILED, Ordering::Relaxed);
    }

    fn generation_failed(&self) -> bool {
        self.dispatch.load(Ordering::Relaxed) == GENERATION_FAILED
    }

    pub(super) fn retain_join_failure(&self) -> bool {
        self.dispatch.load(Ordering::Relaxed) >= OWNER_ENTERED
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

pub(super) fn record_request(method: &AgentdMethod) {
    let _ = OBSERVATION.try_with(|observation| observation.request(method));
}

pub(crate) fn record_owner_entry() {
    let _ = OBSERVATION.try_with(|observation| observation.owner_entry());
}

pub(crate) fn record_generation_failure() {
    let _ = OBSERVATION.try_with(|observation| observation.generation_failure());
}

pub(super) fn generation_failed() -> bool {
    OBSERVATION
        .try_with(|observation| observation.generation_failed())
        .unwrap_or(false)
}

pub(crate) fn record_phase(phase: ControlPhase) {
    // Direct in-process callers have no socket observation. This does not grant
    // authority, change owner dispatch, or create a drain/effect receipt.
    let _ = OBSERVATION.try_with(|observation| observation.record(phase));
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
