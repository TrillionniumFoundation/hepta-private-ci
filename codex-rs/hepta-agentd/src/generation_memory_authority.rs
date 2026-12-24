//! Explicit per-record issuer over the existing kernel.authority single writer.
//! No readonly material callback is given a mutation capability here.

use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseReadV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_contracts::authority_lease::AuthorityLeaseScopeV1;

use crate::AgentdError;

fn namespace(record: &ContextAdmissionRecordV2) -> AuthorityLeaseScopeV1 {
    AuthorityLeaseScopeV1 {
        operation_class: "context-admission-v2".into(),
        destination_id: record.authority_domain_digest.to_string(),
        scope_sha256: *record.scope_digest.as_array(),
    }
}

/// Explicit issuer phase only. The caller must already own the original admin
/// capability and the classification/value policy; this function infers neither.
/// It creates one exact record, never renews or replaces an existing admission.
/// Do not call it inside a read-only material or currentness callback.
pub fn issue_context_admission_record_v1(
    owner: &AuthorityLeaseRegistry,
    principal_id: String,
    authority_epoch: u64,
    record: &ContextAdmissionRecordV2,
) -> Result<AuthorityLeaseReadV1, AgentdError> {
    record.validate_shape().map_err(invalid)?;
    let scope = namespace(record);
    let cut = owner
        .verifier()
        .read_scope_snapshot(&scope)
        .map_err(invalid)?;
    if record.contains_secret
        || cut.frontier.authority_epoch != authority_epoch
        || record.issued_unix_ms > cut.observed_unix_ms
        || cut.observed_unix_ms >= record.expires_unix_ms
    {
        return Err(invalid("record is not live in the explicit issuer epoch"));
    }
    owner
        .put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: record.admission_id.to_string(),
                authority_epoch,
                revision: 1,
                binding: AuthorityLeaseBinding {
                    principal_id,
                    operation_class: scope.operation_class,
                    destination_id: scope.destination_id,
                    scope_sha256: scope.scope_sha256,
                    payload_sha256: *record.record_digest.as_array(),
                },
                issued_at_unix_ms: record.issued_unix_ms,
                expires_at_unix_ms: record.expires_unix_ms,
            },
            0,
        )
        .map_err(invalid)
}

fn invalid(detail: impl std::fmt::Display) -> AgentdError {
    AgentdError::Protocol(format!("Context authority admission: {detail}"))
}

#[cfg(test)]
#[path = "generation_memory_authority_tests.rs"]
mod tests;
