use super::*;
use codex_hepta_types::StableId;
use eval::ProductEvaluationExecutionClaimV1;
use eval::ProductEvaluationExecutionStateV1;
use eval::ProductEvaluationExecutionStoreErrorV1;
use eval::ProductEvaluationExecutionStoreV1;
use pretty_assertions::assert_eq;

// These are ordinary journal bytes, deliberately not a signed execution or a
// product qualification. The actual runner remains responsible for both.
#[test]
fn original_execution_readback_retains_exact_cut_without_writer_operations() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("executions");
    let binding = Digest32::of_bytes(b"bootstrap-execution-owner");
    let key = eval::ProductEvaluationExecutionKeyV1 {
        plan_id: StableId::new("completed-bootstrap-plan").unwrap(),
        binding_digest: Digest32::of_bytes(b"bootstrap-plan-binding"),
    };
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(&path)
        .unwrap();
    let mut writer =
        eval::LockedFileProductEvaluationExecutionStoreV1::create(file, binding).unwrap();
    assert_eq!(
        writer.claim(&key).unwrap(),
        ProductEvaluationExecutionClaimV1::Claimed
    );
    let pending = writer.anchor();
    drop(writer);

    let pending_bytes = std::fs::read(&path).unwrap();
    let file = File::open(&path).unwrap();
    let mut recovery = PinnedExecutionReadbackV1 {
        reader: eval::ReadOnlyProductEvaluationExecutionStoreV1::open(file, binding, pending)
            .unwrap(),
    };
    assert_eq!(
        recovery.readback(&key).unwrap(),
        ProductEvaluationExecutionStateV1::Pending
    );
    assert_eq!(
        recovery.claim(&key),
        Err(ProductEvaluationExecutionStoreErrorV1::Rejected)
    );
    assert_eq!(
        recovery.complete(&key, b"must not publish"),
        Err(ProductEvaluationExecutionStoreErrorV1::Rejected)
    );
    assert_eq!(std::fs::read(&path).unwrap(), pending_bytes);
    drop(recovery);

    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&path)
        .unwrap();
    let mut writer =
        eval::LockedFileProductEvaluationExecutionStoreV1::recover(file, binding, pending).unwrap();
    let completed = b"ordinary stored completion, not an authenticated execution";
    writer.complete(&key, completed).unwrap();
    let exact = writer.anchor();
    drop(writer);

    let completed_bytes = std::fs::read(&path).unwrap();
    let mut recovery = PinnedExecutionReadbackV1 {
        reader: eval::ReadOnlyProductEvaluationExecutionStoreV1::open(
            File::open(&path).unwrap(),
            binding,
            exact,
        )
        .unwrap(),
    };
    assert_eq!(
        recovery.readback(&key).unwrap(),
        ProductEvaluationExecutionStateV1::Completed(completed.to_vec())
    );
    let conflicting = eval::ProductEvaluationExecutionKeyV1 {
        plan_id: key.plan_id.clone(),
        binding_digest: Digest32::of_bytes(b"another-plan-binding"),
    };
    assert_eq!(
        recovery.readback(&conflicting),
        Err(ProductEvaluationExecutionStoreErrorV1::Conflict)
    );
    let missing = eval::ProductEvaluationExecutionKeyV1 {
        plan_id: StableId::new("missing-bootstrap-plan").unwrap(),
        binding_digest: key.binding_digest,
    };
    assert_eq!(
        recovery.readback(&missing),
        Err(ProductEvaluationExecutionStoreErrorV1::Missing)
    );
    assert_eq!(std::fs::read(&path).unwrap(), completed_bytes);
    drop(recovery);

    assert!(matches!(
        eval::ReadOnlyProductEvaluationExecutionStoreV1::open(
            File::open(&path).unwrap(),
            binding,
            pending,
        ),
        Err(eval::LockedFileProductEvaluationExecutionErrorV1::Rollback)
    ));
    assert_eq!(std::fs::read(&path).unwrap(), completed_bytes);
}
