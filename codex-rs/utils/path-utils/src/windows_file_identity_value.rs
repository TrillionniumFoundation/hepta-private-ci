//! Validate the identity value returned by a Windows file-handle query.

use std::io;

pub(super) fn checked_identity(
    volume_serial_number: u64,
    identifier: [u8; 16],
) -> io::Result<(u64, [u8; 16])> {
    // MS-FSCC 2.1.10 reserves zero for unsupported IDs and all ones for
    // non-unique IDs. Matching sentinels cannot establish object identity.
    // https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fscc/98860416-1caf-4c80-a9ab-8d61e1ccf5a5
    if identifier == [0; 16] || identifier == [u8::MAX; 16] {
        return Err(io::Error::new(
            io::ErrorKind::Unsupported,
            "Windows filesystem did not provide a unique 128-bit file ID",
        ));
    }
    Ok((volume_serial_number, identifier))
}

#[cfg(test)]
#[path = "windows_file_identity_value_tests.rs"]
mod tests;
