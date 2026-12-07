//! Independently supplied trust authenticates every durable frontier transition.
//! An archival signature check is never returned as fresh admission authority.

use super::*;
use codex_hepta_contracts::FinalUseRevocationConvergenceReport;
use codex_hepta_contracts::MAX_REVOCATION_FEED_LIFETIME_MS;

pub struct FleetRevocationTrustV1 {
    feed: FinalUseRevocationFeedVerifier,
    convergence: FinalUseRevocationConvergenceVerifier,
    clock: Arc<dyn AuthorityClock>,
    convergence_sla_ms: u64,
}

impl fmt::Debug for FleetRevocationTrustV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("FleetRevocationTrustV1")
            .field("convergence_sla_ms", &self.convergence_sla_ms)
            .finish_non_exhaustive()
    }
}

/// Non-serializable proof, borrowed only while the caller retains the current
/// owner transaction. Public snapshots and receipt hashes cannot create it.
pub(crate) struct AuthenticatedFleetSnapshot<'a> {
    snapshot: &'a FleetRevocationSnapshotV1,
    verified_at_ms: u64,
    report: FinalUseRevocationConvergenceReport,
}

impl AuthenticatedFleetSnapshot<'_> {
    pub(crate) fn snapshot(&self) -> &FleetRevocationSnapshotV1 {
        self.snapshot
    }
    pub(crate) fn verified_at_ms(&self) -> u64 {
        self.verified_at_ms
    }
    pub(crate) fn report(&self) -> &FinalUseRevocationConvergenceReport {
        &self.report
    }
}

impl FleetRevocationTrustV1 {
    /// The product supplies its existing protected clock and independently
    /// pinned feed/node verifiers. Trust is never loaded from a fleet snapshot.
    pub fn new(
        feed: FinalUseRevocationFeedVerifier,
        convergence: FinalUseRevocationConvergenceVerifier,
        clock: Arc<dyn AuthorityClock>,
        convergence_sla_ms: u64,
    ) -> Result<Self, FleetRevocationSnapshotError> {
        if !(1..=MAX_REVOCATION_FEED_LIFETIME_MS).contains(&convergence_sla_ms) {
            return Err(FleetRevocationSnapshotError::Control(
                FleetRevocationError::InvalidSla,
            ));
        }
        Ok(Self {
            feed,
            convergence,
            clock,
            convergence_sla_ms,
        })
    }

    pub(crate) fn authenticate_current<'a>(
        &self,
        snapshot: &'a FleetRevocationSnapshotV1,
    ) -> Result<AuthenticatedFleetSnapshot<'a>, FleetRevocationSnapshotError> {
        let now = self.clock.now_unix_ms().map_err(|_| {
            FleetRevocationSnapshotError::Control(FleetRevocationError::ClockUnavailable)
        })?;
        let report = self.authenticate_at(snapshot, now)?;
        Ok(AuthenticatedFleetSnapshot {
            snapshot,
            verified_at_ms: now,
            report,
        })
    }

    /// Fresh read-only convergence evidence for maintenance and diagnostics.
    /// This report is not a use permit; effects still enter the live authority
    /// and owner dispatch boundary with an independently signed grant.
    pub fn current_report(
        &self,
        snapshot: &FleetRevocationSnapshotV1,
    ) -> Result<FinalUseRevocationConvergenceReport, FleetRevocationSnapshotError> {
        self.authenticate_current(snapshot)
            .map(|authenticated| authenticated.report)
    }

    pub(crate) fn authenticate_transition<'a>(
        &self,
        previous: Option<&FleetRevocationSnapshotV1>,
        next: &'a FleetRevocationSnapshotV1,
    ) -> Result<AuthenticatedFleetSnapshot<'a>, FleetRevocationSnapshotError> {
        let authenticated = self.authenticate_current(next)?;
        let Some(previous) = previous else {
            return Ok(authenticated);
        };
        let old = previous
            .current_update
            .as_ref()
            .ok_or(FleetRevocationSnapshotError::InvalidShape)?;
        // Previously accepted state may now be expired. Authenticate its exact
        // signed bytes at the last instant in its own signed interval solely
        // to compare history. This result is discarded and cannot admit an
        // effect or make the old publication fresh.
        let archival_time = old
            .update
            .expires_at_unix_ms
            .checked_sub(1)
            .ok_or(FleetRevocationSnapshotError::InvalidShape)?;
        self.authenticate_at(previous, archival_time)?;
        let new = next
            .current_update
            .as_ref()
            .ok_or(FleetRevocationSnapshotError::InvalidShape)?;
        let old_head = &old.update.head;
        let new_head = &new.update.head;
        if new_head.authority_epoch < old_head.authority_epoch
            || (new_head.authority_epoch == old_head.authority_epoch
                && new_head.revision < old_head.revision)
        {
            return Err(FleetRevocationSnapshotError::Control(
                FleetRevocationError::StaleUpdate,
            ));
        }
        if new_head.authority_epoch == old_head.authority_epoch
            && !new_head
                .revoked_grant_ids
                .is_superset(&old_head.revoked_grant_ids)
        {
            return Err(FleetRevocationSnapshotError::Control(
                FleetRevocationError::ConflictingUpdate,
            ));
        }
        if new_head.authority_epoch == old_head.authority_epoch
            && new_head.revision == old_head.revision
        {
            if !super::same_signed_update(old, new) {
                return Err(FleetRevocationSnapshotError::Control(
                    FleetRevocationError::ConflictingUpdate,
                ));
            }
            // A same-head update may append exact new node evidence, but cannot
            // remove or replace an already accepted node acknowledgement.
            if previous
                .acknowledgements
                .iter()
                .any(|old| !next.acknowledgements.contains(old))
            {
                return Err(FleetRevocationSnapshotError::Control(
                    FleetRevocationError::ConflictingAck,
                ));
            }
        }
        Ok(authenticated)
    }

    pub(crate) fn refresh_authority(
        &self,
        authority: &codex_hepta_contracts::FinalUseAuthority,
        authenticated: &AuthenticatedFleetSnapshot<'_>,
    ) -> Result<(), FleetRevocationSnapshotError> {
        let update = authenticated
            .snapshot
            .current_update
            .as_ref()
            .ok_or(FleetRevocationSnapshotError::InvalidShape)?;
        self.feed
            .refresh_authority_from_feed(authority, update, authenticated.verified_at_ms)
            .map(|_| ())
            .map_err(|error| {
                FleetRevocationSnapshotError::Control(FleetRevocationError::Control(error))
            })
    }

    fn authenticate_at(
        &self,
        snapshot: &FleetRevocationSnapshotV1,
        now: u64,
    ) -> Result<FinalUseRevocationConvergenceReport, FleetRevocationSnapshotError> {
        snapshot.validate_shape()?;
        if snapshot.convergence_sla_ms != self.convergence_sla_ms {
            return Err(FleetRevocationSnapshotError::Control(
                FleetRevocationError::InvalidSla,
            ));
        }
        let update = snapshot
            .current_update
            .as_ref()
            .ok_or(FleetRevocationSnapshotError::InvalidShape)?;
        self.convergence
            .verify(&self.feed, update, &snapshot.acknowledgements, now)
            .map_err(|error| {
                FleetRevocationSnapshotError::Control(FleetRevocationError::Control(error))
            })
    }
}
