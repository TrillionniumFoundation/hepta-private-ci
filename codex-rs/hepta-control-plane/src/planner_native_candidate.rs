//! Verify all canonical permutations and the first domain error before moving an object.
use super::super::GlobalStateSnapshotV1;
use super::super::OwnerReadinessV1;
use super::super::PlanCandidateV1;
use super::super::PlannerError;
use super::PlanResult;
use super::codec;
use super::reply;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

pub(super) struct CandidateOrder {
    pub(super) owners: Vec<usize>,
    pub(super) payloads: Vec<usize>,
    pub(super) costs: Vec<usize>,
}
fn first_equal(order: &[usize], same: impl Fn(usize, usize) -> bool) -> Option<usize> {
    order
        .windows(2)
        .position(|pair| same(pair[0], pair[1]))
        .map(|index| index + 1)
}
pub(super) fn decode(
    snapshot: &GlobalStateSnapshotV1,
    candidate: &PlanCandidateV1,
    previous: Option<&StableId>,
    source: &[u8],
    output: &[u8],
) -> PlanResult<CandidateOrder> {
    let result = reply::open(source, output)?;
    let status = result.header[2];
    if !(status == 0 || (6..=17).contains(&status)) || result.header[4..7] != [0, 0, 0] {
        return Err("candidate header");
    }
    let early = [
        candidate.plan_digest.is_zero(),
        previous.is_some_and(|id| id == &candidate.candidate_id),
        candidate.required_owner_ids.len() > 32,
        candidate.final_payload_digests.len() > 64,
        candidate.resource_costs.len() > 32,
        candidate.candidate_id.as_str() == "abstain" && !candidate.final_payload_digests.is_empty(),
        candidate
            .final_payload_digests
            .iter()
            .any(|digest| digest.is_zero()),
    ];
    for (index, &condition) in early.iter().enumerate() {
        let code = index as u64 + 6;
        if (status == 0 || code < status) && condition {
            return Err("candidate first error");
        }
        if code == status && !condition {
            return Err("candidate error witness");
        }
    }
    if (6..=12).contains(&status) {
        if result.header[3] != 0 || !reply::zero(result.body) {
            return Err("candidate early error body");
        }
        return Ok(Err(match status {
            6 => PlannerError::EmptyDigest("candidate plan"),
            7 => PlannerError::DuplicateCandidate(candidate.candidate_id.to_string()),
            8 => PlannerError::LimitExceeded("candidate required owners"),
            9 => PlannerError::LimitExceeded("candidate payloads"),
            10 => PlannerError::LimitExceeded("candidate resource axes"),
            11 => PlannerError::AbstainUnavailable,
            12 => PlannerError::EmptyDigest("candidate final payload"),
            _ => return Err("candidate early status"),
        }));
    }
    let owners = reply::permutation(
        &result.body[..256],
        candidate.required_owner_ids.len(),
        32,
        |a, b| candidate.required_owner_ids[a].cmp(&candidate.required_owner_ids[b]),
    )?;
    let payloads = reply::permutation(
        &result.body[256..768],
        candidate.final_payload_digests.len(),
        64,
        |a, b| candidate.final_payload_digests[a].cmp(&candidate.final_payload_digests[b]),
    )?;
    let costs = reply::permutation(
        &result.body[768..],
        candidate.resource_costs.len(),
        32,
        |a, b| candidate.resource_costs[a].cmp(&candidate.resource_costs[b]),
    )?;
    let witnesses = [
        first_equal(&owners, |a, b| {
            candidate.required_owner_ids[a] == candidate.required_owner_ids[b]
        }),
        first_equal(&payloads, |a, b| {
            candidate.final_payload_digests[a] == candidate.final_payload_digests[b]
        }),
        first_equal(&costs, |a, b| {
            candidate.resource_costs[a].axis == candidate.resource_costs[b].axis
        }),
        costs
            .iter()
            .position(|&index| candidate.resource_costs[index].value < FixedQ32::ZERO),
        owners.iter().position(|&index| {
            !snapshot.owner_summaries.iter().any(|summary| {
                summary.owner_id == candidate.required_owner_ids[index]
                    && summary.readiness == OwnerReadinessV1::Ready
            })
        }),
    ];
    for (index, &witness) in witnesses.iter().enumerate() {
        let code = index as u64 + 13;
        if (status == 0 || code < status) && witness.is_some() {
            return Err("candidate normalized first error");
        }
        if code == status && witness.map(|value| value as u64) != Some(result.header[3]) {
            return Err("candidate normalized witness");
        }
    }
    if status != 0 {
        let ordinal =
            usize::try_from(result.header[3]).map_err(|_| "candidate witness conversion")?;
        return Ok(Err(match status {
            13 => PlannerError::DuplicateOwner(
                candidate.required_owner_ids[owners[ordinal]].to_string(),
            ),
            14 => PlannerError::DuplicateCandidate(format!(
                "candidate {} contains a duplicate final payload digest",
                candidate.candidate_id
            )),
            15 => PlannerError::DuplicateResourceAxis(
                candidate.resource_costs[costs[ordinal]].axis.to_string(),
            ),
            16 => PlannerError::InvalidResourceReservation(candidate.candidate_id.to_string()),
            17 => PlannerError::UnknownCandidateOwner {
                candidate: candidate.candidate_id.to_string(),
                owner: candidate.required_owner_ids[owners[ordinal]].to_string(),
            },
            _ => return Err("candidate normalized status"),
        }));
    }
    if result.header[3] != 0 {
        return Err("candidate success witness");
    }
    Ok(Ok(CandidateOrder {
        owners,
        payloads,
        costs,
    }))
}

pub(super) fn run(
    snapshot: &GlobalStateSnapshotV1,
    candidate: &PlanCandidateV1,
    rank: usize,
    previous: Option<&StableId>,
) -> PlanResult<CandidateOrder> {
    let source = codec::candidate(snapshot, candidate, rank, previous);
    let output = codec::invoke(&source)?;
    decode(snapshot, candidate, previous, &source, &output)
}
