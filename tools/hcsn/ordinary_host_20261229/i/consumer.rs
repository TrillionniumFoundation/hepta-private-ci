//! Optional in-process diagnostic sink. No persistence, scoring or retry.
//! Receivers see status only. Keep the durable journal as the source of truth.
use std::num::NonZeroUsize;
use std::sync::mpsc::{self, Receiver, SyncSender, TrySendError};

use codex_hepta_agentd::{
    AgentdArg0PathsV1, AgentdConfig, AgentdError, NativeAppendDispositionV1,
    NativeObserverTerminalityV1,
};
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::{
    NativeAppendStageV1, NativeAppendTraceV1, NativeBoundaryStatus, NativeDurableCaptureV1,
    NativeOwnerAuthority, NativeRunStatus, OrdinaryNativeReportV1, OrdinaryNativeWorkerV1,
};

pub enum CaptureClass {
    DriverOrHandoffError,
    NoAttempt,
    ConfigurationMissing,
    JournalUnavailable,
    AwaitingObserver,
    SignedIntentStored,
    KnownCommit,
    HistoricalOutcomeReceipt,
    NoReceiptObserved,
}

pub struct Physical {
    pub status: NativeRunStatus,
    pub boundary: NativeBoundaryStatus,
    pub terminal_observed: bool,
    pub owner: NativeOwnerAuthority,
}

pub struct NewRecord {
    pub watermark: NativeObserverTerminalityV1,
    pub is_correction: bool,
}

pub struct LocalStatus {
    pub physical: Option<Physical>,
    pub capture: CaptureClass,
    pub stage: NativeAppendStageV1,
    pub disposition: Option<NativeAppendDispositionV1>,
    pub new_record: Option<NewRecord>,
}

fn summarize(report: OrdinaryNativeReportV1, trace: NativeAppendTraceV1) -> LocalStatus {
    use CaptureClass as C;
    use NativeDurableCaptureV1 as D;
    let (physical, capture) = match report.result {
        Err(_) => (None, C::DriverOrHandoffError),
        Ok(value) => {
            let capture = match value.capture {
                D::NoAttempt { .. } => C::NoAttempt,
                D::ConfigurationMissing => C::ConfigurationMissing,
                D::JournalUnavailable { .. } => C::JournalUnavailable,
                D::Pending { .. } => C::AwaitingObserver,
                D::SignedIntentStored { .. } => C::SignedIntentStored,
                D::KnownCommit { .. } => C::KnownCommit,
                D::HistoricalOutcomeReceipt { .. } => C::HistoricalOutcomeReceipt,
                D::NoReceiptObserved { .. } => C::NoReceiptObserved,
            };
            let output = value.output;
            (Some(Physical {
                status: output.status,
                boundary: output.boundary_status,
                terminal_observed: output.terminal_observed,
                owner: output.owner_authority,
            }), capture)
        }
    };
    LocalStatus {
        physical,
        capture,
        stage: trace.stage(),
        disposition: trace.disposition(),
        new_record: trace.observation().map(|observed| NewRecord {
            watermark: observed.terminality,
            is_correction: observed.correction_predecessor.is_some(),
        }),
    }
}

/// One consuming owner. A reader must drain the bounded channel concurrently.
pub struct StatusSink(SyncSender<LocalStatus>);

impl StatusSink {
    pub fn channel(capacity: NonZeroUsize) -> (Self, Receiver<LocalStatus>) {
        let (tx, rx) = mpsc::sync_channel(capacity.get());
        (Self(tx), rx)
    }

    /// An authorized deployment must bind the worker and supply its original
    /// Agentd configuration and sole journal owner before this call.
    pub async fn serve(
        self,
        worker: OrdinaryNativeWorkerV1,
        agentd: AgentdConfig,
        paths: AgentdArg0PathsV1,
        control: DurableInferenceControl,
    ) -> Result<(), AgentdError> {
        worker.serve_detailed(agentd, paths, control, move |report, trace| {
            match self.0.try_send(summarize(report, trace)) {
                Ok(()) => Ok(()),
                Err(TrySendError::Full(_)) => Err(AgentdError::Protocol(
                    "ordinary status queue full".into(),
                )),
                Err(TrySendError::Disconnected(_)) => Err(AgentdError::Protocol(
                    "ordinary status reader unavailable".into(),
                )),
            }
        }).await
    }
}
