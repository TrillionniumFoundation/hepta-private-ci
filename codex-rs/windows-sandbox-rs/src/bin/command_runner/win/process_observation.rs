//! Facts from one borrowed process handle, never launch or resource-return authority.
use std::io;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::BorrowedHandle;
use windows_sys::Win32::Foundation::HANDLE;

#[derive(Debug, Eq, PartialEq)]
pub(super) enum ProcessObservation {
    Pending,
    Exited(u32),
}

/// The original caller retains its handle and supplies its existing wait budget.
/// Only a signalled process with a successful exit-code query proves root exit.
pub(super) fn observe_process(
    process: BorrowedHandle<'_>,
    timeout_ms: u32,
) -> io::Result<ProcessObservation> {
    let process = process.as_raw_handle() as HANDLE;
    match super::child_exit::wait_for_native_child(process, timeout_ms) {
        Ok(super::child_exit::NativeChildState::Pending) => Ok(ProcessObservation::Pending),
        Ok(super::child_exit::NativeChildState::Exited(code)) => {
            Ok(ProcessObservation::Exited(code as u32))
        }
        Err(error) => match error
            .root_cause()
            .downcast_ref::<io::Error>()
            .and_then(io::Error::raw_os_error)
        {
            Some(code) => Err(io::Error::from_raw_os_error(code)),
            None => Err(io::Error::other(error)),
        },
    }
}

#[cfg(test)]
#[path = "process_observation_tests.rs"]
mod tests;
