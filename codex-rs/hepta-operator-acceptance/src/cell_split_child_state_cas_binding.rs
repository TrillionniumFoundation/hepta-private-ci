use super::CellSplitChildStateCasErrorV1;
use super::CellSplitChildStateCasOwnerV1;
use super::CellSplitExecutionIntentV1;
use super::CellSplitExecutionStepV1;
use super::CellSplitMigrationAuthorityPortV1;
use super::CellStateBatchReceiptV1;
use super::CellStateCasReceiptV1;
use super::CellStateMigrationV1;
use super::ChildCasEntryV1;
use super::ChildStateBatchCommitV1;
use super::Digest32;
use super::ErrorKind;
use super::FROZEN;
use super::FROZEN_INPUT;
use super::MAX_CHILD_BYTES;
use super::MAX_MANIFEST_BYTES;
use super::PathBuf;
use super::SCHEMA;
use super::canonical_json;
use super::encode_cell_state_v1;
use super::fs;
use super::secure_hash_bounded;
use super::secure_read;
use super::sha256;

impl<A: CellSplitMigrationAuthorityPortV1> CellSplitChildStateCasOwnerV1<A> {
    fn binding(
        &self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), CellSplitChildStateCasErrorV1> {
        let expected_key = sha256(
            format!(
                "hepta.learning.cell-split.execution-owner.v1\0{}\0{}\0{}",
                self.plan_digest,
                CellSplitExecutionStepV1::ChildStateMigration.index(),
                intent.previous_receipt_digest,
            )
            .as_bytes(),
        );
        if intent.schema != "hepta.learning.cell-split.execution-owner.v1"
            || intent.step != CellSplitExecutionStepV1::ChildStateMigration
            || intent.owner_id != self.plan.owner_ids[1]
            || intent.plan_digest != self.plan_digest
            || intent.idempotency_key != expected_key
            || !digest_shape(&intent.previous_receipt_digest)
            || !digest_shape(&intent.idempotency_key)
            || secure_read(&self.root.join(FROZEN), MAX_MANIFEST_BYTES)?
                != canonical_json(&self.plan)?
            || secure_read(&self.root.join(FROZEN_INPUT), MAX_MANIFEST_BYTES)?
                != self.frozen_input_bytes
        {
            return Err(CellSplitChildStateCasErrorV1::Invalid);
        }
        Ok(())
    }

    pub(super) fn verify_live(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), CellSplitChildStateCasErrorV1> {
        self.binding(intent)?;
        self.authority
            .verify_committed_artifact(&self.plan, &intent.previous_receipt_digest)
            .map_err(|e| CellSplitChildStateCasErrorV1::Denied(e.to_string()))?;
        if self
            .authority
            .current_parent_anchor(&self.plan)
            .map_err(|e| CellSplitChildStateCasErrorV1::Denied(e.to_string()))?
            != self.migration.parent_anchor()
        {
            return Err(CellSplitChildStateCasErrorV1::Invalid);
        }
        Ok(())
    }

    pub(super) fn commit_path(&self, intent: &CellSplitExecutionIntentV1) -> PathBuf {
        self.root
            .join(format!("migration-{}.json", intent.idempotency_key))
    }

    pub(super) fn child_path(
        &self,
        index: usize,
        intent: &CellSplitExecutionIntentV1,
        digest: Digest32,
    ) -> PathBuf {
        self.root.join(format!(
            "child-{}-{index:02}-{digest}.q24",
            intent.idempotency_key
        ))
    }

    /// Reconstruct every typed receipt from the frozen Neuron projection.
    /// Actual child bytes MUST always be re-read before the batch witness
    /// becomes a committed fact; there is no digest-only bypass.
    pub(super) fn expected_manifest(
        &self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<ChildStateBatchCommitV1, CellSplitChildStateCasErrorV1> {
        let mut entries = Vec::with_capacity(self.migration.children().len());
        let mut receipts = Vec::with_capacity(self.migration.children().len());
        for (index, child) in self.migration.children().iter().enumerate() {
            let payload = encode_cell_state_v1(child);
            if payload.is_empty() || payload.len() > MAX_CHILD_BYTES {
                return Err(CellSplitChildStateCasErrorV1::Invalid);
            }
            let payload_digest = Digest32::of_bytes(&payload);
            // Read and hash the real child CAS file, not a declared digest.
            // Reopening up to 64 children must not materialize a second
            // 16 MiB Vec per child merely to compare identical Q24 bytes.
            // The secure reader checks inode, mode, ownership and path drift,
            // and rejects an oversized file before streaming it.
            let (disk_digest, disk_size) = secure_hash_bounded(
                &self.child_path(index, intent, payload_digest),
                MAX_CHILD_BYTES as u64,
            )?;
            if disk_digest != payload_digest.to_string() || disk_size != payload.len() as u64 {
                return Err(CellSplitChildStateCasErrorV1::Invalid);
            }
            let mut receipt = CellStateCasReceiptV1 {
                operation_id: self.migration.operation_id().clone(),
                child_cell_id: child.child_cell_id.clone(),
                parent_anchor: self.migration.parent_anchor(),
                payload_digest,
                encoded_size_bytes: payload.len() as u64,
                fence_digest: self.migration.fence_digest(),
                receipt_digest: Digest32::ZERO,
            };
            receipt.receipt_digest = receipt.content_digest();
            entries.push(ChildCasEntryV1 {
                child_id: child.child_cell_id.to_string(),
                state_digest: child.state_digest.to_string(),
                payload_digest: payload_digest.to_string(),
                payload_bytes: payload.len() as u64,
                cas_receipt_digest: receipt.receipt_digest.to_string(),
            });
            receipts.push(receipt);
        }
        let witness = Digest32::of_bytes(&canonical_json(&(
            SCHEMA,
            &self.plan_digest,
            intent,
            self.migration.parent_anchor().sequence,
            self.migration.parent_anchor().checkpoint_digest.to_string(),
            self.migration.fence_digest().to_string(),
            &entries,
        ))?);
        let mut typed = self.migration.clone();
        typed
            .record_payloads_durable(receipts.clone())
            .map_err(|e| CellSplitChildStateCasErrorV1::Migration(e.to_string()))?;
        let batch = CellStateBatchReceiptV1::new(
            self.migration.operation_id().clone(),
            self.migration.parent_anchor(),
            self.migration.fence_digest(),
            receipts.iter().map(|r| r.receipt_digest).collect(),
            witness,
        );
        typed
            .commit_children(batch.clone())
            .map_err(|e| CellSplitChildStateCasErrorV1::Migration(e.to_string()))?;
        let acknowledged = typed
            .acknowledge()
            .map_err(|e| CellSplitChildStateCasErrorV1::Migration(e.to_string()))?;
        Ok(ChildStateBatchCommitV1 {
            schema: SCHEMA.into(),
            intent: intent.clone(),
            parent_anchor_sequence: self.migration.parent_anchor().sequence,
            parent_checkpoint_digest: self.migration.parent_anchor().checkpoint_digest.to_string(),
            split_digest: self.migration.split_digest().to_string(),
            fence_digest: self.migration.fence_digest().to_string(),
            children: entries,
            commit_witness_digest: witness.to_string(),
            batch_receipt_digest: batch.receipt_digest.to_string(),
            migration_receipt_digest: acknowledged.receipt_digest.to_string(),
        })
    }

    pub(super) fn read_manifest(
        &self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<Option<Vec<u8>>, CellSplitChildStateCasErrorV1> {
        self.binding(intent)?;
        match fs::symlink_metadata(self.commit_path(intent)) {
            Ok(_) => Ok(Some(secure_read(
                &self.commit_path(intent),
                MAX_MANIFEST_BYTES,
            )?)),
            Err(error) if error.kind() == ErrorKind::NotFound => Ok(None),
            Err(error) => Err(error.into()),
        }
    }

    pub(super) fn verify_manifest(
        &self,
        intent: &CellSplitExecutionIntentV1,
        bytes: &[u8],
    ) -> Result<bool, CellSplitChildStateCasErrorV1> {
        let recorded: ChildStateBatchCommitV1 = serde_json::from_slice(bytes)?;
        let expected = self.expected_manifest(intent)?;
        Ok(recorded == expected && canonical_json(&recorded)? == bytes)
    }
}

/// The validated projection is frozen independently of the coordinator plan.
/// This prevents an alternate parent checkpoint or alternate Q24 children
/// from being replayed under the same split ID after a lost acknowledgement.
pub(super) fn frozen_migration_bytes(
    migration: &CellStateMigrationV1,
    plan_digest: &str,
) -> Result<Vec<u8>, CellSplitChildStateCasErrorV1> {
    let children = migration
        .children()
        .iter()
        .map(|child| {
            let encoded = encode_cell_state_v1(child);
            (
                child.child_cell_id.to_string(),
                child.state_digest.to_string(),
                sha256(&encoded),
                encoded.len() as u64,
            )
        })
        .collect::<Vec<_>>();
    canonical_json(&(
        "hepta.learning.cell-split.frozen-migration-input.v1",
        plan_digest,
        migration.operation_id().as_str(),
        migration.parent_anchor().sequence,
        migration.parent_anchor().checkpoint_digest.to_string(),
        migration.split_digest().to_string(),
        migration.fence_digest().to_string(),
        children,
    ))
    .map_err(Into::into)
}

fn digest_shape(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
        && value.bytes().any(|b| b != b'0')
}
