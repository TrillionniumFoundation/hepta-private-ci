//! The final witness read must not hide a concurrent CURRENT revocation.
use super::*;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicBool;

struct RevokeOnWitnessRead {
    witness: FileAnchorWitnessStore,
    current: Arc<Current>,
    armed: Arc<AtomicBool>,
    reads: Arc<AtomicU64>,
    writes: Arc<AtomicU64>,
}

impl AnchorWitnessStore for RevokeOnWitnessRead {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        let anchor = self.witness.current()?;
        self.reads.fetch_add(1, Ordering::SeqCst);
        if self.armed.swap(false, Ordering::SeqCst) {
            *self.current.0.lock().unwrap() = (None, None);
        }
        Ok(anchor)
    }

    fn compare_and_swap(
        &mut self,
        before: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.writes.fetch_add(1, Ordering::SeqCst);
        self.witness.compare_and_swap(before, next)
    }
}

#[test]
fn published_feature_readers_refuse_current_revoked_during_witness_read() {
    for mode in ["checkpoint", "history", "readonly"] {
        let files = Files::new();
        let (specs, binding) = profile();
        let current = Arc::new(Current(Mutex::new((Some(binding.clone()), None))));
        let mut owner = CellOwnerJournalV1::open_guarded(
            files.file("journal"),
            files.witness(),
            specs.clone(),
            /*max_records*/ 16,
            binding.clone(),
            current.clone(),
        )
        .unwrap();
        let proposal = cell::proposal(&mut owner, cell::input("feature"));
        let receipt = commit_cell_step(&mut owner, proposal, /*now_micros*/ 13).unwrap();
        let checkpoint = owner
            .witnessed_checkpoint(
                &receipt.scope,
                &receipt.operation_id,
                receipt.semantic_request_digest,
            )
            .unwrap();
        drop(owner);
        let before = (files.bytes(), fs::read(files.0.join("witness")).unwrap());
        let armed = Arc::new(AtomicBool::new(mode == "readonly"));
        let reads = Arc::new(AtomicU64::new(0));
        let writes = Arc::new(AtomicU64::new(0));
        let witness = RevokeOnWitnessRead {
            witness: files.witness(),
            current: current.clone(),
            armed: armed.clone(),
            reads: reads.clone(),
            writes: writes.clone(),
        };
        let result = if mode == "readonly" {
            crate::CellOwnerJournalReadbackV1::open_guarded(
                files.file("journal"),
                witness,
                specs,
                /*max_records*/ 16,
                binding,
                current,
            )
            .map(|_| ())
        } else {
            let mut reader = CellOwnerJournalV1::open_guarded(
                files.file("journal"),
                witness,
                specs,
                /*max_records*/ 16,
                binding,
                current,
            )
            .unwrap();
            reads.store(0, Ordering::SeqCst);
            writes.store(0, Ordering::SeqCst);
            armed.store(true, Ordering::SeqCst);
            if mode == "checkpoint" {
                reader
                    .witnessed_checkpoint(
                        &receipt.scope,
                        &receipt.operation_id,
                        receipt.semantic_request_digest,
                    )
                    .map(|_| ())
            } else {
                reader
                    .witnessed_history(&[crate::CellHistoricalCheckpointQueryV1 {
                        commit_frame_anchor: checkpoint.shared_frame_anchor,
                        scope: receipt.scope.clone(),
                        operation_id: receipt.operation_id.clone(),
                        semantic_request_digest: receipt.semantic_request_digest,
                    }])
                    .map(|_| ())
            }
        };
        assert_eq!(result, Err(CellExecutionError::OwnerUnavailable), "{mode}");
        let expected_reads = if mode == "readonly" { 2 } else { 1 };
        assert_eq!(reads.load(Ordering::SeqCst), expected_reads, "{mode}");
        assert_eq!(writes.load(Ordering::SeqCst), 0, "{mode}");
        assert_eq!(
            (files.bytes(), fs::read(files.0.join("witness")).unwrap()),
            before,
            "{mode}",
        );
    }
}
