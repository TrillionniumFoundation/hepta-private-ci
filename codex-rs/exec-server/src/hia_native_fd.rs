//! Borrowed-descriptor transfer through the admitted HIA component.

pub(crate) use codex_utils_hia_native::fd_transfer::write_all;

#[cfg(all(test, target_os = "linux", target_arch = "x86_64"))]
#[path = "hia_native_fd_tests.rs"]
mod tests;
