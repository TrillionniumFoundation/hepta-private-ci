//! Boot identities are equality keys, never ordered generation numbers.

use super::*;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FleetHostIncarnationV1 {
    pub host_id: String,
    pub failure_domain_id: String,
    pub boot_id: String,
    pub generation: u64,
}

impl FleetHostIncarnationV1 {
    pub(super) fn validate(&self) -> Result<(), DurableFleetError> {
        validate_identity(&self.host_id)?;
        validate_identity(&self.failure_domain_id)?;
        validate_boot_id(&self.boot_id)?;
        if self.generation == 0 {
            return Err(DurableFleetError::CorruptState);
        }
        Ok(())
    }
}

impl DurableFleetOwner {
    /// Record a trusted host observation's boot identity and obtain its durable
    /// monotonic incarnation. This is host fencing metadata, never allocation
    /// authority. Product callers read the boot identity from the actual host.
    pub fn observe_host_incarnation(
        &mut self,
        host_id: &str,
        failure_domain_id: &str,
        boot_id: &str,
    ) -> Result<u64, DurableFleetError> {
        validate_identity(host_id)?;
        validate_identity(failure_domain_id)?;
        validate_boot_id(boot_id)?;
        let operation_id = format!(
            "host-boot-{}",
            operation_digest(b"host-boot-id", &(host_id, boot_id))?
        );
        let digest = operation_digest(b"host-incarnation", &(host_id, failure_domain_id, boot_id))?;
        let guard = self.lock_and_recover()?;
        if let Some(current) = self.inner.state().fleet_host_incarnations.get(host_id)
            && current.boot_id == boot_id
            && current.failure_domain_id == failure_domain_id
        {
            return Ok(current.generation);
        }
        if self
            .lookup_operation(
                &operation_id,
                FleetOperationKindV1::HostIncarnation,
                Some(&digest),
            )?
            .is_some()
        {
            // Replaying an older boot must not restore its old incarnation or
            // turn it into another "new" boot under a different operation ID.
            return Err(DurableFleetError::OperationConflict(host_id.to_string()));
        }
        self.inner.record_host_incarnation(
            &guard,
            &operation_id,
            host_id,
            failure_domain_id,
            boot_id,
        )?;
        self.finish_operation(&guard, &operation_id)?;
        self.inner
            .state()
            .fleet_host_incarnations
            .get(host_id)
            .map(|record| record.generation)
            .ok_or(DurableFleetError::CorruptState)
    }
}

fn validate_boot_id(value: &str) -> Result<(), DurableFleetError> {
    if value.len() != 36
        || value.bytes().enumerate().any(|(index, byte)| {
            if [8, 13, 18, 23].contains(&index) {
                byte != b'-'
            } else {
                !byte.is_ascii_hexdigit() || byte.is_ascii_uppercase()
            }
        })
    {
        return Err(DurableFleetError::InvalidOperationId);
    }
    Ok(())
}
