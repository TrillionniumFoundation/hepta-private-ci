//! Authority -> nonblocking fleet owner -> exact local physical effect.
//! The initial owner-only observation ends before entering the authority.

use super::*;
use crate::FleetEffectRequestV1;
use crate::FleetFinalUseError;
use crate::FleetNodeRevocationState;
use crate::FleetRevocationTrustV1;
use crate::RevocationBoundGrantUseWitnessV1;
use crate::binding_for_fleet_effect;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_contracts::VerifiedUseAuthorityRefV1;
use codex_hepta_contracts::claim_final_use;
use codex_hepta_contracts::dispatch_final_use_with_witness;

impl DurableFleetOwner {
    /// Legacy lifecycle operation is allowed only while this strict store has
    /// never carried allocation or revocation authority. Holding the owner
    /// across the effect prevents a concurrent first allocation from racing
    /// this decision. Revoked/expired/compacted grants never reopen the gate.
    pub fn dispatch_unconfigured_effect<T>(
        &mut self,
        effect: impl FnOnce() -> T,
    ) -> Result<T, DurableFleetError> {
        let guard = self.lock_and_recover()?;
        let state = self.inner.state();
        if !state.fleet_grants.active_grants.is_empty()
            || !state.fleet_grants.history.is_empty()
            || state.fleet_grants.compacted_history_records != 0
            || state.fleet_revocation_frontier.is_some()
        {
            return Err(DurableFleetError::FinalUseConfigurationRequired);
        }
        let result = effect();
        drop(guard);
        Ok(result)
    }

    pub(crate) fn dispatch_fleet_effect<T>(
        &mut self,
        authority: &FinalUseAuthority,
        trust: &FleetRevocationTrustV1,
        signed: &SignedFinalUseGrant,
        request: &FleetEffectRequestV1,
        effect: impl FnOnce(&RevocationBoundGrantUseWitnessV1) -> T,
    ) -> Result<(T, RevocationBoundGrantUseWitnessV1), FleetFinalUseError> {
        let (snapshot, allocation) = {
            let _guard = self
                .lock_and_recover()
                .map_err(FleetFinalUseError::Durable)?;
            let state = self.inner.state();
            let snapshot = state
                .fleet_revocation_frontier
                .clone()
                .ok_or(FleetFinalUseError::RevocationSnapshotMissing)?;
            let allocation = state
                .fleet_grants
                .active_grants
                .get(&request.allocation_id)
                .cloned()
                .ok_or(FleetFinalUseError::BindingMismatch)?;
            (snapshot, allocation)
        };
        let expected = binding_for_fleet_effect(&allocation, request)?;
        if signed.grant.authority_epoch != allocation.authority_epoch {
            return Err(FleetFinalUseError::BindingMismatch);
        }
        let snapshot_sha256 = snapshot
            .semantic_digest()
            .map_err(FleetFinalUseError::Snapshot)?;
        let authenticated = trust
            .authenticate_current(&snapshot)
            .map_err(FleetFinalUseError::Snapshot)?;
        // Never enter an authority update while holding the fleet owner. The
        // exact snapshot and allocation are checked again inside both fences.
        trust
            .refresh_authority(authority, &authenticated)
            .map_err(FleetFinalUseError::Snapshot)?;
        #[cfg(all(test, unix))]
        super::effect_tests::before_claim();
        let token =
            claim_final_use(authority, signed, &expected).map_err(FleetFinalUseError::Authority)?;
        let (result, _) =
            dispatch_final_use_with_witness(authority, token, &expected, |authority_witness| {
                let guard = self
                    .try_lock_and_recover()
                    .map_err(FleetFinalUseError::Durable)?;
                #[cfg(all(test, unix))]
                super::effect_tests::after_owner_reload();
                let state = self.inner.state();
                let current_snapshot = state
                    .fleet_revocation_frontier
                    .as_ref()
                    .ok_or(FleetFinalUseError::RevocationSnapshotChanged)?;
                if current_snapshot
                    .semantic_digest()
                    .map_err(FleetFinalUseError::Snapshot)?
                    != snapshot_sha256
                {
                    return Err(FleetFinalUseError::RevocationSnapshotChanged);
                }
                if state.fleet_grants.active_grants.get(&request.allocation_id) != Some(&allocation)
                {
                    return Err(FleetFinalUseError::BindingMismatch);
                }
                // Sample protected time again after owner recovery and I/O. The
                // earlier dispatch witness is evidence of the held fence, not a
                // clock substitute that can extend a grant's expiry.
                let authenticated = trust
                    .authenticate_current(current_snapshot)
                    .map_err(FleetFinalUseError::Snapshot)?;
                let report = authenticated.report();
                if !report.converged() || !report.acknowledged_nodes.contains(&request.node_id) {
                    return Err(FleetFinalUseError::NodeNotReady(
                        FleetNodeRevocationState::CatchingUp,
                    ));
                }
                let reference = match &authority_witness.authority_ref {
                    VerifiedUseAuthorityRefV1::FinalUse(reference) => reference,
                    _ => return Err(FleetFinalUseError::BindingMismatch),
                };
                let update = current_snapshot
                    .current_update
                    .as_ref()
                    .ok_or(FleetFinalUseError::RevocationSnapshotMissing)?;
                let now = authenticated.verified_at_ms();
                if report.authority_epoch != allocation.authority_epoch
                    || report.authority_epoch != authority_witness.authority_epoch
                    || report.revision != reference.revocation_revision
                    || reference.grant_id != signed.grant.grant_id
                    || update
                        .update
                        .head
                        .revoked_grant_ids
                        .contains(&signed.grant.grant_id)
                    || now < authority_witness.verified_at_unix_ms
                    || now < signed.grant.not_before_unix_ms
                    || now >= signed.grant.expires_at_unix_ms
                {
                    return Err(FleetFinalUseError::BindingMismatch);
                }
                let grant = self
                    .inner
                    .verify_final_use_at(
                        &guard,
                        now,
                        &request.allocation_id,
                        request.lease_generation,
                        &request.host_id,
                        request.host_generation,
                        &request.semantic_digest,
                    )
                    .map_err(FleetFinalUseError::Durable)?;
                let witness = RevocationBoundGrantUseWitnessV1 {
                    grant,
                    revocation_snapshot_sha256: snapshot_sha256.clone(),
                    revocation_authority_epoch: report.authority_epoch,
                    revocation_revision: report.revision,
                    node_id: request.node_id.clone(),
                    signed_final_use_grant_id: signed.grant.grant_id.clone(),
                    authority_witness: authority_witness.clone(),
                };
                let result = effect(&witness);
                drop(guard);
                Ok((result, witness))
            })
            .map_err(FleetFinalUseError::Authority)?;
        result
    }
}
