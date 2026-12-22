//! Private, bounded binary primitives for untrusted restore claims.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::shared_ridge_restore::MAX_SHARED_RIDGE_RESTORE_BYTES_V1;
use crate::shared_ridge_restore::SharedRidgeRestoreErrorV1 as Error;

pub(super) const MAX_ITEMS: usize = 4096;
const MAX_STRING_BYTES: usize = 512;

/// Local wire implementations preserve existing types without granting authority.
pub(super) trait Wire: Sized {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error>;
    fn get(input: &mut Reader<'_>) -> Result<Self, Error>;
}

pub(super) struct Reader<'a> {
    bytes: &'a [u8],
    position: usize,
}

impl<'a> Reader<'a> {
    pub(super) fn new(bytes: &'a [u8]) -> Self {
        Self { bytes, position: 0 }
    }

    pub(super) fn take(&mut self, count: usize) -> Result<&'a [u8], Error> {
        let end = self.position.checked_add(count).ok_or(Error::Bounds)?;
        let value = self
            .bytes
            .get(self.position..end)
            .ok_or(Error::Invalid("truncated"))?;
        self.position = end;
        Ok(value)
    }

    pub(super) fn remaining(&self) -> usize {
        self.bytes.len() - self.position
    }
}

pub(super) fn append(output: &mut Vec<u8>, bytes: &[u8]) -> Result<(), Error> {
    if output.len().checked_add(bytes.len()).ok_or(Error::Bounds)?
        > MAX_SHARED_RIDGE_RESTORE_BYTES_V1
    {
        return Err(Error::Bounds);
    }
    output.extend_from_slice(bytes);
    Ok(())
}

macro_rules! integer_wire {
    ($($ty:ty),+ $(,)?) => {
        $(impl Wire for $ty {
            fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
                append(output, &self.to_be_bytes())
            }
            fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
                let bytes = input.take(size_of::<Self>())?
                    .try_into().map_err(|_| Error::Invalid("integer"))?;
                Ok(Self::from_be_bytes(bytes))
            }
        })+
    };
}
integer_wire!(u8, u32, u64, i64);

impl Wire for usize {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        u64::try_from(*self).map_err(|_| Error::Bounds)?.put(output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        Self::try_from(u64::get(input)?).map_err(|_| Error::Bounds)
    }
}

impl<const N: usize> Wire for [u8; N] {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        append(output, self)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        input
            .take(N)?
            .try_into()
            .map_err(|_| Error::Invalid("array"))
    }
}

pub(super) fn put_slice<T: Wire>(values: &[T], output: &mut Vec<u8>) -> Result<(), Error> {
    if values.len() > MAX_ITEMS {
        return Err(Error::Bounds);
    }
    u32::try_from(values.len())
        .map_err(|_| Error::Bounds)?
        .put(output)?;
    for value in values {
        value.put(output)?;
    }
    Ok(())
}

impl<T: Wire> Wire for Vec<T> {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        put_slice(self, output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        let count = u32::get(input)? as usize;
        // Every admitted element has at least one encoded byte. Check before
        // allocation, including an absent or truncated element body.
        if count > MAX_ITEMS || count > input.remaining() {
            return Err(Error::Bounds);
        }
        let mut values = Vec::with_capacity(count);
        for _ in 0..count {
            values.push(T::get(input)?);
        }
        Ok(values)
    }
}

impl<T: Wire> Wire for Option<T> {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        match self {
            None => 0_u8.put(output),
            Some(value) => {
                1_u8.put(output)?;
                value.put(output)
            }
        }
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        match u8::get(input)? {
            0 => Ok(None),
            1 => Ok(Some(T::get(input)?)),
            _ => Err(Error::Invalid("option tag")),
        }
    }
}

impl Wire for String {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        if self.len() > MAX_STRING_BYTES {
            return Err(Error::Bounds);
        }
        (self.len() as u32).put(output)?;
        append(output, self.as_bytes())
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        let count = u32::get(input)? as usize;
        if count > MAX_STRING_BYTES {
            return Err(Error::Bounds);
        }
        String::from_utf8(input.take(count)?.to_vec()).map_err(|_| Error::Invalid("UTF-8"))
    }
}

impl Wire for StableId {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        self.as_str().to_owned().put(output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        Self::new(String::get(input)?).map_err(|_| Error::Invalid("stable ID"))
    }
}

impl Wire for AgentId {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        self.as_str().to_owned().put(output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        Self::parse(String::get(input)?).map_err(|_| Error::Invalid("agent ID"))
    }
}

impl Wire for Sha256Digest {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        self.as_str().to_owned().put(output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        Self::parse(String::get(input)?).map_err(|_| Error::Invalid("policy digest"))
    }
}

impl Wire for Digest32 {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        self.as_array().put(output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        Ok(Self::from_array(<[u8; 32]>::get(input)?))
    }
}

impl Wire for Generation {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        (*self).get().put(output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        Self::new(u64::get(input)?).map_err(|_| Error::Invalid("generation"))
    }
}

impl Wire for AuthorityPosture {
    fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
        self.flags().wire_mask().put(output)
    }
    fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        Self::try_from_wire_bytes(&[u8::get(input)?]).map_err(|_| Error::Invalid("authority flags"))
    }
}

macro_rules! wire_struct {
    ($ty:ty { $($field:ident),+ $(,)? }) => {
        impl Wire for $ty {
            fn put(&self, output: &mut Vec<u8>) -> Result<(), Error> {
                $(self.$field.put(output)?;)+
                Ok(())
            }
            fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
                Ok(Self { $($field: Wire::get(input)?,)+ })
            }
        }
    };
}
pub(super) use wire_struct;
