//! Original trusted registration data and unchanged shape validation.
//! Live token verification remains with the original issuer owner.
use std::io;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use serde::Deserialize;
use serde::Serialize;

/// Exact trusted launcher inputs. This is an administrative registration,
/// never a value accepted from an ordinary service request or audit witness.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct HostAuthorityWriterRegistration {
    pub registered_agent_id: AgentId,
    pub spawn_generation: u64,
    pub owner_epoch: u64,
    pub local_lease_id: String,
    pub local_lease_generation: u64,
    pub authority_lease: AuthorityLease,
}

impl HostAuthorityWriterRegistration {
    pub(crate) fn validate(&self) -> io::Result<()> {
        if self.spawn_generation == 0
            || self.owner_epoch == 0
            || self.local_lease_generation == 0
            || self.local_lease_id.is_empty()
            || self.local_lease_id.len() > 128
            || self.local_lease_id.as_bytes().contains(&0)
            || self.authority_lease.binding.principal_id != self.registered_agent_id.as_str()
            || self.authority_lease.binding.operation_class != "runtime.agentd.production_writer"
        {
            return Err(io::Error::other("invalid trusted writer registration"));
        }
        Ok(())
    }

}
