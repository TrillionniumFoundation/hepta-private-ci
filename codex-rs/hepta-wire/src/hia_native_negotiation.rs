use super::MAX_NEGOTIATION_VERSIONS;
use super::NegotiatedWire;
use super::NegotiationError;
use super::NegotiationOffer;
use super::WireCapabilities;
use super::WireVersion;

const REPLY_BYTES: usize = 32;
const REQUEST_WORDS: usize = 6 + 2 * MAX_NEGOTIATION_VERSIONS;

pub(super) fn negotiate(
    local: &NegotiationOffer,
    remote: &NegotiationOffer,
    required: WireCapabilities,
) -> Result<NegotiatedWire, NegotiationError> {
    negotiate_with(
        local,
        remote,
        required,
        codex_utils_hia_native::wire_negotiation,
    )
}

fn negotiate_with<E>(
    local: &NegotiationOffer,
    remote: &NegotiationOffer,
    required: WireCapabilities,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, E>,
) -> Result<NegotiatedWire, NegotiationError> {
    let header = [
        1,
        local.versions.len() as u64,
        remote.versions.len() as u64,
        local.capabilities.bits(),
        remote.capabilities.bits(),
        required.bits(),
    ];
    let length = (header.len() + local.versions.len() + remote.versions.len()) * 8;
    let mut source = [0_u8; REQUEST_WORDS * 8];
    let source = source
        .get_mut(..length)
        .ok_or(NegotiationError::NativeBoundary)?;
    let versions = local
        .versions
        .iter()
        .chain(&remote.versions)
        .copied()
        .map(u64::from);
    for (bytes, word) in source
        .chunks_exact_mut(/*chunk_size*/ 8)
        .zip(header.into_iter().chain(versions))
    {
        bytes.copy_from_slice(&word.to_le_bytes());
    }

    let mut output = [0xa5_u8; REPLY_BYTES];
    let written =
        invoke(source, &mut output, &mut []).map_err(|_| NegotiationError::NativeBoundary)?;
    if written != REPLY_BYTES as u32 {
        return Err(NegotiationError::NativeBoundary);
    }
    let mut words = [0_u64; 4];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(/*chunk_size*/ 8)) {
        *word = u64::from_le_bytes(
            bytes
                .try_into()
                .map_err(|_| NegotiationError::NativeBoundary)?,
        );
    }
    let [protocol, tag, a, b] = words;
    if protocol != 1 {
        return Err(NegotiationError::NativeBoundary);
    }

    let unknown = required.bits() & !WireCapabilities::KNOWN_MASK;
    if unknown != 0 {
        return if tag == 3 && a == unknown && b == 0 {
            Err(NegotiationError::UnknownCapabilities(unknown))
        } else {
            Err(NegotiationError::NativeBoundary)
        };
    }
    let common = local.capabilities.intersection(remote.capabilities);
    let has_common_version = WireVersion::SUPPORTED_DESCENDING.iter().any(|version| {
        local.versions.contains(&version.as_u16()) && remote.versions.contains(&version.as_u16())
    });
    let is_viable = |candidate: WireVersion| {
        local.versions.contains(&candidate.as_u16())
            && remote.versions.contains(&candidate.as_u16())
            && candidate
                .provided_version_semantics()
                .contains(required.intersection(WireCapabilities::VERSION_SCOPED))
            && common.contains(required.union(candidate.required_capabilities()))
    };
    match tag {
        0 => {
            let version = match a {
                1 => WireVersion::V1,
                2 => WireVersion::V2,
                _ => return Err(NegotiationError::NativeBoundary),
            };
            let capabilities =
                WireCapabilities::from_bits(b).map_err(|_| NegotiationError::NativeBoundary)?;
            let semantics = version.provided_version_semantics();
            let unavailable = WireCapabilities::VERSION_SCOPED.bits() & !semantics.bits();
            // Check the reply's invariants without repeating the selection algorithm.
            if !local.versions.contains(&version.as_u16())
                || !remote.versions.contains(&version.as_u16())
                || !semantics.contains(required.intersection(WireCapabilities::VERSION_SCOPED))
                || !capabilities.contains(required.union(version.required_capabilities()))
                || capabilities.bits() != common.bits() & !unavailable
                || WireVersion::SUPPORTED_DESCENDING
                    .into_iter()
                    .take_while(|candidate| *candidate != version)
                    .any(is_viable)
            {
                return Err(NegotiationError::NativeBoundary);
            }
            Ok(NegotiatedWire {
                version,
                capabilities,
            })
        }
        1 if a == 0 && b == 0 && !has_common_version => Err(NegotiationError::NoCommonVersion),
        2 if a == required.bits()
            && b == common.bits()
            && has_common_version
            && !WireVersion::SUPPORTED_DESCENDING.into_iter().any(is_viable) =>
        {
            Err(NegotiationError::MissingRequiredCapabilities {
                required: a,
                common: b,
            })
        }
        _ => Err(NegotiationError::NativeBoundary),
    }
}

#[cfg(test)]
#[path = "hia_native_negotiation_tests.rs"]
mod tests;
