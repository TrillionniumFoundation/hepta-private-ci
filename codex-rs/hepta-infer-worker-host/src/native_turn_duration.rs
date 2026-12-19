//! Prospective, process-local host submission-to-terminal observations.
//!
//! This is neither a durable Segment nor a provider execution/billing clock.
//! Only the live owner can construct a measured value; replay has no live clock.

use std::time::Instant;

use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use super::CodexTurnBinding;
use super::NativeRunOutput;
use super::codex_request_digest;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeDurationUnknownReasonV1 {
    NotProspectivelyCaptured,
    NoCorrelatedTerminal,
    SourceMismatch,
    ClockWentBackwards,
    DurationOverflow,
}

/// A fact produced inside one live invocation, with no deserialization path.
/// Nanoseconds are the integer representation, not a precision guarantee.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeObservedDurationV1 {
    request_id: String,
    request_digest: Digest32,
    connection_id: u64,
    thread_id: String,
    turn_id: String,
    correlation_digest: Digest32,
    elapsed_nanos: u64,
}

impl NativeObservedDurationV1 {
    pub fn request_id(&self) -> &str {
        &self.request_id
    }
    pub fn request_digest(&self) -> Digest32 {
        self.request_digest
    }
    /// Process-local identity, not a cross-restart clock epoch.
    pub fn connection_id(&self) -> u64 {
        self.connection_id
    }
    pub fn correlation_digest(&self) -> Digest32 {
        self.correlation_digest
    }
    pub fn elapsed_nanos(&self) -> u64 {
        self.elapsed_nanos
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum NativeDurationObservationV1 {
    Observed(NativeObservedDurationV1),
    Unknown(NativeDurationUnknownReasonV1),
}

/// The original settled output and a separate live observation. A measured
/// interval never changes cancellation, owner loss, usage or success semantics.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeRunWithDurationV1 {
    output: NativeRunOutput,
    duration: NativeDurationObservationV1,
}

impl NativeRunWithDurationV1 {
    pub fn output(&self) -> &NativeRunOutput {
        &self.output
    }
    pub fn duration(&self) -> &NativeDurationObservationV1 {
        &self.duration
    }
    pub fn into_parts(self) -> (NativeRunOutput, NativeDurationObservationV1) {
        (self.output, self.duration)
    }
}

struct Started {
    at: Instant,
    request_id: String,
    request_digest: Digest32,
    connection_id: u64,
    thread_id: String,
}

enum CaptureState {
    Disabled,
    AwaitingSubmission,
    Started(Started),
    Finished(NativeDurationObservationV1),
}

/// Private to the original driver. Callers cannot supply a timestamp or epoch.
pub(super) struct NativeDurationCapture {
    state: CaptureState,
}

impl NativeDurationCapture {
    pub(super) fn disabled() -> Self {
        Self {
            state: CaptureState::Disabled,
        }
    }
    pub(super) fn enabled() -> Self {
        Self {
            state: CaptureState::AwaitingSubmission,
        }
    }

    /// Called after FinalUse entry, immediately before host submission begins.
    pub(super) fn submitted(
        &mut self,
        request_id: &str,
        intent: &CodexOperationIntent,
        connection_id: u64,
    ) {
        match self.state {
            CaptureState::Disabled | CaptureState::Finished(_) => return,
            CaptureState::Started(_) => {
                self.state = CaptureState::Finished(NativeDurationObservationV1::Unknown(
                    NativeDurationUnknownReasonV1::SourceMismatch,
                ));
                return;
            }
            CaptureState::AwaitingSubmission => {}
        }
        let Some(source) = intent.app_server_binding.as_ref().filter(|source| {
            source.connection_id == connection_id
                && source.client_user_message_id.as_str() == request_id
        }) else {
            self.state = CaptureState::Finished(NativeDurationObservationV1::Unknown(
                NativeDurationUnknownReasonV1::SourceMismatch,
            ));
            return;
        };
        self.state = CaptureState::Started(Started {
            at: Instant::now(),
            request_id: request_id.to_owned(),
            request_digest: codex_request_digest(intent),
            connection_id: source.connection_id,
            thread_id: intent.thread_id.to_string(),
        });
    }

    /// Called only after the original opaque event passed terminal correlation.
    pub(super) fn correlated_terminal(
        &mut self,
        binding: &CodexTurnBinding,
        event: &RemoteAppServerObservedEvent,
        output: &NativeRunOutput,
    ) {
        if !matches!(self.state, CaptureState::Started(_)) {
            return;
        }
        let ended = Instant::now();
        let CaptureState::Started(started) =
            std::mem::replace(&mut self.state, CaptureState::AwaitingSubmission)
        else {
            unreachable!("checked private capture state");
        };
        let correlation = output
            .codex_terminal_correlation_digest
            .as_deref()
            .and_then(|value| value.parse::<Digest32>().ok());
        let observation = if !output.terminal_observed
            || event.connection_id() != started.connection_id
            || codex_request_digest(&binding.intent) != started.request_digest
            || binding.intent.thread_id.as_str() != started.thread_id
            || output.thread_id != started.thread_id
            || output.turn_id != binding.turn_id.as_str()
            || correlation.is_none()
        {
            NativeDurationObservationV1::Unknown(NativeDurationUnknownReasonV1::SourceMismatch)
        } else {
            match elapsed_nanos(started.at, ended) {
                Ok(elapsed_nanos) => {
                    NativeDurationObservationV1::Observed(NativeObservedDurationV1 {
                        request_id: started.request_id,
                        request_digest: started.request_digest,
                        connection_id: started.connection_id,
                        thread_id: started.thread_id,
                        turn_id: output.turn_id.clone(),
                        correlation_digest: correlation.expect("checked correlation"),
                        elapsed_nanos,
                    })
                }
                Err(reason) => NativeDurationObservationV1::Unknown(reason),
            }
        };
        self.state = CaptureState::Finished(observation);
    }

    pub(super) fn finish(self, output: NativeRunOutput) -> NativeRunWithDurationV1 {
        let mut duration = match self.state {
            CaptureState::Disabled | CaptureState::AwaitingSubmission => {
                NativeDurationObservationV1::Unknown(
                    NativeDurationUnknownReasonV1::NotProspectivelyCaptured,
                )
            }
            CaptureState::Started(_) => NativeDurationObservationV1::Unknown(
                NativeDurationUnknownReasonV1::NoCorrelatedTerminal,
            ),
            CaptureState::Finished(value) => value,
        };
        if let NativeDurationObservationV1::Observed(value) = &duration
            && (!output.terminal_observed
                || output.thread_id != value.thread_id
                || output.turn_id != value.turn_id
                || output
                    .codex_terminal_correlation_digest
                    .as_deref()
                    .and_then(|text| text.parse::<Digest32>().ok())
                    != Some(value.correlation_digest))
        {
            duration =
                NativeDurationObservationV1::Unknown(NativeDurationUnknownReasonV1::SourceMismatch);
        }
        NativeRunWithDurationV1 { output, duration }
    }
}

fn elapsed_nanos(start: Instant, end: Instant) -> Result<u64, NativeDurationUnknownReasonV1> {
    let elapsed = end
        .checked_duration_since(start)
        .ok_or(NativeDurationUnknownReasonV1::ClockWentBackwards)?;
    duration_nanos(elapsed)
}

fn duration_nanos(elapsed: std::time::Duration) -> Result<u64, NativeDurationUnknownReasonV1> {
    u64::try_from(elapsed.as_nanos()).map_err(|_| NativeDurationUnknownReasonV1::DurationOverflow)
}

#[cfg(test)]
#[path = "native_turn_duration_tests.rs"]
mod tests;
