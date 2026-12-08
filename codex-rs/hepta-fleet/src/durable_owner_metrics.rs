//! Read the loaded owner state at one local clock sample.

use super::*;

impl DurableFleetOwner {
    pub(in crate::durable_owner) fn metrics(
        &mut self,
        guard: &OwnerLock,
    ) -> Result<FleetOperationalMetricsV1, DurableFleetError> {
        guard.check_root(&self.root)?;
        let now_ms = self.clock.now_unix_ms()?;
        let ledger = LeaseLedger::from_snapshot(
            self.sampled_clock(now_ms)?,
            self.state.fleet_grants.clone(),
        )?;
        let ledger_metrics = ledger.metrics()?;
        let observed_capacity = self
            .state
            .fleet_capacity_observations
            .iter()
            .map(|(host_id, observation)| (host_id.clone(), observation.capacity))
            .collect();
        let stale_hosts = self
            .state
            .fleet_capacity_observations
            .values()
            .filter(|observation| observation.valid_until_ms <= now_ms)
            .count();
        let revocation_lag = self
            .state
            .fleet_revocation_frontier
            .as_ref()
            .and_then(|snapshot| snapshot.current_update.as_ref())
            .map(|update| now_ms.saturating_sub(update.update.issued_at_unix_ms));
        Ok(FleetOperationalMetricsV1 {
            fleet_active_grants: usize_to_u64(ledger_metrics.active_grants)?,
            fleet_expired_uncollected_grants: usize_to_u64(
                ledger_metrics.expired_uncollected_grants,
            )?,
            fleet_revoked_uncompacted_grants: usize_to_u64(
                ledger_metrics.revoked_uncompacted_grants,
            )?,
            fleet_reserved_resource: ledger_metrics.reserved_by_host,
            fleet_observed_capacity: observed_capacity,
            fleet_stale_hosts: usize_to_u64(stale_hosts)?,
            fleet_grant_issue_total: self.counters.issue,
            fleet_grant_renew_total: self.counters.renew,
            fleet_grant_revoke_total: self.counters.revoke,
            fleet_revocation_lag_ms: revocation_lag,
            fleet_registry_conflict_total: self.counters.registry_conflicts,
            fleet_indeterminate_commit_total: self.counters.indeterminate_commits,
            fleet_staging_debris: staging_debris(&self.supervisor_state_root)?,
            fleet_compaction_backlog: generation_backlog(&self.directory)?,
        })
    }
}
