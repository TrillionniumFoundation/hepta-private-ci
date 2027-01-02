//! Windows positional reads restore the shared file cursor on both outcomes.
//! This independent test reader observes synchronous fixture handles;
//! production recovery uses explicit OVERLAPPED offsets on retained handles.

use std::fs::File;
use std::io;
use std::io::Seek;
use std::io::SeekFrom;
use std::os::windows::fs::FileExt;

pub(super) fn read_exact_from(file: &File, buffer: &mut [u8], mut offset: u64) -> io::Result<()> {
    let mut cursor = file;
    let original = cursor.stream_position()?;
    let read = (|| {
        let mut completed = 0;
        while completed < buffer.len() {
            match file.seek_read(&mut buffer[completed..], offset) {
                Ok(0) => {
                    return Err(io::Error::new(
                        io::ErrorKind::UnexpectedEof,
                        "retained recovery file ended during a bounded read",
                    ));
                }
                Ok(count) => {
                    offset = offset.checked_add(count as u64).ok_or_else(|| {
                        io::Error::new(io::ErrorKind::InvalidInput, "recovery read offset overflow")
                    })?;
                    completed += count;
                }
                Err(error) if error.kind() == io::ErrorKind::Interrupted => {}
                Err(error) => return Err(error),
            }
        }
        Ok(())
    })();
    // seek_read changes the Windows file cursor even with an explicit offset.
    // Restore it even after a short/error read, and propagate restoration errors.
    cursor.seek(SeekFrom::Start(original))?;
    read
}

#[cfg(test)]
pub(in crate::sqlite_recovery) fn read_exact_at(file: &File, bytes: &mut [u8]) -> io::Result<()> {
    read_exact_from(file, bytes, /*offset*/ 0)
}
