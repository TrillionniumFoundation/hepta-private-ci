use std::io;

// Control requests are complete newline-delimited frames before this optional
// half-close. Darwin may report NotConnected after the peer replies and closes.
// The caller must still read and validate the complete bounded response.
pub(crate) fn finish_write_shutdown(result: io::Result<()>) -> io::Result<()> {
    match result {
        Err(error) if error.kind() == io::ErrorKind::NotConnected => Ok(()),
        result => result,
    }
}

#[cfg(all(test, unix))]
#[path = "control_io_tests.rs"]
mod tests;
