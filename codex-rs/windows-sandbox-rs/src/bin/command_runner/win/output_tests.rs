use super::read_output;
use std::io;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::ptr;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Storage::FileSystem::WriteFile;
use windows_sys::Win32::System::Pipes::CreatePipe;

fn test_pipe() -> io::Result<(HANDLE, OwnedHandle)> {
    let mut reader = 0;
    let mut writer = 0;
    let created = unsafe { CreatePipe(&mut reader, &mut writer, ptr::null(), 65_536) };
    if created == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok((reader, unsafe { OwnedHandle::from_raw_handle(writer as _) }))
}

fn write_all(writer: &OwnedHandle, bytes: &[u8]) -> io::Result<()> {
    let mut offset = 0;
    while offset < bytes.len() {
        let mut written = 0;
        let result = unsafe {
            WriteFile(
                writer.as_raw_handle() as _,
                bytes[offset..].as_ptr(),
                (bytes.len() - offset) as u32,
                &mut written,
                ptr::null_mut(),
            )
        };
        if result == 0 {
            return Err(io::Error::last_os_error());
        }
        if written == 0 {
            return Err(io::ErrorKind::WriteZero.into());
        }
        offset += written as usize;
    }
    Ok(())
}

#[test]
fn drains_queued_output_without_waiting_for_inherited_writer_to_close() -> io::Result<()> {
    for length in [0, 20_003] {
        let (reader, writer) = test_pipe()?;
        let expected = (0..length)
            .map(|index| (index % 251) as u8)
            .collect::<Vec<_>>();
        write_all(&writer, &expected)?;
        let writer = Arc::new(writer);
        let descendant_writer = Arc::clone(&writer);
        let root_exited = Arc::new(AtomicBool::new(true));
        let (tx, rx) = mpsc::channel();
        let mut wrote_after_snapshot = false;
        let task = read_output(reader, Some(root_exited), move |bytes| {
            if !wrote_after_snapshot {
                // This arrives after the root-exit queue snapshot. It must
                // not extend the capture or replace already queued bytes.
                write_all(&descendant_writer, b"descendant-after-root-exit")?;
                wrote_after_snapshot = true;
            }
            tx.send(bytes.to_vec()).map_err(io::Error::other)
        });
        let mut actual = Vec::new();
        loop {
            match rx.recv_timeout(Duration::from_secs(2)) {
                Ok(bytes) => actual.extend(bytes),
                Err(mpsc::RecvTimeoutError::Disconnected) => break,
                Err(mpsc::RecvTimeoutError::Timeout) => {
                    panic!("reader waited for inherited writer")
                }
            }
        }
        task.join().expect("output reader panicked")?;
        assert_eq!(actual, expected);
        // The writer is deliberately still owned when the reader completes.
        drop(writer);
    }
    Ok(())
}

#[test]
fn idle_live_reader_observes_root_exit_and_preserves_final_bytes() -> io::Result<()> {
    let (reader, writer) = test_pipe()?;
    let root_exited = Arc::new(AtomicBool::new(false));
    let (tx, rx) = mpsc::channel();
    let task = read_output(reader, Some(Arc::clone(&root_exited)), move |bytes| {
        tx.send(bytes.to_vec()).map_err(io::Error::other)
    });
    write_all(&writer, b"before")?;
    let mut actual = rx
        .recv_timeout(Duration::from_secs(2))
        .expect("initial output");
    // No writer is closed: the live reader must remain able to observe exit.
    write_all(&writer, b"-after")?;
    root_exited.store(true, Ordering::Release);
    loop {
        match rx.recv_timeout(Duration::from_secs(2)) {
            Ok(bytes) => actual.extend(bytes),
            Err(mpsc::RecvTimeoutError::Disconnected) => break,
            Err(mpsc::RecvTimeoutError::Timeout) => panic!("idle reader did not observe root exit"),
        }
    }
    task.join().expect("output reader panicked")?;
    assert_eq!(actual, b"before-after");
    drop(writer);
    Ok(())
}
