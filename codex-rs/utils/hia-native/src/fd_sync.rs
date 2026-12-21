//! Synchronous acknowledgement of an inherited file or directory descriptor.
use std::fs::File;
use std::io;
use std::os::fd::AsRawFd;

unsafe extern "C" {
    fn codex_hia_fd_sync(fd: i32) -> u32;
}

/// Waits for the kernel's full synchronization acknowledgement.
///
/// The file remains borrowed and open. HIA retries EINTR; every other syscall
/// error returns to the existing owner without a Rust fallback or replay.
pub fn sync_all(file: &File) -> io::Result<()> {
    // SAFETY: the shared borrow keeps the same descriptor alive throughout this
    // synchronous call. Native code neither closes it nor retains a reference.
    // The archive is admitted under the separate, closed fd-sync platform profile.
    match unsafe { codex_hia_fd_sync(file.as_raw_fd()) } {
        0 => Ok(()),
        error @ 1..=4095 => Err(io::Error::from_raw_os_error(error as i32)),
        _ => Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "HIA descriptor sync returned an invalid status",
        )),
    }
}
