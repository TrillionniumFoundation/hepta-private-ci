use super::checked_identity;
use pretty_assertions::assert_eq;
use std::io;

#[test]
fn non_unique_file_ids_are_errors_instead_of_equal_identities() {
    for identifier in [[0; 16], [u8::MAX; 16]] {
        for volume_serial_number in [0, 1 << 40, u64::MAX] {
            assert_eq!(
                checked_identity(volume_serial_number, identifier).map_err(|error| error.kind()),
                Err(io::ErrorKind::Unsupported)
            );
        }
    }
}

#[test]
fn usable_identifiers_preserve_every_identifier_and_volume_bit() -> io::Result<()> {
    for fill in [0, u8::MAX] {
        for index in 0..16 {
            let mut identifier = [fill; 16];
            identifier[index] ^= 1;
            for volume_serial_number in [0, 1 << 40, u64::MAX] {
                assert_eq!(
                    checked_identity(volume_serial_number, identifier)?,
                    (volume_serial_number, identifier)
                );
            }
        }
    }
    Ok(())
}
