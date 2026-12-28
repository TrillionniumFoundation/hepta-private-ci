use super::IdProfileV1;
use super::IdentityError;
use super::MAX_STABLE_ID_BYTES;
use crate::BoundedValueError;

pub(super) fn validate(raw: &str, profile: IdProfileV1) -> Result<(), IdentityError> {
    let length = u64::try_from(raw.len()).map_err(|_| IdentityError::NativeBoundary)?;
    let mut source = [0_u8; 24 + MAX_STABLE_ID_BYTES];
    for (index, word) in [1, profile_word(profile), length].into_iter().enumerate() {
        source[index * 8..index * 8 + 8].copy_from_slice(&word.to_le_bytes());
    }
    let prefix_length = raw.len().min(MAX_STABLE_ID_BYTES);
    source[24..24 + prefix_length].copy_from_slice(&raw.as_bytes()[..prefix_length]);
    let mut output = [0_u8; 32];
    let written =
        codex_utils_hia_native::types_identity(&source[..24 + prefix_length], &mut output, &mut [])
            .map_err(|_| IdentityError::NativeBoundary)?;
    decode_reply(raw, profile, written, &output)
}

fn profile_word(profile: IdProfileV1) -> u64 {
    match profile {
        IdProfileV1::Stable => 0,
        IdProfileV1::Module => 1,
        IdProfileV1::Namespaced => 2,
        IdProfileV1::Execution => 3,
        IdProfileV1::Schema => 4,
        IdProfileV1::Normalization => 5,
        IdProfileV1::Receipt => 6,
        IdProfileV1::Artifact => 7,
    }
}

fn decode_reply(
    raw: &str,
    profile: IdProfileV1,
    written: u32,
    output: &[u8; 32],
) -> Result<(), IdentityError> {
    if written != 32 {
        return Err(IdentityError::NativeBoundary);
    }
    let mut words = [0_u64; 4];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(8)) {
        *word = u64::from_le_bytes(
            bytes
                .try_into()
                .map_err(|_| IdentityError::NativeBoundary)?,
        );
    }
    if words[0] != 1 || words[1] != profile_word(profile) || words[3] != raw.len() as u64 {
        return Err(IdentityError::NativeBoundary);
    }

    // These checks bind native decisions to the borrowed input and preserve
    // the error boundary. The host does not execute the identifier grammar.
    let bound_status = if raw.is_empty() {
        Some(1)
    } else if raw.len() > MAX_STABLE_ID_BYTES {
        Some(2)
    } else if raw.contains('\0') {
        Some(3)
    } else {
        None
    };
    match (words[2], bound_status) {
        (0, None) => Ok(()),
        (1, Some(1)) => Err(IdentityError::Bounded(BoundedValueError::Empty)),
        (2, Some(2)) => Err(IdentityError::Bounded(BoundedValueError::TooLarge {
            actual: raw.len(),
            maximum: MAX_STABLE_ID_BYTES,
        })),
        (3, Some(3)) => Err(IdentityError::Bounded(BoundedValueError::Nul)),
        (4, None)
            if matches!(
                profile,
                IdProfileV1::Stable | IdProfileV1::Module | IdProfileV1::Namespaced
            ) =>
        {
            Err(IdentityError::InvalidCharacter)
        }
        (5, None) if profile != IdProfileV1::Stable => Err(IdentityError::NonCanonical),
        _ => Err(IdentityError::NativeBoundary),
    }
}

#[cfg(test)]
#[path = "identity_native_tests.rs"]
mod tests;
