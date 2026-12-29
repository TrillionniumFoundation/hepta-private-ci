//! HIA counter validation for the two original compaction report contracts.

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum Counts {
    Legacy([u64; 8]),
    Durable([u64; 14]),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum AccountingError {
    InvalidLossAccounting,
    ProtectedReferenceLost,
}

const SOURCE_BYTES: usize = 128;
const REPLY_BYTES: usize = 160;

#[cfg(feature = "hia-native")]
pub(crate) fn validate(counts: Counts) -> Result<(), AccountingError> {
    let source = encode(counts);
    let mut reply = [0xa5; REPLY_BYTES];
    let written = codex_utils_hia_native::compact_loss_accounting(&source, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA compaction loss accounting ABI failed: {error}"));
    decode(&source, written, &reply)
}

fn encode(counts: Counts) -> [u8; SOURCE_BYTES] {
    let mut source = [0; SOURCE_BYTES];
    source[..8].copy_from_slice(&1_u64.to_le_bytes());
    let (profile, values): (u64, &[u64]) = match &counts {
        Counts::Legacy(values) => (0, values),
        Counts::Durable(values) => (1, values),
    };
    source[8..16].copy_from_slice(&profile.to_le_bytes());
    for (bytes, value) in source[16..].chunks_exact_mut(8).zip(values) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    source
}

fn decode(
    source: &[u8; SOURCE_BYTES],
    written: u32,
    reply: &[u8; REPLY_BYTES],
) -> Result<(), AccountingError> {
    assert!(
        written == REPLY_BYTES as u32
            && reply[..8] == 1_u64.to_le_bytes()
            && reply[16..144] == source[..]
            && reply[144..] == [0; 16],
        "HIA compaction loss accounting reply framing differs"
    );
    let mut profile = [0; 8];
    profile.copy_from_slice(&source[8..16]);
    let profile = u64::from_le_bytes(profile);
    let mut values = [0_u64; 14];
    for (value, bytes) in values.iter_mut().zip(source[16..].chunks_exact(8)) {
        let mut word = [0; 8];
        word.copy_from_slice(bytes);
        *value = u64::from_le_bytes(word);
    }
    assert!(
        source[..8] == 1_u64.to_le_bytes()
            && profile <= 1
            && (profile == 1 || values[8..] == [0; 6]),
        "HIA compaction loss accounting source framing differs"
    );
    // Admit the returned decision using inverse arithmetic, without selecting
    // a host result after a native failure or replacing the native invocation.
    let accounting_matches = values[0].checked_sub(values[1]) == Some(values[4])
        && values[1].checked_sub(values[2]) == Some(values[3])
        && (profile == 0
            || (values[8].checked_sub(values[9]) == Some(values[10])
                && values[11].checked_sub(values[12]) == Some(values[13])));
    let protected_matches = values[6] == values[5]
        && values[0]
            .checked_sub(values[5])
            .is_some_and(|remaining| values[7] <= remaining);
    let mut status = [0; 8];
    status.copy_from_slice(&reply[8..16]);
    match u64::from_le_bytes(status) {
        0 if accounting_matches && protected_matches => Ok(()),
        1 if !accounting_matches => Err(AccountingError::InvalidLossAccounting),
        2 if accounting_matches && !protected_matches => {
            Err(AccountingError::ProtectedReferenceLost)
        }
        status => {
            panic!("HIA compaction loss accounting returned an inconsistent status: {status}")
        }
    }
}

#[cfg(test)]
#[path = "loss_accounting_native_tests.rs"]
mod tests;
