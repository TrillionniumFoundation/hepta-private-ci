use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::CognitiveStore;
use crate::CompactCheckpoint;
use crate::CompactFence;
use crate::CompactLease;
use crate::CompactLossReport;
use crate::CompactParentSnapshot;
use crate::CompactPersistenceAppend;
use crate::CompactPersistenceJournal;
use crate::CompactPersistenceSnapshot;
use crate::CompactPersistenceState;
use crate::CompactReconcileOutcome;
use crate::CompactSummaryReceipt;
use crate::LocalAtomicWitnessError;
use crate::LocalCompactExecutor;
use crate::LocalCompactExecutorError;
use crate::LocalLeaseAcquire;
use crate::LocalLeaseOutbox;
use crate::checkpoint_digest;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::local_compact_executor::MAX_JOURNAL_EVENTS;

const OP_A: &str = "capacity:operation-a";
const OP_B: &str = "capacity:operation-b";
const OP_C: &str = "capacity:operation-c";
const JOURNAL_ID: &str = "journal:compact-capacity";

struct Fixture {
    temp: TempDir,
    store: CognitiveStore,
    lease: LocalLeaseOutbox,
    executor: LocalCompactExecutor,
    current: CompactParentSnapshot,
    checkpoint: CompactCheckpoint,
}

impl Fixture {
    async fn open(owner_number: u8) -> Self {
        let temp = TempDir::new().expect("temp dir");
        let owner = agent_id(owner_number);
        let store = CognitiveStore::open(&layout(&temp, &owner))
            .await
            .expect("store");
        let fence = CompactFence::new(
            /*authority_epoch*/ 7,
            /*owner_epoch*/ 11,
            /*generation*/ 1,
            "compact-capacity-fence",
        )
        .expect("fence");
        let current = CompactParentSnapshot::new(
            "context:compact-capacity",
            /*parent_event_start*/ 1,
            /*parent_event_end*/ 4,
            /*expected_parent_revision*/ 2,
            Sha256Digest::for_bytes(b"compact-capacity-parent"),
            fence.clone(),
        )
        .expect("parent snapshot");
        let checkpoint = CompactCheckpoint::new(
            "checkpoint:compact-capacity",
            CompactLease::from_snapshot(current.clone()),
            Vec::new(),
            CompactSummaryReceipt::new(
                Sha256Digest::for_bytes(b"capacity-summary"),
                Sha256Digest::for_bytes(b"capacity-model"),
                Sha256Digest::for_bytes(b"capacity-policy"),
            ),
            CompactLossReport::new(
                Vec::new(),
                /*omitted_span_count*/ 0,
                Vec::new(),
                /*semantic_loss_score_ppm*/ 0,
            )
            .expect("loss report"),
            /*checkpoint_revision*/ 0,
        )
        .expect("checkpoint");
        let lease_duration_seconds = 86_400;
        let expires_at = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_secs()
            .checked_add(lease_duration_seconds)
            .expect("lease deadline");
        let lease = match store
            .acquire_local_lease_bound(
                "lease:compact-capacity",
                fence.authority_epoch,
                fence.owner_epoch,
                fence.generation,
                fence.fencing_token.clone(),
                expires_at,
            )
            .await
            .expect("bound lease")
        {
            LocalLeaseAcquire::Acquired(lease) | LocalLeaseAcquire::Replay(lease) => lease,
        };
        let executor = store
            .open_local_compact_executor_bound(JOURNAL_ID, fence, &lease)
            .await
            .expect("bound executor");
        Self {
            temp,
            store,
            lease,
            executor,
            current,
            checkpoint,
        }
    }

    // Build only reader-valid historical rows with the original event codec.
    // The bounded fixture avoids thousands of public replay/transaction cycles.
    async fn seed(
        &self,
        completed_count: usize,
        opened_operations: &[(&str, CompactPersistenceState)],
    ) {
        let mut journal =
            CompactPersistenceJournal::new(self.current.fence.clone()).expect("fixture journal");
        let digest = checkpoint_digest(&self.checkpoint).expect("checkpoint digest");
        for index in 0..completed_count {
            let operation = format!("capacity:seed:{index}");
            journal
                .append_intent(&operation, &self.checkpoint, &self.current)
                .expect("fixture intent");
            journal
                .mark_indeterminate(&operation, "fixture-unknown")
                .expect("fixture observation");
            journal
                .reconcile(&operation, CompactReconcileOutcome::Committed)
                .expect("fixture committed");
            journal
                .record_rehydration(&operation, &digest, self.checkpoint.checkpoint_revision)
                .expect("fixture witness");
        }
        for &(operation, state) in opened_operations {
            journal
                .append_intent(operation, &self.checkpoint, &self.current)
                .expect("fixture open intent");
            match state {
                CompactPersistenceState::Pending => {}
                CompactPersistenceState::Committed => {
                    journal
                        .commit_checkpoint(operation, &digest)
                        .expect("fixture open commit");
                }
                other => panic!("unsupported fixture state: {other:?}"),
            }
        }
        assert!(journal.entries().len() <= MAX_JOURNAL_EVENTS);
        let expected = journal.snapshot();
        let mut transaction = self
            .store
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .expect("fixture transaction");
        for entry in journal.entries() {
            self.executor
                .insert_event(&mut transaction, entry)
                .await
                .expect("fixture event");
        }
        transaction.commit().await.expect("fixture commit");
        assert_eq!(
            self.executor
                .snapshot()
                .await
                .expect("full original reader"),
            expected
        );
    }

    async fn assert_reopen(self, expected: CompactPersistenceSnapshot) {
        let owner = self.store.owner_agent_id().clone();
        let binding = self.lease.binding().expect("bound lease metadata");
        let head = self.lease.head_witness().await.expect("exact lease head");
        let Self {
            temp,
            store,
            lease,
            executor,
            current,
            ..
        } = self;
        drop(executor);
        drop(lease);
        store.close().await;

        let reopened_store = CognitiveStore::open(&layout(&temp, &owner))
            .await
            .expect("normal store reopen");
        let reopened_lease = reopened_store
            .reopen_host_bound_lease(
                head,
                binding.authority_epoch,
                binding.owner_epoch,
                binding.lease_expires_at_unix_seconds,
            )
            .await
            .expect("exact bound lease reopen");
        let reopened_executor = reopened_store
            .open_local_compact_executor_bound(JOURNAL_ID, current.fence, &reopened_lease)
            .await
            .expect("normal executor reopen");
        assert_eq!(
            reopened_executor
                .snapshot()
                .await
                .expect("reopened full journal"),
            expected
        );
        drop(reopened_executor);
        drop(reopened_lease);
        reopened_store.close().await;
    }
}

fn assert_capacity(error: LocalCompactExecutorError) {
    match error {
        LocalCompactExecutorError::Invalid(message) => {
            assert!(
                message.starts_with("compact journal capacity exhausted"),
                "{message}"
            );
        }
        other => panic!("expected a capacity rejection, got {other:?}"),
    }
}

#[tokio::test]
async fn reserves_every_pending_operation_and_keeps_the_final_completion_slots() {
    let fixture = Fixture::open(/*owner_number*/ 209).await;
    fixture.seed(/*completed_count*/ 1_022, &[]).await;
    for operation in [OP_A, OP_B] {
        fixture
            .executor
            .append_intent(operation, &fixture.checkpoint, &fixture.current)
            .await
            .expect("two pending operations fit with both reserves");
    }
    let two_pending = fixture.executor.snapshot().await.expect("two pending");
    assert_eq!(two_pending.entries.len(), 4_090);
    assert_capacity(
        fixture
            .executor
            .append_intent(OP_C, &fixture.checkpoint, &fixture.current)
            .await
            .expect_err("third admission must preserve both completion reserves"),
    );
    assert_eq!(
        fixture.executor.snapshot().await.expect("unchanged"),
        two_pending
    );

    fixture
        .executor
        .mark_indeterminate(OP_A, "first-unknown")
        .await
        .expect("first observation has a reserved slot");
    let first_unknown = fixture.executor.snapshot().await.expect("first unknown");
    assert_capacity(
        fixture
            .executor
            .mark_indeterminate(OP_A, "additional-unknown")
            .await
            .expect_err("repeated observation must not consume completion reserve"),
    );
    assert_eq!(
        fixture.executor.snapshot().await.expect("unchanged"),
        first_unknown
    );
    fixture
        .executor
        .reconcile(OP_A, CompactReconcileOutcome::Committed)
        .await
        .expect("first commit uses its reserve");
    fixture
        .executor
        .rehydrate(
            OP_A,
            &fixture.checkpoint,
            fixture.checkpoint.checkpoint_revision,
        )
        .await
        .expect("ordinary witness uses its reserve");
    fixture
        .executor
        .mark_indeterminate(OP_B, "second-operation-unknown")
        .await
        .expect("second operation retains its own observation slot");
    fixture
        .executor
        .reconcile(OP_B, CompactReconcileOutcome::Committed)
        .await
        .expect("second commit uses its own reserve");
    let witness = fixture
        .store
        .write_local_rehydration_witness(
            &fixture.lease,
            &fixture.executor,
            OP_B,
            &fixture.checkpoint,
            fixture.checkpoint.checkpoint_revision,
        )
        .await
        .expect("atomic writer can use the final row");
    assert!(!witness.is_replay());
    assert_eq!(witness.receipt().witness_sequence, 4_096);
    let full = fixture
        .executor
        .snapshot()
        .await
        .expect("full valid journal");
    assert_eq!(full.entries.len(), MAX_JOURNAL_EVENTS);
    assert_eq!(
        fixture
            .executor
            .append_intent(OP_A, &fixture.checkpoint, &fixture.current)
            .await
            .expect("exact intent replay at capacity"),
        CompactPersistenceAppend::Replay { sequence: 4_089 }
    );
    let replay = fixture
        .store
        .write_local_rehydration_witness(
            &fixture.lease,
            &fixture.executor,
            OP_B,
            &fixture.checkpoint,
            fixture.checkpoint.checkpoint_revision,
        )
        .await
        .expect("exact atomic witness replay at capacity");
    assert!(replay.is_replay());
    assert_eq!(
        replay.receipt().witness_sequence,
        witness.receipt().witness_sequence
    );
    assert_capacity(
        fixture
            .executor
            .append_intent(OP_C, &fixture.checkpoint, &fixture.current)
            .await
            .expect_err("new work remains rejected at the unchanged reader cap"),
    );
    assert_eq!(
        fixture
            .executor
            .snapshot()
            .await
            .expect("unchanged full journal"),
        full
    );
    fixture.assert_reopen(full).await;
}

#[tokio::test]
async fn both_writers_refuse_overflow_without_reclassifying_old_committed_records() {
    let fixture = Fixture::open(/*owner_number*/ 210).await;
    fixture
        .seed(
            /*completed_count*/ 1_023,
            &[
                (OP_A, CompactPersistenceState::Committed),
                (OP_B, CompactPersistenceState::Committed),
            ],
        )
        .await;
    let before = fixture
        .executor
        .snapshot()
        .await
        .expect("old valid full journal");
    assert_eq!(before.entries.len(), MAX_JOURNAL_EVENTS);
    assert_capacity(
        fixture
            .executor
            .rehydrate(
                OP_A,
                &fixture.checkpoint,
                fixture.checkpoint.checkpoint_revision,
            )
            .await
            .expect_err("ordinary writer must preserve the reader cap"),
    );
    let atomic_error = fixture
        .store
        .write_local_rehydration_witness(
            &fixture.lease,
            &fixture.executor,
            OP_B,
            &fixture.checkpoint,
            fixture.checkpoint.checkpoint_revision,
        )
        .await
        .expect_err("atomic writer must apply the same reader cap");
    match atomic_error {
        LocalAtomicWitnessError::Compact(error) => assert_capacity(error),
        other => panic!("expected the compact capacity error, got {other:?}"),
    }
    assert_eq!(
        fixture
            .executor
            .snapshot()
            .await
            .expect("unchanged history"),
        before
    );
    for operation in [OP_A, OP_B] {
        assert_eq!(
            fixture.executor.state(operation).await.expect("old state"),
            Some(CompactPersistenceState::Committed)
        );
        assert_eq!(
            fixture
                .executor
                .rehydration(operation)
                .await
                .expect("old witness state"),
            None
        );
    }
    let digest = checkpoint_digest(&fixture.checkpoint).expect("checkpoint digest");
    assert_eq!(
        fixture
            .executor
            .commit_checkpoint(OP_A, &digest)
            .await
            .expect("old committed replay remains available"),
        CompactPersistenceAppend::Replay { sequence: 4_094 }
    );
    fixture.assert_reopen(before).await;
}

#[tokio::test]
async fn old_reserve_debt_can_complete_without_admitting_more_obligations() {
    let fixture = Fixture::open(/*owner_number*/ 211).await;
    fixture
        .seed(
            /*completed_count*/ 1_023,
            &[
                (OP_A, CompactPersistenceState::Pending),
                (OP_B, CompactPersistenceState::Pending),
            ],
        )
        .await;
    let before = fixture
        .executor
        .snapshot()
        .await
        .expect("old pending journal");
    assert_eq!(before.entries.len(), 4_094);
    assert_capacity(
        fixture
            .executor
            .append_intent(OP_C, &fixture.checkpoint, &fixture.current)
            .await
            .expect_err("old debt cannot authorize another obligation"),
    );
    assert_eq!(
        fixture.executor.snapshot().await.expect("unchanged"),
        before
    );
    fixture
        .executor
        .mark_indeterminate(OP_A, "first-observation-of-old-pending")
        .await
        .expect("old debt may make non-increasing completion progress");
    let unknown = fixture
        .executor
        .snapshot()
        .await
        .expect("old unknown state");
    assert_eq!(unknown.entries.len(), 4_095);
    assert_capacity(
        fixture
            .executor
            .reconcile(OP_A, CompactReconcileOutcome::StillIndeterminate)
            .await
            .expect_err("an extra observation cannot increase old debt"),
    );
    assert_eq!(
        fixture.executor.snapshot().await.expect("unchanged"),
        unknown
    );
    fixture
        .executor
        .reconcile(OP_A, CompactReconcileOutcome::Rejected)
        .await
        .expect("caller-supplied rejection is an original legal completion");
    assert_eq!(
        fixture
            .executor
            .state(OP_A)
            .await
            .expect("completed old operation"),
        Some(CompactPersistenceState::Rejected)
    );
    assert_eq!(
        fixture
            .executor
            .state(OP_B)
            .await
            .expect("other old operation"),
        Some(CompactPersistenceState::Pending)
    );
    assert_eq!(
        fixture
            .executor
            .append_intent(OP_B, &fixture.checkpoint, &fixture.current)
            .await
            .expect("pending replay does not grow debt"),
        CompactPersistenceAppend::Replay { sequence: 4_094 }
    );
    let final_snapshot = fixture
        .executor
        .snapshot()
        .await
        .expect("old debt remains explicit");
    assert_eq!(final_snapshot.entries.len(), MAX_JOURNAL_EVENTS);
    // OP_B remains Pending. A finite append-only cap cannot erase old reserve debt.
    fixture.assert_reopen(final_snapshot).await;
}
