//! HIA decisions with source-bound, fail-closed typed admission.
//!
//! Admission verifies the proposed transition; it never supplies a Rust fallback
//! answer. A successful resource sum is checked by subtraction from the proposed
//! total, without calculating a replacement total on the host.

use super::AllocationGrant;
use super::Error;
use super::HostObservation;
use super::LeaseDisposition;
use super::MAX_ACTIVE_GRANTS;
use super::MAX_HOSTS;
use super::Resources;
use super::equivalent;
use super::validate_digest;
use super::validate_grant;
use super::validate_identity;

#[path = "lease_native_wire.rs"]
mod wire;

use wire::FOLD_HEADER_BYTES;
use wire::FOLD_ROW_BYTES;
use wire::FOLD_ROWS;
use wire::GRANT_BYTES;
use wire::HOST_BYTES;
use wire::Operation;
use wire::Reply;
use wire::Request;

#[derive(Debug, Eq, PartialEq)]
pub(super) enum HostDecision {
    Insert,
    Unchanged,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) enum IssueDecision {
    NeedCapacity,
    Unchanged,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) enum RenewDecision {
    Unchanged,
    Revoke {
        generation: u64,
    },
    Renew {
        generation: u64,
        expires_at_ms: u64,
        readmit: bool,
    },
}

pub(super) struct IssueInput<'a> {
    pub(super) now_ms: u64,
    pub(super) grant_count: usize,
    pub(super) grant: &'a AllocationGrant,
    pub(super) host: Option<&'a HostObservation>,
    pub(super) current: Option<&'a AllocationGrant>,
}

pub(super) struct RenewInput<'a> {
    pub(super) now_ms: u64,
    pub(super) allocation_id: &'a str,
    pub(super) expected_generation: u64,
    pub(super) authority_epoch: u64,
    pub(super) semantic_digest: &'a str,
    pub(super) disposition: &'a LeaseDisposition,
    pub(super) current: Option<&'a AllocationGrant>,
    pub(super) host: Option<&'a HostObservation>,
}

pub(super) fn resource_add(left: Resources, right: Resources) -> Result<Resources, Error> {
    let mut request = Request::new(Operation::ResourceAdd, /* bytes */ 64);
    request.resources(/* offset */ 16, left);
    request.resources(/* offset */ 40, right);
    admit_add(request.run()?, left, right)
}

fn admit_add(reply: Reply, left: Resources, right: Resources) -> Result<Resources, Error> {
    let result = reply_resources(reply)?;
    if result.cpu_millis.checked_sub(left.cpu_millis) != Some(right.cpu_millis)
        || result.memory_bytes.checked_sub(left.memory_bytes) != Some(right.memory_bytes)
        || result
            .accelerator_millis
            .checked_sub(left.accelerator_millis)
            != Some(right.accelerator_millis)
    {
        return Err(Error::NativeBoundary);
    }
    Ok(result)
}

pub(super) fn resource_fits(usage: Resources, capacity: Resources) -> Result<bool, Error> {
    let mut request = Request::new(Operation::ResourceFits, /* bytes */ 64);
    request.resources(/* offset */ 16, usage);
    request.resources(/* offset */ 40, capacity);
    admit_fits(request.run()?, usage, capacity)
}

fn admit_fits(reply: Reply, usage: Resources, capacity: Resources) -> Result<bool, Error> {
    if reply.status != 0 || reply.values[0] > 1 || reply.values[1..] != [0, 0] {
        return Err(Error::NativeBoundary);
    }
    let fits = reply.values[0] == 1;
    // A negative answer cannot authorize an overcommit; a positive answer must
    // also satisfy the typed capacity bound before it reaches a state mutation.
    if fits
        && (usage.cpu_millis > capacity.cpu_millis
            || usage.memory_bytes > capacity.memory_bytes
            || usage.accelerator_millis > capacity.accelerator_millis)
    {
        return Err(Error::NativeBoundary);
    }
    Ok(fits)
}

pub(super) fn host_admission(
    host_count: usize,
    current: Option<&HostObservation>,
    observation: &HostObservation,
) -> Result<HostDecision, Error> {
    let mut request = Request::new(Operation::HostAdmission, 32 + 2 * HOST_BYTES);
    request.word(
        /* offset */ 16,
        u64::try_from(host_count).map_err(|_| Error::NativeBoundary)?,
    );
    request.word(/* offset */ 24, u64::from(current.is_some()));
    request.host(/* offset */ 32, observation)?;
    if let Some(current) = current {
        request.host(32 + HOST_BYTES, current)?;
    }
    admit_host(request.run()?, host_count, current, observation)
}

fn admit_host(
    reply: Reply,
    host_count: usize,
    current: Option<&HostObservation>,
    observation: &HostObservation,
) -> Result<HostDecision, Error> {
    if reply.values != [0; 3]
        || validate_identity(&observation.host_id, "host").is_err()
        || validate_identity(&observation.failure_domain_id, "failure domain").is_err()
        || observation.generation == 0
        || observation.observed_at_ms >= observation.valid_until_ms
        || observation.capacity == Resources::default()
        || current.is_some_and(|current| current.host_id != observation.host_id)
    {
        return Err(Error::NativeBoundary);
    }
    match (reply.status, current) {
        (1, Some(current)) if current == observation => Ok(HostDecision::Unchanged),
        (0, Some(current)) if observation.generation > current.generation => {
            Ok(HostDecision::Insert)
        }
        (0, None) if host_count < MAX_HOSTS => Ok(HostDecision::Insert),
        _ => Err(Error::NativeBoundary),
    }
}

pub(super) fn issue(input: &IssueInput<'_>) -> Result<IssueDecision, Error> {
    let mut request = Request::new(Operation::Issue, 48 + 2 * GRANT_BYTES + HOST_BYTES);
    request.word(/* offset */ 16, input.now_ms);
    request.word(
        /* offset */ 24,
        u64::try_from(input.grant_count).map_err(|_| Error::NativeBoundary)?,
    );
    request.word(/* offset */ 32, u64::from(input.host.is_some()));
    request.word(/* offset */ 40, u64::from(input.current.is_some()));
    request.grant(/* offset */ 48, input.grant)?;
    if let Some(host) = input.host {
        request.host(48 + GRANT_BYTES, host)?;
    }
    if let Some(current) = input.current {
        request.grant(48 + GRANT_BYTES + HOST_BYTES, current)?;
    }
    admit_issue(request.run()?, input)
}

fn admit_issue(reply: Reply, input: &IssueInput<'_>) -> Result<IssueDecision, Error> {
    let host = input.host.ok_or(Error::NativeBoundary)?;
    if reply.values != [0; 3]
        || validate_grant(input.grant).is_err()
        || host.host_id != input.grant.host_id
        || input.now_ms < host.observed_at_ms
        || input.now_ms >= host.valid_until_ms
        || input.grant.host_generation != host.generation
        || input.grant.failure_domain_id != host.failure_domain_id
        || input.grant.expires_at_ms <= input.now_ms
        || input.grant.expires_at_ms > host.valid_until_ms
    {
        return Err(Error::NativeBoundary);
    }
    match (reply.status, input.current) {
        (1, Some(current)) if equivalent(current, input.grant) => Ok(IssueDecision::Unchanged),
        (0, None) if input.grant_count < MAX_ACTIVE_GRANTS => Ok(IssueDecision::NeedCapacity),
        _ => Err(Error::NativeBoundary),
    }
}

pub(super) fn renew_or_revoke(input: &RenewInput<'_>) -> Result<RenewDecision, Error> {
    let mut request = Request::new(Operation::RenewOrRevoke, /* bytes */ 1544);
    request.word(/* offset */ 16, input.now_ms);
    request.word(/* offset */ 24, input.expected_generation);
    request.word(/* offset */ 32, input.authority_epoch);
    if let LeaseDisposition::Renew { expires_at_ms } = input.disposition {
        request.word(/* offset */ 40, /* value */ 1);
        request.word(/* offset */ 48, *expires_at_ms);
    }
    request.word(/* offset */ 56, u64::from(input.current.is_some()));
    request.word(/* offset */ 64, u64::from(input.host.is_some()));
    request.text(/* offset */ 72, input.allocation_id)?;
    request.text(/* offset */ 208, input.semantic_digest)?;
    if let Some(current) = input.current {
        request.grant(/* offset */ 344, current)?;
    }
    if let Some(host) = input.host {
        request.host(/* offset */ 1224, host)?;
    }
    admit_renew(request.run()?, input)
}

fn admit_renew(reply: Reply, input: &RenewInput<'_>) -> Result<RenewDecision, Error> {
    let current = input.current.ok_or(Error::NativeBoundary)?;
    if validate_identity(input.allocation_id, "allocation").is_err()
        || validate_digest(input.semantic_digest).is_err()
        || current.allocation_id != input.allocation_id
        || current.lease_generation != input.expected_generation
        || current.authority_epoch != input.authority_epoch
        || current.semantic_digest != input.semantic_digest
    {
        return Err(Error::NativeBoundary);
    }
    match input.disposition {
        LeaseDisposition::Revoke if current.revoked => {
            if reply.status == 1 && reply.values == [0; 3] {
                Ok(RenewDecision::Unchanged)
            } else {
                Err(Error::NativeBoundary)
            }
        }
        LeaseDisposition::Revoke => {
            if reply.status != 2
                || current.lease_generation.checked_add(1) != Some(reply.values[0])
                || reply.values[1..] != [0, 0]
            {
                return Err(Error::NativeBoundary);
            }
            Ok(RenewDecision::Revoke {
                generation: reply.values[0],
            })
        }
        LeaseDisposition::Renew { expires_at_ms } => {
            let host = input.host.ok_or(Error::NativeBoundary)?;
            if current.revoked
                || host.host_id != current.host_id
                || host.generation != current.host_generation
                || input.now_ms >= host.valid_until_ms
                || *expires_at_ms <= input.now_ms
                || *expires_at_ms > host.valid_until_ms
            {
                return Err(Error::NativeBoundary);
            }
            // Renewal deliberately has no lower observed_at clock check.
            if *expires_at_ms == current.expires_at_ms {
                return if reply.status == 1 && reply.values == [0; 3] {
                    Ok(RenewDecision::Unchanged)
                } else {
                    Err(Error::NativeBoundary)
                };
            }
            let readmit = current.expires_at_ms <= input.now_ms;
            if reply.status != 3
                || current.lease_generation.checked_add(1) != Some(reply.values[0])
                || reply.values[1] != *expires_at_ms
                || reply.values[2] != u64::from(readmit)
            {
                return Err(Error::NativeBoundary);
            }
            Ok(RenewDecision::Renew {
                generation: reply.values[0],
                expires_at_ms: reply.values[1],
                readmit,
            })
        }
    }
}

pub(super) fn committed_resources<'a>(
    host_id: &str,
    now_ms: u64,
    mut grants: impl Iterator<Item = &'a AllocationGrant>,
) -> Result<Resources, Error> {
    let mut sum = Resources::default();
    loop {
        // Every original BTreeMap value is transported in its original order.
        // This chunk size is not a host, grant, or commitment admission limit.
        let rows: Vec<_> = grants.by_ref().take(FOLD_ROWS).collect();
        if rows.is_empty() {
            return Ok(sum);
        }
        let mut request = Request::new(
            Operation::CommitmentFold,
            FOLD_HEADER_BYTES + FOLD_ROW_BYTES * rows.len(),
        );
        request.word(
            /* offset */ 16,
            u64::try_from(rows.len()).map_err(|_| Error::NativeBoundary)?,
        );
        request.word(/* offset */ 24, now_ms);
        request.resources(/* offset */ 32, sum);
        request.text(/* offset */ 56, host_id)?;
        for (index, grant) in rows.iter().enumerate() {
            let offset = FOLD_HEADER_BYTES + index * FOLD_ROW_BYTES;
            request.text(offset, &grant.host_id)?;
            request.word(offset + 136, grant.expires_at_ms);
            request.resources(offset + 144, grant.resources);
            request.word(offset + 168, u64::from(grant.revoked));
        }
        sum = admit_fold(request.run()?, sum, &rows, host_id, now_ms)?;
    }
}

fn admit_fold(
    reply: Reply,
    incoming: Resources,
    rows: &[&AllocationGrant],
    host_id: &str,
    now_ms: u64,
) -> Result<Resources, Error> {
    let result = reply_resources(reply)?;
    let mut residual = result;
    for grant in rows
        .iter()
        .rev()
        .filter(|grant| grant.host_id == host_id && !grant.revoked && grant.expires_at_ms > now_ms)
    {
        residual.cpu_millis = residual
            .cpu_millis
            .checked_sub(grant.resources.cpu_millis)
            .ok_or(Error::NativeBoundary)?;
        residual.memory_bytes = residual
            .memory_bytes
            .checked_sub(grant.resources.memory_bytes)
            .ok_or(Error::NativeBoundary)?;
        residual.accelerator_millis = residual
            .accelerator_millis
            .checked_sub(grant.resources.accelerator_millis)
            .ok_or(Error::NativeBoundary)?;
    }
    if residual != incoming {
        return Err(Error::NativeBoundary);
    }
    Ok(result)
}

fn reply_resources(reply: Reply) -> Result<Resources, Error> {
    if reply.status != 0 {
        return Err(Error::NativeBoundary);
    }
    Ok(Resources {
        cpu_millis: reply.values[0],
        memory_bytes: reply.values[1],
        accelerator_millis: reply.values[2],
    })
}

#[cfg(test)]
#[path = "lease_native_tests.rs"]
mod tests;
