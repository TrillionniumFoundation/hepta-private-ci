//! Bounded transport of complete scalar values and complete byte sequences.
//!
//! A byte string is compared in ordered 64-byte pieces without a product size
//! cap or whole-string allocation. Both full lengths accompany every piece.
//! Native `NextPiece` is never treated as completion of the receipt predicate.

use super::*;

pub(super) const REQUEST_BYTES: usize = 192;
pub(super) const REPLY_BYTES: usize = 200;
const CHUNK_BYTES: usize = 64;

#[derive(Clone, Copy, Debug)]
#[repr(u64)]
pub(super) enum Field {
    Schema = 1,
    Namespace = 2,
    Lease = 3,
    Owner = 4,
    Grant = 5,
    AuthorityEpoch = 6,
    OwnerEpoch = 7,
    Generation = 8,
    Inherited = 9,
    Fence = 10,
    Payload = 11,
}

enum Action {
    NextField,
    NextPiece,
}

pub(super) struct Policy<'a, F> {
    pub(super) call: &'a mut F,
}

pub(super) fn native_error(message: impl Into<String>) -> ProductionWriterError {
    ProductionWriterError::Local(LocalLeaseOutboxError::Store(
        CognitiveStoreError::NativeBoundary(message.into()),
    ))
}

impl<F> Policy<'_, F>
where
    F: FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
{
    pub(super) fn scalar(
        &mut self,
        field: Field,
        actual: u64,
        expected: u64,
    ) -> Result<(), ProductionWriterError> {
        self.invoke([1, field as u64, 0, actual, expected, 0, 0, 0], &[], &[])?;
        Ok(())
    }

    pub(super) fn inherited(
        &mut self,
        source: Option<u64>,
        generation: u64,
    ) -> Result<(), ProductionWriterError> {
        self.invoke(
            [
                1,
                Field::Inherited as u64,
                2,
                source.unwrap_or_default(),
                generation,
                u64::from(source.is_some()),
                0,
                0,
            ],
            &[],
            &[],
        )?;
        Ok(())
    }

    pub(super) fn bytes(
        &mut self,
        field: Field,
        actual: &[u8],
        expected: &[u8],
    ) -> Result<(), ProductionWriterError> {
        let actual_length = u64::try_from(actual.len())
            .map_err(|_| native_error("receipt byte length does not fit the native ABI"))?;
        let expected_length = u64::try_from(expected.len()).map_err(|_| {
            native_error("expected receipt byte length does not fit the native ABI")
        })?;
        let mut offset = 0_usize;
        loop {
            // This equality only selects the canonical transport shape. HIA
            // still receives both complete lengths and owns acceptance.
            let count = if actual.len() == expected.len() {
                (actual.len() - offset).min(CHUNK_BYTES)
            } else {
                0
            };
            let words = [
                1,
                field as u64,
                1,
                actual_length,
                expected_length,
                0,
                offset as u64,
                count as u64,
            ];
            match self.invoke(
                words,
                &actual[offset..offset + count],
                &expected[offset..offset + count],
            )? {
                Action::NextField => return Ok(()),
                Action::NextPiece => offset += count,
            }
        }
    }

    fn invoke(
        &mut self,
        words: [u64; 8],
        actual: &[u8],
        expected: &[u8],
    ) -> Result<Action, ProductionWriterError> {
        let mut source = [0_u8; REQUEST_BYTES];
        for (slot, word) in source[..64].chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
            slot.copy_from_slice(&word.to_le_bytes());
        }
        source[64..64 + actual.len()].copy_from_slice(actual);
        source[128..128 + expected.len()].copy_from_slice(expected);
        let mut output = [0_u8; REPLY_BYTES];
        let length = (self.call)(&source, &mut output, &mut []).map_err(|error| {
            native_error(format!("native queued receipt rejected its frame: {error}"))
        })?;
        if length != REPLY_BYTES as u32 || output[..REQUEST_BYTES] != source {
            return Err(native_error(
                "native queued receipt reply binding is invalid",
            ));
        }
        let code = u64::from_le_bytes(
            output[REQUEST_BYTES..]
                .try_into()
                .map_err(|_| native_error("native queued receipt action word is invalid"))?,
        );
        // Edge checks prevent a partial byte comparison from authorizing the
        // next field. They do not re-evaluate HIA's value comparisons.
        let byte_extent =
            words[3] == words[4] && words[6] <= words[3] && words[7] <= words[3] - words[6];
        let must_advance =
            (words[2] == 2 && words[5] == 0) || (words[2] == 1 && words[3] == 0 && words[4] == 0);
        match code {
            16 if !must_advance => Err(ProductionWriterError::StaleReceipt),
            1 if words[2] != 1 || (byte_extent && words[7] == words[3] - words[6]) => {
                Ok(Action::NextField)
            }
            2 if words[2] == 1
                && byte_extent
                && words[7] != 0
                && words[7] < words[3] - words[6] =>
            {
                Ok(Action::NextPiece)
            }
            _ => Err(native_error(
                "native queued receipt continuation is invalid",
            )),
        }
    }
}
