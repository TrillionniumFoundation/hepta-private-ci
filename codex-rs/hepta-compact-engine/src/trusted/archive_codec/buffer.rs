//! Bounded archive input and output buffers.

use super::*;

impl Encoder {
    pub(crate) fn new(domain: &[u8]) -> Result<Self, WireError> {
        let mut result = Self { bytes: Vec::new() };
        result.put(domain)?;
        Ok(result)
    }

    pub(crate) fn put(&mut self, bytes: &[u8]) -> Result<(), WireError> {
        if self
            .bytes
            .len()
            .checked_add(bytes.len())
            .is_none_or(|n| n > MAX_ARCHIVE_BYTES)
        {
            return Err(WireError("archive byte limit"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(())
    }

    pub(crate) fn finish(self) -> Vec<u8> {
        self.bytes
    }
}

impl<'a> Decoder<'a> {
    pub(crate) fn new(bytes: &'a [u8], domain: &[u8]) -> Result<Self, WireError> {
        if bytes.len() > MAX_ARCHIVE_BYTES || !bytes.starts_with(domain) {
            return Err(WireError("archive domain or length"));
        }
        Ok(Self {
            bytes,
            offset: domain.len(),
        })
    }

    pub(super) fn take(&mut self, length: usize) -> Result<&'a [u8], WireError> {
        let end = self
            .offset
            .checked_add(length)
            .ok_or(WireError("archive length overflow"))?;
        let result = self
            .bytes
            .get(self.offset..end)
            .ok_or(WireError("truncated archive"))?;
        self.offset = end;
        Ok(result)
    }

    pub(crate) fn finish(self) -> Result<(), WireError> {
        if self.offset != self.bytes.len() {
            return Err(WireError("trailing archive bytes"));
        }
        Ok(())
    }
}
