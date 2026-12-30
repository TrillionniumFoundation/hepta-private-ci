use std::io;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::ptr;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use windows_sys::Win32::Foundation::ERROR_BROKEN_PIPE;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Storage::FileSystem::ReadFile;
use windows_sys::Win32::System::Pipes::PeekNamedPipe;

/// Owns a single output reader. Pipe capture drains the bytes queued when it
/// observes root exit, even if a descendant keeps the write handle open.
/// ConPTY has no root-exit signal and continues reading until console closure.
pub(super) fn read_output<F>(
    handle: HANDLE,
    root_exited: Option<Arc<AtomicBool>>,
    mut on_chunk: F,
) -> std::thread::JoinHandle<io::Result<()>>
where
    F: FnMut(&[u8]) -> io::Result<()> + Send + 'static,
{
    std::thread::spawn(move || {
        let _handle = unsafe { OwnedHandle::from_raw_handle(handle as _) };
        let mut buffer = [0u8; 8192];
        let mut remaining_after_exit = None;
        loop {
            let read_limit = if let Some(root_exited) = root_exited.as_ref() {
                // Never enter a blocking read while the root is alive either:
                // it can exit while a descendant still owns the write handle.
                let stopped = root_exited.load(Ordering::Acquire);
                let mut available = 0;
                let peeked = unsafe {
                    PeekNamedPipe(
                        handle,
                        ptr::null_mut(),
                        0,
                        ptr::null_mut(),
                        &mut available,
                        ptr::null_mut(),
                    )
                };
                if peeked == 0 {
                    let error = io::Error::last_os_error();
                    return if error.raw_os_error() == Some(ERROR_BROKEN_PIPE as i32) {
                        Ok(())
                    } else {
                        Err(error)
                    };
                }
                if stopped && remaining_after_exit.is_none() {
                    // Fix this budget once. Later descendant output cannot
                    // extend completion indefinitely.
                    remaining_after_exit = Some(available);
                }
                if remaining_after_exit == Some(0) {
                    return Ok(());
                }
                if available == 0 {
                    std::thread::sleep(Duration::from_millis(5));
                    continue;
                }
                available
                    .min(remaining_after_exit.unwrap_or(u32::MAX))
                    .min(buffer.len() as u32)
            } else {
                buffer.len() as u32
            };
            let mut bytes_read = 0;
            let read = unsafe {
                ReadFile(
                    handle,
                    buffer.as_mut_ptr(),
                    read_limit,
                    &mut bytes_read,
                    ptr::null_mut(),
                )
            };
            if read == 0 {
                let error = io::Error::last_os_error();
                return if error.raw_os_error() == Some(ERROR_BROKEN_PIPE as i32) {
                    Ok(())
                } else {
                    Err(error)
                };
            }
            if bytes_read == 0 {
                return Ok(());
            }
            on_chunk(&buffer[..bytes_read as usize])?;
            if let Some(remaining) = remaining_after_exit.as_mut() {
                *remaining -= bytes_read;
            }
        }
    })
}

#[cfg(test)]
#[path = "output_tests.rs"]
mod tests;
