//! Commit boot fencing with the same core/index/head transaction as allocations.

use super::*;

impl DurableFleetOwner {
    pub(in crate::durable_owner) fn record_host_incarnation(
        &mut self,
        guard: &OwnerLock,
        operation_id: &str,
        host_id: &str,
        failure_domain_id: &str,
        boot_id: &str,
    ) -> Result<DurableFleetMutationReceiptV1, DurableFleetError> {
        guard.check_root(&self.root)?;
        let previous = self.state.fleet_host_incarnations.get(host_id);
        if previous.is_none() && self.state.fleet_host_incarnations.len() >= crate::MAX_HOSTS {
            return Err(crate::LeaseLedgerError::CapacityExceeded.into());
        }
        let previous_generation = previous.map_or(0, |record| record.generation).max(
            self.state
                .fleet_hosts
                .get(host_id)
                .map_or(0, |record| record.generation),
        );
        let generation = previous_generation
            .checked_add(1)
            .ok_or(DurableFleetError::ArithmeticOverflow)?;
        let record = crate::FleetHostIncarnationV1 {
            host_id: host_id.to_string(),
            failure_domain_id: failure_domain_id.to_string(),
            boot_id: boot_id.to_string(),
            generation,
        };
        record.validate()?;
        let now_ms = self.clock.now_unix_ms()?;
        let mut ledger = LeaseLedger::from_snapshot(
            self.sampled_clock(now_ms)?,
            self.state.fleet_grants.clone(),
        )?;
        // Never carry a previous boot's allocations or observed capacity into
        // the new incarnation. Fresh capacity must be observed separately.
        ledger.retire_host(host_id)?;
        let mut candidate = self.state.clone();
        candidate.fleet_hosts.remove(host_id);
        candidate.fleet_capacity_observations.remove(host_id);
        candidate
            .fleet_host_incarnations
            .insert(host_id.to_string(), record);
        candidate.fleet_grants = ledger.snapshot();
        candidate.fleet_resource_totals = ledger.reserved_by_host().clone();
        let operation = FleetOperationReceiptV1 {
            operation_id: operation_id.to_string(),
            operation_kind: FleetOperationKindV1::HostIncarnation,
            operation_digest: operation_digest(
                b"host-incarnation",
                &(host_id, failure_domain_id, boot_id),
            )?,
            committed_generation: next_generation(candidate.generation)?,
            committed_at_ms: now_ms,
            lease_receipt: None,
            authority_witness: None,
            issued_grant_digest: None,
        };
        append_operation(&mut candidate, operation.clone())?;
        self.commit(candidate, operation)
    }
}
