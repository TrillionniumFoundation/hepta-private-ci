//! Persistence boundaries for metadata-only lease lifecycle state.

#[cfg(not(windows))]
use std::fs::File;
#[cfg(not(windows))]
use std::io::Write;
#[cfg(not(windows))]
use std::path::Path;

use super::LeaseOperationKindV1;
use super::LeaseOperationStateV1;
use super::LeaseOperationV1;
use super::LeaseRegistryErrorV1;
use super::MAX_METADATA_BYTES;
use super::MAX_RECORDS;
use super::SCHEMA_VERSION;
use super::SecretLeaseMetadataV1;
use super::SecretLeaseStateV1;
use super::StoredRegistryV1;

#[cfg(test)]
#[derive(Clone, Copy, Eq, PartialEq)]
pub(super) enum PersistFailure {
    BeforeRename,
    AfterRename,
}

pub(super) fn validate_state(state: &StoredRegistryV1) -> Result<(), LeaseRegistryErrorV1> {
    if state.schema_version != SCHEMA_VERSION
        || state.operations.len() > MAX_RECORDS
        || state.leases.len() > MAX_RECORDS
    {
        return Err(LeaseRegistryErrorV1::CorruptState);
    }
    for (id, operation) in &state.operations {
        if id != &operation.operation_id
            || !identifier(id)
            || operation.semantic_sha256 == [0; 32]
            || operation
                .lease_id
                .as_deref()
                .is_some_and(|value| !identifier(value))
        {
            return Err(LeaseRegistryErrorV1::CorruptState);
        }
        match (operation.kind, operation.lease_id.as_ref()) {
            (LeaseOperationKindV1::Issue, None) => {}
            (LeaseOperationKindV1::Renew | LeaseOperationKindV1::Revoke, Some(lease_id))
                if state.leases.contains_key(lease_id) => {}
            _ => return Err(LeaseRegistryErrorV1::CorruptState),
        }
    }
    for (id, lease) in &state.leases {
        if id != &lease.lease_id {
            return Err(LeaseRegistryErrorV1::CorruptState);
        }
        validate_lease(lease).map_err(|_| LeaseRegistryErrorV1::CorruptState)?;
    }
    Ok(())
}

pub(super) fn validate_lease(lease: &SecretLeaseMetadataV1) -> Result<(), LeaseRegistryErrorV1> {
    if !identifier(&lease.lease_id)
        || !identifier(&lease.secret_reference_id)
        || !identifier(&lease.consumer_id)
        || lease.scope_sha256 == [0; 32]
        || lease.provider_metadata_sha256 == [0; 32]
        || lease.generation == 0
        || lease.expires_at_unix_ms <= lease.issued_at_unix_ms
    {
        return Err(LeaseRegistryErrorV1::InvalidInput);
    }
    let encoded = serde_json::to_vec(lease).map_err(|_| LeaseRegistryErrorV1::InvalidInput)?;
    if encoded.len() > MAX_METADATA_BYTES {
        return Err(LeaseRegistryErrorV1::InvalidInput);
    }
    Ok(())
}

#[cfg(not(windows))]
pub(super) fn persist(
    path: &Path,
    state: &StoredRegistryV1,
    #[cfg(test)] failure: Option<PersistFailure>,
) -> Result<(), LeaseRegistryErrorV1> {
    let parent = path.parent().ok_or(LeaseRegistryErrorV1::Unavailable)?;
    std::fs::create_dir_all(parent).map_err(|_| LeaseRegistryErrorV1::Unavailable)?;
    let bytes = serde_json::to_vec(state).map_err(|_| LeaseRegistryErrorV1::Unavailable)?;
    let file_name = path
        .file_name()
        .and_then(|value| value.to_str())
        .ok_or(LeaseRegistryErrorV1::Unavailable)?;
    let next = parent.join(format!("{file_name}.next"));
    let mut file = File::create(&next).map_err(|_| LeaseRegistryErrorV1::Unavailable)?;
    file.write_all(&bytes)
        .and_then(|()| file.sync_all())
        .map_err(|_| LeaseRegistryErrorV1::Unavailable)?;
    #[cfg(test)]
    if failure == Some(PersistFailure::BeforeRename) {
        return Err(LeaseRegistryErrorV1::Unavailable);
    }
    std::fs::rename(&next, path).map_err(|_| LeaseRegistryErrorV1::Unavailable)?;
    #[cfg(test)]
    if failure == Some(PersistFailure::AfterRename) {
        return Err(LeaseRegistryErrorV1::IndeterminateDurability);
    }
    let directory = File::open(parent);
    directory
        .and_then(|directory| directory.sync_all())
        .map_err(|_| LeaseRegistryErrorV1::IndeterminateDurability)
}

pub(super) fn identifier(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 256
        && value
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"_-.:/".contains(&b))
}

pub(super) fn refresh_lease_uncertainty(
    state: &mut StoredRegistryV1,
    operation: &LeaseOperationV1,
) -> Result<(), LeaseRegistryErrorV1> {
    let Some(lease_id) = operation.lease_id.as_ref() else {
        return Ok(());
    };
    let lease = state
        .leases
        .get_mut(lease_id)
        .ok_or(LeaseRegistryErrorV1::LeaseNotFound)?;
    if matches!(
        lease.state,
        SecretLeaseStateV1::Revoked | SecretLeaseStateV1::Expired
    ) {
        return Ok(());
    }
    let mut uncertainty = SecretLeaseStateV1::Active;
    for pending in state.operations.values() {
        if pending.lease_id.as_ref() != Some(lease_id)
            || pending.state != LeaseOperationStateV1::Unknown
        {
            continue;
        }
        match pending.kind {
            LeaseOperationKindV1::Revoke => {
                uncertainty = SecretLeaseStateV1::RevokeUnknown;
                break;
            }
            LeaseOperationKindV1::Renew => uncertainty = SecretLeaseStateV1::RenewUnknown,
            LeaseOperationKindV1::Issue => {}
        }
    }
    lease.state = uncertainty;
    Ok(())
}
