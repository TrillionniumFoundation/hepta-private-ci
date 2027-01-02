use super::*;

impl DecisionCellOwnerV1 {
    pub fn commit_successor_state(
        &mut self,
    ) -> Result<StateCommitReceiptV1, DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        self.ensure_live()?;
        if self.phase != DecisionCellPhaseV1::Running {
            return Err(DecisionCellOwnerErrorV1::InvalidPhase(self.phase));
        }
        let pending = self
            .pending
            .take()
            .ok_or(DecisionCellOwnerErrorV1::MissingStep)?;
        let receipt = self.state_owner.commit(
            pending.operation_id.clone(),
            self.definition.cell_id.clone(),
            self.definition.generation,
            self.state_schema_digest,
            self.current_state.state_digest,
            pending.state_payload.clone(),
            self.host_evidence_digest,
            self.observer_evidence_digest,
        )?;
        if receipt.state_digest != pending.step.receipt.state_successor_digest {
            return Err(DecisionCellOwnerErrorV1::Binding("successor checkpoint"));
        }
        self.current_state = receipt.clone();
        self.last = Some(pending);
        self.phase = DecisionCellPhaseV1::Ready;
        Ok(receipt)
    }

    /// Commit the successor and replace the durable state snapshot before
    /// publishing the new in-memory head. A failed snapshot leaves the live
    /// owner at its predecessor so callers can retry or quarantine it.
    pub fn commit_successor_state_persisted(
        &mut self,
        path: impl AsRef<Path>,
    ) -> Result<StateCommitReceiptV1, DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        let expected_snapshot = DurableStateOwnerV1::predecessor_for_snapshot(
            path.as_ref(),
            &self.state_owner.snapshot(),
        )?;
        let mut candidate = self.clone();
        let receipt = candidate.commit_successor_state()?;
        self.persist_candidate(path, candidate, expected_snapshot)?;
        Ok(receipt)
    }

    pub fn replay_last(
        &self,
        expected: &CellRoleStepV1<DecisionResultV1>,
    ) -> Result<(), DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        let last = self
            .last
            .as_ref()
            .ok_or(DecisionCellOwnerErrorV1::MissingStep)?;
        let intuition = decide_calibrated_v3(last.request.clone(), &self.profile)?;
        let actual = DecisionAdapterV1::adapt(&last.context, &intuition, &last.binding)?;
        if actual != *expected {
            return Err(DecisionCellOwnerErrorV1::ReplayMismatch);
        }
        Ok(())
    }

    pub fn recover_restart(
        &mut self,
    ) -> Result<DecisionStateRecoveryReceiptV1, DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        self.ensure_live()?;
        let loaded = self
            .loaded
            .as_ref()
            .ok_or(DecisionCellOwnerErrorV1::InvalidPhase(self.phase))?;
        self.state_owner
            .reload(&self.definition.cell_id, &self.current_state)?;
        self.pending = None;
        self.phase = DecisionCellPhaseV1::Ready;
        Ok(DecisionStateRecoveryReceiptV1 {
            cell_id: self.definition.cell_id.clone(),
            generation: self.definition.generation,
            restored_state_digest: self.current_state.state_digest,
            checkpoint_receipt_digest: loaded.artifact_load_digest,
            recovered: true,
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    pub fn rollback(&mut self) -> Result<DecisionRollbackReceiptV1, DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        self.ensure_live()?;
        let last = self
            .last
            .as_ref()
            .ok_or(DecisionCellOwnerErrorV1::MissingStep)?;
        let predecessor =
            if last.step.receipt.state_predecessor_digest == self.initial_state.state_digest {
                self.initial_state.clone()
            } else {
                return Err(DecisionCellOwnerErrorV1::Binding("predecessor checkpoint"));
            };
        self.state_owner
            .rollback(&self.definition.cell_id, &predecessor)?;
        let from = self.current_state.state_digest;
        self.current_state = predecessor.clone();
        self.last = None;
        self.phase = DecisionCellPhaseV1::Ready;
        Ok(DecisionRollbackReceiptV1 {
            cell_id: self.definition.cell_id.clone(),
            generation: self.definition.generation,
            from_state_digest: from,
            restored_state_digest: predecessor.state_digest,
            predecessor_receipt_digest: predecessor.receipt_digest,
            rolled_back: true,
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    pub fn rollback_persisted(
        &mut self,
        path: impl AsRef<Path>,
    ) -> Result<DecisionRollbackReceiptV1, DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        let expected_snapshot = DurableStateOwnerV1::predecessor_for_snapshot(
            path.as_ref(),
            &self.state_owner.snapshot(),
        )?;
        let mut candidate = self.clone();
        let receipt = candidate.rollback()?;
        self.persist_candidate(path, candidate, expected_snapshot)?;
        Ok(receipt)
    }

    pub fn tombstone(&mut self) -> Result<DecisionTombstoneReceiptV1, DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        if self.phase == DecisionCellPhaseV1::Tombstoned {
            return Err(DecisionCellOwnerErrorV1::Tombstoned);
        }
        if self.phase != DecisionCellPhaseV1::Retired {
            return Err(DecisionCellOwnerErrorV1::InvalidPhase(self.phase));
        }
        let reason = Digest32::of_parts(&[
            b"hepta.decision.tombstone.reason.v1",
            self.definition.cell_id.as_str().as_bytes(),
            self.current_state.state_digest.as_array(),
        ]);
        let tombstone = self.state_owner.tombstone_with_evidence(
            self.definition.cell_id.clone(),
            self.definition.generation,
            reason,
            self.host_evidence_digest,
            self.observer_evidence_digest,
        )?;
        let witness = Digest32::of_parts(&[
            b"hepta.decision.no-resurrection.v1",
            tombstone.receipt_digest.as_array(),
            self.definition.cell_id.as_str().as_bytes(),
            &self.definition.generation.get().to_be_bytes(),
        ]);
        self.phase = DecisionCellPhaseV1::Tombstoned;
        Ok(DecisionTombstoneReceiptV1 {
            cell_id: self.definition.cell_id.clone(),
            generation: self.definition.generation,
            state_tombstone_digest: tombstone.receipt_digest,
            no_resurrection_witness_digest: witness,
            tombstoned: true,
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    pub fn tombstone_persisted(
        &mut self,
        path: impl AsRef<Path>,
    ) -> Result<DecisionTombstoneReceiptV1, DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        let expected_snapshot = DurableStateOwnerV1::predecessor_for_snapshot(
            path.as_ref(),
            &self.state_owner.snapshot(),
        )?;
        let mut candidate = self.clone();
        let receipt = candidate.tombstone()?;
        self.persist_candidate(path, candidate, expected_snapshot)?;
        Ok(receipt)
    }
}
