//! Preflight arithmetic before changing active, expiry, resource or history indexes.

use super::*;

impl LeaseLedger {
    pub(super) fn renew(
        &mut self,
        current: AllocationGrant,
        expires_at_ms: u64,
        now_ms: u64,
    ) -> Result<LeaseReceipt, Error> {
        let host = self
            .hosts
            .get(&current.host_id)
            .cloned()
            .ok_or(Error::HostNotFound)?;
        if now_ms < host.observed_at_ms
            || now_ms >= host.valid_until_ms
            || host.generation != current.host_generation
        {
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
        self.remove_expiry(&current);
        let grant = self
            .active_grants
            .get_mut(&current.allocation_id)
            .ok_or(Error::AllocationNotFound)?;
        grant.expires_at_ms = expires_at_ms;
        grant.lease_generation = next_generation;
        let updated = grant.clone();
        let result = receipt(&updated, LeaseOutcome::Renewed);
        self.insert_expiry(&updated);
        Ok(result)
    }

    pub(super) fn revoke(
        &mut self,
        current: AllocationGrant,
        now_ms: u64,
    ) -> Result<LeaseReceipt, Error> {
        let next_generation = current
            .lease_generation
            .checked_add(1)
            .ok_or(Error::ArithmeticOverflow)?;
        self.ensure_archive_capacity(1)?;
        let mut grant = self
            .active_grants
            .remove(&current.allocation_id)
            .ok_or(Error::AllocationNotFound)?;
        self.remove_expiry(&grant);
        self.release_resources(&grant)?;
        grant.revoked = true;
        grant.lease_generation = next_generation;
        let result = receipt(&grant, LeaseOutcome::Revoked);
        self.archive(grant, GrantTerminalReason::Revoked, now_ms)?;
        Ok(result)
    }

    pub(super) fn collect_expired_at(&mut self, now_ms: u64) -> Result<usize, Error> {
        let deadlines = self
            .expiry_index
            .range(..=now_ms)
            .map(|(deadline, _)| *deadline)
            .collect::<Vec<_>>();
        let count = deadlines
            .iter()
            .filter_map(|deadline| self.expiry_index.get(deadline))
            .map(BTreeSet::len)
            .sum();
        self.ensure_archive_capacity(count)?;
        let mut expired = 0;
        for deadline in deadlines {
            let allocation_ids = self.expiry_index.remove(&deadline).unwrap_or_default();
            for allocation_id in allocation_ids {
                let grant = self
                    .active_grants
                    .remove(&allocation_id)
                    .ok_or(Error::CorruptSnapshot)?;
                self.release_resources(&grant)?;
                self.archive(grant, GrantTerminalReason::Expired, now_ms)?;
                expired += 1;
            }
        }
        Ok(expired)
    }

    pub(super) fn retire_host_generation(
        &mut self,
        host_id: &str,
        now_ms: u64,
    ) -> Result<(), Error> {
        let allocation_ids = self
            .active_grants
            .values()
            .filter(|grant| grant.host_id == host_id)
            .map(|grant| grant.allocation_id.clone())
            .collect::<Vec<_>>();
        self.ensure_archive_capacity(allocation_ids.len())?;
        for allocation_id in allocation_ids {
            let grant = self
                .active_grants
                .remove(&allocation_id)
                .ok_or(Error::CorruptSnapshot)?;
            self.remove_expiry(&grant);
            self.release_resources(&grant)?;
            self.archive(grant, GrantTerminalReason::HostGenerationReplaced, now_ms)?;
        }
        Ok(())
    }

    pub(super) fn archive(
        &mut self,
        grant: AllocationGrant,
        terminal_reason: GrantTerminalReason,
        terminal_at_ms: u64,
    ) -> Result<(), Error> {
        self.ensure_archive_capacity(1)?;
        if self.history.len() == MAX_GRANT_HISTORY {
            self.compact_history(MAX_GRANT_HISTORY - 1)?;
        }
        self.history.push_back(GrantHistoryRecord {
            grant,
            terminal_reason,
            terminal_at_ms,
        });
        Ok(())
    }

    pub(super) fn insert_expiry(&mut self, grant: &AllocationGrant) {
        self.expiry_index
            .entry(grant.expires_at_ms)
            .or_default()
            .insert(grant.allocation_id.clone());
    }

    pub(super) fn remove_expiry(&mut self, grant: &AllocationGrant) {
        let remove_deadline =
            self.expiry_index
                .get_mut(&grant.expires_at_ms)
                .is_some_and(|entries| {
                    entries.remove(&grant.allocation_id);
                    entries.is_empty()
                });
        if remove_deadline {
            self.expiry_index.remove(&grant.expires_at_ms);
        }
    }

    pub(super) fn release_resources(&mut self, grant: &AllocationGrant) -> Result<(), Error> {
        let committed = self
            .committed_by_host
            .get(&grant.host_id)
            .copied()
            .ok_or(Error::CorruptSnapshot)?
            .checked_sub(grant.resources)?;
        if committed.is_empty() {
            self.committed_by_host.remove(&grant.host_id);
        } else {
            self.committed_by_host
                .insert(grant.host_id.clone(), committed);
        }
        Ok(())
    }

    pub(super) fn expired_resources_for_host(
        &self,
        host_id: &str,
        now_ms: u64,
    ) -> Result<ResourceVectorV1, Error> {
        let mut released = ResourceVectorV1::default();
        for (_, identities) in self.expiry_index.range(..=now_ms) {
            for identity in identities {
                let grant = self
                    .active_grants
                    .get(identity)
                    .ok_or(Error::CorruptSnapshot)?;
                if grant.host_id == host_id {
                    released = released.checked_add(grant.resources)?;
                }
            }
        }
        Ok(released)
    }

    fn ensure_archive_capacity(&self, additional: usize) -> Result<(), Error> {
        let total = self
            .history
            .len()
            .checked_add(additional)
            .ok_or(Error::ArithmeticOverflow)?;
        let compacted = u64::try_from(total.saturating_sub(MAX_GRANT_HISTORY))
            .map_err(|_| Error::ArithmeticOverflow)?;
        self.compacted_history_records
            .checked_add(compacted)
            .ok_or(Error::ArithmeticOverflow)?;
        Ok(())
    }
}
