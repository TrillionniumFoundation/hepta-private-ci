//! Pure prompt revision and governed lifecycle decisions. The registry owns mutation.
use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

use crate::Error;
use crate::Lifecycle;

#[derive(Clone, Copy)]
pub(super) enum Request<'a> {
    Advance,
    Retire {
        factor_id: &'a StableId,
        state: Option<Lifecycle>,
        reason: Digest32,
    },
    Revoke {
        factor_id: &'a StableId,
        state: Option<Lifecycle>,
        reason: Digest32,
        cutoff_unix_ms: u64,
    },
}

type NativeInvoker = fn(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>;

pub(super) fn decide(request: Request<'_>, revision: Revision) -> Result<Revision, Error> {
    let invoke: NativeInvoker = codex_utils_hia_native::prompt_lifecycle_revision;
    #[cfg(test)]
    let invoke = tests::invoker().unwrap_or(invoke);
    decide_with(request, revision, invoke)
}

fn decide_with(
    request: Request<'_>,
    revision: Revision,
    invoke: NativeInvoker,
) -> Result<Revision, Error> {
    let (action, factor_id, state, reason, cutoff) = match request {
        Request::Advance => (2, None, None, Digest32::ZERO, 0),
        Request::Retire {
            factor_id,
            state,
            reason,
        } => (0, Some(factor_id), state, reason, 0),
        Request::Revoke {
            factor_id,
            state,
            reason,
            cutoff_unix_ms,
        } => (1, Some(factor_id), state, reason, cutoff_unix_ms),
    };
    let state_code = match state {
        Some(Lifecycle::Draft) | None => 0,
        Some(Lifecycle::Admitted) => 1,
        Some(Lifecycle::Retired) => 2,
        Some(Lifecycle::Revoked) => 3,
    };
    let words = [
        1,
        action,
        u64::from(state.is_some()),
        state_code,
        revision.get(),
        u64::from(!reason.is_zero()),
        cutoff,
    ];
    let mut source = [0_u8; 56];
    for (slot, word) in source.chunks_exact_mut(8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; 72];
    let written = invoke(&source, &mut output, &mut []).map_err(|_| Error::NativeBoundary)?;
    if written != 72 || output[16..] != source {
        return Err(Error::NativeBoundary);
    }
    let status = u64::from_le_bytes(output[..8].try_into().map_err(|_| Error::NativeBoundary)?);
    let next = u64::from_le_bytes(
        output[8..16]
            .try_into()
            .map_err(|_| Error::NativeBoundary)?,
    );
    if status != 0 && next != 0 {
        return Err(Error::NativeBoundary);
    }
    match status {
        0 => {
            // Validate the returned revision as a postcondition; never recover
            // a failed native decision by running the reference implementation.
            if revision.get().checked_add(1) != Some(next) {
                return Err(Error::NativeBoundary);
            }
            Revision::new(next).map_err(|_| Error::NativeBoundary)
        }
        1 => match request {
            Request::Retire { .. } if reason.is_zero() => {
                Err(Error::EmptyDigest("retirement reason"))
            }
            Request::Revoke { .. } if reason.is_zero() => {
                Err(Error::EmptyDigest("revocation reason"))
            }
            Request::Advance | Request::Retire { .. } | Request::Revoke { .. } => {
                Err(Error::NativeBoundary)
            }
        },
        2 => match factor_id {
            Some(factor_id) if state.is_none() => Err(Error::FactorNotFound(factor_id.to_string())),
            Some(_) | None => Err(Error::NativeBoundary),
        },
        3 => match request {
            Request::Retire { .. } | Request::Revoke { .. } => Err(Error::InvalidTransition),
            Request::Advance => Err(Error::NativeBoundary),
        },
        4 if revision.get() == u64::MAX => Err(Error::RevisionOverflow),
        _ => Err(Error::NativeBoundary),
    }
}

#[cfg(test)]
#[path = "prompt_lifecycle_revision_native_tests.rs"]
mod tests;
