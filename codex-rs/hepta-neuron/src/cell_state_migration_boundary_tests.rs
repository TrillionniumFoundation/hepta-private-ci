//! Transaction rejection tests using actual create-new child payload files.
//! Batch witnesses below are content-only test inputs. They do not attest to
//! host directory sync, atomic multi-file publication, or production authority.

#[path = "cell_state_migration_boundary_fixture.rs"]
mod fixture;

use std::fs;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::CellStateBatchReceiptV1;
use crate::CellStateCasReceiptV1;
use crate::CellStateMigrationErrorV1;
use crate::CellStateMigrationPhaseV1;
use crate::CellStateMigrationV1;
use crate::JournalAnchor;
use crate::encode_cell_state_v1;

static NEXT: AtomicU64 = AtomicU64::new(0);

struct PayloadFiles(PathBuf);

impl PayloadFiles {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-migration-boundary-{}-{serial}",
            std::process::id()
        ));
        fs::create_dir(&root).expect("exclusive test directory");
        Self(root)
    }

    fn persist(&self, migration: &CellStateMigrationV1) -> Vec<CellStateCasReceiptV1> {
        migration
            .children()
            .iter()
            .enumerate()
            .map(|(index, child)| {
                let path = self.0.join(format!("child-{index}.q24"));
                let file = OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(&path)
                    .expect("exclusive child file");
                let receipt = migration
                    .persist_child_state(&child.child_cell_id, file)
                    .expect("write and sync actual child state");
                assert_eq!(
                    fs::read(path).expect("read actual persisted payload"),
                    encode_cell_state_v1(child)
                );
                receipt
            })
            .collect()
    }
}

impl Drop for PayloadFiles {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn observation(
    migration: &CellStateMigrationV1,
) -> (CellStateMigrationPhaseV1, JournalAnchor, Digest32, bool) {
    (
        migration.phase(),
        migration.parent_anchor(),
        migration.fence_digest(),
        // Preserve this API's state meaning; it is not a parent-retirement grant.
        migration.parent_retirement_is_fenced(),
    )
}

fn foreign_digest() -> Digest32 {
    Digest32::of_bytes(b"foreign migration context")
}

fn content_batch(
    migration: &CellStateMigrationV1,
    receipts: &[CellStateCasReceiptV1],
) -> CellStateBatchReceiptV1 {
    CellStateBatchReceiptV1::new(
        migration.operation_id().clone(),
        migration.parent_anchor(),
        migration.fence_digest(),
        receipts
            .iter()
            .map(|receipt| receipt.receipt_digest)
            .collect(),
        Digest32::of_bytes(b"content-only test witness; not a host commit"),
    )
}

#[derive(Clone, Copy, Debug)]
enum PayloadMutation {
    Operation,
    ParentSequence,
    ParentCheckpoint,
    Fence,
    Payload,
    Size,
    UnknownChild,
    MissingChild,
    DuplicateChild,
    ExtraChild,
}

#[test]
fn payload_receipts_reject_resealed_bindings_without_advancing_the_transaction() {
    for mutation in [
        PayloadMutation::Operation,
        PayloadMutation::ParentSequence,
        PayloadMutation::ParentCheckpoint,
        PayloadMutation::Fence,
        PayloadMutation::Payload,
        PayloadMutation::Size,
        PayloadMutation::UnknownChild,
        PayloadMutation::MissingChild,
        PayloadMutation::DuplicateChild,
        PayloadMutation::ExtraChild,
    ] {
        let (mut migration, _) = fixture::prepared();
        let files = PayloadFiles::new();
        let valid = files.persist(&migration);
        let mut invalid = valid.clone();
        let child_id = invalid[0].child_cell_id.clone();
        let foreign_child = StableId::new("cell.foreign").expect("foreign child ID");
        match mutation {
            PayloadMutation::Operation => {
                invalid[0].operation_id =
                    StableId::new("split.foreign").expect("foreign operation ID");
            }
            PayloadMutation::ParentSequence => invalid[0].parent_anchor.sequence += 1,
            PayloadMutation::ParentCheckpoint => {
                invalid[0].parent_anchor.checkpoint_digest = foreign_digest();
            }
            PayloadMutation::Fence => invalid[0].fence_digest = foreign_digest(),
            PayloadMutation::Payload => invalid[0].payload_digest = foreign_digest(),
            PayloadMutation::Size => invalid[0].encoded_size_bytes += 1,
            PayloadMutation::UnknownChild => invalid[0].child_cell_id = foreign_child.clone(),
            PayloadMutation::MissingChild => {
                invalid.pop().expect("two projected children");
            }
            PayloadMutation::DuplicateChild => invalid[1] = invalid[0].clone(),
            PayloadMutation::ExtraChild => invalid.push(invalid[0].clone()),
        }
        // Valid self-digests must not turn foreign context into a valid receipt.
        for receipt in &mut invalid {
            receipt.receipt_digest = receipt.content_digest();
        }
        let expected = match mutation {
            PayloadMutation::UnknownChild => CellStateMigrationErrorV1::UnknownChild(foreign_child),
            PayloadMutation::MissingChild | PayloadMutation::ExtraChild => {
                CellStateMigrationErrorV1::ChildCount
            }
            _ => CellStateMigrationErrorV1::ReceiptMismatch(child_id),
        };
        let before = observation(&migration);
        assert_eq!(
            migration.record_payloads_durable(invalid),
            Err(expected),
            "mutation: {mutation:?}"
        );
        assert_eq!(observation(&migration), before, "mutation: {mutation:?}");
        migration
            .record_payloads_durable(valid)
            .expect("valid actual payload receipts still advance");
        assert_eq!(
            migration.phase(),
            CellStateMigrationPhaseV1::PayloadsDurable
        );
    }
}

#[derive(Clone, Copy, Debug)]
enum PrematureAction {
    Commit,
    Acknowledge,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum BatchMutation {
    Operation,
    ParentSequence,
    ParentCheckpoint,
    Fence,
    MissingChild,
    DuplicateChild,
    ExtraChild,
    ForeignChild,
    ZeroWitness,
    ReceiptDigest,
}

#[test]
fn batch_commit_rejects_wrong_phase_and_resealed_bindings_without_acknowledgment() {
    for action in [PrematureAction::Commit, PrematureAction::Acknowledge] {
        let (mut migration, _) = fixture::prepared();
        let files = PayloadFiles::new();
        let receipts = files.persist(&migration);
        let batch = content_batch(&migration, &receipts);
        let before = observation(&migration);
        match action {
            PrematureAction::Commit => assert_eq!(
                migration.commit_children(batch.clone()),
                Err(CellStateMigrationErrorV1::InvalidState)
            ),
            PrematureAction::Acknowledge => assert_eq!(
                migration.acknowledge(),
                Err(CellStateMigrationErrorV1::InvalidState)
            ),
        }
        assert_eq!(observation(&migration), before, "action: {action:?}");
        migration
            .record_payloads_durable(receipts)
            .expect("payloads");
        migration.commit_children(batch).expect("content batch");
        let receipt = migration.acknowledge().expect("content state transition");
        assert_eq!(receipt.phase, CellStateMigrationPhaseV1::Acknowledged);
        assert!(migration.parent_retirement_is_fenced());
    }

    for mutation in [
        BatchMutation::Operation,
        BatchMutation::ParentSequence,
        BatchMutation::ParentCheckpoint,
        BatchMutation::Fence,
        BatchMutation::MissingChild,
        BatchMutation::DuplicateChild,
        BatchMutation::ExtraChild,
        BatchMutation::ForeignChild,
        BatchMutation::ZeroWitness,
        BatchMutation::ReceiptDigest,
    ] {
        let (mut migration, _) = fixture::prepared();
        let files = PayloadFiles::new();
        let receipts = files.persist(&migration);
        let valid = content_batch(&migration, &receipts);
        migration
            .record_payloads_durable(receipts)
            .expect("payloads");
        let mut invalid = valid.clone();
        match mutation {
            BatchMutation::Operation => {
                invalid.operation_id =
                    StableId::new("split.foreign").expect("foreign operation ID");
            }
            BatchMutation::ParentSequence => invalid.parent_anchor.sequence += 1,
            BatchMutation::ParentCheckpoint => {
                invalid.parent_anchor.checkpoint_digest = foreign_digest();
            }
            BatchMutation::Fence => invalid.fence_digest = foreign_digest(),
            BatchMutation::MissingChild => {
                invalid.child_receipt_digests.pop().expect("two children");
            }
            BatchMutation::DuplicateChild => {
                invalid.child_receipt_digests[1] = invalid.child_receipt_digests[0];
            }
            BatchMutation::ExtraChild => {
                invalid
                    .child_receipt_digests
                    .push(invalid.child_receipt_digests[0]);
            }
            BatchMutation::ForeignChild => {
                invalid.child_receipt_digests[0] = foreign_digest();
            }
            BatchMutation::ZeroWitness => invalid.commit_witness_digest = Digest32::ZERO,
            BatchMutation::ReceiptDigest => {}
        }
        invalid = CellStateBatchReceiptV1::new(
            invalid.operation_id,
            invalid.parent_anchor,
            invalid.fence_digest,
            invalid.child_receipt_digests,
            invalid.commit_witness_digest,
        );
        if mutation == BatchMutation::ReceiptDigest {
            invalid.receipt_digest = Digest32::ZERO;
        }
        let before = observation(&migration);
        assert_eq!(
            migration.commit_children(invalid),
            Err(CellStateMigrationErrorV1::BatchCommitMismatch),
            "mutation: {mutation:?}"
        );
        assert_eq!(observation(&migration), before, "mutation: {mutation:?}");
        migration
            .commit_children(valid)
            .expect("valid content batch");
        let receipt = migration.acknowledge().expect("content state transition");
        assert_eq!(receipt.phase, CellStateMigrationPhaseV1::Acknowledged);
        assert!(migration.parent_retirement_is_fenced());
    }
}
