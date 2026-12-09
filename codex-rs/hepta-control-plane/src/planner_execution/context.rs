/// Identities independently observed from the current authority and executor
/// owners. Nonzero digests are bindings, not proof of ownership or authority.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ExecutionContextBindingV1 {
    pub revocation_frontier_digest: Digest32,
    pub authority_policy_digest: Digest32,
    pub executor_generation_digest: Digest32,
}

impl ExecutionContextBindingV1 {
    fn validate(self) -> Result<(), PlannerExecutionError> {
        if self.revocation_frontier_digest.is_zero()
            || self.authority_policy_digest.is_zero()
            || self.executor_generation_digest.is_zero()
        {
            return Err(PlannerExecutionError::InvalidExecutionContext);
        }
        Ok(())
    }
}

/// A trusted owner provider must refresh this observation on every call in
/// one monotonic clock domain. A caller-supplied snapshot is not a live lease.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CurrentExecutionContextV1 {
    pub observed_at_micros: u64,
    pub revocation_frontier_digest: Digest32,
    pub authority_policy_digest: Digest32,
    pub executor_generation_digest: Digest32,
}

impl CurrentExecutionContextV1 {
    pub fn binding(self) -> ExecutionContextBindingV1 {
        ExecutionContextBindingV1 {
            revocation_frontier_digest: self.revocation_frontier_digest,
            authority_policy_digest: self.authority_policy_digest,
            executor_generation_digest: self.executor_generation_digest,
        }
    }
}

/// Legacy observations lack an authenticated current execution binding. They
/// remain available for read-only recovery and cannot qualify a new effect.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ExecutionContextEvidenceV1 {
    LegacyUnqualified,
    Bound(ExecutionContextBindingV1),
}

const GRANT_RECORD_PREFIX: &[u8] = b"hepta.control.execution-grant-record.v2";

fn canonical_grant_record_body(grant: &VerifiedExecutionGrantV1) -> Vec<u8> {
    let ExecutionContextEvidenceV1::Bound(binding) = grant.execution_context else {
        return grant.canonical_body.clone();
    };
    let mut bytes = GRANT_RECORD_PREFIX.to_vec();
    for digest in [
        grant.request_digest,
        grant.final_payload_digest,
        grant.issuer_identity_digest,
        grant.signature_digest,
        binding.revocation_frontier_digest,
        binding.authority_policy_digest,
        binding.executor_generation_digest,
    ] {
        push_digest(&mut bytes, digest);
    }
    bytes.extend_from_slice(&grant.authority_epoch.to_be_bytes());
    bytes.extend_from_slice(&grant.expires_at_micros.to_be_bytes());
    push_bytes(&mut bytes, &grant.canonical_body);
    bytes
}

fn archived_grant_context(
    kind: PlannerBodyKindV1,
    bytes: &[u8],
    request: &GrantRequestV1,
    semantic_digest: Digest32,
) -> Result<ExecutionContextEvidenceV1, PlannerExecutionError> {
    if bytes.is_empty() || bytes.len() > crate::MAX_PLANNER_ENVELOPE_BYTES {
        return Err(PlannerExecutionError::ReconciliationBindingMismatch);
    }
    // The anchored outer record distinguishes legacy opaque owner bytes from
    // the versioned encoding. Never infer a version or downgrade from content.
    if kind == PlannerBodyKindV1::AuthorityGrant {
        return Ok(ExecutionContextEvidenceV1::LegacyUnqualified);
    }
    if kind != PlannerBodyKindV1::AuthorityGrantV2 || !bytes.starts_with(GRANT_RECORD_PREFIX) {
        return Err(PlannerExecutionError::ReconciliationBindingMismatch);
    }
    let mut rest = &bytes[GRANT_RECORD_PREFIX.len()..];
    let mut grant = VerifiedExecutionGrantV1 {
        request_digest: decode_request_digest(&mut rest)?,
        final_payload_digest: decode_request_digest(&mut rest)?,
        grant_digest: semantic_digest,
        issuer_identity_digest: decode_request_digest(&mut rest)?,
        signature_digest: decode_request_digest(&mut rest)?,
        execution_context: ExecutionContextEvidenceV1::Bound(ExecutionContextBindingV1 {
            revocation_frontier_digest: decode_request_digest(&mut rest)?,
            authority_policy_digest: decode_request_digest(&mut rest)?,
            executor_generation_digest: decode_request_digest(&mut rest)?,
        }),
        authority_epoch: decode_request_u64(&mut rest)?,
        expires_at_micros: decode_request_u64(&mut rest)?,
        canonical_body: Vec::new(),
    };
    let length = usize::try_from(decode_request_u64(&mut rest)?)
        .map_err(|_| PlannerExecutionError::ReconciliationBindingMismatch)?;
    grant.canonical_body = take_request_bytes(&mut rest, length)?.to_vec();
    let ExecutionContextEvidenceV1::Bound(binding) = grant.execution_context else {
        return Err(PlannerExecutionError::ReconciliationBindingMismatch);
    };
    binding.validate()?;
    if !rest.is_empty()
        || grant.canonical_body.is_empty()
        || grant.authority_epoch == 0
        || grant.expires_at_micros == 0
        || grant.expires_at_micros > request.expires_at_micros
        || grant.request_digest != grant_request_digest(request)
        || grant.final_payload_digest != request.final_payload_digest
        || binding.revocation_frontier_digest != request.revocation_frontier_digest
        || authority_grant_digest(&grant) != semantic_digest
        || canonical_grant_record_body(&grant) != bytes
    {
        return Err(PlannerExecutionError::ReconciliationBindingMismatch);
    }
    Ok(grant.execution_context)
}
