use std::ffi::OsString;

use crate::native_memory_types::NativeMemoryModelConfigV1;

// Preserve the original asynchronous test interface and its complete case
// bodies. Both adapters invoke the same synchronous owned production path.
// They do not create a second worker, a detached task or another timeout.
pub(super) async fn execute(
    config: &NativeMemoryModelConfigV1,
    input: Vec<u8>,
    cancellation: &tokio_util::sync::CancellationToken,
    before_spawn: impl FnOnce() -> Result<(), String>,
) -> Result<Vec<u8>, String> {
    execute_with_environment(
        config,
        input,
        cancellation,
        std::env::vars_os(),
        before_spawn,
    )
    .await
}

async fn execute_with_environment(
    config: &NativeMemoryModelConfigV1,
    input: Vec<u8>,
    cancellation: &tokio_util::sync::CancellationToken,
    environment: impl IntoIterator<Item = (OsString, OsString)>,
    before_spawn: impl FnOnce() -> Result<(), String>,
) -> Result<Vec<u8>, String> {
    std::future::ready(
        super::execute_with_environment_owned(
            config,
            input,
            cancellation,
            environment,
            before_spawn,
        )
        .map_err(|error| error.message),
    )
    .await
}

#[cfg(unix)]
#[path = "native_memory_process_source16d_tests.rs"]
mod tests;

#[cfg(not(unix))]
#[path = "native_memory_process_platform_tests.rs"]
mod platform_tests;
