//! Borrowed physical-terminal and capture facts from one live control owner.
//! This view is not a current permission, learning ACK, task score, or authority
//! to replay an effect. Optional Observer bytes remain untrusted claims.
use super::DurableInferenceControl;
use super::Error;
use super::capture::NativeCaptureRecordV1;
use super::native::NativeDispatch;
use super::native::NativeReservationState;
use super::native::NativeRunOutput;
use super::native::NativeRunRecord;
use super::native::NativeRunStatus;
use super::validate_identity;

/// Private fields prevent construction from caller-provided clones. Borrowed
/// references keep this same owner from advancing while the view is used.
#[derive(Debug, Eq, PartialEq)]
pub struct NativeTerminalReadV1<'a> {
    record: &'a NativeRunRecord,
    dispatch: &'a NativeDispatch,
    output: &'a NativeRunOutput,
    capture: Option<&'a NativeCaptureRecordV1>,
}

impl<'a> NativeTerminalReadV1<'a> {
    pub fn record(&self) -> &'a NativeRunRecord {
        self.record
    }
    pub fn dispatch(&self) -> &'a NativeDispatch {
        self.dispatch
    }
    pub fn output(&self) -> &'a NativeRunOutput {
        self.output
    }
    /// Absence proves neither non-submission nor permission to retry.
    pub fn capture(&self) -> Option<&'a NativeCaptureRecordV1> {
        self.capture
    }
}

impl DurableInferenceControl {
    /// Read one exact terminal from the original owner without append, reopen,
    /// dispatch, repair, authority refresh, or a task-success interpretation.
    /// The original capture reader rejects poison even without a capture, and
    /// verifies any capture against the complete current physical record.
    pub fn native_terminal_read(
        &self,
        request_id: &str,
    ) -> Result<NativeTerminalReadV1<'_>, Error> {
        let capture = self.native_capture_record(request_id)?;
        validate_identity(request_id, "native terminal read request")?;
        let record = self
            .native_record(request_id)
            .ok_or(Error::RequestNotFound)?;
        let output = record
            .observation
            .as_ref()
            .ok_or(Error::TerminalObservationMissing)?;
        let dispatch = record
            .dispatch
            .as_ref()
            .ok_or(Error::TerminalObservationMissing)?;
        if record.state != NativeReservationState::Released
            || !output.terminal_observed
            || output.status == NativeRunStatus::Indeterminate
        {
            return Err(Error::TerminalObservationMissing);
        }
        if record.request.request_id != request_id
            || record.request.model != output.model
            || dispatch.thread_id != output.thread_id
            || dispatch.model_provider != output.model_provider
            || record.turn_id.as_deref() != Some(output.turn_id.as_str())
        {
            return Err(Error::AssignmentMismatch);
        }
        Ok(NativeTerminalReadV1 {
            record,
            dispatch,
            output,
            capture,
        })
    }
}
