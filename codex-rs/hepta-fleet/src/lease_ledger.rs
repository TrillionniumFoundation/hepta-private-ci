#![forbid(unsafe_code)]

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;

const MAX_HOSTS: usize = 256;
const MAX_ACTIVE_GRANTS: usize = 16_384;

#[cfg(feature = "hia-native")]
#[path = "lease_native.rs"]
mod native;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct Resources {
    pub cpu_millis: u64,
    pub memory_bytes: u64,
    pub accelerator_millis: u64,
}

impl Resources {
    #[cfg(not(feature = "hia-native"))]
    pub fn checked_add(self, other: Self) -> Result<Self, Error> {
        Ok(Self {
            cpu_millis: self
                .cpu_millis
                .checked_add(other.cpu_millis)
                .ok_or(Error::ArithmeticOverflow)?,
            memory_bytes: self
                .memory_bytes
                .checked_add(other.memory_bytes)
                .ok_or(Error::ArithmeticOverflow)?,
            accelerator_millis: self
                .accelerator_millis
                .checked_add(other.accelerator_millis)
                .ok_or(Error::ArithmeticOverflow)?,
        })
    }

    #[cfg(feature = "hia-native")]
    pub fn checked_add(self, other: Self) -> Result<Self, Error> {
        native::resource_add(self, other)
    }

    #[cfg(not(feature = "hia-native"))]
    pub fn fits(self, capacity: Self) -> bool {
        self.cpu_millis <= capacity.cpu_millis
            && self.memory_bytes <= capacity.memory_bytes
            && self.accelerator_millis <= capacity.accelerator_millis
    }

    #[cfg(feature = "hia-native")]
    pub fn fits(self, capacity: Self) -> bool {
        // The existing bool API rejects a malformed native response.
        native::resource_fits(self, capacity).unwrap_or_default()
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HostObservation {
    pub host_id: String,
    pub failure_domain_id: String,
    pub generation: u64,
    pub observed_at_ms: u64,
    pub valid_until_ms: u64,
    pub capacity: Resources,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AllocationGrant {
    pub allocation_id: String,
    pub request_id: String,
    pub principal_id: String,
    pub host_id: String,
    pub failure_domain_id: String,
    pub host_generation: u64,
    pub authority_epoch: u64,
    pub lease_generation: u64,
    pub expires_at_ms: u64,
    pub resources: Resources,
    pub semantic_digest: String,
    pub revoked: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum LeaseDisposition {
    Renew { expires_at_ms: u64 },
    Revoke,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum LeaseOutcome {
    Issued,
    Renewed,
    Revoked,
    Unchanged,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LeaseReceipt {
    pub allocation_id: String,
    pub lease_generation: u64,
    pub expires_at_ms: u64,
    pub revoked: bool,
    pub outcome: LeaseOutcome,
    pub semantic_digest: String,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Error {
    InvalidIdentity(&'static str),
    InvalidDigest,
    InvalidTime,
    InvalidGeneration,
    HostCapacity,
    CapacityExceeded,
    GrantCapacityExceeded,
    HostNotFound,
    AllocationNotFound,
    Conflict,
    StaleHost,
    StaleLease,
    Revoked,
    ArithmeticOverflow,
    #[cfg(feature = "hia-native")]
    NativeBoundary,
}

impl fmt::Display for Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for Error {}

#[derive(Debug)]
pub struct LeaseLedger {
    hosts: BTreeMap<String, HostObservation>,
    grants: BTreeMap<String, AllocationGrant>,
}

impl Default for LeaseLedger {
    fn default() -> Self {
        Self::new()
    }
}

impl LeaseLedger {
    pub fn new() -> Self {
        Self {
            hosts: BTreeMap::new(),
            grants: BTreeMap::new(),
        }
    }

    #[cfg(not(feature = "hia-native"))]
    pub fn admit_host(&mut self, observation: HostObservation) -> Result<(), Error> {
        validate_identity(&observation.host_id, "host")?;
        validate_identity(&observation.failure_domain_id, "failure domain")?;
        if observation.generation == 0
            || observation.observed_at_ms >= observation.valid_until_ms
            || observation.capacity == Resources::default()
        {
            return Err(Error::HostCapacity);
        }
        if let Some(current) = self.hosts.get(&observation.host_id) {
            if observation.generation < current.generation {
                return Err(Error::InvalidGeneration);
            }
            if observation.generation == current.generation && observation != *current {
                return Err(Error::Conflict);
            }
            if observation == *current {
                return Ok(());
            }
        } else if self.hosts.len() >= MAX_HOSTS {
            return Err(Error::CapacityExceeded);
        }
        self.hosts.insert(observation.host_id.clone(), observation);
        Ok(())
    }

    #[cfg(feature = "hia-native")]
    pub fn admit_host(&mut self, observation: HostObservation) -> Result<(), Error> {
        match native::host_admission(
            self.hosts.len(),
            self.hosts.get(&observation.host_id),
            &observation,
        )? {
            native::HostDecision::Unchanged => Ok(()),
            native::HostDecision::Insert => {
                self.hosts.insert(observation.host_id.clone(), observation);
                Ok(())
            }
        }
    }

    #[cfg(not(feature = "hia-native"))]
    pub fn issue(
        &mut self,
        now_ms: u64,
        mut grant: AllocationGrant,
    ) -> Result<LeaseReceipt, Error> {
        validate_grant(&grant)?;
        let host = self.hosts.get(&grant.host_id).ok_or(Error::HostNotFound)?;
        if now_ms < host.observed_at_ms || now_ms >= host.valid_until_ms {
            return Err(Error::StaleHost);
        }
        if grant.host_generation != host.generation
            || grant.failure_domain_id != host.failure_domain_id
        {
            return Err(Error::StaleHost);
        }
        if grant.expires_at_ms <= now_ms || grant.expires_at_ms > host.valid_until_ms {
            return Err(Error::InvalidTime);
        }
        if let Some(current) = self.grants.get(&grant.allocation_id) {
            if equivalent(current, &grant) {
                return Ok(receipt(current, LeaseOutcome::Unchanged));
            }
            return Err(Error::Conflict);
        }
        if self.grants.len() >= MAX_ACTIVE_GRANTS {
            return Err(Error::GrantCapacityExceeded);
        }
        let committed = self.committed_resources(&grant.host_id, now_ms)?;
        if !committed.checked_add(grant.resources)?.fits(host.capacity) {
            return Err(Error::CapacityExceeded);
        }
        grant.revoked = false;
        let result = receipt(&grant, LeaseOutcome::Issued);
        self.grants.insert(grant.allocation_id.clone(), grant);
        Ok(result)
    }

    #[cfg(feature = "hia-native")]
    pub fn issue(
        &mut self,
        now_ms: u64,
        mut grant: AllocationGrant,
    ) -> Result<LeaseReceipt, Error> {
        let host = self.hosts.get(&grant.host_id);
        let current = self.grants.get(&grant.allocation_id);
        let input = native::IssueInput {
            now_ms,
            grant_count: self.grants.len(),
            grant: &grant,
            host,
            current,
        };
        if native::issue(&input)? == native::IssueDecision::Unchanged {
            return Ok(receipt(
                current.ok_or(Error::NativeBoundary)?,
                LeaseOutcome::Unchanged,
            ));
        }
        let host = host.ok_or(Error::NativeBoundary)?;
        let committed = self.committed_resources(&grant.host_id, now_ms)?;
        if !native::resource_fits(committed.checked_add(grant.resources)?, host.capacity)? {
            return Err(Error::CapacityExceeded);
        }
        grant.revoked = false;
        let result = receipt(&grant, LeaseOutcome::Issued);
        self.grants.insert(grant.allocation_id.clone(), grant);
        Ok(result)
    }

    #[cfg(not(feature = "hia-native"))]
    pub fn renew_or_revoke(
        &mut self,
        now_ms: u64,
        allocation_id: &str,
        expected_lease_generation: u64,
        authority_epoch: u64,
        semantic_digest: &str,
        disposition: LeaseDisposition,
    ) -> Result<LeaseReceipt, Error> {
        validate_identity(allocation_id, "allocation")?;
        validate_digest(semantic_digest)?;
        let current = self
            .grants
            .get(allocation_id)
            .cloned()
            .ok_or(Error::AllocationNotFound)?;
        if current.lease_generation != expected_lease_generation {
            return Err(Error::StaleLease);
        }
        if current.authority_epoch != authority_epoch || current.semantic_digest != semantic_digest
        {
            return Err(Error::Conflict);
        }
        match disposition {
            LeaseDisposition::Revoke if current.revoked => {
                Ok(receipt(&current, LeaseOutcome::Unchanged))
            }
            LeaseDisposition::Revoke => {
                let next_generation = current
                    .lease_generation
                    .checked_add(1)
                    .ok_or(Error::ArithmeticOverflow)?;
                let grant = self
                    .grants
                    .get_mut(allocation_id)
                    .ok_or(Error::AllocationNotFound)?;
                grant.revoked = true;
                grant.lease_generation = next_generation;
                Ok(receipt(grant, LeaseOutcome::Revoked))
            }
            LeaseDisposition::Renew { .. } if current.revoked => Err(Error::Revoked),
            LeaseDisposition::Renew { expires_at_ms } => {
                let host = self
                    .hosts
                    .get(&current.host_id)
                    .ok_or(Error::HostNotFound)?;
                if now_ms >= host.valid_until_ms || host.generation != current.host_generation {
                    return Err(Error::StaleHost);
                }
                if expires_at_ms <= now_ms || expires_at_ms > host.valid_until_ms {
                    return Err(Error::InvalidTime);
                }
                if expires_at_ms == current.expires_at_ms {
                    return Ok(receipt(&current, LeaseOutcome::Unchanged));
                }
                let next_generation = current
                    .lease_generation
                    .checked_add(1)
                    .ok_or(Error::ArithmeticOverflow)?;
                if current.expires_at_ms <= now_ms {
                    // Expired grants are excluded from current commitments.
                    // Re-admit their resources before reactivating the lease.
                    let committed = self.committed_resources(&current.host_id, now_ms)?;
                    if !committed
                        .checked_add(current.resources)?
                        .fits(host.capacity)
                    {
                        return Err(Error::CapacityExceeded);
                    }
                }
                let grant = self
                    .grants
                    .get_mut(allocation_id)
                    .ok_or(Error::AllocationNotFound)?;
                grant.expires_at_ms = expires_at_ms;
                grant.lease_generation = next_generation;
                Ok(receipt(grant, LeaseOutcome::Renewed))
            }
        }
    }

    #[cfg(feature = "hia-native")]
    pub fn renew_or_revoke(
        &mut self,
        now_ms: u64,
        allocation_id: &str,
        expected_lease_generation: u64,
        authority_epoch: u64,
        semantic_digest: &str,
        disposition: LeaseDisposition,
    ) -> Result<LeaseReceipt, Error> {
        let current = self.grants.get(allocation_id).cloned();
        let host = current
            .as_ref()
            .and_then(|grant| self.hosts.get(&grant.host_id));
        let decision = native::renew_or_revoke(&native::RenewInput {
            now_ms,
            allocation_id,
            expected_generation: expected_lease_generation,
            authority_epoch,
            semantic_digest,
            disposition: &disposition,
            current: current.as_ref(),
            host,
        })?;
        let current = current.ok_or(Error::NativeBoundary)?;
        match decision {
            native::RenewDecision::Unchanged => Ok(receipt(&current, LeaseOutcome::Unchanged)),
            native::RenewDecision::Revoke { generation } => {
                let grant = self
                    .grants
                    .get_mut(allocation_id)
                    .ok_or(Error::AllocationNotFound)?;
                grant.revoked = true;
                grant.lease_generation = generation;
                Ok(receipt(grant, LeaseOutcome::Revoked))
            }
            native::RenewDecision::Renew {
                generation,
                expires_at_ms,
                readmit,
            } => {
                if readmit {
                    let host = host.ok_or(Error::NativeBoundary)?;
                    let committed = self.committed_resources(&current.host_id, now_ms)?;
                    if !native::resource_fits(
                        committed.checked_add(current.resources)?,
                        host.capacity,
                    )? {
                        return Err(Error::CapacityExceeded);
                    }
                }
                let grant = self
                    .grants
                    .get_mut(allocation_id)
                    .ok_or(Error::AllocationNotFound)?;
                grant.expires_at_ms = expires_at_ms;
                grant.lease_generation = generation;
                Ok(receipt(grant, LeaseOutcome::Renewed))
            }
        }
    }

    pub fn get(&self, allocation_id: &str) -> Option<&AllocationGrant> {
        self.grants.get(allocation_id)
    }

    #[cfg(not(feature = "hia-native"))]
    fn committed_resources(&self, host_id: &str, now_ms: u64) -> Result<Resources, Error> {
        self.grants
            .values()
            .filter(|grant| {
                grant.host_id == host_id && !grant.revoked && grant.expires_at_ms > now_ms
            })
            .try_fold(Resources::default(), |sum, grant| {
                sum.checked_add(grant.resources)
            })
    }

    #[cfg(feature = "hia-native")]
    fn committed_resources(&self, host_id: &str, now_ms: u64) -> Result<Resources, Error> {
        native::committed_resources(host_id, now_ms, self.grants.values())
    }
}

fn validate_identity(value: &str, field: &'static str) -> Result<(), Error> {
    if value.is_empty()
        || value.len() > 128
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"._:-".contains(&byte))
    {
        return Err(Error::InvalidIdentity(field));
    }
    Ok(())
}

fn validate_digest(value: &str) -> Result<(), Error> {
    if value.len() != 64
        || value.bytes().all(|byte| byte == b'0')
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
    {
        return Err(Error::InvalidDigest);
    }
    Ok(())
}

fn validate_grant(grant: &AllocationGrant) -> Result<(), Error> {
    for (value, field) in [
        (&grant.allocation_id, "allocation"),
        (&grant.request_id, "request"),
        (&grant.principal_id, "principal"),
        (&grant.host_id, "host"),
        (&grant.failure_domain_id, "failure domain"),
    ] {
        validate_identity(value, field)?;
    }
    validate_digest(&grant.semantic_digest)?;
    if grant.host_generation == 0 || grant.authority_epoch == 0 || grant.lease_generation == 0 {
        return Err(Error::InvalidGeneration);
    }
    if grant.resources == Resources::default() {
        return Err(Error::HostCapacity);
    }
    Ok(())
}

fn equivalent(left: &AllocationGrant, right: &AllocationGrant) -> bool {
    left.allocation_id == right.allocation_id
        && left.request_id == right.request_id
        && left.principal_id == right.principal_id
        && left.host_id == right.host_id
        && left.failure_domain_id == right.failure_domain_id
        && left.host_generation == right.host_generation
        && left.authority_epoch == right.authority_epoch
        && left.lease_generation == right.lease_generation
        && left.expires_at_ms == right.expires_at_ms
        && left.resources == right.resources
        && left.semantic_digest == right.semantic_digest
}

fn receipt(grant: &AllocationGrant, outcome: LeaseOutcome) -> LeaseReceipt {
    LeaseReceipt {
        allocation_id: grant.allocation_id.clone(),
        lease_generation: grant.lease_generation,
        expires_at_ms: grant.expires_at_ms,
        revoked: grant.revoked,
        outcome,
        semantic_digest: grant.semantic_digest.clone(),
    }
}

#[cfg(test)]
#[path = "lease_ledger_tests.rs"]
mod tests;
