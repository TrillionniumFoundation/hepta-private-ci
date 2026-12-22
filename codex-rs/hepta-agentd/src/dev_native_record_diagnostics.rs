//! Static failure sites for the private development record path.
//!
//! These codes never contain a record, token, path, or underlying error.
//! OwnerBegin includes the original Current/Begin exchange and does not prove
//! whether Begin reached the owner. MemoryCall may fail before or after commit.
//! AfterMemoryReturn means the existing sealed Memory method returned success;
//! later receipt checks, response construction, or owner acknowledgement can fail.
//! No code authorizes a retry, resets Unknown, or proves an external execution.

use std::fmt;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum DevNativeRecordStage {
    BeforeBeginControlReady,
    BeforeBeginHostConfigured,
    BeforeBeginFrame,
    BeforeBeginClock,
    BeforeBeginPrepare,
    BeforeBeginHostState,
    BeforeBeginGeneration,
    OwnerBegin,
    AfterBeginAuthority,
    AfterBeginPendingAttach,
    BeforeMemoryBinding,
    BeforeMemoryAuthority,
    BeforeMemoryCutRead,
    BeforeMemoryCutMatch,
    BeforeMemoryInputEncoding,
    BeforeMemoryCapability,
    MemoryCall,
    AfterMemoryReturnReceiptValidation,
    AfterMemoryReturnReceiptBinding,
    AfterMemoryReturnCutRead,
    AfterMemoryReturnCutMatch,
    AfterMemoryReturnAuthority,
    AfterMemoryReturnGeneration,
    AfterMemoryReturnResponse,
    AfterMemoryReturnFrame,
    AfterMemoryReturnOwnerAck,
    AfterMemoryReturnPendingDetach,
}

impl DevNativeRecordStage {
    pub(crate) const fn public_stage_message(self) -> &'static str {
        match self {
            Self::BeforeBeginControlReady => "dev_native_record.stage.before_begin.control_ready",
            Self::BeforeBeginHostConfigured => {
                "dev_native_record.stage.before_begin.host_configured"
            }
            Self::BeforeBeginFrame => "dev_native_record.stage.before_begin.frame",
            Self::BeforeBeginClock => "dev_native_record.stage.before_begin.clock",
            Self::BeforeBeginPrepare => "dev_native_record.stage.before_begin.prepare",
            Self::BeforeBeginHostState => "dev_native_record.stage.before_begin.host_state",
            Self::BeforeBeginGeneration => "dev_native_record.stage.before_begin.generation",
            Self::OwnerBegin => "dev_native_record.stage.owner_begin",
            Self::AfterBeginAuthority => "dev_native_record.stage.after_begin.authority",
            Self::AfterBeginPendingAttach => "dev_native_record.stage.after_begin.pending_attach",
            Self::BeforeMemoryBinding => "dev_native_record.stage.before_memory.binding",
            Self::BeforeMemoryAuthority => "dev_native_record.stage.before_memory.authority",
            Self::BeforeMemoryCutRead => "dev_native_record.stage.before_memory.cut_read",
            Self::BeforeMemoryCutMatch => "dev_native_record.stage.before_memory.cut_match",
            Self::BeforeMemoryInputEncoding => {
                "dev_native_record.stage.before_memory.input_encoding"
            }
            Self::BeforeMemoryCapability => "dev_native_record.stage.before_memory.capability",
            Self::MemoryCall => "dev_native_record.stage.memory_call",
            Self::AfterMemoryReturnReceiptValidation => {
                "dev_native_record.stage.after_memory_return.receipt_validation"
            }
            Self::AfterMemoryReturnReceiptBinding => {
                "dev_native_record.stage.after_memory_return.receipt_binding"
            }
            Self::AfterMemoryReturnCutRead => {
                "dev_native_record.stage.after_memory_return.cut_read"
            }
            Self::AfterMemoryReturnCutMatch => {
                "dev_native_record.stage.after_memory_return.cut_match"
            }
            Self::AfterMemoryReturnAuthority => {
                "dev_native_record.stage.after_memory_return.authority"
            }
            Self::AfterMemoryReturnGeneration => {
                "dev_native_record.stage.after_memory_return.generation"
            }
            Self::AfterMemoryReturnResponse => {
                "dev_native_record.stage.after_memory_return.response"
            }
            Self::AfterMemoryReturnFrame => "dev_native_record.stage.after_memory_return.frame",
            Self::AfterMemoryReturnOwnerAck => {
                "dev_native_record.stage.after_memory_return.owner_ack"
            }
            Self::AfterMemoryReturnPendingDetach => {
                "dev_native_record.stage.after_memory_return.pending_detach"
            }
        }
    }

    pub(crate) fn from_public_stage_message(message: &str) -> Option<Self> {
        [
            Self::BeforeBeginControlReady,
            Self::BeforeBeginHostConfigured,
            Self::BeforeBeginFrame,
            Self::BeforeBeginClock,
            Self::BeforeBeginPrepare,
            Self::BeforeBeginHostState,
            Self::BeforeBeginGeneration,
            Self::OwnerBegin,
            Self::AfterBeginAuthority,
            Self::AfterBeginPendingAttach,
            Self::BeforeMemoryBinding,
            Self::BeforeMemoryAuthority,
            Self::BeforeMemoryCutRead,
            Self::BeforeMemoryCutMatch,
            Self::BeforeMemoryInputEncoding,
            Self::BeforeMemoryCapability,
            Self::MemoryCall,
            Self::AfterMemoryReturnReceiptValidation,
            Self::AfterMemoryReturnReceiptBinding,
            Self::AfterMemoryReturnCutRead,
            Self::AfterMemoryReturnCutMatch,
            Self::AfterMemoryReturnAuthority,
            Self::AfterMemoryReturnGeneration,
            Self::AfterMemoryReturnResponse,
            Self::AfterMemoryReturnFrame,
            Self::AfterMemoryReturnOwnerAck,
            Self::AfterMemoryReturnPendingDetach,
        ]
        .into_iter()
        .find(|stage| stage.public_stage_message() == message)
    }
}

impl fmt::Display for DevNativeRecordStage {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(self.public_stage_message())
    }
}

impl std::error::Error for DevNativeRecordStage {}
