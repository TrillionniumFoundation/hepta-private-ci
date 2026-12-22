//! Encoding and reply-edge checks; the accepted decision is computed in HIA.
use super::*;

const REQUEST_BYTES: usize = 256;
const REPLY_BYTES: usize = 264;
const FENCE_BYTES: usize = 64;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Phase {
    Preflight,
    Locked,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Action {
    Proceed,
    Acquire,
    Reopen,
    ExpireThenAcquire,
    AcquireAfter,
}

pub(super) fn native_error(message: impl Into<String>) -> ProductionWriterError {
    ProductionWriterError::Local(LocalLeaseOutboxError::Store(
        CognitiveStoreError::NativeBoundary(message.into()),
    ))
}

pub(super) fn decide(
    phase: Phase,
    inspection: &LocalLeaseHeadInspection,
    generation: u64,
    expected_fence: &str,
    binding: (u64, u64, u64),
    call: &mut impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Action, ProductionWriterError> {
    // This exact string was already produced by authority.fencing_token_digest()
    // after the original authority/durability checks. No digest is computed here.
    if expected_fence.len() != FENCE_BYTES {
        return Err(native_error(
            "production fence encoding is not a complete digest",
        ));
    }
    let disposition = match inspection.disposition {
        LocalLeaseHeadDisposition::Missing => 0,
        LocalLeaseHeadDisposition::Active => 1,
        LocalLeaseHeadDisposition::ExpiredActive => 2,
        LocalLeaseHeadDisposition::Released => 3,
        LocalLeaseHeadDisposition::RolledBack => 4,
    };
    let mut words = [0_u64; 16];
    words[..9].copy_from_slice(&[
        1,
        match phase {
            Phase::Preflight => 0,
            Phase::Locked => 1,
        },
        disposition,
        u64::from(inspection.head.is_some()),
        generation,
        0,
        binding.0,
        binding.1,
        binding.2,
    ]);
    let mut source = [0_u8; REQUEST_BYTES];
    source[128..192].copy_from_slice(expected_fence.as_bytes());
    if let Some(head) = inspection.head.as_ref() {
        words[5] = head.generation;
        words[9] = u64::from(head.authority_epoch.is_some());
        words[10] = head.authority_epoch.unwrap_or_default();
        words[11] = u64::from(head.owner_epoch.is_some());
        words[12] = head.owner_epoch.unwrap_or_default();
        words[13] = u64::from(head.lease_expires_at_unix_seconds.is_some());
        words[14] = head.lease_expires_at_unix_seconds.unwrap_or_default();
        words[15] = u64::try_from(head.fencing_token.len())
            .map_err(|_| native_error("production head byte length does not fit the ABI"))?;
        let witness = head.fencing_token.len().min(FENCE_BYTES);
        source[192..192 + witness].copy_from_slice(&head.fencing_token.as_bytes()[..witness]);
    }
    for (slot, word) in source[..128].chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; REPLY_BYTES];
    let length = call(&source, &mut output, &mut []).map_err(|error| {
        native_error(format!(
            "native production lease head rejected its frame: {error}"
        ))
    })?;
    if length != REPLY_BYTES as u32 || output[..REQUEST_BYTES] != source {
        return Err(native_error(
            "native production lease head reply binding is invalid",
        ));
    }
    let code = u64::from_le_bytes(
        output[REQUEST_BYTES..]
            .try_into()
            .map_err(|_| native_error("native production lease head action word is invalid"))?,
    );
    // These are reply protocol edges, not substitute business comparisons.
    // A rejection never falls back to the original Rust decision.
    let binding_present = inspection.head.as_ref().is_some_and(|head| {
        head.authority_epoch.is_some()
            && head.owner_epoch.is_some()
            && head.lease_expires_at_unix_seconds.is_some()
    });
    // Presence admits a control-flow edge; numeric and complete-fence equality
    // remain HIA decisions. A business error cannot impersonate an impossible
    // branch, and an absent required Option cannot admit a successful effect.
    let action = match (
        phase,
        disposition,
        inspection.head.is_some(),
        binding_present,
        code,
    ) {
        (Phase::Preflight, 1, true, _, 16)
        | (Phase::Locked, 1, true, _, 16)
        | (Phase::Locked, 2, true, false, 16)
        | (Phase::Locked, 0, true, _, 16)
        | (Phase::Locked, 1..=4, false, _, 16) => {
            return Err(ProductionWriterError::StaleReceipt);
        }
        (Phase::Preflight, 1, true, true, 1)
        | (Phase::Preflight, 1, false, _, 1)
        | (Phase::Preflight, 0 | 2 | 3 | 4, _, _, 1) => Action::Proceed,
        (Phase::Locked, 0, false, _, 2) => Action::Acquire,
        (Phase::Locked, 1, true, true, 3) => Action::Reopen,
        (Phase::Locked, 2, true, true, 4) => Action::ExpireThenAcquire,
        (Phase::Locked, 3 | 4, true, _, 5) => Action::AcquireAfter,
        _ => {
            return Err(native_error(
                "native production lease head continuation is invalid",
            ));
        }
    };
    Ok(action)
}
