//! Pure shared-journal admission; the existing owner retains persistence.
use super::Error;

#[derive(Clone, Copy, Debug)]
pub(super) struct Budget {
    pub journal_bytes: u64,
    pub encoded_bytes: u64,
    pub capture_reserved_bytes: u64,
    pub neuron_reserved_bytes: u64,
    pub new_response_reserved_bytes: u64,
    pub dispatch_output_headroom_bytes: u64,
    pub maximum_line_bytes: u64,
    pub maximum_journal_bytes: u64,
}

impl Budget {
    #[cfg(not(feature = "hia-native"))]
    pub(super) fn validate(self) -> Result<(), Error> {
        let total = [
            self.journal_bytes,
            self.encoded_bytes,
            self.capture_reserved_bytes,
            self.neuron_reserved_bytes,
            self.new_response_reserved_bytes,
            self.dispatch_output_headroom_bytes,
        ]
        .into_iter()
        .try_fold(/*init*/ 0_u64, u64::checked_add)
        .ok_or(Error::ArithmeticOverflow)?;
        if self.encoded_bytes > self.maximum_line_bytes || total > self.maximum_journal_bytes {
            return Err(Error::CapacityExceeded);
        }
        Ok(())
    }

    #[cfg(feature = "hia-native")]
    pub(super) fn validate(self) -> Result<(), Error> {
        let source = encode(self);
        let mut reply = [0xa5; REPLY_BYTES];
        let written =
            codex_utils_hia_native::inference_journal_budget(&source, &mut reply, &mut [])
                .unwrap_or_else(|error| panic!("HIA inference journal budget ABI failed: {error}"));
        #[cfg(test)]
        let written = tests::corrupt_reply(written, &mut reply);
        decode(&source, written, &reply)
    }
}

#[cfg(any(feature = "hia-native", test))]
const SOURCE_BYTES: usize = 80;
#[cfg(any(feature = "hia-native", test))]
const REPLY_BYTES: usize = 112;

#[cfg(any(feature = "hia-native", test))]
fn encode(budget: Budget) -> [u8; SOURCE_BYTES] {
    let words = [
        1,
        budget.journal_bytes,
        budget.encoded_bytes,
        budget.capture_reserved_bytes,
        budget.neuron_reserved_bytes,
        budget.new_response_reserved_bytes,
        budget.dispatch_output_headroom_bytes,
        budget.maximum_line_bytes,
        budget.maximum_journal_bytes,
        0,
    ];
    let mut source = [0; SOURCE_BYTES];
    for (bytes, word) in source.chunks_exact_mut(8).zip(words) {
        bytes.copy_from_slice(&word.to_le_bytes());
    }
    source
}

#[cfg(any(feature = "hia-native", test))]
fn decode(
    source: &[u8; SOURCE_BYTES],
    written: u32,
    reply: &[u8; REPLY_BYTES],
) -> Result<(), Error> {
    assert!(
        written == REPLY_BYTES as u32
            && reply[..8] == 1_u64.to_le_bytes()
            && reply[16..96] == source[..]
            && reply[96..] == [0; 16],
        "HIA inference journal budget reply framing differs"
    );
    let mut bytes = [0; 8];
    bytes.copy_from_slice(&reply[8..16]);
    match u64::from_le_bytes(bytes) {
        0 => Ok(()),
        1 => Err(Error::ArithmeticOverflow),
        2 => Err(Error::CapacityExceeded),
        status => panic!("HIA inference journal budget returned an unknown status: {status}"),
    }
}

#[cfg(test)]
#[path = "journal_budget_tests.rs"]
pub(super) mod tests;
