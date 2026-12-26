//! Atomic planner-operation publication over the existing signed store.

use codex_hepta_types::Digest32;

use crate::FeasiblePlanReceiptV1;
use crate::PlannerCheckpointV1;
use crate::PlannerDecisionEnvelopeV1;
use crate::SignedPlannerCheckpointV1;

use super::PlannerStoreError;
use super::PlannerStoreV1;
use super::RecordKind;
#[cfg(test)]
use super::TestFault;
use super::codec;
use super::replay;

impl PlannerStoreV1 {
    /// Persist one sealed decision, its operation result, and its optional
    /// selection under one signed checkpoint. A repeated complete operation
    /// returns the current checkpoint without selecting an older plan again.
    pub fn commit_plan_operation(
        &mut self,
        operation_identity: Digest32,
        envelope: &PlannerDecisionEnvelopeV1,
        receipt: &FeasiblePlanReceiptV1,
        selection_identity: Option<Digest32>,
    ) -> Result<SignedPlannerCheckpointV1, PlannerStoreError> {
        self.ensure_current()?;
        if envelope.receipt_digest() != receipt.receipt_digest()
            || selection_identity.is_some() != receipt.chosen_candidate_id().is_some()
        {
            return Err(PlannerStoreError::IdentityConflict);
        }
        let decision = receipt.receipt_digest();
        let mut records = vec![
            (
                RecordKind::Decision,
                decision,
                decision,
                envelope.canonical_bytes().to_vec(),
            ),
            (
                RecordKind::OperationResult,
                operation_identity,
                decision,
                Vec::new(),
            ),
        ];
        if let Some(selection) = selection_identity {
            records.push((RecordKind::SelectedPlan, selection, decision, Vec::new()));
        }
        let already_committed = self.entries.iter().any(|entry| {
            entry.kind == RecordKind::OperationResult && entry.identity == operation_identity
        });
        let mut pending = Vec::new();
        for (kind, identity, target, body) in records {
            match self.entries.iter().find(|entry| entry.identity == identity) {
                Some(existing)
                    if existing.kind == kind
                        && existing.target == target
                        && existing.body == body =>
                {
                    ()
                }
                Some(_) => return Err(PlannerStoreError::IdentityConflict),
                None => pending.push((kind, identity, target, body)),
            }
        }
        if already_committed && !pending.is_empty() {
            return Err(PlannerStoreError::InvalidTransition);
        }
        if pending.is_empty() {
            return Ok(self.checkpoint.clone());
        }
        self.commit_record_batch(pending)
    }

    // Callers first validate the current signed anchor and idempotence. This
    // helper validates the complete prospective prefix before touching disk.
    pub(super) fn commit_record_batch(
        &mut self,
        records: Vec<(RecordKind, Digest32, Digest32, Vec<u8>)>,
    ) -> Result<SignedPlannerCheckpointV1, PlannerStoreError> {
        if records.is_empty()
            || self
                .entries
                .len()
                .checked_add(records.len())
                .is_none_or(|count| count > self.options.maximum_records)
        {
            return Err(PlannerStoreError::LimitExceeded);
        }
        let mut prospective = self.entries.clone();
        let mut sequence = self.checkpoint.checkpoint.sequence;
        let mut predecessor = self.checkpoint.checkpoint.head_digest;
        let mut frames = Vec::new();
        for (kind, identity, target, body) in records {
            sequence = sequence
                .checked_add(1)
                .ok_or(PlannerStoreError::LimitExceeded)?;
            let entry = codec::make_entry(
                self.checkpoint.checkpoint.store_id,
                sequence,
                kind,
                identity,
                target,
                predecessor,
                body,
            )?;
            let frame = codec::encode_entry(self.checkpoint.checkpoint.store_id, &entry)?;
            let total = frames
                .len()
                .checked_add(frame.len())
                .ok_or(PlannerStoreError::LimitExceeded)?;
            if u64::try_from(total).map_err(|_| PlannerStoreError::LimitExceeded)?
                > self.options.maximum_bytes
            {
                return Err(PlannerStoreError::LimitExceeded);
            }
            frames.extend_from_slice(&frame);
            predecessor = entry.digest;
            prospective.push(entry);
        }
        replay(&prospective)?;
        if self
            .files
            .active_len()?
            .checked_add(frames.len() as u64)
            .is_none_or(|size| size > self.options.rotate_after_bytes)
        {
            self.compact()?;
        }
        self.files
            .check_capacity(&self.options, frames.len(), /*new_segment*/ false)?;
        #[cfg(test)]
        if self.fault == Some(TestFault::PartialAppend) {
            self.poisoned = true;
            self.files.append_and_sync(&frames[..frames.len() / 2])?;
            return Err(PlannerStoreError::InjectedFailure);
        }
        if let Err(error) = self.files.append_and_sync(&frames) {
            self.poisoned = true;
            return Err(error);
        }
        #[cfg(test)]
        if self.fault == Some(TestFault::AfterFileSync) {
            self.poisoned = true;
            return Err(PlannerStoreError::InjectedFailure);
        }
        let signed = self.publish_checkpoint(PlannerCheckpointV1 {
            store_id: self.checkpoint.checkpoint.store_id,
            sequence,
            head_digest: predecessor,
            retired: false,
        })?;
        #[cfg(test)]
        if self.fault == Some(TestFault::AfterAnchor) {
            self.poisoned = true;
            return Err(PlannerStoreError::InjectedFailure);
        }
        self.entries = prospective;
        self.checkpoint = signed.clone();
        Ok(signed)
    }
}
