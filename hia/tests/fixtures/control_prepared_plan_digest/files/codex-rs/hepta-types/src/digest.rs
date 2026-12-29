use std::error::Error;
use std::fmt;
use std::io;
use std::io::Read;
use std::str::FromStr;

use sha2::Digest;
use sha2::Sha256;

/// A content digest whose display and parse forms are exactly 64 lowercase hex
/// characters.
#[derive(Clone, Copy, Eq, Hash, Ord, PartialEq, PartialOrd)]
pub struct Digest32([u8; 32]);

const DIGEST_BUFFER_BYTES: usize = 256;

/// Incremental SHA-256 for producers whose exact byte stream arrives in parts.
/// Uses a fixed buffer to batch small fragments; callers define framing and
/// bound their own inputs.
pub struct Digest32Builder {
    hasher: Sha256,
    buffer: [u8; DIGEST_BUFFER_BYTES],
    buffered: usize,
}

impl Default for Digest32Builder {
    fn default() -> Self {
        Self {
            hasher: Sha256::default(),
            buffer: [0; DIGEST_BUFFER_BYTES],
            buffered: 0,
        }
    }
}

impl Digest32Builder {
    pub fn update(&mut self, mut bytes: &[u8]) {
        if self.buffered != 0 {
            let take = bytes.len().min(DIGEST_BUFFER_BYTES - self.buffered);
            self.buffer[self.buffered..self.buffered + take].copy_from_slice(&bytes[..take]);
            self.buffered += take;
            bytes = &bytes[take..];
            if self.buffered != DIGEST_BUFFER_BYTES {
                return;
            }
            self.hasher.update(self.buffer.as_slice());
            self.buffered = 0;
        }
        if bytes.len() >= DIGEST_BUFFER_BYTES {
            let complete = bytes.len() - bytes.len() % DIGEST_BUFFER_BYTES;
            self.hasher.update(&bytes[..complete]);
            bytes = &bytes[complete..];
        }
        self.buffer[..bytes.len()].copy_from_slice(bytes);
        self.buffered = bytes.len();
    }

    pub fn finish(mut self) -> Digest32 {
        self.hasher.update(&self.buffer[..self.buffered]);
        Digest32::from_array(self.hasher.finalize().into())
    }
}

impl Digest32 {
    pub const ZERO: Self = Self([0; 32]);

    pub const fn from_array(bytes: [u8; 32]) -> Self {
        Self(bytes)
    }

    pub fn of_bytes(bytes: &[u8]) -> Self {
        let digest = Sha256::digest(bytes);
        let mut value = [0; 32];
        value.copy_from_slice(&digest);
        Self(value)
    }

    /// Hash an already-authorized reader with fixed scratch space. Read at
    /// most `maximum_bytes + 1` bytes; excess input and I/O errors never return
    /// a digest of a silently truncated prefix. No path is opened here.
    pub fn of_reader(mut reader: impl Read, maximum_bytes: u64) -> io::Result<Self> {
        let mut hasher = Digest32Builder::default();
        let mut buffer = [0_u8; 32 * 1024];
        let mut remaining = maximum_bytes;
        loop {
            let limit = remaining.saturating_add(1).min(buffer.len() as u64) as usize;
            let count = match reader.read(&mut buffer[..limit]) {
                Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
                result => result?,
            };
            if count == 0 {
                return Ok(hasher.finish());
            }
            if count as u64 > remaining {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidData,
                    "digest input limit",
                ));
            }
            remaining -= count as u64;
            hasher.update(&buffer[..count]);
        }
    }

    /// Hash several byte slices as one exact byte stream without concatenating
    /// them into a temporary allocation.
    pub fn of_parts(parts: &[&[u8]]) -> Self {
        let mut hasher = Digest32Builder::default();
        for part in parts {
            hasher.update(part);
        }
        hasher.finish()
    }

    pub const fn as_array(&self) -> &[u8; 32] {
        &self.0
    }

    pub const fn into_array(self) -> [u8; 32] {
        self.0
    }

    pub fn is_zero(self) -> bool {
        self == Self::ZERO
    }
}

impl fmt::Debug for Digest32 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_tuple("Digest32")
            .field(&self.to_string())
            .finish()
    }
}

impl fmt::Display for Digest32 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        for byte in self.0 {
            write!(formatter, "{byte:02x}")?;
        }
        Ok(())
    }
}

impl FromStr for Digest32 {
    type Err = DigestParseError;

    fn from_str(value: &str) -> Result<Self, Self::Err> {
        if value.len() != 64 {
            return Err(DigestParseError::Length(value.len()));
        }
        let bytes = value.as_bytes();
        let mut digest = [0; 32];
        for (index, output) in digest.iter_mut().enumerate() {
            let high =
                decode_hex(bytes[index * 2]).ok_or(DigestParseError::Character(index * 2))?;
            let low = decode_hex(bytes[index * 2 + 1])
                .ok_or(DigestParseError::Character(index * 2 + 1))?;
            *output = (high << 4) | low;
        }
        Ok(Self(digest))
    }
}

fn decode_hex(byte: u8) -> Option<u8> {
    match byte {
        b'0'..=b'9' => Some(byte - b'0'),
        b'a'..=b'f' => Some(byte - b'a' + 10),
        _ => None,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DigestParseError {
    Length(usize),
    Character(usize),
}

impl fmt::Display for DigestParseError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Length(length) => write!(formatter, "digest length must be 64, found {length}"),
            Self::Character(index) => write!(formatter, "invalid lowercase hex at byte {index}"),
        }
    }
}

impl Error for DigestParseError {}

#[cfg(test)]
#[path = "digest_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "digest_stream_tests.rs"]
mod stream_tests;
