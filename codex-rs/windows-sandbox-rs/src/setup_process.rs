//! Keep an owned setup helper alive until its real terminal state is known.

use std::io;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::OwnedHandle;
use std::time::Duration;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::STILL_ACTIVE;
use windows_sys::Win32::Foundation::WAIT_FAILED;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::System::Threading::GetExitCodeProcess;
use windows_sys::Win32::System::Threading::INFINITE;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

pub(crate) struct SetupProcess {
    handle: OwnedHandle,
    terminal: bool,
}

impl SetupProcess {
    pub(crate) fn new(handle: OwnedHandle) -> Self {
        Self {
            handle,
            terminal: false,
        }
    }

    pub(crate) fn wait(&mut self) -> io::Result<u32> {
        self.wait_with(wait_process, exit_code, || {
            std::thread::sleep(Duration::from_millis(/*millis*/ 100))
        })
    }

    fn wait_with(
        &mut self,
        mut wait: impl FnMut(HANDLE) -> io::Result<()>,
        mut query: impl FnMut(HANDLE) -> io::Result<u32>,
        mut pause: impl FnMut(),
    ) -> io::Result<u32> {
        let handle = self.handle.as_raw_handle() as HANDLE;
        let mut first_error = None;
        loop {
            let signaled = match wait(handle) {
                Ok(()) => true,
                Err(error) => {
                    first_error.get_or_insert(error);
                    false
                }
            };
            let code = query(handle);
            if signaled || code.as_ref().is_ok_and(|code| *code != STILL_ACTIVE as u32) {
                self.terminal = true;
                return match first_error {
                    Some(error) => Err(error),
                    None => code,
                };
            }
            // A failed wait or an unreadable/still-active exit code does not
            // prove that NetUserSetInfo has stopped. Keep ownership and avoid
            // a busy loop; never release the account lease on an unknown helper.
            pause();
        }
    }
}

fn wait_process(handle: HANDLE) -> io::Result<()> {
    match unsafe { WaitForSingleObject(handle, INFINITE) } {
        WAIT_OBJECT_0 => Ok(()),
        WAIT_FAILED => Err(io::Error::last_os_error()),
        status => Err(io::Error::other(format!(
            "unexpected setup process wait: {status}"
        ))),
    }
}

fn exit_code(handle: HANDLE) -> io::Result<u32> {
    let mut code = 0;
    if unsafe { GetExitCodeProcess(handle, &mut code) } != 0 {
        Ok(code)
    } else {
        Err(io::Error::last_os_error())
    }
}

impl Drop for SetupProcess {
    fn drop(&mut self) {
        if !self.terminal {
            let _ = self.wait();
        }
    }
}

#[cfg(test)]
#[path = "setup_process_tests.rs"]
mod tests;
