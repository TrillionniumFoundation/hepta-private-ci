//! Composition regressions for existing exports and original CURRENT.
use super::*;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicBool;

#[test]
fn guarded_cell_preserves_existing_exports_history_and_shared_readback() {
    let files = Files::new();
    let (specs, binding) = profile();
    let current = Arc::new(Current(Mutex::new((Some(binding.clone()), None))));
    let mut owner = CellOwnerJournalV1::open_guarded(
        files.file("journal"),
        files.witness(),
        specs.clone(),
        16,
        binding.clone(),
        current.clone(),
    )
    .unwrap();
    let proposal = cell::proposal(&mut owner, cell::input("feature"));
    let receipt = commit_cell_step(&mut owner, proposal, 13).unwrap();
    let evidence = owner
        .witnessed_checkpoint(
            &receipt.scope,
            &receipt.operation_id,
            receipt.semantic_request_digest,
        )
        .unwrap();
    assert_eq!(evidence.receipt, receipt);
    let query = crate::CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: evidence.shared_frame_anchor,
        scope: receipt.scope.clone(),
        operation_id: receipt.operation_id.clone(),
        semantic_request_digest: receipt.semantic_request_digest,
    };
    let history = owner.witnessed_history(&[query]).unwrap();
    assert_eq!(history.checkpoints[0].receipt, receipt);
    let snapshot = owner.snapshot(&receipt.scope).unwrap();
    drop(owner);
    let before = (files.bytes(), fs::read(files.0.join("witness")).unwrap());
    let reader = crate::CellOwnerJournalReadbackV1::open_guarded(
        files.file("journal"),
        files.witness(),
        specs,
        16,
        binding,
        current.clone(),
    )
    .unwrap();
    assert_eq!(reader.snapshot(&receipt.scope).unwrap(), snapshot);
    let peer = files.file("journal");
    peer.try_lock_shared().unwrap();
    peer.unlock().unwrap();
    assert!(matches!(
        peer.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    *current.0.lock().unwrap() = (None, None);
    assert_eq!(
        reader.snapshot(&receipt.scope),
        Err(CellExecutionError::OwnerUnavailable)
    );
    drop(reader);
    assert_eq!(
        (files.bytes(), fs::read(files.0.join("witness")).unwrap()),
        before
    );
}

struct RevokeOnRead {
    inner: FileAnchorWitnessStore,
    current: Arc<Current>,
    armed: Arc<AtomicBool>,
}

impl AnchorWitnessStore for RevokeOnRead {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        let actual = self.inner.current()?;
        if self.armed.swap(false, Ordering::SeqCst) {
            *self.current.0.lock().unwrap() = (None, None);
        }
        Ok(actual)
    }

    fn compare_and_swap(
        &mut self,
        before: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.inner.compare_and_swap(before, next)
    }
}

#[test]
fn guarded_exports_history_and_readback_recheck_current_after_witness_read() {
    for route in ["checkpoint", "history", "readback"] {
        let files = Files::new();
        let (specs, binding) = profile();
        let current = Arc::new(Current(Mutex::new((Some(binding.clone()), None))));
        let armed = Arc::new(AtomicBool::new(false));
        let mut owner = CellOwnerJournalV1::open_guarded(
            files.file("journal"),
            RevokeOnRead {
                inner: files.witness(),
                current: current.clone(),
                armed: armed.clone(),
            },
            specs.clone(),
            16,
            binding.clone(),
            current.clone(),
        )
        .unwrap();
        let proposal = cell::proposal(&mut owner, cell::input("feature"));
        let receipt = commit_cell_step(&mut owner, proposal, 13).unwrap();
        let evidence = owner
            .witnessed_checkpoint(
                &receipt.scope,
                &receipt.operation_id,
                receipt.semantic_request_digest,
            )
            .unwrap();
        match route {
            "checkpoint" => {
                armed.store(true, Ordering::SeqCst);
                assert_eq!(
                    owner.witnessed_checkpoint(
                        &receipt.scope,
                        &receipt.operation_id,
                        receipt.semantic_request_digest,
                    ),
                    Err(CellExecutionError::OwnerUnavailable)
                );
            }
            "history" => {
                let query = crate::CellHistoricalCheckpointQueryV1 {
                    commit_frame_anchor: evidence.shared_frame_anchor,
                    scope: receipt.scope.clone(),
                    operation_id: receipt.operation_id.clone(),
                    semantic_request_digest: receipt.semantic_request_digest,
                };
                armed.store(true, Ordering::SeqCst);
                assert_eq!(
                    owner.witnessed_history(&[query]),
                    Err(CellExecutionError::OwnerUnavailable)
                );
            }
            "readback" => {
                drop(owner);
                let reader = crate::CellOwnerJournalReadbackV1::open_guarded(
                    files.file("journal"),
                    RevokeOnRead {
                        inner: files.witness(),
                        current: current.clone(),
                        armed: armed.clone(),
                    },
                    specs,
                    16,
                    binding,
                    current,
                )
                .unwrap();
                armed.store(true, Ordering::SeqCst);
                assert_eq!(
                    reader.snapshot(&receipt.scope),
                    Err(CellExecutionError::OwnerUnavailable)
                );
            }
            _ => unreachable!(),
        }
    }
}
