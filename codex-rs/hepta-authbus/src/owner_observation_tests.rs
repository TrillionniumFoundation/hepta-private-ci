#![allow(clippy::expect_used)]

use std::future::Future;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use pretty_assertions::assert_eq;
use tokio::sync::oneshot;

use super::AuthBusAuthorityOwner;
use super::MAX_QUEUED_MUTATIONS;
use super::writer_lock_path;
use crate::AuthBusAuthorityError;
use crate::AuthBusMutationDisposition;
use crate::AuthBusMutationPhase;
use crate::AuthBusMutationSnapshot;
use crate::IssuerPurpose;
use crate::ownership_test_support::Fixture;
use crate::ownership_test_support::OWNER_ID;
use crate::ownership_test_support::epoch;
use crate::ownership_test_support::id;
use crate::ownership_test_support::issuer;

#[tokio::test]
async fn observation_binding_never_changes_queue_admission() {
    let left = Fixture::new();
    let right = Fixture::new();
    let a = left.bootstrap().await;
    let b = right.bootstrap().await;
    let observation = a.mutation_observation();
    observation
        .scope(b.admin().enroll_issuer(
            IssuerPurpose::Message,
            issuer("issuer:right", /*generation*/ 1),
        ))
        .await
        .expect("a read-only observation cannot reject another owner's operation");
    assert_eq!(observation.snapshot(), AuthBusMutationSnapshot::default());
    assert_eq!(b.read().owner_diagnostics().committed, 1);
    observation
        .scope(a.admin().enroll_issuer(
            IssuerPurpose::Message,
            issuer("issuer:first", /*generation*/ 1),
        ))
        .await
        .expect("bind the actual same-owner command");
    let first = observation.snapshot();
    assert_eq!(first.phase, AuthBusMutationPhase::Finished);
    assert_eq!(
        first.disposition,
        Some(AuthBusMutationDisposition::Committed)
    );
    observation
        .scope(a.admin().enroll_issuer(
            IssuerPurpose::Message,
            issuer("issuer:second", /*generation*/ 1),
        ))
        .await
        .expect("reusing an observer cannot reject an otherwise valid command");
    assert_eq!(observation.snapshot(), first);
    assert_eq!(a.read().owner_diagnostics().committed, 2);
    a.close().await.expect("close left");
    b.close().await.expect("close right");
}

#[tokio::test]
async fn checkpoint_only_success_never_reports_a_domain_commit() {
    let fixture = Fixture::new();
    let owner = fixture.bootstrap().await;
    let checkpoint = owner.mutation_observation();
    checkpoint
        .scope(owner.admin().sync_checkpoint())
        .await
        .expect("sync");
    assert_eq!(checkpoint.snapshot().disposition, None);
    assert_eq!(checkpoint.snapshot().returned_success, Some(true));
    let challenge = owner.mutation_observation();
    assert_eq!(
        challenge
            .scope(owner.effects().trusted_time_challenge())
            .await
            .expect("classical challenge"),
        None
    );
    assert_eq!(challenge.snapshot().disposition, None);
    let snapshot = owner.read().owner_diagnostics();
    assert_eq!(snapshot.committed, 0);
    assert_eq!(snapshot.completed_without_domain_result, 2);
    owner.close().await.expect("close");
}

#[tokio::test]
async fn observation_does_not_retain_an_owner_or_mint_an_admission() {
    let fixture = Fixture::new();
    let owner = fixture.bootstrap().await;
    let observation = owner.mutation_observation();
    let before = std::fs::read(&fixture.checkpoint).expect("checkpoint");
    let value = observation
        .scope(async { "not an authority operation" })
        .await;
    assert_eq!(value, "not an authority operation");
    assert_eq!(observation.snapshot(), AuthBusMutationSnapshot::default());
    assert_eq!(owner.read().owner_diagnostics().attempts, 0);
    assert_eq!(
        std::fs::read(&fixture.checkpoint).expect("checkpoint"),
        before
    );
    drop(owner);
    let replacement = fixture.reopen().await;
    observation
        .scope(replacement.admin().enroll_issuer(
            IssuerPurpose::Message,
            issuer("issuer:new-instance", /*generation*/ 1),
        ))
        .await
        .expect("old observation is not an authority token");
    assert_eq!(observation.snapshot(), AuthBusMutationSnapshot::default());
    replacement.close().await.expect("close");
}

#[tokio::test]
async fn cancellation_is_not_reported_as_success() {
    let fixture = Fixture::new();
    let owner = Arc::new(fixture.bootstrap().await);
    let held = owner
        .writer
        .try_reserve_many(MAX_QUEUED_MUTATIONS)
        .expect("original capacity");
    let waiting = owner.mutation_observation();
    let copied = Arc::new(AtomicBool::new(/*v*/ false));
    let copied_in_factory = Arc::clone(&copied);
    let mut command = Box::pin(waiting.scope(owner.mutate(|| {
        copied_in_factory.store(/*val*/ true, Ordering::SeqCst);
        |_host| async { Ok::<(), AuthBusAuthorityError>(()) }
    })));
    let mut context = Context::from_waker(Waker::noop());
    assert!(command.as_mut().poll(&mut context).is_pending());
    assert!(!copied.load(Ordering::SeqCst));
    drop(command);
    assert_eq!(
        waiting.snapshot().disposition,
        Some(AuthBusMutationDisposition::NotStarted)
    );
    drop(held);

    let entered = owner.mutation_observation();
    let task_observation = entered.clone();
    let task_owner = Arc::clone(&owner);
    let (started, ready) = oneshot::channel();
    let caller = tokio::spawn(async move {
        task_observation
            .scope(task_owner.mutate(|| {
                move |_host| async move {
                    let _ = started.send(());
                    std::future::pending::<Result<(), AuthBusAuthorityError>>().await
                }
            }))
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), ready)
        .await
        .expect("bounded start")
        .expect("started");
    caller.abort();
    assert!(caller.await.expect_err("waiter cancelled").is_cancelled());
    assert_eq!(entered.snapshot().phase, AuthBusMutationPhase::Running);
    assert_eq!(entered.snapshot().disposition, None);
    // This deliberately abandons the real writer, not merely its caller.
    owner.writer_task.abort();
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        while entered.snapshot().phase != AuthBusMutationPhase::Finished {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("writer abort finishes observation");
    let snapshot = owner.read().owner_diagnostics();
    assert_eq!(snapshot.cancelled, 2);
    assert_eq!(snapshot.not_started, 1);
    assert_eq!(snapshot.reconcile_required, 1);
    assert_eq!(snapshot.committed, 0);
    assert_eq!((snapshot.waiting, snapshot.in_flight), (0, 0));
    assert!(snapshot.checkpoint_pending);
    Arc::try_unwrap(owner)
        .ok()
        .expect("no caller owns authority")
        .close()
        .await
        .expect_err("aborted writer has no successful close receipt");
}

#[tokio::test]
async fn accepted_waiter_cancellation_preserves_completion_and_orderly_close() {
    let fixture = Fixture::new();
    let owner = Arc::new(fixture.bootstrap().await);
    let observation = owner.mutation_observation();
    let task_observation = observation.clone();
    let task_owner = Arc::clone(&owner);
    let (started, ready) = oneshot::channel();
    let (release, released) = oneshot::channel();
    let caller = tokio::spawn(async move {
        task_observation
            .scope(task_owner.mutate(|| {
                move |host| async move {
                    let _ = started.send(());
                    released.await.map_err(|_| {
                        AuthBusAuthorityError::Storage("test release dropped".to_owned())
                    })?;
                    host.enroll_issuer(
                        IssuerPurpose::Message,
                        issuer("issuer:drained", /*generation*/ 1),
                    )
                    .await
                }
            }))
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), ready)
        .await
        .expect("bounded start")
        .expect("started");
    caller.abort();
    assert!(caller.await.expect_err("waiter cancelled").is_cancelled());
    let snapshot = observation.snapshot();
    assert!(snapshot.waiter_cancelled);
    assert_eq!(snapshot.phase, AuthBusMutationPhase::Running);
    assert_eq!(snapshot.disposition, None);
    assert_eq!(owner.read().owner_diagnostics().reconcile_required, 0);
    let owner = Arc::try_unwrap(owner)
        .ok()
        .expect("only actual accepted command retains state");
    let mut close = Box::pin(owner.close());
    let mut context = Context::from_waker(Waker::noop());
    assert!(close.as_mut().poll(&mut context).is_pending());
    assert!(
        writer_lock_path(&fixture.database)
            .expect("database lease")
            .is_file()
    );
    assert!(
        writer_lock_path(&fixture.checkpoint)
            .expect("checkpoint lease")
            .is_file()
    );
    assert!(matches!(
        AuthBusAuthorityOwner::open(&fixture.database, fixture.checkpoint.clone(), OWNER_ID).await,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));
    release.send(()).expect("same accepted writer is waiting");
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), close)
        .await
        .expect("bounded drain")
        .expect("close");
    assert_eq!(observation.snapshot().phase, AuthBusMutationPhase::Finished);
    assert_eq!(
        observation.snapshot().disposition,
        Some(AuthBusMutationDisposition::Committed)
    );
    assert_eq!(observation.snapshot().returned_success, Some(true));
    let reopened = fixture.reopen().await;
    reopened
        .read()
        .message_issuer(&id("issuer:drained"), epoch(/*value*/ 1))
        .await
        .expect("durable issuer");
    reopened.close().await.expect("close reopened");
}

#[tokio::test]
async fn unknown_entered_storage_result_requires_reconciliation() {
    let fixture = Fixture::new();
    let owner = fixture.bootstrap().await;
    let observation = owner.mutation_observation();
    let result = observation
        .scope(owner.mutate(|| {
            |_host| async {
                Err::<(), AuthBusAuthorityError>(crate::authority_store::storage(
                    sqlx::Error::PoolClosed,
                ))
            }
        }))
        .await;
    assert!(matches!(result, Err(AuthBusAuthorityError::Storage(_))));
    assert_eq!(
        observation.snapshot().disposition,
        Some(AuthBusMutationDisposition::ReconcileRequired)
    );
    owner.close().await.expect("close");
}
