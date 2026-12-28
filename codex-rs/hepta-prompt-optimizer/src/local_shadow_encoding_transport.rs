//! Borrowed transport and strict admission for canonical encoding fragments.

use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

pub(super) const ROWS_PER_CALL: usize = 1_024;
pub(super) const OUTPUT_CAPACITY: usize = 1 << 20;
pub(super) const SENTINEL: u8 = 0xa5;
const MAX_SOURCE: usize = 516_160;
const MAX_REPLY: usize = 1_006_720;
const HEADER_BYTES: usize = 64;

pub(super) type NativeInvoker = fn(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum BoundaryError {
    Framing,
    Native,
    InputMutation,
    Reply,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(super) enum Operation {
    CandidateHeader = 0,
    CandidateRows = 1,
    InteractionHeader = 2,
    InteractionRows = 3,
    ConstraintHeader = 4,
    ConstraintRows = 5,
    ProposalHeader = 6,
    SelectionRows = 7,
    ProposalFooter = 8,
}

pub(super) struct Frame {
    pub(super) bytes: Vec<u8>,
    header: [u64; 8],
    expected_length: usize,
}

impl Frame {
    pub(super) fn new(
        operation: Operation,
        total: u64,
        cursor: u64,
        count: usize,
    ) -> Result<Self, BoundaryError> {
        let (width, fixed_length): (usize, usize) = match operation {
            Operation::CandidateHeader => (0, 272),
            Operation::CandidateRows => (504, HEADER_BYTES),
            Operation::InteractionHeader | Operation::ConstraintHeader => (0, HEADER_BYTES),
            Operation::InteractionRows | Operation::ConstraintRows => (312, HEADER_BYTES),
            Operation::ProposalHeader => (0, 552),
            Operation::SelectionRows => (272, HEADER_BYTES),
            Operation::ProposalFooter => (0, 88),
        };
        let count_word = u64::try_from(count).map_err(|_| BoundaryError::Framing)?;
        if width == 0 {
            let expected_cursor = if operation == Operation::ProposalFooter {
                total
            } else {
                0
            };
            if count != 0 || cursor != expected_cursor {
                return Err(BoundaryError::Framing);
            }
        } else if count > ROWS_PER_CALL || cursor > total || count_word > total - cursor {
            return Err(BoundaryError::Framing);
        }
        let expected_length = count
            .checked_mul(width)
            .and_then(|rows| fixed_length.checked_add(rows))
            .ok_or(BoundaryError::Framing)?;
        if expected_length > MAX_SOURCE {
            return Err(BoundaryError::Framing);
        }
        let header = [
            1,
            operation as u64,
            total,
            cursor,
            count_word,
            u64::try_from(width).map_err(|_| BoundaryError::Framing)?,
            0,
            0,
        ];
        let mut bytes = Vec::with_capacity(expected_length);
        for value in header {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        Ok(Self {
            bytes,
            header,
            expected_length,
        })
    }

    pub(super) fn word(&mut self, value: u64) {
        self.bytes.extend_from_slice(&value.to_le_bytes());
    }

    pub(super) fn signed(&mut self, value: i64) {
        self.bytes.extend_from_slice(&value.to_le_bytes());
    }

    pub(super) fn raw(&mut self, value: &[u8]) {
        self.bytes.extend_from_slice(value);
    }

    pub(super) fn id(&mut self, value: &StableId) -> Result<(), BoundaryError> {
        let bytes = value.as_str().as_bytes();
        if bytes.is_empty() || bytes.len() > 128 {
            return Err(BoundaryError::Framing);
        }
        self.word(u64::try_from(bytes.len()).map_err(|_| BoundaryError::Framing)?);
        let mut padded = [0; 128];
        padded[..bytes.len()].copy_from_slice(bytes);
        self.raw(&padded);
        Ok(())
    }

    pub(super) fn encode(
        self,
        invoke: NativeInvoker,
        admit_payload: impl FnOnce(&[u8]) -> Result<(), BoundaryError>,
    ) -> Result<Vec<u8>, BoundaryError> {
        if self.bytes.len() != self.expected_length {
            return Err(BoundaryError::Framing);
        }
        // Keep a separate pre-call copy: an echo of mutated input is not admission.
        let before = self.bytes.clone();
        let mut output = vec![SENTINEL; OUTPUT_CAPACITY];
        let status = invoke(&self.bytes, &mut output, &mut []);
        if self.bytes != before {
            return Err(BoundaryError::InputMutation);
        }
        let written = status.map_err(|_| BoundaryError::Native)?;
        let payload = self.admit_reply(&before, &output, written, admit_payload)?;
        Ok(payload.to_vec())
    }

    pub(super) fn admit_reply<'a>(
        &self,
        before: &[u8],
        output: &'a [u8],
        written: u32,
        admit_payload: impl FnOnce(&[u8]) -> Result<(), BoundaryError>,
    ) -> Result<&'a [u8], BoundaryError> {
        if self.bytes != before || before.len() != self.expected_length {
            return Err(BoundaryError::InputMutation);
        }
        let written = usize::try_from(written).map_err(|_| BoundaryError::Reply)?;
        let payload_start = HEADER_BYTES
            .checked_add(before.len())
            .ok_or(BoundaryError::Reply)?;
        if written < payload_start || written > output.len() || written > MAX_REPLY {
            return Err(BoundaryError::Reply);
        }
        let mut actual = [0_u64; 8];
        for (value, bytes) in actual
            .iter_mut()
            .zip(output[..HEADER_BYTES].chunks_exact(/*chunk_size*/ 8))
        {
            *value = u64::from_le_bytes(bytes.try_into().map_err(|_| BoundaryError::Reply)?);
        }
        let expected = [
            1,
            self.header[1],
            u64::try_from(before.len()).map_err(|_| BoundaryError::Reply)?,
            u64::try_from(written - payload_start).map_err(|_| BoundaryError::Reply)?,
            self.header[2],
            self.header[3],
            self.header[3]
                .checked_add(self.header[4])
                .ok_or(BoundaryError::Reply)?,
            0,
        ];
        if actual != expected
            || output[HEADER_BYTES..payload_start] != *before
            || output[written..].iter().any(|byte| *byte != SENTINEL)
        {
            return Err(BoundaryError::Reply);
        }
        let payload = &output[payload_start..written];
        admit_payload(payload)?;
        Ok(payload)
    }
}

/// Decodes HIA canonical bytes against original typed fields, without building
/// a replacement preimage or a replacement digest.
pub(super) struct Reader<'a> {
    remaining: &'a [u8],
}

impl<'a> Reader<'a> {
    pub(super) fn new(bytes: &'a [u8]) -> Self {
        Self { remaining: bytes }
    }

    fn take(&mut self, count: usize) -> Result<&'a [u8], BoundaryError> {
        let (head, tail) = self
            .remaining
            .split_at_checked(count)
            .ok_or(BoundaryError::Reply)?;
        self.remaining = tail;
        Ok(head)
    }

    pub(super) fn bytes(&mut self, expected: &[u8]) -> Result<(), BoundaryError> {
        if self.take(expected.len())? == expected {
            Ok(())
        } else {
            Err(BoundaryError::Reply)
        }
    }

    pub(super) fn byte(&mut self, expected: u8) -> Result<(), BoundaryError> {
        self.bytes(&[expected])
    }

    pub(super) fn u32(&mut self, expected: u32) -> Result<(), BoundaryError> {
        let actual = u32::from_be_bytes(
            self.take(/*count*/ 4)?
                .try_into()
                .map_err(|_| BoundaryError::Reply)?,
        );
        if actual == expected {
            Ok(())
        } else {
            Err(BoundaryError::Reply)
        }
    }

    pub(super) fn u64(&mut self, expected: u64) -> Result<(), BoundaryError> {
        let actual = u64::from_be_bytes(
            self.take(/*count*/ 8)?
                .try_into()
                .map_err(|_| BoundaryError::Reply)?,
        );
        if actual == expected {
            Ok(())
        } else {
            Err(BoundaryError::Reply)
        }
    }

    pub(super) fn i64(&mut self, expected: i64) -> Result<(), BoundaryError> {
        let actual = i64::from_be_bytes(
            self.take(/*count*/ 8)?
                .try_into()
                .map_err(|_| BoundaryError::Reply)?,
        );
        if actual == expected {
            Ok(())
        } else {
            Err(BoundaryError::Reply)
        }
    }

    pub(super) fn saturated_count(&mut self, total: u64) -> Result<(), BoundaryError> {
        self.u32(u32::try_from(total).unwrap_or(u32::MAX))
    }

    pub(super) fn id(&mut self, expected: &StableId) -> Result<(), BoundaryError> {
        let bytes = expected.as_str().as_bytes();
        self.u32(u32::try_from(bytes.len()).map_err(|_| BoundaryError::Reply)?)?;
        self.bytes(bytes)
    }

    pub(super) fn finish(self) -> Result<(), BoundaryError> {
        if self.remaining.is_empty() {
            Ok(())
        } else {
            Err(BoundaryError::Reply)
        }
    }
}
