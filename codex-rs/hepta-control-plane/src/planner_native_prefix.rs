//! Admission of the native prefix result and its stable candidate permutation.
use super::super::GlobalStateSnapshotV1;
use super::super::PlannerError;
use super::super::PlanningRequestV1;
use super::PlanResult;
use super::codec;
use super::reply;

pub(super) fn decode(
    snapshot: &GlobalStateSnapshotV1,
    request: &PlanningRequestV1,
    source: &[u8],
    output: &[u8],
) -> PlanResult<(Vec<usize>, u64)> {
    let result = reply::open(source, output)?;
    let status = result.header[2];
    if status > 5 || result.header[3] != 0 || result.header[4] != 0 {
        return Err("prefix header");
    }
    let invalid = [
        request.evaluation_policy_digest.is_zero(),
        request.resource_profile_digest.is_zero(),
        request.deadline_micros <= request.now_micros,
        request.candidates.is_empty() || request.candidates.len() > 128,
        request.resource_reservations.is_empty() || request.resource_reservations.len() > 32,
    ];
    for (index, &condition) in invalid.iter().enumerate() {
        let code = index as u64 + 1;
        if (status == 0 || code < status) && condition {
            return Err("prefix first error");
        }
        if code == status && !condition {
            return Err("prefix error witness");
        }
    }
    if status != 0 {
        if result.header[5] != 0 || result.header[6] != 0 || !reply::zero(result.body) {
            return Err("prefix error body");
        }
        return Ok(Err(match status {
            1 => PlannerError::EmptyDigest("evaluation policy"),
            2 => PlannerError::EmptyDigest("resource profile"),
            3 => PlannerError::InvalidTime("planning deadline"),
            4 => PlannerError::LimitExceeded("plan candidates"),
            5 => PlannerError::LimitExceeded("resource reservations"),
            _ => return Err("prefix status"),
        }));
    }
    let expires = result.header[6];
    if result.header[5] != request.candidates.len() as u64
        || expires > snapshot.expires_at_micros
        || expires > request.deadline_micros
        || (expires != snapshot.expires_at_micros && expires != request.deadline_micros)
    {
        return Err("prefix expiry or count");
    }
    let order = reply::permutation(result.body, request.candidates.len(), 128, |left, right| {
        request.candidates[left]
            .candidate_id
            .cmp(&request.candidates[right].candidate_id)
    })?;
    Ok(Ok((order, expires)))
}

pub(super) fn run(
    snapshot: &GlobalStateSnapshotV1,
    request: &PlanningRequestV1,
) -> PlanResult<(Vec<usize>, u64)> {
    let source = codec::prefix(snapshot, request);
    let output = codec::invoke(&source)?;
    decode(snapshot, request, &source, &output)
}
