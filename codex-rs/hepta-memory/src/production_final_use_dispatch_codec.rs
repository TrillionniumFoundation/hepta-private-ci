//! Canonical bounded transport of complete final-use binding fields.

use super::super::CognitiveStoreError;
use super::super::FinalUseError;
use super::super::LocalLeaseOutboxError;
use super::super::ProductionWriterError;
use codex_utils_hia_native::NativeAbiError;

pub(super) const REQUEST_BYTES: usize = 192;
pub(super) const REPLY_BYTES: usize = 200;
const CHUNK: usize = 64;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(super) enum Field {
    Subject = 1,
    Destination = 2,
    Scope = 3,
    Payload = 4,
    Request = 5,
}

enum Action {
    NextField,
    NextPiece,
}

pub(super) struct Policy<'a, F> {
    pub(super) call: &'a mut F,
}

impl<F> Policy<'_, F>
where
    F: FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
{
    pub(super) fn bytes(
        &mut self,
        field: Field,
        expected: &[u8],
        actual: &[u8],
    ) -> Result<(), ProductionWriterError> {
        let expected_length = u64::try_from(expected.len())
            .map_err(|_| boundary("final-use expected length is outside native transport"))?;
        let actual_length = u64::try_from(actual.len())
            .map_err(|_| boundary("final-use actual length is outside native transport"))?;
        let mut offset = 0_usize;
        loop {
            // Unequal complete lengths are sent to HIA without indexing either
            // field. This is transport framing, not a Rust binding decision.
            let count = if expected.len() == actual.len() {
                (expected.len() - offset).min(CHUNK)
            } else {
                0
            };
            let words = [
                1,
                field as u64,
                1,
                expected_length,
                actual_length,
                0,
                offset as u64,
                count as u64,
            ];
            let action = self.invoke(
                words,
                &expected[offset..offset + count],
                &actual[offset..offset + count],
            )?;
            match action {
                Action::NextField => return Ok(()),
                Action::NextPiece => offset += count,
            }
        }
    }

    fn invoke(
        &mut self,
        words: [u64; 8],
        expected: &[u8],
        actual: &[u8],
    ) -> Result<Action, ProductionWriterError> {
        let mut source = [0_u8; REQUEST_BYTES];
        for (slot, word) in source[..64].chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
            slot.copy_from_slice(&word.to_le_bytes());
        }
        source[64..64 + expected.len()].copy_from_slice(expected);
        source[128..128 + actual.len()].copy_from_slice(actual);
        let mut output = [0_u8; REPLY_BYTES];
        let length = (self.call)(&source, &mut output, &mut []).map_err(|error| {
            boundary(&format!("final-use binding native call failed: {error:?}"))
        })?;
        if length as usize != REPLY_BYTES || output[..REQUEST_BYTES] != source {
            return Err(boundary(
                "final-use binding reply length or complete echo differs",
            ));
        }
        let code = u64::from_le_bytes(
            output[REQUEST_BYTES..]
                .try_into()
                .map_err(|_| boundary("final-use binding reply decision is incomplete"))?,
        );
        let complete_lengths_equal = words[3] == words[4];
        let offset = words[6];
        let count = words[7];
        let valid_extent =
            complete_lengths_equal && offset <= words[3] && count <= words[3] - offset;
        let empty = complete_lengths_equal && words[3] == 0;
        match code {
            1 if valid_extent && count == words[3] - offset => Ok(Action::NextField),
            2 if valid_extent && count != 0 && count < words[3] - offset => Ok(Action::NextPiece),
            16 if !empty => Err(ProductionWriterError::FinalUse(
                FinalUseError::BindingMismatch,
            )),
            _ => Err(boundary(
                "final-use binding reply is not a permitted continuation edge",
            )),
        }
    }
}

fn boundary(message: &str) -> ProductionWriterError {
    ProductionWriterError::Local(LocalLeaseOutboxError::Store(
        CognitiveStoreError::NativeBoundary(message.to_string()),
    ))
}
