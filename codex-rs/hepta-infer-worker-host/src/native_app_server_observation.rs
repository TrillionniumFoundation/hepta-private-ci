//! Exact-bound, cancellation-linearized App Server observations.
//!
//! Text assembly retains the current authoritative completion and metadata
//! budgets. This attempt owns no authorization or persistent journal.

use codex_app_server_client::RemoteAppServerObservedEvent;
use tokio::time::Instant;
use tokio_util::sync::CancellationToken;

use super::AgentOutput;
use super::CodexTurnBinding;
use super::LOCAL_CANCELLED;
use super::LOCAL_DEADLINE_ELAPSED;
use super::NativeBoundaryStatus;
use super::NativeRunOutput;
use super::classify_observation_failure;

pub(super) struct NativeTurnObservation {
    binding: CodexTurnBinding,
    messages: AgentOutput,
}

impl NativeTurnObservation {
    pub(super) fn new(binding: CodexTurnBinding) -> Self {
        Self {
            binding,
            messages: AgentOutput::default(),
        }
    }

    pub(super) fn binding(&self) -> &CodexTurnBinding {
        &self.binding
    }

    /// Local cancellation/deadline already observed at event selection wins
    /// over text publication, while authenticated usage/terminal facts remain.
    pub(super) fn observe_selected_event(
        &mut self,
        output: &mut NativeRunOutput,
        observed: &RemoteAppServerObservedEvent,
        deadline: Instant,
        cancellation: &CancellationToken,
    ) -> Result<bool, String> {
        if output.terminal_observed {
            return Ok(false);
        }
        let reason = if cancellation.is_cancelled() {
            Some(LOCAL_CANCELLED)
        } else if Instant::now() >= deadline {
            Some(LOCAL_DEADLINE_ELAPSED)
        } else {
            None
        };
        if let Some(reason) = reason {
            if output.boundary_status == NativeBoundaryStatus::Indeterminate {
                output.boundary_status = classify_observation_failure(reason);
            }
            if output.stop_reason.is_none() {
                output.stop_reason = Some(reason.to_string());
            }
            // Freeze text before reducing. An authenticated usage/terminal
            // event still records physical facts; invalid witnesses still fail.
            self.observe_event(output, observed)?;
            return Err(reason.to_string());
        }
        self.observe_event(output, observed)
    }

    pub(super) fn observe_event(
        &mut self,
        output: &mut NativeRunOutput,
        observed: &RemoteAppServerObservedEvent,
    ) -> Result<bool, String> {
        super::observe_event(output, &mut self.messages, observed, &self.binding)
    }
}
