//! Failure-only observations for the explicitly opted-in session CLI fixture.
//! The retained Windows handle observes the spawned process object, not a PID lookup.
#[cfg(windows)]
use std::io;
#[cfg(windows)]
use std::os::windows::io::AsHandle;
#[cfg(windows)]
use std::os::windows::io::AsRawHandle;
#[cfg(windows)]
use std::os::windows::io::OwnedHandle;
use std::process::Child;
#[cfg(windows)]
use std::process::ExitStatus;
use std::time::Instant;

pub(super) struct CliProcessObservation {
    process_id: u32,
    started: Instant,
    #[cfg(windows)]
    process_handle: io::Result<OwnedHandle>,
}

impl CliProcessObservation {
    pub(super) fn capture(child: &Child) -> Self {
        Self {
            process_id: child.id(),
            started: Instant::now(),
            #[cfg(windows)]
            process_handle: child.as_handle().try_clone_to_owned(),
        }
    }

    pub(super) fn report(&self, phase: u8) {
        let (state, exit_code, os_error) = self.process_state();
        eprintln!(
            "CLI_PROCESS phase={phase} pid={} elapsed_us={} process_state={state} process_exit={exit_code:?} observation_os_error={os_error:?}",
            self.process_id,
            self.started.elapsed().as_micros(),
        );
    }

    #[cfg(windows)]
    pub(super) fn report_termination(&self, result: &io::Result<ExitStatus>) {
        self.report(/*phase*/ 3);
        match result {
            Ok(status) => eprintln!(
                "CLI_TERMINATION pid={} exit_code={:?} success={}",
                self.process_id,
                status.code(),
                status.success(),
            ),
            Err(error) => eprintln!(
                "CLI_TERMINATION pid={} error_kind={:?} os_error={:?}",
                self.process_id,
                error.kind(),
                error.raw_os_error(),
            ),
        }
    }

    pub(super) fn report_drain(&self, outcome: u8) {
        self.report(/*phase*/ 4);
        eprintln!("CLI_OUTPUT_DRAIN pid={} outcome={outcome}", self.process_id,);
    }

    #[cfg(not(windows))]
    fn process_state(&self) -> (&'static str, Option<u32>, Option<i32>) {
        ("not_windows", None, None)
    }

    #[cfg(windows)]
    fn process_state(&self) -> (&'static str, Option<u32>, Option<i32>) {
        let handle = match &self.process_handle {
            Ok(handle) => handle,
            Err(error) => return ("handle_clone_error", None, error.raw_os_error()),
        };
        // SAFETY: this live OwnedHandle is a duplicate of the spawned Child's
        // process handle. A zero interval queries state without waiting.
        let wait = unsafe { wait_for_single_object(handle.as_raw_handle(), 0) };
        match wait {
            0 => {
                let mut exit_code = 0;
                // SAFETY: the retained process handle remains live, and the
                // output points to a valid u32 for the duration of this call.
                let success =
                    unsafe { get_exit_code_process(handle.as_raw_handle(), &raw mut exit_code) };
                if success == 0 {
                    (
                        "exit_query_error",
                        None,
                        io::Error::last_os_error().raw_os_error(),
                    )
                } else {
                    ("exited", Some(exit_code), None)
                }
            }
            258 => ("running_at_observation", None, None),
            u32::MAX => (
                "wait_error",
                None,
                io::Error::last_os_error().raw_os_error(),
            ),
            _ => ("unexpected_wait_result", None, None),
        }
    }
}

// Test-only declarations keep the fixture free of an additional crate/lockfile
// dependency. HANDLE is an opaque pointer, DWORD is u32, and BOOL is i32.
#[cfg(windows)]
#[link(name = "kernel32")]
unsafe extern "system" {
    #[link_name = "WaitForSingleObject"]
    fn wait_for_single_object(handle: *mut std::ffi::c_void, milliseconds: u32) -> u32;
    #[link_name = "GetExitCodeProcess"]
    fn get_exit_code_process(handle: *mut std::ffi::c_void, exit_code: *mut u32) -> i32;
}
