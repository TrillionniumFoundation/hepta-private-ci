//! Pure snapshot validation and canonical encoding; no clock or I/O observations.

use super::*;

pub(super) fn initial_state(workspace_reservations_sha256: String) -> DurableFleetStateV1 {
    let ledger = LeaseLedger::new();
    DurableFleetStateV1 {
        schema_version: DURABLE_FLEET_STATE_SCHEMA_VERSION,
        generation: 0,
        time_floor_ms: 0,
        previous_state_sha256: state_anchor_digest(),
        fleet_hosts: BTreeMap::new(),
        fleet_host_incarnations: BTreeMap::new(),
        fleet_capacity_observations: BTreeMap::new(),
        fleet_grants: ledger.snapshot(),
        fleet_resource_totals: BTreeMap::new(),
        fleet_revocation_frontier: None,
        workspace_reservations_sha256,
        fleet_operation_receipts: VecDeque::new(),
        compacted_operation_receipts: 0,
        compacted_operation_receipts_sha256: operation_anchor_digest(),
        content_sha256: String::new(),
    }
}

pub(super) fn validate_state(
    state: &DurableFleetStateV1,
    clock: Arc<dyn FleetClock>,
) -> Result<(), DurableFleetError> {
    if state.schema_version != DURABLE_FLEET_STATE_SCHEMA_VERSION
        || state.fleet_operation_receipts.len() > MAX_DURABLE_OPERATION_RECEIPTS
        || !valid_digest(&state.previous_state_sha256)
        || !valid_digest(&state.workspace_reservations_sha256)
        || !valid_digest(&state.compacted_operation_receipts_sha256)
        || state.content_sha256 != state_digest(state)?
    {
        return Err(DurableFleetError::CorruptState);
    }
    if state.fleet_host_incarnations.len() > crate::MAX_HOSTS {
        return Err(DurableFleetError::CorruptState);
    }
    for (host_id, record) in &state.fleet_host_incarnations {
        record.validate()?;
        if host_id != &record.host_id {
            return Err(DurableFleetError::CorruptState);
        }
        if let Some(host) = state.fleet_hosts.get(host_id)
            && (host.generation != record.generation
                || host.failure_domain_id != record.failure_domain_id)
        {
            return Err(DurableFleetError::CorruptState);
        }
    }
    let mut operation_ids = BTreeSet::new();
    if (state.generation == 0) != state.fleet_operation_receipts.is_empty()
        || state
            .fleet_operation_receipts
            .back()
            .is_some_and(|receipt| {
                receipt.committed_generation != state.generation
                    || receipt.committed_at_ms != state.time_floor_ms
            })
        || (state.generation == 0 && state.time_floor_ms != 0)
    {
        return Err(DurableFleetError::CorruptState);
    }
    let mut previous_receipt: Option<&FleetOperationReceiptV1> = None;
    for receipt in &state.fleet_operation_receipts {
        match (receipt.operation_kind, &receipt.issued_grant_digest) {
            (FleetOperationKindV1::Issue, Some(digest))
                if valid_digest(digest)
                    && receipt.lease_receipt.is_some()
                    && receipt.authority_witness.is_some() => {}
            (FleetOperationKindV1::Issue, _) => return Err(DurableFleetError::CorruptState),
            (_, None) => {}
            (_, Some(_)) => return Err(DurableFleetError::CorruptState),
        }
        validate_operation_id(&receipt.operation_id)?;
        if !valid_digest(&receipt.operation_digest)
            || receipt.committed_generation == 0
            || receipt.committed_generation > state.generation
            || receipt.committed_at_ms > state.time_floor_ms
            || previous_receipt.is_some_and(|previous| {
                previous.committed_generation.checked_add(1) != Some(receipt.committed_generation)
                    || previous.committed_at_ms > receipt.committed_at_ms
            })
            || !operation_ids.insert(receipt.operation_id.as_str())
        {
            return Err(DurableFleetError::CorruptState);
        }
        if let Some(witness) = &receipt.authority_witness {
            witness
                .validate()
                .map_err(|_| DurableFleetError::CorruptState)?;
        }
        previous_receipt = Some(receipt);
    }
    if let Some(snapshot) = &state.fleet_revocation_frontier {
        snapshot.validate_shape()?;
    }
    let ledger = LeaseLedger::from_snapshot(clock, state.fleet_grants.clone())?;
    if ledger.reserved_by_host().clone() != state.fleet_resource_totals {
        return Err(DurableFleetError::CorruptState);
    }
    if state.fleet_hosts.len() != state.fleet_capacity_observations.len()
        || state.fleet_hosts.len() != state.fleet_grants.hosts.len()
    {
        return Err(DurableFleetError::CorruptState);
    }
    for (host_id, observation) in &state.fleet_capacity_observations {
        observation.validate()?;
        let host = state
            .fleet_hosts
            .get(host_id)
            .ok_or(DurableFleetError::CorruptState)?;
        let ledger_host = state
            .fleet_grants
            .hosts
            .get(host_id)
            .ok_or(DurableFleetError::CorruptState)?;
        if host.host_id != observation.host_id
            || host_id != &observation.host_id
            || observation.observed_at_ms > state.time_floor_ms
            || host.failure_domain_id != observation.failure_domain_id
            || host.generation != observation.host_generation
            || ledger_host != &observation.host_observation()?
        {
            return Err(DurableFleetError::CorruptState);
        }
    }
    Ok(())
}

pub(super) fn append_operation(
    state: &mut DurableFleetStateV1,
    operation: FleetOperationReceiptV1,
) -> Result<(), DurableFleetError> {
    state.fleet_operation_receipts.push_back(operation);
    while state.fleet_operation_receipts.len() > MAX_DURABLE_OPERATION_RECEIPTS {
        let removed = state
            .fleet_operation_receipts
            .pop_front()
            .ok_or(DurableFleetError::CorruptState)?;
        let encoded = serde_json::to_vec(&removed)?;
        let mut digest = Sha256::new();
        digest.update(b"hepta.runtime.fleet.operation-receipt-chain.v1\0");
        digest.update(state.compacted_operation_receipts_sha256.as_bytes());
        digest.update(encoded);
        state.compacted_operation_receipts_sha256 = format!("{:x}", digest.finalize());
        state.compacted_operation_receipts = state
            .compacted_operation_receipts
            .checked_add(1)
            .ok_or(DurableFleetError::ArithmeticOverflow)?;
    }
    Ok(())
}

pub(super) fn operation_digest<T: Serialize>(
    domain: &[u8],
    value: &T,
) -> Result<String, DurableFleetError> {
    let encoded = serde_json::to_vec(value)?;
    let mut digest = Sha256::new();
    digest.update(b"hepta.runtime.fleet.operation.v1\0");
    digest.update(domain);
    digest.update([0]);
    digest.update(encoded);
    Ok(format!("{:x}", digest.finalize()))
}

pub(super) fn state_digest(state: &DurableFleetStateV1) -> Result<String, DurableFleetError> {
    let mut candidate = state.clone();
    candidate.content_sha256.clear();
    let encoded = serde_json::to_vec(&candidate)?;
    let mut digest = Sha256::new();
    digest.update(b"hepta.runtime.fleet.durable-state.v1\0");
    digest.update(encoded);
    Ok(format!("{:x}", digest.finalize()))
}

pub(super) fn state_anchor_digest() -> String {
    format!(
        "{:x}",
        Sha256::digest(b"hepta.runtime.fleet.state-anchor.v1")
    )
}

pub(super) fn operation_anchor_digest() -> String {
    format!(
        "{:x}",
        Sha256::digest(b"hepta.runtime.fleet.operation-anchor.v1")
    )
}

pub(super) fn parse_state_generation(name: &str) -> Result<Option<u64>, DurableFleetError> {
    if !name.starts_with(STATE_FILE_PREFIX) {
        return Ok(None);
    }
    let value = name
        .strip_prefix(STATE_FILE_PREFIX)
        .and_then(|value| value.strip_suffix(STATE_FILE_SUFFIX))
        .filter(|value| value.len() == 20 && value.bytes().all(|byte| byte.is_ascii_digit()))
        .ok_or(DurableFleetError::CorruptState)?;
    value
        .parse::<u64>()
        .map(Some)
        .map_err(|_| DurableFleetError::CorruptState)
}

pub(super) fn state_name(generation: u64) -> String {
    format!("{STATE_FILE_PREFIX}{generation:020}{STATE_FILE_SUFFIX}")
}

pub(super) fn next_generation(generation: u64) -> Result<u64, DurableFleetError> {
    generation
        .checked_add(1)
        .ok_or(DurableFleetError::ArithmeticOverflow)
}

pub(super) fn validate_operation_id(value: &str) -> Result<(), DurableFleetError> {
    if value.is_empty()
        || value.len() > 128
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"._:-".contains(&byte))
    {
        return Err(DurableFleetError::InvalidOperationId);
    }
    Ok(())
}

pub(super) fn valid_digest(value: &str) -> bool {
    value.len() == 64
        && !value.bytes().all(|byte| byte == b'0')
        && value
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
}

pub(super) fn usize_to_u64(value: usize) -> Result<u64, DurableFleetError> {
    u64::try_from(value).map_err(|_| DurableFleetError::ArithmeticOverflow)
}
