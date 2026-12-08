use super::*;

impl<W: CellSplitCnsKernelWitnessV1> CellSplitCnsKernelRuntimePortV1<W> {
    /// Read-only dual-owner qualification. Verify the original CNS runtime
    /// signature and independent durable owner readback, require a fresh signed
    /// serving successor route, then join those ORIGINAL receipt bytes to the
    /// fsynced Control C binding. Never attempts the physical cutover, claims
    /// Final-use or acknowledges a pending/poisoned Control Begin.
    ///
    /// This API is evidence for an independent Observer, not an authorization
    /// to activate or promote a Cell.
    pub fn verify_original_cns_control_commit_v1(
        &mut self,
        control: &NduPublicationOwnerV1,
    ) -> Result<(), String> {
        let original = self
            .witness
            .read_original_commit(&self.intent.idempotency_key)
            .map_err(|error| error.to_string())?
            .ok_or("CNS original durable effect receipt is missing")?;
        self.verify_original_commit(&original)?;
        let current = self.signed_route_with_current_original_commit(&original)?;
        if current.generation != self.plan.child_generation
            || current.artifact_digest != self.plan.child_artifact_digest
            || current.route_digest != self.binding.successor_route_digest
            || current.route_fence_digest != self.plan.route_fence_digest
        {
            return Err("CNS does not currently serve the signed successor".into());
        }
        let original_bytes = cell_split_cns_control_original_receipt_bytes_v1(&original)?;
        let control_before = control
            .verify_original_cns_receipt_frontier_v1(&original_bytes)
            .map_err(|error| format!("Control original CNS Commit binding rejected: {error}"))?;
        // Control readback and independent CNS verification can race a later
        // rollback. Demand a second current signed original-owner observation
        // before exporting even read-only acceptance.
        self.verify_original_commit(&original)?;
        let still_live = self.signed_route_with_current_original_commit(&original)?;
        if still_live.generation != self.plan.child_generation
            || still_live.route_digest != self.binding.successor_route_digest
            || still_live.route_fence_digest != self.plan.route_fence_digest
        {
            return Err("signed CNS successor changed during Control join".into());
        }
        let control_after = control
            .verify_original_cns_receipt_frontier_v1(&original_bytes)
            .map_err(|error| format!("Control CNS binding changed during join: {error}"))?;
        // Identical CNS receipt bytes do not establish one Control revision:
        // a Neuron checkpoint CAS may have fsynced P between the two signed
        // runtime reads. Reject that cross-frontier join, including inode,
        // original WAL sequence/head/bytes and NDU checkpoint drift.
        if control_before != control_after {
            return Err("original Control WAL frontier changed during CNS readback".into());
        }
        Ok(())
    }

    /// Read-only Control high-water qualification against an *external*
    /// independently signed and challenge-bound Observer response. The remote
    /// reader must fetch its OWN durable high-water before signing; this
    /// verifier never forwards the local original WAL frontier as input.
    ///
    /// Equality is deliberate: a stale remote minimum or rolled-back local
    /// Control state is rejected instead of accepting a digest-only prefix.
    /// The independent signer/key custody and persistent monotonic store must
    /// still be audited; this method cannot authorize physical Cell Split.
    pub fn verify_independent_control_highwater_v1<O: CellSplitIndependentControlObserverV1>(
        &mut self,
        control: &NduPublicationOwnerV1,
        observer: &mut O,
        pinned_observer_key: &VerifyingKey,
        expected_observer_id: &str,
    ) -> Result<(), String> {
        if pinned_observer_key.is_weak()
            || pinned_observer_key == &self.runtime_key
            || expected_observer_id.is_empty()
            || expected_observer_id == self.binding.cns_id
            || expected_observer_id == self.intent.owner_id
        {
            return Err("Control Observer signer is not independently pinned".into());
        }
        let original_before = control
            .read_original_local_frontier_v1()
            .map_err(|error| format!("original Control high-water unavailable: {error}"))?;
        if original_before.snapshot.snapshot_digest.to_string() != self.plan.ndu_snapshot_digest {
            return Err("Control snapshot differs from the frozen NDU plan".into());
        }

        let nonce = secure_cns_nonce()?;
        let claimed = observer
            .read_signed_highwater(
                &self.plan.split_id,
                original_before.snapshot.scope_id.as_str(),
                &nonce,
            )
            .map_err(|error| format!("independent Control high-water unavailable: {error}"))?;
        if claimed.schema != CELL_SPLIT_SIGNED_CONTROL_HIGHWATER_SCHEMA_V1
            || claimed.observer_id != expected_observer_id
            || claimed.plan_digest != self.intent.plan_digest
            || claimed.split_id != self.plan.split_id
            || claimed.scope_id != original_before.snapshot.scope_id.as_str()
            || claimed.ndu_owner_id != original_before.snapshot.owner_id.as_str()
            || claimed.ndu_snapshot_digest != self.plan.ndu_snapshot_digest
            || claimed.generation != original_before.snapshot.generation.get()
            || claimed.route_fence != original_before.snapshot.route_fence
            || claimed.revocation_epoch != original_before.snapshot.revocation_epoch
            || claimed.sequence != original_before.sequence
            || claimed.wal_head != original_before.head.to_string()
            || claimed.checkpoint_digest != original_before.checkpoint.to_string()
            || claimed.wal_bytes != original_before.wal_bytes
            || claimed.wal_device != original_before.wal_device
            || claimed.wal_inode != original_before.wal_inode
            || claimed.marker_device != original_before.marker_device
            || claimed.marker_inode != original_before.marker_inode
            || claimed.original_cns_receipt_binding
                != original_before
                    .original_cns_receipt_binding
                    .map(|value| value.to_string())
            || claimed.challenge_nonce != nonce
        {
            return Err("independent Control high-water mismatches original owner".into());
        }
        let signature = Signature::from_slice(&claimed.observer_signature_bytes)
            .map_err(|error| error.to_string())?;
        pinned_observer_key
            .verify_strict(
                &cell_split_control_highwater_signing_bytes_v1(&claimed)?,
                &signature,
            )
            .map_err(|_| "independent Control Observer signature is invalid".to_string())?;
        // An independently signed answer is not current if model checkpoint
        // CAS or Control C advanced while the remote observer was responding.
        let original_after = control
            .read_original_local_frontier_v1()
            .map_err(|error| format!("original Control recheck unavailable: {error}"))?;
        if original_before != original_after {
            return Err("Control WAL changed during independent Observer readback".into());
        }
        Ok(())
    }

    /// Read-only double-collect join across three independent facts:
    /// (1) original signed CNS runtime effect and serving successor,
    /// (2) exact original Control WAL Commit and full-history frontier,
    /// (3) separately signed and challenge-bound Control high-water.
    ///
    /// None of the individual read APIs constitutes this joined evidence.
    /// Before and after the full read sequence, replay the original locked
    /// Control WAL and reject intervening Neuron checkpoint/CNS revisions.
    /// An absent original CNS commit must fail BEFORE contacting the remote
    /// high-water Observer; remote availability cannot launder that absence.
    ///
    /// This is only bounded observational consistency, NOT cross-owner
    /// atomicity, external rollback custody, Final-use or effect authority.
    /// No physical Cell Split can be admitted through this API.
    pub fn verify_original_cns_control_independent_highwater_join_v1<
        O: CellSplitIndependentControlObserverV1,
    >(
        &mut self,
        control: &NduPublicationOwnerV1,
        observer: &mut O,
        pinned_observer_key: &VerifyingKey,
        expected_observer_id: &str,
    ) -> Result<(), String> {
        let before = control
            .read_original_local_frontier_v1()
            .map_err(|error| format!("original Control WAL unavailable before join: {error}"))?;
        // First demand a real original CNS signed effect, not a digest-only
        // Control frontier or a successful remote Observer callback.
        self.verify_original_cns_control_commit_v1(control)?;
        self.verify_independent_control_highwater_v1(
            control,
            observer,
            pinned_observer_key,
            expected_observer_id,
        )?;
        // Revalidate original CNS effect, its durable sequence and current
        // signed serving route AFTER the potentially slow external RPC.
        self.verify_original_cns_control_commit_v1(control)?;
        let after = control
            .read_original_local_frontier_v1()
            .map_err(|error| format!("original Control WAL unavailable after join: {error}"))?;
        if before != after {
            return Err("original Control WAL changed across signed CNS/Observer join".into());
        }
        Ok(())
    }

    /// Audit an unresolved ORIGINAL Control B against the current, signed CNS
    /// runtime without creating a Control C or touching a live route. The
    /// independently pinned predecessor and successor snapshots are required:
    /// a caller's arbitrary digest cannot re-identify the original Begin.
    ///
    /// An orphan B is NEVER a completion/activation receipt, even if the
    /// current CNS has an authentic matching original commit. The separate
    /// recovery owner must still resolve the fsynced Control transaction,
    /// independent rollback custody, Final-use and Supervisor fence.
    ///
    /// Recheck the same original WAL inode/bytes and original CNS revision
    /// around each potentially slow signed RPC. This bounded double-collect
    /// is NOT a distributed linearization point or an anti-rollback witness.
    pub fn inspect_orphan_control_and_signed_cns_v1(
        &mut self,
        original_control_wal: &Path,
        pinned_predecessor: &NduSnapshotRefV1,
        pinned_successor: &NduSnapshotRefV1,
        original_checkpoint: Digest32,
    ) -> Result<CellSplitOrphanCnsReadOnlyObservationV1, String> {
        pinned_predecessor
            .validate()
            .map_err(|error| format!("original predecessor snapshot invalid: {error:?}"))?;
        pinned_successor
            .validate()
            .map_err(|error| format!("original successor snapshot invalid: {error:?}"))?;
        if pinned_predecessor.snapshot_digest.to_string() != self.plan.ndu_snapshot_digest
            || pinned_predecessor.generation.get() != self.plan.parent_generation
            || pinned_successor.generation.get() != self.plan.child_generation
            || pinned_predecessor.scope_id != pinned_successor.scope_id
            || pinned_predecessor.owner_id != pinned_successor.owner_id
            || pinned_predecessor.policy_digest != pinned_successor.policy_digest
            || pinned_successor.route_fence <= pinned_predecessor.route_fence
            || pinned_successor.revocation_epoch < pinned_predecessor.revocation_epoch
        {
            return Err("orphan Control lineage is not bound to frozen split".into());
        }
        let expected_parent = pinned_predecessor
            .semantic_digest()
            .map_err(|error| format!("cannot bind predecessor: {error:?}"))?;
        let expected_child = pinned_successor
            .semantic_digest()
            .map_err(|error| format!("cannot bind successor: {error:?}"))?;
        let pending = NduPublicationOwnerV1::inspect_original_pending_begin_v1(
            original_control_wal,
            pinned_predecessor,
            original_checkpoint,
        )
        .map_err(|error| format!("original Control orphan Begin unavailable: {error}"))?;
        if pending.predecessor_semantic_digest != expected_parent
            || pending.successor_semantic_digest != expected_child
            || pending.previous_checkpoint != original_checkpoint
            || pending.migrated_checkpoint.is_zero()
        {
            return Err("original orphan Begin differs from frozen Control handoff".into());
        }

        // A missing original durable CNS record is UNKNOWN, not a negative
        // physical-effect ACK. Never replay a missing or ambiguous cutover.
        let original = self
            .witness
            .read_original_commit(&self.intent.idempotency_key)
            .map_err(|error| error.to_string())?
            .ok_or("original CNS effect is unresolved; never replay")?;
        let first = self.signed_route_with_current_original_commit(&original)?;
        if first.generation != self.plan.child_generation
            || first.artifact_digest != self.plan.child_artifact_digest
            || first.route_digest != self.binding.successor_route_digest
            || first.route_fence_digest != self.plan.route_fence_digest
        {
            return Err("original CNS is not serving the authenticated child".into());
        }
        let during = NduPublicationOwnerV1::inspect_original_pending_begin_v1(
            original_control_wal,
            pinned_predecessor,
            original_checkpoint,
        )
        .map_err(|error| format!("Control orphan changed after signed CNS read: {error}"))?;
        if pending != during {
            return Err("original Control orphan frontier drifted during signed CNS read".into());
        }
        let current = self.signed_route_with_current_original_commit(&original)?;
        if current.generation != first.generation
            || current.artifact_digest != first.artifact_digest
            || current.route_digest != first.route_digest
            || current.route_fence_digest != first.route_fence_digest
            || current.authority_epoch != first.authority_epoch
        {
            return Err("CNS serving child changed between signed observations".into());
        }
        let final_control = NduPublicationOwnerV1::inspect_original_pending_begin_v1(
            original_control_wal,
            pinned_predecessor,
            original_checkpoint,
        )
        .map_err(|error| format!("Control orphan changed during final readback: {error}"))?;
        if final_control != pending {
            return Err("original Control orphan changed during final CNS verification".into());
        }
        Ok(CellSplitOrphanCnsReadOnlyObservationV1 {
            posture: NonAuthorizingPosture::DENY_ALL,
            original_pending_begin: pending,
            original_cns_commit: original,
            signed_serving_route: current,
        })
    }
}
