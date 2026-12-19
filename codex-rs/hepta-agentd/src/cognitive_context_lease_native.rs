//! Pure lease plans. The existing Agentd host owns clock sampling, its mutex,
//! and every mutation of the process-local lease table.
use std::collections::BTreeMap;
use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_utils_hia_native::NativeAbiError;

use super::CONTEXT_PLAN_LEASE_CAPACITY;
use super::CognitiveContextError;
use super::CognitiveContextPlan;
use super::ContextPlanLeaseV1;
use super::conflict;

const HEADER: usize = 160;
const ROW: usize = 192;
const REPLY_HEADER: usize = 32;

#[derive(Clone, Copy)]
enum Operation<'a> {
    Cleanup,
    Validate {
        key: &'a str,
        wire: &'a str,
        retrieval: Option<Digest32>,
        ranker: Option<Digest32>,
    },
}

pub(super) fn cleanup(
    leases: &mut BTreeMap<String, ContextPlanLeaseV1>,
    origin: Instant,
    now: Instant,
) -> Result<(), CognitiveContextError> {
    cleanup_with(
        leases,
        origin,
        now,
        codex_utils_hia_native::cognitive_context_lease,
    )
}

fn cleanup_with(
    leases: &mut BTreeMap<String, ContextPlanLeaseV1>,
    origin: Instant,
    now: Instant,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<(), CognitiveContextError> {
    let source = encode(leases, origin, now, Operation::Cleanup)?;
    let (_, indices) = evaluate(&source, Operation::Cleanup, invoke)?;
    let mut selected = indices.into_iter().peekable();
    let removals: Vec<String> = leases
        .keys()
        .enumerate()
        .filter_map(|(index, key)| {
            if selected.peek() == Some(&index) {
                selected.next();
                Some(key.clone())
            } else {
                None
            }
        })
        .collect();
    // All native output, including every removal index, was checked before
    // any mutation. The caller still holds the original mutex throughout.
    for key in removals {
        leases.remove(&key);
    }
    Ok(())
}

#[allow(clippy::too_many_arguments)]
pub(super) fn validate(
    leases: &BTreeMap<String, ContextPlanLeaseV1>,
    origin: Instant,
    now: Instant,
    key: &str,
    plan: &CognitiveContextPlan,
    retrieval: Option<Digest32>,
    ranker: Option<Digest32>,
) -> Result<(), CognitiveContextError> {
    validate_with(
        leases,
        origin,
        now,
        Operation::Validate {
            key,
            wire: &plan.plan_receipt_digest,
            retrieval,
            ranker,
        },
        codex_utils_hia_native::cognitive_context_lease,
    )
}

fn validate_with(
    leases: &BTreeMap<String, ContextPlanLeaseV1>,
    origin: Instant,
    now: Instant,
    operation: Operation<'_>,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<(), CognitiveContextError> {
    let source = encode(leases, origin, now, operation)?;
    let (status, _) = evaluate(&source, operation, invoke)?;
    let message = match status {
        0 => return Ok(()),
        1 => "context plan is unknown to this Agent generation",
        2 => "context plan monotonic lease expired",
        3 => "context plan receipt changed before final use",
        4 => "context retrieval profile changed before final use",
        5 => "context ranker policy changed before final use",
        6 => "context plan lease lost its authenticated binding",
        value => return Err(unavailable(NativeAbiError::InvalidResult(value))),
    };
    Err(conflict(message))
}

fn encode(
    leases: &BTreeMap<String, ContextPlanLeaseV1>,
    origin: Instant,
    now: Instant,
    operation: Operation<'_>,
) -> Result<Vec<u8>, CognitiveContextError> {
    // This private map starts empty and the original registration path keeps
    // at most 1024 entries. There is no new limit on a public caller's strings.
    if leases.len() > CONTEXT_PLAN_LEASE_CAPACITY {
        return Err(unavailable(NativeAbiError::InvalidRequest));
    }
    let (key, wire, retrieval, ranker) = match operation {
        Operation::Cleanup => (None, None, None, None),
        Operation::Validate {
            key,
            wire,
            retrieval,
            ranker,
        } => (Some(key), Some(wire), retrieval, ranker),
    };
    // Intern complete strings, including arbitrarily long or non-ASCII wire
    // receipts. This preserves exact equality; HIA makes every lease decision.
    let keys = intern(leases.keys().map(String::as_str).chain(key));
    let receipts = intern(
        leases
            .values()
            .map(|lease| lease.wire_receipt_digest.as_str())
            .chain(wire),
    );
    let mut source = vec![0_u8; HEADER + ROW * leases.len()];
    put(&mut source, 0, 1);
    put(&mut source, 16, leases.len() as u64);
    timestamp(&mut source, 40, now, origin)?;
    put(&mut source, 144, CONTEXT_PLAN_LEASE_CAPACITY as u64);
    if let (Some(key), Some(wire)) = (key, wire) {
        put(&mut source, 8, 1);
        put(&mut source, 24, keys[key]);
        put(&mut source, 32, receipts[wire]);
        optional_digest(&mut source, 64, retrieval);
        optional_digest(&mut source, 104, ranker);
    }
    for (index, (key, lease)) in leases.iter().enumerate() {
        let row = HEADER + ROW * index;
        put(&mut source, row, keys[key.as_str()]);
        put(
            &mut source,
            row + 8,
            receipts[lease.wire_receipt_digest.as_str()],
        );
        timestamp(&mut source, row + 16, lease.expires_at, origin)?;
        source[row + 40..row + 72].copy_from_slice(lease.authenticated_receipt_digest.as_array());
        source[row + 72..row + 104].copy_from_slice(lease.request_binding_digest.as_array());
        optional_digest(&mut source, row + 104, lease.retrieval_context_digest);
        optional_digest(&mut source, row + 144, lease.ranker_policy_digest);
    }
    Ok(source)
}

fn intern<'a>(values: impl Iterator<Item = &'a str>) -> BTreeMap<&'a str, u64> {
    let mut values: BTreeMap<&str, u64> = values.map(|value| (value, 0)).collect();
    for (index, id) in values.values_mut().enumerate() {
        *id = index as u64 + 1;
    }
    values
}

fn timestamp(
    source: &mut [u8],
    at: usize,
    value: Instant,
    origin: Instant,
) -> Result<(), CognitiveContextError> {
    let nonnegative = value >= origin;
    let duration = if nonnegative {
        value.checked_duration_since(origin)
    } else {
        origin.checked_duration_since(value)
    }
    .ok_or_else(|| unavailable(NativeAbiError::InvalidRequest))?;
    put(source, at, u64::from(nonnegative));
    put(source, at + 8, duration.as_secs());
    put(source, at + 16, u64::from(duration.subsec_nanos()));
    Ok(())
}

fn optional_digest(source: &mut [u8], at: usize, digest: Option<Digest32>) {
    if let Some(digest) = digest {
        put(source, at, 1);
        source[at + 8..at + 40].copy_from_slice(digest.as_array());
    }
}

fn put(bytes: &mut [u8], at: usize, value: u64) {
    bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
}

fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(bytes[at..at + 8].try_into().expect("validated frame word"))
}

fn evaluate(
    source: &[u8],
    operation: Operation<'_>,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<(u64, Vec<usize>), CognitiveContextError> {
    let count = (source.len() - HEADER) / ROW;
    let cleanup = matches!(operation, Operation::Cleanup);
    let base = REPLY_HEADER + source.len();
    let capacity = base + if cleanup { count * 8 } else { 0 };
    let mut output = vec![0xa5_u8; capacity];
    let written = invoke(source, &mut output, &mut []).map_err(unavailable)? as usize;
    let invalid = || unavailable(NativeAbiError::InvalidResult(written as u64));
    if written < base
        || written > capacity
        || word(&output, 0) != 1
        || word(&output, 24) != 0
        || output[REPLY_HEADER..base] != *source
    {
        return Err(invalid());
    }
    let status = word(&output, 8);
    let removed = usize::try_from(word(&output, 16)).map_err(|_| invalid())?;
    if removed > count
        || written != base + removed * 8
        || (cleanup && status != 0)
        || (!cleanup && (removed != 0 || status > 6))
    {
        return Err(invalid());
    }
    let mut indices = Vec::with_capacity(removed);
    for at in (base..written).step_by(8) {
        let index = usize::try_from(word(&output, at)).map_err(|_| invalid())?;
        if index >= count || indices.last().is_some_and(|previous| *previous >= index) {
            return Err(invalid());
        }
        indices.push(index);
    }
    Ok((status, indices))
}

fn unavailable(error: NativeAbiError) -> CognitiveContextError {
    CognitiveContextError::ReadUnavailable(format!("native context plan lease failed: {error}"))
}

#[cfg(test)]
#[path = "cognitive_context_lease_native_tests.rs"]
mod tests;
