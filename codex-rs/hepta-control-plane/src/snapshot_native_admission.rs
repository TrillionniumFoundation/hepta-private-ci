//! Validate the complete reply before any source object is moved or published.
use super::super::OwnerReadinessV1;
use super::super::OwnerSummaryV1;
use super::super::PlannerError;
use super::super::SnapshotRequestV1;
use super::codec;
use super::relations::Admission;
use super::relations::membership;
use super::relations::permutation;
use super::relations::zero;

pub(super) struct Admitted {
    pub required: Vec<usize>,
    pub owners: Vec<usize>,
    pub missing: Vec<bool>,
    pub flags: Vec<u32>,
    pub expiry: u64,
}

fn prefix(request: &SnapshotRequestV1, owners: usize) -> Option<(u64, PlannerError)> {
    for (index, (value, label)) in [
        (request.objective_digest, "objective"),
        (request.configuration_digest, "configuration"),
        (request.revocation_frontier_digest, "revocation frontier"),
        (request.snapshot_policy_digest, "snapshot policy"),
    ]
    .into_iter()
    .enumerate()
    {
        if value.is_zero() {
            return Some(((index + 1) as u64, PlannerError::EmptyDigest(label)));
        }
    }
    if request.maximum_owner_age_micros == 0 {
        return Some((5, PlannerError::InvalidTime("maximum owner age")));
    }
    if request.expires_at_micros <= request.collected_at_micros {
        return Some((6, PlannerError::InvalidTime("snapshot expiry")));
    }
    if request.required_owner_ids.len() > 32 || owners > 32 {
        return Some((7, PlannerError::LimitExceeded("owners")));
    }
    None
}
fn error(
    output: &[u8],
    code: u64,
    witness: usize,
    error: PlannerError,
) -> Admission<Result<Admitted, PlannerError>> {
    if codec::word(output, 8) != code
        || codec::word(output, 16) != witness as u64
        || codec::word(output, 32) != 0
        || codec::word(output, 40) != 0
        || !zero(&output[codec::MISSING..])
    {
        return Err("snapshot domain first-error or zero-result witness");
    }
    Ok(Err(error))
}

pub(super) fn decode(
    request: &SnapshotRequestV1,
    owners: &[OwnerSummaryV1],
    public: bool,
    source: &[u8],
    output: &[u8],
) -> Admission<Result<Admitted, PlannerError>> {
    if source.len() != codec::SOURCE
        || output.len() != codec::REPLY
        || source != codec::encode(request, owners, public)
        || &output[64..codec::BODY] != source
        || codec::word(output, 0) != 1
        || codec::word(output, 24) != 0
        || codec::word(output, 48) != 0
        || codec::word(output, 56) != 0
    {
        return Err("snapshot reply frame or complete input echo");
    }
    if request.required_owner_ids.len() > 32 || owners.len() > 32 {
        if !zero(&output[codec::BODY..]) {
            return Err("snapshot oversized input cannot carry row witnesses");
        }
        let (code, cause) = if public {
            (7, PlannerError::LimitExceeded("owners"))
        } else {
            prefix(request, owners.len()).ok_or("snapshot absent oversized-input error")?
        };
        return error(output, code, 0, cause);
    }
    let required = permutation(
        &request.required_owner_ids,
        &output[codec::REQUIRED_ORDER..codec::REQUIRED_ORDER + 128],
        |value| value,
    )?;
    let ordered_owners = permutation(
        owners,
        &output[codec::OWNER_ORDER..codec::OWNER_ORDER + 128],
        |value| &value.owner_id,
    )?;
    if !zero(&output[codec::OWNER_REQUIRED + owners.len() * 4..codec::OWNER_REQUIRED + 128])
        || !zero(&output[codec::REQUIRED_OWNER + required.len() * 4..codec::REQUIRED_OWNER + 128])
    {
        return Err("snapshot membership extent");
    }
    let mut owner_members = Vec::with_capacity(owners.len());
    for (rank, source) in ordered_owners.iter().enumerate() {
        owner_members.push(membership(
            &request.required_owner_ids,
            &required,
            &owners[*source].owner_id,
            codec::index(output, codec::OWNER_REQUIRED + rank * 4),
            |value| value,
        )?);
    }
    let mut required_members = Vec::with_capacity(required.len());
    for (rank, source) in required.iter().enumerate() {
        required_members.push(membership(
            owners,
            &ordered_owners,
            &request.required_owner_ids[*source],
            codec::index(output, codec::REQUIRED_OWNER + rank * 4),
            |value| &value.owner_id,
        )?);
    }
    if public {
        if let Some(rank) = owner_members.iter().position(|present| !present) {
            return error(output, 18, rank + 1, PlannerError::IncompleteSnapshot);
        }
    }
    if let Some((code, cause)) = prefix(request, owners.len()) {
        return error(output, code, 0, cause);
    }
    for (rank, pair) in required.windows(2).enumerate() {
        if request.required_owner_ids[pair[0]] == request.required_owner_ids[pair[1]] {
            return error(
                output,
                8,
                rank + 2,
                PlannerError::DuplicateOwner(request.required_owner_ids[pair[0]].to_string()),
            );
        }
    }
    for (rank, pair) in ordered_owners.windows(2).enumerate() {
        if owners[pair[0]].owner_id == owners[pair[1]].owner_id {
            return error(
                output,
                9,
                rank + 2,
                PlannerError::DuplicateOwner(owners[pair[0]].owner_id.to_string()),
            );
        }
    }
    for (rank, original) in ordered_owners.iter().enumerate() {
        let owner = &owners[*original];
        let cause = if !owner_members[rank] {
            Some((
                10,
                PlannerError::DuplicateOwner(format!(
                    "unexpected owner summary outside required-owner set: {}",
                    owner.owner_id,
                )),
            ))
        } else if owner.configuration_digest.is_zero() {
            Some((11, PlannerError::EmptyDigest("owner configuration")))
        } else if owner.source_frontier_digest.is_zero() {
            Some((12, PlannerError::EmptyDigest("owner source frontier")))
        } else if owner.support_digest.is_zero() {
            Some((13, PlannerError::EmptyDigest("owner support")))
        } else if owner.objective_digest != request.objective_digest {
            Some((14, PlannerError::MixedObjective))
        } else if owner.body_generation != request.body_generation {
            Some((15, PlannerError::MixedBodyGeneration))
        } else if owner.configuration_digest != request.configuration_digest {
            Some((16, PlannerError::MixedConfiguration))
        } else if owner.observed_at_micros > request.collected_at_micros {
            Some((
                17,
                PlannerError::FutureOwnerSummary(owner.owner_id.to_string()),
            ))
        } else {
            None
        };
        if let Some((code, cause)) = cause {
            return error(output, code, rank + 1, cause);
        }
    }
    if codec::word(output, 8) != 0
        || codec::word(output, 16) != 0
        || !zero(&output[codec::MISSING + required.len() * 4..codec::MISSING + 128])
        || !zero(&output[codec::FLAGS + owners.len() * 4..codec::FLAGS + 128])
    {
        return Err("snapshot false domain error or success extent");
    }
    let mut missing = Vec::with_capacity(required.len());
    for (rank, present) in required_members.iter().enumerate() {
        let flag = codec::index(output, codec::MISSING + rank * 4);
        if flag != u32::from(!present) {
            return Err("snapshot missing-owner classification");
        }
        missing.push(flag == 1);
    }
    let mut flags = Vec::with_capacity(owners.len());
    for (rank, original) in ordered_owners.iter().enumerate() {
        let owner = &owners[*original];
        let age = request
            .collected_at_micros
            .checked_sub(owner.observed_at_micros)
            .ok_or("snapshot future owner in success reply")?;
        let stale = owner.expires_at_micros <= request.collected_at_micros
            || age > request.maximum_owner_age_micros;
        let unavailable = owner.readiness != OwnerReadinessV1::Ready;
        let expected = u32::from(stale) + 2 * u32::from(unavailable);
        let actual = codec::index(output, codec::FLAGS + rank * 4);
        if actual != expected {
            return Err("snapshot stale or unavailable classification");
        }
        flags.push(actual);
    }
    let origin = usize::try_from(codec::word(output, 32))
        .map_err(|_| "snapshot expiry origin conversion")?;
    let expiry = codec::word(output, 40);
    if origin > owners.len() {
        return Err("snapshot expiry origin range");
    }
    if origin == owners.len() {
        if expiry != request.expires_at_micros {
            return Err("snapshot request expiry witness");
        }
    } else if expiry != owners[ordered_owners[origin]].expires_at_micros
        || expiry >= request.expires_at_micros
    {
        return Err("snapshot owner expiry witness");
    }
    for (rank, original) in ordered_owners.iter().enumerate() {
        let bound = owners[*original].expires_at_micros;
        if expiry > bound || (origin < owners.len() && rank < origin && expiry == bound) {
            return Err("snapshot minimum expiry or first-origin witness");
        }
    }
    Ok(Ok(Admitted {
        required,
        owners: ordered_owners,
        missing,
        flags,
        expiry,
    }))
}
