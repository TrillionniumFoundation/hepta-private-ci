//! Bounded, fresh local process invocation; no retries or model persistence.
//!
//! Explicit original process environment and group-cleanup policy.
//!
//! This selects process mechanics only. The actual model keeps all current
//! owner checks, admitted receipts and typed uncertain-terminal propagation.

use std::ffi::OsString;

use crate::native_memory_types::NativeMemoryModelConfigV1;

use super::NativeMemoryProcessError;
#[cfg(not(unix))]
use super::NativeMemoryProcessTerminal;

pub(super) fn execute_owned(
    config: &NativeMemoryModelConfigV1,
    input: Vec<u8>,
    cancellation: &tokio_util::sync::CancellationToken,
    before_spawn: impl FnOnce() -> Result<(), String>,
) -> Result<Vec<u8>, NativeMemoryProcessError> {
    execute_with_environment_owned(
        config,
        input,
        cancellation,
        std::env::vars_os(),
        before_spawn,
    )
}

fn execute_with_environment_owned(
    config: &NativeMemoryModelConfigV1,
    input: Vec<u8>,
    cancellation: &tokio_util::sync::CancellationToken,
    environment: impl IntoIterator<Item = (OsString, OsString)>,
    before_spawn: impl FnOnce() -> Result<(), String>,
) -> Result<Vec<u8>, NativeMemoryProcessError> {
    #[cfg(unix)]
    {
        super::unix::source16d::execute_owned(
            config,
            input,
            cancellation,
            environment,
            before_spawn,
        )
    }
    #[cfg(not(unix))]
    {
        let _ = (config, input, cancellation, environment, before_spawn);
        Err(NativeMemoryProcessError {
            message: "native worker process-group ownership is unavailable on this platform"
                .to_string(),
            terminal: NativeMemoryProcessTerminal::NotStarted,
        })
    }
}

#[cfg(test)]
#[path = "native_memory_process_source16d_test_api.rs"]
mod original_test_api;
