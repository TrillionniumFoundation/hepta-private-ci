//! The pure decision boundary inside the existing Memory writer transaction.
//!
//! Admission, current-owner verification, SQL decoding, journal hashing, SQLite
//! integer conversion, the append, and the commit remain in operation_claims.

use super::ClaimRow;
use super::ClaimState;
use super::DurableDispatchClaim;
use super::MAX_DURABLE_DISPATCH_ATTEMPTS;
use crate::CognitiveStoreError;
use crate::LocalLeaseOutboxError;
use codex_utils_hia_native::NativeAbiError;

const INPUT_BYTES: usize = 112;
const OUTPUT_BYTES: usize = 160;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct Deadlines {
    pub(super) attempt: u32,
    pub(super) expiry: u64,
    pub(super) eligible: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Decision {
    Append(Deadlines),
    ReusePrevious,
}

pub(super) fn claim(
    previous: Option<&ClaimRow>,
    owner_generation: u64,
    fencing_token: &str,
    now: u64,
    duration: u64,
) -> Result<Decision, LocalLeaseOutboxError> {
    let words = frame(previous, Request {
        action: 0, attempt: 0, generation: owner_generation, fence: fencing_token,
        same_digest: false, now, duration,
    });
    execute(words)
}

pub(super) fn renew(
    previous: Option<&ClaimRow>,
    claim: &DurableDispatchClaim,
    now: u64,
    duration: u64,
) -> Result<Deadlines, LocalLeaseOutboxError> {
    let words = frame(previous, Request {
        action: 1, attempt: claim.attempt, generation: claim.owner_generation,
        fence: &claim.fencing_token,
        same_digest: previous.is_some_and(|row| row.claim_sha256 == claim.claim_sha256),
        now, duration,
    });
    match execute(words)? {
        Decision::Append(value) => Ok(value),
        Decision::ReusePrevious => Err(boundary("renewal returned an unsupported replay")),
    }
}

pub(super) fn transition(
    previous: Option<&ClaimRow>,
    claim: &DurableDispatchClaim,
    now: u64,
    target: ClaimState,
) -> Result<Decision, LocalLeaseOutboxError> {
    let action = match target {
        ClaimState::Entered => 2,
        ClaimState::Settled => 3,
        ClaimState::Claimed => 4,
        ClaimState::Renewed => 5,
    };
    execute(frame(previous, Request {
        action, attempt: claim.attempt, generation: claim.owner_generation,
        fence: &claim.fencing_token,
        same_digest: previous.is_some_and(|row| row.claim_sha256 == claim.claim_sha256),
        now, duration: 0,
    }))
}

struct Request<'a> {
    action: u64,
    attempt: u32,
    generation: u64,
    fence: &'a str,
    same_digest: bool,
    now: u64,
    duration: u64,
}

fn frame(previous: Option<&ClaimRow>, request: Request<'_>) -> [u64; 14] {
    let Request { action, attempt, generation, fence, same_digest, now, duration } = request;
    let state = previous.map_or(0, |row| match row.state {
        ClaimState::Claimed => 0,
        ClaimState::Renewed => 1,
        ClaimState::Entered => 2,
        ClaimState::Settled => 3,
    });
    [
        1,
        action,
        u64::from(previous.is_some()),
        state,
        previous.map_or(0, |row| u64::from(row.attempt)),
        previous.map_or(0, |row| row.owner_generation),
        previous.map_or(0, |row| row.lease_expires_at_unix_ms),
        previous.map_or(0, |row| row.next_eligible_at_unix_ms),
        u64::from(attempt),
        generation,
        u64::from(previous.is_some_and(|row| row.fencing_token == fence)),
        u64::from(same_digest),
        now,
        duration,
    ]
}

fn execute(words: [u64; 14]) -> Result<Decision, LocalLeaseOutboxError> {
    execute_with(words, codex_utils_hia_native::memory_claim_transition)
}

fn execute_with(
    words: [u64; 14],
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Decision, LocalLeaseOutboxError> {
    let mut source = [0_u8; INPUT_BYTES];
    for (word, destination) in words.iter().zip(source.chunks_exact_mut(8)) {
        destination.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; OUTPUT_BYTES];
    let written = invoke(&source, &mut output, &mut [])
        .map_err(|error| boundary(format!("Memory claim native invocation failed: {error}")))?;
    if written != OUTPUT_BYTES as u32 || output[48..] != source || output[..8] != 1_u64.to_le_bytes() {
        return Err(boundary("Memory claim native reply length, version or request binding differs"));
    }
    let mut result = [0_u64; 6];
    for (word, source) in result.iter_mut().zip(output[..48].chunks_exact(8)) {
        let mut bytes = [0_u8; 8];
        bytes.copy_from_slice(source);
        *word = u64::from_le_bytes(bytes);
    }
    decode(words, result)
}

fn decode(words: [u64; 14], result: [u64; 6]) -> Result<Decision, LocalLeaseOutboxError> {
    let [_, disposition, code, attempt, expiry, eligible] = result;
    match disposition {
        0 if code == 0 => {
            let attempt = u32::try_from(attempt)
                .map_err(|_| boundary("Memory claim reply attempt exceeds u32"))?;
            match words[1] {
                0 => {
                    let expected_attempt = if words[2] == 0 {
                        Some(1)
                    } else {
                        words[4].checked_add(1)
                    };
                    if expected_attempt != Some(u64::from(attempt))
                        || !(1..=MAX_DURABLE_DISPATCH_ATTEMPTS).contains(&attempt)
                        || expiry.checked_sub(words[12]) != Some(words[13])
                        || !matches!(eligible.checked_sub(expiry), Some(50 | 100 | 200 | 400 | 800 | 1600 | 3200 | 5000))
                    {
                        return Err(boundary("Memory claim append reply is inconsistent"));
                    }
                }
                1 => {
                    if words[2] != 1
                        || u64::from(attempt) != words[4]
                        || expiry.checked_sub(words[12]) != Some(words[13])
                        || expiry <= words[6]
                        || !matches!(eligible.checked_sub(expiry), Some(50 | 100 | 200 | 400 | 800 | 1600 | 3200 | 5000))
                    {
                        return Err(boundary("Memory claim renewal reply is inconsistent"));
                    }
                }
                2 | 3 => {
                    if words[2] != 1
                        || u64::from(attempt) != words[4]
                        || expiry != words[6]
                        || eligible != words[7]
                    {
                        return Err(boundary("Memory claim transition reply changed stored fields"));
                    }
                }
                _ => return Err(boundary("Memory claim action cannot append")),
            }
            Ok(Decision::Append(Deadlines { attempt, expiry, eligible }))
        }
        1 if code == 0 && [attempt, expiry, eligible] == [0, 0, 0] => {
            let claim_replay = words[1] == 0
                && words[2] == 1
                && words[3] <= 1
                && words[5] == words[9]
                && words[10] == 1
                && words[12] < words[6];
            let settled_replay = words[1] == 3
                && words[2] == 1
                && words[3] == 3
                && words[4] == words[8]
                && words[5] == words[9]
                && words[10] == 1;
            if !claim_replay && !settled_replay {
                return Err(boundary("Memory claim reply requested an unbound replay"));
            }
            Ok(Decision::ReusePrevious)
        }
        2 if [attempt, expiry, eligible] == [0, 0, 0] => {
            let allowed = match words[1] {
                0 => (1..=8).contains(&code),
                1 => (7..=12).contains(&code),
                2 => matches!(code, 9 | 13 | 14),
                3..=5 => matches!(code, 9 | 13),
                _ => false,
            };
            if !allowed {
                return Err(boundary("Memory claim reply has an invalid domain error for this action"));
            }
            Err(domain_error(code, words[7]))
        }
        _ => Err(boundary("Memory claim native reply envelope is invalid")),
    }
}

fn domain_error(code: u64, next_eligible: u64) -> LocalLeaseOutboxError {
    match code {
        1 => LocalLeaseOutboxError::StaleFence(
            "durable dispatch claim is held by a live owner".to_string(),
        ),
        2 => LocalLeaseOutboxError::StaleFence(
            "expired durable dispatch claim requires a strictly newer owner generation".to_string(),
        ),
        3 => LocalLeaseOutboxError::IllegalTransition(format!(
            "durable dispatch retry is not eligible until {next_eligible}"
        )),
        4 => LocalLeaseOutboxError::IllegalTransition(
            "durable dispatch already entered the effect boundary; reconcile instead of retry".to_string(),
        ),
        5 => LocalLeaseOutboxError::IllegalTransition(
            "durable dispatch claim is already terminal".to_string(),
        ),
        6 => LocalLeaseOutboxError::CapacityExceeded {
            resource: "durable dispatch attempts",
            maximum: MAX_DURABLE_DISPATCH_ATTEMPTS as usize,
        },
        7 => LocalLeaseOutboxError::Invalid("dispatch claim lease overflow".to_string()),
        8 => LocalLeaseOutboxError::Invalid("dispatch retry deadline overflow".to_string()),
        9 => LocalLeaseOutboxError::StaleFence("dispatch claim is missing".to_string()),
        10 => LocalLeaseOutboxError::StaleFence(
            "dispatch claim renewal does not match the current claim head".to_string(),
        ),
        11 => LocalLeaseOutboxError::StaleFence("dispatch claim lease already expired".to_string()),
        12 => LocalLeaseOutboxError::Invalid(
            "dispatch claim renewal must extend the lease".to_string(),
        ),
        13 => LocalLeaseOutboxError::StaleFence(
            "dispatch claim transition does not match the current claim head".to_string(),
        ),
        14 => LocalLeaseOutboxError::StaleFence(
            "dispatch claim expired before effect entry".to_string(),
        ),
        _ => boundary("Memory claim native reply has an unknown domain error"),
    }
}

pub(super) fn boundary(message: impl Into<String>) -> LocalLeaseOutboxError {
    LocalLeaseOutboxError::Store(CognitiveStoreError::NativeBoundary(message.into()))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn initial_words() -> [u64; 14] {
        frame(None, Request {
            action: 0, attempt: 0, generation: 7, fence: "fence",
            same_digest: false, now: 1000, duration: 200,
        })
    }

    fn encoded_reply(source: &[u8], output: &mut [u8], result: [u64; 6]) {
        for (word, destination) in result.iter().zip(output[..48].chunks_exact_mut(8)) {
            destination.copy_from_slice(&word.to_le_bytes());
        }
        output[48..].copy_from_slice(source);
    }

    fn assert_boundary(result: Result<Decision, LocalLeaseOutboxError>) {
        assert!(matches!(
            result,
            Err(LocalLeaseOutboxError::Store(CognitiveStoreError::NativeBoundary(_)))
        ));
    }

    #[test]
    fn invocation_failures_cannot_become_stored_corruption_or_domain_failures() {
        for error in [
            NativeAbiError::InvalidRequest,
            NativeAbiError::InsufficientBuffer,
            NativeAbiError::InvalidResult(u64::MAX),
            NativeAbiError::BufferTooLarge {
                buffer: codex_utils_hia_native::NativeBuffer::Source,
                actual: usize::MAX,
            },
        ] {
            assert_boundary(execute_with(initial_words(), |_, _, _| Err(error)));
        }
    }

    #[test]
    fn malformed_replies_are_rejected_before_any_writer_append() {
        let good = [1, 0, 0, 1, 1200, 1250];
        for offset in 0..OUTPUT_BYTES {
            assert_boundary(execute_with(initial_words(), |source, output, workspace| {
                assert!(workspace.is_empty());
                encoded_reply(source, output, good);
                output[offset] ^= 0x80;
                Ok(OUTPUT_BYTES as u32)
            }));
        }
        for written in [0, 1, 159, 161, u32::MAX] {
            assert_boundary(execute_with(initial_words(), |source, output, _| {
                encoded_reply(source, output, good);
                Ok(written)
            }));
        }
    }

    #[test]
    fn unknown_error_codes_and_invalid_envelopes_never_reuse_or_fall_back() {
        for reply in [
            [1, 3, 0, 0, 0, 0],
            [1, 1, 0, 0, 0, 0],
            [1, 2, 0, 0, 0, 0],
            [1, 2, 15, 0, 0, 0],
            [1, 2, 9, 0, 0, 0],
            [1, 2, 7, 1, 0, 0],
            [1, 0, 0, 0, 1200, 1250],
            [1, 0, 0, 1, 1201, 1251],
            [1, 0, 0, 1, 1200, 1249],
            [1, 0, 0, u64::MAX, 1200, 1250],
        ] {
            assert_boundary(execute_with(initial_words(), |source, output, _| {
                encoded_reply(source, output, reply);
                Ok(OUTPUT_BYTES as u32)
            }));
        }
    }
}
