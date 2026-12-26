//! Shared exact ancillary ownership checks for the inherited Session handoff.

use std::io;
use std::mem;
use std::os::fd::FromRawFd;
use std::os::fd::OwnedFd;
use std::os::fd::RawFd;

/// Adopt all received rights so rejecting a frame closes every owned descriptor.
///
/// # Safety
/// `message` must describe a completed recvmsg into a live, aligned, bounded
/// ancillary buffer. Its descriptor rights must not have been adopted already.
pub(crate) unsafe fn received_descriptors(message: &libc::msghdr) -> (Vec<OwnedFd>, bool) {
    let mut descriptors = Vec::new();
    let mut valid = true;
    // libc uses size_t or socklen_t for these lengths. Normalize them before
    // the existing checked arithmetic over the retained Rust buffer.
    #[cfg(target_env = "gnu")]
    let control_len = message.msg_controllen;
    #[cfg(not(target_env = "gnu"))]
    let control_len = message.msg_controllen as usize;
    // SAFETY: recvmsg initialized a kernel-bounded ancillary chain in the
    // aligned buffer retained by the caller throughout this traversal.
    let mut header = unsafe { libc::CMSG_FIRSTHDR(message) };
    while !header.is_null() {
        // SAFETY: CMSG iteration provides an in-bounds header, and CMSG_LEN(0)
        // gives its minimum length before payload arithmetic.
        let value = unsafe { &*header };
        #[cfg(target_env = "gnu")]
        let header_len = value.cmsg_len;
        #[cfg(not(target_env = "gnu"))]
        let header_len = value.cmsg_len as usize;
        let minimum = unsafe { libc::CMSG_LEN(0) } as usize;
        let offset = (header as usize).checked_sub(message.msg_control as usize);
        if header_len < minimum
            || offset
                .and_then(|offset| offset.checked_add(header_len))
                .is_none_or(|end| end > control_len)
        {
            valid = false;
            break;
        }
        let count_bytes = header_len - minimum;
        if value.cmsg_level == libc::SOL_SOCKET && value.cmsg_type == libc::SCM_RIGHTS {
            valid &= count_bytes.is_multiple_of(mem::size_of::<RawFd>());
            for index in 0..count_bytes / mem::size_of::<RawFd>() {
                // SAFETY: each complete descriptor lies within the ancillary
                // payload. Kernel-transferred descriptors have unique owned
                // numbers; adopting them immediately closes all on rejection.
                let descriptor = unsafe {
                    libc::CMSG_DATA(header)
                        .cast::<RawFd>()
                        .add(index)
                        .read_unaligned()
                };
                if descriptor < 0 {
                    valid = false;
                } else {
                    descriptors.push(unsafe { OwnedFd::from_raw_fd(descriptor) });
                }
            }
        } else {
            valid = false;
        }
        // SAFETY: same retained, bounded ancillary chain as above.
        header = unsafe { libc::CMSG_NXTHDR(message, header) };
    }
    (descriptors, valid)
}

pub(crate) fn require_socket(descriptor: RawFd, kind: libc::c_int) -> io::Result<()> {
    for (option, expected) in [(libc::SO_DOMAIN, libc::AF_UNIX), (libc::SO_TYPE, kind)] {
        let mut actual: libc::c_int = 0;
        let mut length = mem::size_of_val(&actual) as libc::socklen_t;
        // SAFETY: actual and its length are initialized writable values of the
        // exact size expected by these integer socket options.
        let result = unsafe {
            libc::getsockopt(
                descriptor,
                libc::SOL_SOCKET,
                option,
                (&mut actual as *mut libc::c_int).cast(),
                &mut length,
            )
        };
        if result != 0 {
            return Err(io::Error::last_os_error());
        }
        if length as usize != mem::size_of_val(&actual) || actual != expected {
            return Err(io::Error::new(
                io::ErrorKind::PermissionDenied,
                "Notes descriptor socket type mismatch",
            ));
        }
    }
    Ok(())
}
