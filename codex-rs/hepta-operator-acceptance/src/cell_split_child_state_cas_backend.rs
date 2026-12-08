use super::CellSplitChildStateCasErrorV1;
use super::CellSplitChildStateCasOwnerV1;
use super::CellSplitDurableEffectBackendV1;
use super::CellSplitExecutionIntentV1;
use super::CellSplitMigrationAuthorityPortV1;
use super::CellSplitOwnedEffectV1;
use super::CellStateMigrationV1;
use super::ErrorKind;
use super::canonical_json;
use super::fs;
use super::write_private_new;

impl<A: CellSplitMigrationAuthorityPortV1> CellSplitDurableEffectBackendV1
    for CellSplitChildStateCasOwnerV1<A>
{
    type Error = CellSplitChildStateCasErrorV1;

    fn authorize_execute(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), Self::Error> {
        self.verify_live(intent)?;
        self.authority
            .verify_final_use(&self.plan, intent)
            .map_err(|e| CellSplitChildStateCasErrorV1::Denied(e.to_string()))
    }

    fn commit_once(&mut self, intent: &CellSplitExecutionIntentV1) -> Result<(), Self::Error> {
        self.authorize_execute(intent)?;
        if let Some(bytes) = self.read_manifest(intent)? {
            if self.verify_manifest(intent, &bytes)? {
                // A signed prior child batch is available through ReadBack,
                // but must not be adopted as a new Execute effect.
                return Err(CellSplitChildStateCasErrorV1::Ambiguous);
            }
            return Err(CellSplitChildStateCasErrorV1::Invalid);
        }
        // Never resume partial external effects or forge an absent batch marker.
        for (index, child) in self.migration.children().iter().enumerate() {
            let digest = CellStateMigrationV1::child_payload_digest(child);
            match fs::symlink_metadata(self.child_path(index, intent, digest)) {
                Ok(_) => return Err(CellSplitChildStateCasErrorV1::Ambiguous),
                Err(error) if error.kind() == ErrorKind::NotFound => {}
                Err(error) => return Err(error.into()),
            }
        }
        for (index, child) in self.migration.children().iter().enumerate() {
            let path = self.child_path(
                index,
                intent,
                CellStateMigrationV1::child_payload_digest(child),
            );
            let mut options = fs::OpenOptions::new();
            options.write(true).create_new(true);
            #[cfg(unix)]
            {
                use std::os::unix::fs::OpenOptionsExt as _;
                options
                    .mode(0o600)
                    .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW);
            }
            let file = options.open(&path)?;
            let receipt = self
                .migration
                .persist_child_state(&child.child_cell_id, file)
                .map_err(|e| CellSplitChildStateCasErrorV1::Migration(e.to_string()))?;
            if receipt.payload_digest != CellStateMigrationV1::child_payload_digest(child) {
                return Err(CellSplitChildStateCasErrorV1::Invalid);
            }
        }
        // All files are fsync'd by Neuron. Directory sync must occur before
        // any commit marker is visible to CNS or Supervisor.
        fs::File::open(&self.root)?.sync_all()?;
        let manifest = self.expected_manifest(intent)?;
        self.verify_live(intent)?;
        self.authority
            .verify_final_use(&self.plan, intent)
            .map_err(|e| CellSplitChildStateCasErrorV1::Denied(e.to_string()))?;
        write_private_new(&self.commit_path(intent), &canonical_json(&manifest)?)?;
        Ok(())
    }

    fn read_committed(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<Option<CellSplitOwnedEffectV1>, Self::Error> {
        let Some(bytes) = self.read_manifest(intent)? else {
            return Ok(None);
        };
        // The raw backend port is also reachable without the surrounding
        // RPC service. Never expose an acknowledged migration if its original
        // commit marker no longer matches every child file on disk.
        if !self.verify_manifest(intent, &bytes)? {
            return Err(CellSplitChildStateCasErrorV1::Invalid);
        }
        let committed_sequence = self
            .migration
            .parent_anchor()
            .sequence
            .checked_add(1)
            .ok_or(CellSplitChildStateCasErrorV1::Invalid)?;
        Ok(Some(CellSplitOwnedEffectV1 {
            owner_sequence: committed_sequence,
            owner_receipt_bytes: bytes,
        }))
    }

    fn verify_current(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
        effect: &CellSplitOwnedEffectV1,
    ) -> Result<bool, Self::Error> {
        self.verify_live(intent)?;
        // A persisted old batch never bypasses a revoked Selector/NDU
        // decision when the coordinator is about to advance the CNS stage.
        self.authority
            .verify_final_use(&self.plan, intent)
            .map_err(|e| CellSplitChildStateCasErrorV1::Denied(e.to_string()))?;
        let Some(bytes) = self.read_manifest(intent)? else {
            return Ok(false);
        };
        Ok(
            effect.owner_sequence == self.current_sequence_for_intent(intent)?
                && effect.owner_receipt_bytes == bytes
                && self.verify_manifest(intent, &bytes)?,
        )
    }

    fn current_sequence(&mut self) -> Result<u64, Self::Error> {
        Ok(self.migration.parent_anchor().sequence)
    }

    fn current_sequence_for_intent(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<u64, Self::Error> {
        let predecessor = self.migration.parent_anchor().sequence;
        // A durable all-child commit marker advances this split's revision,
        // not the immutable parent Neuron checkpoint. Orphaned child payloads
        // must never advance the frontier or be adopted by a fresh Execute.
        match self.read_manifest(intent)? {
            Some(bytes) if self.verify_manifest(intent, &bytes)? => predecessor
                .checked_add(1)
                .ok_or(CellSplitChildStateCasErrorV1::Invalid),
            Some(_) => Err(CellSplitChildStateCasErrorV1::Invalid),
            None => Ok(predecessor),
        }
    }
}
