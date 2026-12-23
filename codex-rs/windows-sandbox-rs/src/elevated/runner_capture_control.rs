use crate::ipc_framed::EmptyPayload;
use crate::ipc_framed::FramedMessage;
use crate::ipc_framed::IPC_PROTOCOL_VERSION;
use crate::ipc_framed::Message;
use std::fs::File;
use std::io;
use std::io::Write;
use std::os::windows::io::AsRawHandle;
use std::ptr;
use std::time::Instant;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::System::Pipes::PIPE_NOWAIT;
use windows_sys::Win32::System::Pipes::PIPE_READMODE_BYTE;
use windows_sys::Win32::System::Pipes::SetNamedPipeHandleState;

/// The capture owns this sole writer after SpawnRequest. Nonblocking synchronous
/// writes leave no helper thread or pending native I/O behind. A partial write
/// advances only by the actual count; neither polling nor Drop replays a prefix.
pub(super) struct CaptureControl {
    pipe: File,
    request: Option<TerminateRequest>,
}

struct TerminateRequest {
    deadline: Instant,
    frame: Vec<u8>,
    written: usize,
}

impl CaptureControl {
    pub(super) fn new(pipe: File) -> Self {
        Self {
            pipe,
            request: None,
        }
    }

    pub(super) fn requested(&self) -> bool {
        self.request.is_some()
    }

    pub(super) fn request(&mut self, deadline: Instant) -> io::Result<()> {
        if self.request.is_some() {
            return Err(io::Error::other("runner termination was already requested"));
        }
        check_deadline(deadline)?;
        let mut frame = Vec::new();
        crate::ipc_framed::write_frame(
            &mut frame,
            &FramedMessage {
                version: IPC_PROTOCOL_VERSION,
                message: Message::Terminate {
                    payload: EmptyPayload {},
                },
            },
        )
        .map_err(io::Error::other)?;
        self.request = Some(TerminateRequest {
            deadline,
            frame,
            written: 0,
        });
        // This is the existing connected outbound byte pipe, with no other
        // capture writer. PIPE_NOWAIT bounds each synchronous write; it does not
        // create an overlapped operation or change the runner's read handle.
        let mode = PIPE_NOWAIT | PIPE_READMODE_BYTE;
        let changed = unsafe {
            SetNamedPipeHandleState(
                self.pipe.as_raw_handle() as HANDLE,
                &mode,
                ptr::null(),
                ptr::null(),
            )
        };
        if changed == 0 {
            return Err(io::Error::last_os_error());
        }
        check_deadline(deadline)
    }

    pub(super) fn poll(&mut self) -> io::Result<()> {
        let Some(request) = &mut self.request else {
            return Ok(());
        };
        check_deadline(request.deadline)?;
        if request.written < request.frame.len() {
            // For a nonblocking byte pipe, a full buffer may yield Ok(0) or a
            // short successful write. Preserve the remaining suffix for the
            // next reader poll. An error is never retried as a complete frame.
            let written = self.pipe.write(&request.frame[request.written..])?;
            if written > request.frame.len() - request.written {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidData,
                    "runner control write exceeded the requested bytes",
                ));
            }
            request.written += written;
        }
        check_deadline(request.deadline)
    }
}

fn check_deadline(deadline: Instant) -> io::Result<()> {
    if Instant::now() >= deadline {
        Err(io::Error::new(
            io::ErrorKind::TimedOut,
            "runner termination was not observed within the original budget",
        ))
    } else {
        Ok(())
    }
}

#[cfg(test)]
#[path = "runner_capture_control_tests.rs"]
mod tests;
