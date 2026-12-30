//! Maintained codec adapter for the original syntect 5.3 dump wire format.
//!
//! The upstream bincode 1 free functions use little-endian fixed-width integer
//! encoding. Keep that explicit legacy configuration for every dump operation;
//! changing to the maintained codec's standard configuration would break the
//! existing syntect, two-face and user-created dump bytes.

pub(super) type Result<T> =
    std::result::Result<T, Box<dyn std::error::Error + Send + Sync + 'static>>;

#[cfg(feature = "dump-create")]
struct DirectWriter<'a, W> {
    writer: &'a mut W,
    bytes_written: usize,
}

#[cfg(feature = "dump-create")]
impl<W: std::io::Write> bincode::enc::write::Writer for DirectWriter<'_, W> {
    fn write(&mut self, mut bytes: &[u8]) -> std::result::Result<(), bincode::error::EncodeError> {
        while !bytes.is_empty() {
            let count = match self.writer.write(bytes) {
                Ok(0) => {
                    return Err(bincode::error::EncodeError::Io {
                        inner: std::io::Error::new(
                            std::io::ErrorKind::WriteZero,
                            "failed to write whole buffer",
                        ),
                        index: self.bytes_written,
                    });
                }
                Ok(count) => count,
                Err(error) if error.kind() == std::io::ErrorKind::Interrupted => continue,
                Err(inner) => {
                    return Err(bincode::error::EncodeError::Io {
                        inner,
                        index: self.bytes_written,
                    });
                }
            };
            self.bytes_written = self.bytes_written.saturating_add(count);
            bytes = &bytes[count..];
        }
        Ok(())
    }
}

#[cfg(feature = "dump-create")]
pub(super) fn serialize_into<W: std::io::Write, T: serde::Serialize>(
    mut writer: W,
    value: &T,
) -> Result<()> {
    // Keep write_all's partial-write, Interrupted and WriteZero behavior without
    // a second buffered flush during Drop after a returned write error.
    let mut direct = DirectWriter {
        writer: &mut writer,
        bytes_written: 0,
    };
    bincode::serde::encode_into_writer(value, &mut direct, bincode::config::legacy())
        .map_err(Into::into)
}

#[cfg(feature = "dump-load")]
pub(super) fn deserialize_from<R: std::io::Read, T: serde::de::DeserializeOwned>(
    mut reader: R,
) -> Result<T> {
    bincode::serde::decode_from_std_read(&mut reader, bincode::config::legacy()).map_err(Into::into)
}

#[cfg(all(test, feature = "dump-create", feature = "dump-load"))]
#[path = "maintained_codec_tests.rs"]
mod tests;
