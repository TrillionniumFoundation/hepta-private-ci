//! The HIA continuation uses the current acknowledged settlement owner.
use std::num::NonZeroU64;

use pretty_assertions::assert_eq;

use super::super::reconcile_continuation::ContinuationPolicy;
use super::super::reconcile_transaction::NativeContinuationPolicy;
use super::*;

struct CorruptReplyAt {
    native: NativeContinuationPolicy,
    phase: u64,
    corrupted: bool,
}

impl ContinuationPolicy for CorruptReplyAt {
    fn call(&mut self, input: &[u8], output: &mut [u8]) -> Result<u32, LocalLeaseOutboxError> {
        let length = self.native.call(input, output)?;
        let phase = u64::from_le_bytes(input[8..16].try_into().expect("complete input phase"));
        if phase == self.phase {
            assert!(!self.corrupted, "the insert must not be repeated");
            self.corrupted = true;
            output[0] = 0xff;
        }
        Ok(length)
    }
}

#[tokio::test]
async fn malformed_native_reply_after_insert_waits_for_rollback_and_preserves_the_owner() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let actual = scenario().await;
        let before = snapshot(&actual.store).await;
        let original_cut = actual.store.recovery_anchor().await.expect("original cut");
        let mut policy = CorruptReplyAt {
            native: NativeContinuationPolicy,
            phase: 17,
            corrupted: false,
        };
        let error = actual
            .owner
            .reconcile_with_payload_hia_continuation(
                actual.occurrence.clone(),
                LocalReconcileOutcome::Committed,
                "malformed commit reply".to_owned(),
                NonZeroU64::new(73).expect("borrowed test owner correlation"),
                &mut policy,
            )
            .await
            .expect_err("invalid framing must not publish a receipt");
        assert!(policy.corrupted);
        assert!(matches!(
            error,
            LocalLeaseOutboxError::Store(crate::CognitiveStoreError::NativeBoundary(ref text))
                if text == "HIA reconciliation continuation protocol: native reply framing or owner binding"
        ));
        assert!(actual.store.commit_gate.commit_allowed());
        assert_eq!(snapshot(&actual.store).await, before);
        assert_eq!(
            actual.store.recovery_anchor().await.expect("rollback cut"),
            original_cut
        );
        let receipt = actual
            .owner
            .reconcile_with_payload(
                actual.occurrence.clone(),
                LocalReconcileOutcome::Committed,
                "subsequent original native entry".to_owned(),
            )
            .await
            .expect("acknowledged rollback keeps the real writer usable");
        assert_eq!(receipt.state, LocalOutcomeState::Committed);
        assert!(!receipt.external_effect);
        let committed = actual.store.recovery_anchor().await.expect("committed cut");
        drop(actual.owner);
        actual.store.close().await;
        let reopened = CognitiveStore::open(&layout(&actual._temp, &agent_id(/*suffix*/ 219)))
            .await
            .expect("reopen settled database");
        assert_eq!(reopened.recovery_anchor().await.expect("reopened cut"), committed);
        reopened.close().await;
    })
    .await;
}

#[tokio::test]
async fn native_reconcile_keeps_both_insert_and_rollback_errors_and_fences_the_owner() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let actual = scenario().await;
        let before_rows = snapshot(&actual.store).await;
        let before_trigger = actual.store.recovery_anchor().await.expect("original cut");
        sqlx::query(
            "CREATE TRIGGER rollback_reconcile BEFORE INSERT ON cognitive_local_events WHEN NEW.event_kind LIKE 'reconcile_%' BEGIN SELECT RAISE(ROLLBACK, 'fixed reconciliation rollback failure'); END",
        )
        .execute(&actual.store.pool)
        .await
        .expect("real SQLite transaction rollback failure injection");
        // Recovery binds complete sqlite_schema, including this persistent fixture.
        let prepared_cut = actual.store.recovery_anchor().await.expect("prepared fault cut");
        assert_eq!(prepared_cut.schema_digest, before_trigger.schema_digest);
        std::assert_ne!(prepared_cut, before_trigger);
        assert_eq!(snapshot(&actual.store).await, before_rows);
        let error = actual
            .owner
            .reconcile_with_payload(
                actual.occurrence.clone(),
                LocalReconcileOutcome::Rejected,
                "rejected".to_owned(),
            )
            .await
            .expect_err("SQLite ended the transaction before explicit rollback ACK");
        assert!(matches!(
            error,
            LocalLeaseOutboxError::Store(crate::CognitiveStoreError::Unavailable(ref text))
                if text.contains("fixed reconciliation rollback failure")
                    && text.contains("SQLite rollback was not acknowledged after operation error")
                    && text.contains("cannot rollback")
        ));
        assert!(!actual.store.commit_gate.commit_allowed());
        assert!(matches!(
            actual.owner.reconcile(actual.occurrence.clone(), LocalReconcileOutcome::Committed).await,
            Err(LocalLeaseOutboxError::Store(crate::CognitiveStoreError::Unavailable(ref text)))
                if text == "cognitive pool is not admitted for guarded writes"
        ));
        drop(actual.owner);
        actual.store.close().await;
        let reopened = CognitiveStore::open(&layout(&actual._temp, &agent_id(/*suffix*/ 219)))
            .await
            .expect("reopen after fenced writer close");
        assert_eq!(reopened.recovery_anchor().await.expect("unchanged cut"), prepared_cut);
        assert_eq!(snapshot(&reopened).await, before_rows);
        reopened.close().await;
    })
    .await;
}

#[tokio::test]
async fn malformed_native_reply_after_commit_retains_the_fact_and_original_replay() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let actual = scenario().await;
        let original = scenario().await;
        let outcome = LocalReconcileOutcome::StillIndeterminate;
        let payload = "commit acknowledged before transport failure".to_owned();
        let expected = original
            .owner
            .frozen_original_reconcile_with_payload(
                original.occurrence.clone(),
                outcome,
                payload.clone(),
            )
            .await
            .expect("original committed observation");
        let mut policy = CorruptReplyAt {
            native: NativeContinuationPolicy,
            phase: 18,
            corrupted: false,
        };
        let error = actual
            .owner
            .reconcile_with_payload_hia_continuation(
                actual.occurrence.clone(),
                outcome,
                payload.clone(),
                NonZeroU64::new(73).expect("borrowed test owner correlation"),
                &mut policy,
            )
            .await
            .expect_err("invalid post-commit reply cannot publish a receipt");
        assert!(policy.corrupted);
        assert!(matches!(
            error,
            LocalLeaseOutboxError::Store(crate::CognitiveStoreError::NativeBoundary(ref text))
                if text == "HIA reconciliation continuation protocol: native reply framing or owner binding"
        ));
        assert!(actual.store.commit_gate.commit_allowed());
        assert_eq!(snapshot(&actual.store).await, snapshot(&original.store).await);
        let committed = actual.store.recovery_anchor().await.expect("committed cut");
        let before = snapshot(&actual.store).await;
        drop(actual.owner);
        actual.store.close().await;
        let reopened = CognitiveStore::open(&layout(&actual._temp, &agent_id(/*suffix*/ 219)))
            .await
            .expect("reopen acknowledged committed fact");
        assert_eq!(reopened.recovery_anchor().await.expect("reopened cut"), committed);
        let owner = match reopened
            .acquire_local_lease("l".repeat(512), /*generation*/ 1, "f".repeat(256))
            .await
            .expect("original lease replay")
        {
            LocalLeaseAcquire::Acquired(owner) | LocalLeaseAcquire::Replay(owner) => owner,
        };
        with_lease_test_unix_seconds(/*seconds*/ u64::MAX, async {
            let replay = owner
                .reconcile_with_payload(actual.occurrence.clone(), outcome, payload)
                .await
                .expect("acknowledged observation replays without an insertion clock");
            assert_eq!(replay, expected);
        })
        .await;
        assert_eq!(snapshot(&reopened).await, before);
        assert!(reopened.commit_gate.commit_allowed());
        drop(owner);
        reopened.close().await;
    })
    .await;
}
