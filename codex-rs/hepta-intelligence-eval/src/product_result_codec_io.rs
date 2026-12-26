//! Bounded owner-local result bytes. This grammar authenticates no producer.

use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

pub(crate) const MAX_RESULT_BYTES: usize = 16 * 1024 * 1024;

/// Independent caps; `max_bytes` bounds encoded bytes, not process RSS.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct ResultCodecLimitsV1 {
    pub(crate) max_bytes: usize,
    pub(crate) metrics: usize,
    pub(crate) evaluation_rows: usize,
    pub(crate) snapshot_ids: usize,
    pub(crate) future_window_ids: usize,
}

impl ResultCodecLimitsV1 {
    pub(crate) fn validate(self) -> Result<(), ResultCodecErrorV1> {
        if !(1..=MAX_RESULT_BYTES).contains(&self.max_bytes)
            || !(1..=128).contains(&self.metrics)
            || !(1..=16_384).contains(&self.evaluation_rows)
            || u64::try_from(self.snapshot_ids).is_err()
            || u64::try_from(self.future_window_ids).is_err()
        {
            return Err(ResultCodecErrorV1::InvalidLimits);
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum ResultCodecErrorV1 {
    InvalidLimits,
    Capacity,
    Encoding,
    Allocation,
    Integrity(&'static str),
}

impl fmt::Display for ResultCodecErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for ResultCodecErrorV1 {}

pub(crate) struct Writer {
    bytes: Option<Vec<u8>>,
    length: usize,
    limit: usize,
}

impl Writer {
    pub(crate) fn measure(limit: usize) -> Self {
        Self {
            bytes: None,
            length: 0,
            limit,
        }
    }

    pub(crate) fn reserve(length: usize) -> Result<Self, ResultCodecErrorV1> {
        if length > MAX_RESULT_BYTES {
            return Err(ResultCodecErrorV1::Capacity);
        }
        let mut bytes = Vec::new();
        bytes
            .try_reserve_exact(length)
            .map_err(|_| ResultCodecErrorV1::Allocation)?;
        Ok(Self {
            bytes: Some(bytes),
            length: 0,
            limit: length,
        })
    }

    pub(crate) fn is_measuring(&self) -> bool {
        self.bytes.is_none()
    }

    pub(crate) fn len(&self) -> usize {
        self.length
    }

    pub(crate) fn put(&mut self, bytes: &[u8]) -> Result<(), ResultCodecErrorV1> {
        let length = self
            .length
            .checked_add(bytes.len())
            .filter(|length| *length <= self.limit)
            .ok_or(ResultCodecErrorV1::Capacity)?;
        if let Some(output) = &mut self.bytes {
            output.extend_from_slice(bytes);
        }
        self.length = length;
        Ok(())
    }

    /// The existing frozen-plan encoder allocates only in the second pass.
    pub(crate) fn measure_opaque(&mut self, length: usize) -> Result<(), ResultCodecErrorV1> {
        if !self.is_measuring() {
            return Err(ResultCodecErrorV1::Encoding);
        }
        self.length = self
            .length
            .checked_add(length)
            .filter(|length| *length <= self.limit)
            .ok_or(ResultCodecErrorV1::Capacity)?;
        Ok(())
    }

    pub(crate) fn byte(&mut self, value: u8) -> Result<(), ResultCodecErrorV1> {
        self.put(&[value])
    }

    pub(crate) fn u64(&mut self, value: u64) -> Result<(), ResultCodecErrorV1> {
        self.put(&value.to_be_bytes())
    }

    pub(crate) fn digest(&mut self, value: Digest32) -> Result<(), ResultCodecErrorV1> {
        self.put(value.as_array())
    }

    pub(crate) fn fixed(&mut self, value: FixedQ32) -> Result<(), ResultCodecErrorV1> {
        self.put(&value.raw().to_be_bytes())
    }

    pub(crate) fn authority(&mut self, value: AuthorityPosture) -> Result<(), ResultCodecErrorV1> {
        if value.grants_any() {
            return Err(ResultCodecErrorV1::Encoding);
        }
        self.byte(/*value*/ 0)
    }

    pub(crate) fn id(&mut self, value: &StableId) -> Result<(), ResultCodecErrorV1> {
        let bytes = value.as_str().as_bytes();
        let length = u16::try_from(bytes.len()).map_err(|_| ResultCodecErrorV1::Encoding)?;
        self.put(&length.to_be_bytes())?;
        self.put(bytes)
    }

    pub(crate) fn usize(&mut self, value: usize, maximum: usize) -> Result<(), ResultCodecErrorV1> {
        if value > maximum {
            return Err(ResultCodecErrorV1::Capacity);
        }
        self.u64(u64::try_from(value).map_err(|_| ResultCodecErrorV1::Capacity)?)
    }

    pub(crate) fn rows<T>(
        &mut self,
        values: &[T],
        maximum: usize,
        mut write: impl FnMut(&mut Self, &T) -> Result<(), ResultCodecErrorV1>,
    ) -> Result<(), ResultCodecErrorV1> {
        self.usize(values.len(), maximum)?;
        for value in values {
            write(self, value)?;
        }
        Ok(())
    }

    pub(crate) fn finish(self) -> Result<Vec<u8>, ResultCodecErrorV1> {
        if self.length != self.limit {
            return Err(ResultCodecErrorV1::Encoding);
        }
        self.bytes.ok_or(ResultCodecErrorV1::Encoding)
    }
}

pub(crate) struct Reader<'a>(&'a [u8]);

impl<'a> Reader<'a> {
    pub(crate) fn new(bytes: &'a [u8], maximum: usize) -> Result<Self, ResultCodecErrorV1> {
        if bytes.len() > maximum || maximum > MAX_RESULT_BYTES {
            return Err(ResultCodecErrorV1::Capacity);
        }
        Ok(Self(bytes))
    }

    pub(crate) fn slice(&mut self, length: usize) -> Result<&'a [u8], ResultCodecErrorV1> {
        let (head, tail) = self
            .0
            .split_at_checked(length)
            .ok_or(ResultCodecErrorV1::Encoding)?;
        self.0 = tail;
        Ok(head)
    }

    pub(crate) fn take<const N: usize>(&mut self) -> Result<[u8; N], ResultCodecErrorV1> {
        let mut value = [0; N];
        value.copy_from_slice(self.slice(N)?);
        Ok(value)
    }

    pub(crate) fn byte(&mut self) -> Result<u8, ResultCodecErrorV1> {
        Ok(self.take::<1>()?[0])
    }

    pub(crate) fn u64(&mut self) -> Result<u64, ResultCodecErrorV1> {
        Ok(u64::from_be_bytes(self.take()?))
    }

    pub(crate) fn digest(&mut self) -> Result<Digest32, ResultCodecErrorV1> {
        Ok(Digest32::from_array(self.take()?))
    }

    pub(crate) fn fixed(&mut self) -> Result<FixedQ32, ResultCodecErrorV1> {
        Ok(FixedQ32::from_raw(i64::from_be_bytes(self.take()?)))
    }

    pub(crate) fn authority(&mut self) -> Result<AuthorityPosture, ResultCodecErrorV1> {
        AuthorityPosture::try_from_wire_bytes(&[self.byte()?])
            .map_err(|_| ResultCodecErrorV1::Encoding)
    }

    pub(crate) fn id(&mut self) -> Result<StableId, ResultCodecErrorV1> {
        let length = usize::from(u16::from_be_bytes(self.take()?));
        if !(1..=128).contains(&length) {
            return Err(ResultCodecErrorV1::Encoding);
        }
        let text =
            std::str::from_utf8(self.slice(length)?).map_err(|_| ResultCodecErrorV1::Encoding)?;
        StableId::new(text).map_err(|_| ResultCodecErrorV1::Encoding)
    }

    pub(crate) fn usize(&mut self, maximum: usize) -> Result<usize, ResultCodecErrorV1> {
        let value = usize::try_from(self.u64()?).map_err(|_| ResultCodecErrorV1::Capacity)?;
        if value > maximum {
            return Err(ResultCodecErrorV1::Capacity);
        }
        Ok(value)
    }

    pub(crate) fn rows<T>(
        &mut self,
        maximum: usize,
        minimum_bytes: usize,
        mut read: impl FnMut(&mut Self) -> Result<T, ResultCodecErrorV1>,
    ) -> Result<Vec<T>, ResultCodecErrorV1> {
        let count = self.usize(maximum)?;
        if minimum_bytes == 0 || count > self.0.len() / minimum_bytes {
            return Err(ResultCodecErrorV1::Encoding);
        }
        let mut values = Vec::new();
        values
            .try_reserve_exact(count)
            .map_err(|_| ResultCodecErrorV1::Allocation)?;
        for _ in 0..count {
            values.push(read(self)?);
        }
        Ok(values)
    }

    pub(crate) fn finish(self) -> Result<(), ResultCodecErrorV1> {
        if !self.0.is_empty() {
            return Err(ResultCodecErrorV1::Encoding);
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "product_result_codec_io_tests.rs"]
mod tests;
