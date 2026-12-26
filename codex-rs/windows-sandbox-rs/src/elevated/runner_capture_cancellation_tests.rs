use super::super::test_support::pipe_pair;
use super::super::tests::blocked_fixture;
use super::RunnerProcessOwner;
use crate::ipc_framed::ExitPayload;
use crate::ipc_framed::FramedMessage;
use crate::ipc_framed::IPC_PROTOCOL_VERSION;
use crate::ipc_framed::Message;
use crate::ipc_framed::read_frame;
use crate::ipc_framed::write_frame;
use anyhow::Context;
use anyhow::Result;
use pretty_assertions::assert_eq;
use std::io::Write;
use std::os::windows::io::AsHandle;
use std::os::windows::io::AsRawHandle;
use std::sync::mpsc;
use std::time::Duration;
use std::time::Instant;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::WAIT_TIMEOUT;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

#[test]
fn capture_cancellation_requires_the_control_frame_and_the_same_native_exit() -> Result<()> {
    let mut child = blocked_fixture()?;
    let mut owner = RunnerProcessOwner::new(child.0.as_handle().try_clone_to_owned()?);
    owner.arm_timeout(Some(5_000))?;
    let (mut control_reader, control_writer) = pipe_pair()?;
    let (mut output_reader, mut output_writer) = pipe_pair()?;
    owner.retain_capture_control(control_writer)?;
    let broker = std::thread::spawn(move || -> Result<()> {
        let request = read_frame(&mut control_reader)?.context("termination control frame")?;
        assert_eq!(request.version, IPC_PROTOCOL_VERSION);
        assert!(matches!(request.message, Message::Terminate { .. }));
        // The real child is still blocked. This fixture's IPC report alone must
        // not satisfy the native terminal observer.
        write_frame(
            &mut output_writer,
            &FramedMessage {
                version: IPC_PROTOCOL_VERSION,
                message: Message::Exit {
                    payload: ExitPayload {
                        exit_code: 23,
                        timed_out: false,
                    },
                },
            },
        )
    });
    let frame = owner.read_capture_frame(&mut output_reader, || true);
    if frame.is_err() {
        drop(owner);
        drop(output_reader);
        broker
            .join()
            .map_err(|_| anyhow::anyhow!("broker fixture panicked"))??;
        return frame.map(|_| ());
    }
    let frame = frame?.context("exit frame")?;
    broker
        .join()
        .map_err(|_| anyhow::anyhow!("broker fixture panicked"))??;
    let Message::Exit { payload } = frame.message else {
        anyhow::bail!("expected the real fixture's exit frame");
    };
    assert_eq!(payload.exit_code, 23);
    assert!(!payload.timed_out);
    assert_eq!(
        unsafe {
            WaitForSingleObject(child.0.as_raw_handle() as HANDLE, /*dwmilliseconds*/ 0)
        },
        WAIT_TIMEOUT
    );
    let first_deadline = owner
        .process
        .observation_deadline
        .context("cancellation deadline")?;
    let (done_tx, done_rx) = mpsc::channel();
    let observer = std::thread::spawn(move || {
        let result = owner.wait_for_exit(payload.exit_code, || false);
        let _ = done_tx.send((result, owner.process.observation_deadline));
    });
    assert!(matches!(done_rx.try_recv(), Err(mpsc::TryRecvError::Empty)));
    child
        .0
        .stdin
        .take()
        .context("fixture stdin")?
        .write_all(b"release\n")?;
    let (result, final_deadline) = done_rx.recv_timeout(Duration::from_secs(/*secs*/ 5))?;
    observer
        .join()
        .map_err(|_| anyhow::anyhow!("native observer panicked"))?;
    result?;
    assert_eq!(final_deadline, Some(first_deadline));
    assert_eq!(child.0.wait()?.code(), Some(23));
    Ok(())
}

#[test]
fn capture_cancellation_without_exit_does_not_reset_the_original_budget() -> Result<()> {
    let child = blocked_fixture()?;
    let mut owner = RunnerProcessOwner::new(child.0.as_handle().try_clone_to_owned()?);
    owner.arm_timeout(Some(5_000))?;
    let original_deadline = Instant::now() + Duration::from_millis(/*millis*/ 100);
    owner.process.deadline = Some(original_deadline);
    let (mut control_reader, control_writer) = pipe_pair()?;
    let (mut output_reader, _output_writer) = pipe_pair()?;
    owner.retain_capture_control(control_writer)?;
    let error = owner
        .read_capture_frame(&mut output_reader, || true)
        .expect_err("a termination request is not an exit observation");
    assert_eq!(
        error
            .downcast_ref::<std::io::Error>()
            .map(std::io::Error::kind),
        Some(std::io::ErrorKind::TimedOut)
    );
    assert_eq!(owner.process.observation_deadline, Some(original_deadline));
    assert!(owner.process.native_exit_code.is_none());
    assert_eq!(
        unsafe {
            WaitForSingleObject(child.0.as_raw_handle() as HANDLE, /*dwmilliseconds*/ 0)
        },
        WAIT_TIMEOUT
    );
    drop(owner);
    let frame = read_frame(&mut control_reader)?.context("one original control frame")?;
    assert!(matches!(frame.message, Message::Terminate { .. }));
    assert!(read_frame(&mut control_reader)?.is_none());
    Ok(())
}
