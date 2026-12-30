use super::super::test_support::pipe_pair;
use super::CaptureControl;
use crate::ipc_framed::IPC_PROTOCOL_VERSION;
use crate::ipc_framed::Message;
use crate::ipc_framed::read_frame;
use anyhow::Context;
use anyhow::Result;
use pretty_assertions::assert_eq;
use std::io::Read;
use std::io::Write;
use std::os::windows::io::AsRawHandle;
use std::ptr;
use std::time::Duration;
use std::time::Instant;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::System::Pipes::PeekNamedPipe;

#[test]
fn capture_control_sends_one_original_frame_on_the_same_real_pipe() -> Result<()> {
    let (mut reader, writer) = pipe_pair()?;
    let mut control = CaptureControl::new(writer);
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 5);
    control.request(deadline)?;
    control.poll()?;
    let request = control.request.as_ref().context("termination request")?;
    assert_eq!(request.written, request.frame.len());
    let frame = read_frame(&mut reader)?.context("real control frame")?;
    assert_eq!(frame.version, IPC_PROTOCOL_VERSION);
    assert!(matches!(frame.message, Message::Terminate { .. }));
    for _ in 0..4 {
        control.poll()?;
    }
    let mut available = 0_u32;
    anyhow::ensure!(
        unsafe {
            PeekNamedPipe(
                reader.as_raw_handle() as HANDLE,
                ptr::null_mut(),
                /*nbuffersize*/ 0,
                ptr::null_mut(),
                &mut available,
                ptr::null_mut(),
            )
        } != 0,
        "observe the real control pipe"
    );
    assert_eq!(available, 0, "a completed request cannot be sent again");
    assert!(control.request(deadline).is_err());
    assert_eq!(
        control.request.as_ref().context("same request")?.deadline,
        deadline
    );
    Ok(())
}

#[test]
fn capture_control_full_pipe_expires_without_replaying_or_extending_the_budget() -> Result<()> {
    let (mut reader, writer) = pipe_pair()?;
    let mut control = CaptureControl::new(writer);
    let deadline = Instant::now() + Duration::from_millis(/*millis*/ 100);
    control.request(deadline)?;
    let filler = [b'x'; 4096];
    let mut filled = 0;
    loop {
        let written = control.pipe.write(&filler)?;
        if written == 0 {
            break;
        }
        filled += written;
        anyhow::ensure!(
            filled < 1024 * 1024,
            "native pipe never applied backpressure"
        );
    }
    assert!(filled > 0);
    control.poll()?;
    assert_eq!(
        control.request.as_ref().context("pending request")?.written,
        0
    );
    let error = loop {
        match control.poll() {
            Ok(()) => std::thread::sleep(Duration::from_millis(/*millis*/ 1)),
            Err(error) => break error,
        }
    };
    assert_eq!(error.kind(), std::io::ErrorKind::TimedOut);
    assert!(Instant::now() >= deadline);
    let request = control.request.as_ref().context("expired request")?;
    assert_eq!(request.deadline, deadline);
    assert_eq!(request.written, 0);
    drop(control);
    let mut actual = Vec::new();
    reader.read_to_end(&mut actual)?;
    assert_eq!(actual, vec![b'x'; filled]);
    Ok(())
}
