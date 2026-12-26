#![allow(clippy::expect_used)]

use std::future::Future;
use std::sync::Arc;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use pretty_assertions::assert_eq;
use tokio::sync::oneshot;

use crate::AuthBusAuthorityError;
use crate::AuthBusMutationDisposition;
use crate::AuthBusMutationPhase;
use crate::AuthBusMutationSnapshot;
use crate::IssuerPurpose;
use crate::ownership_test_support::Fixture;
use crate::ownership_test_support::epoch;
use crate::ownership_test_support::id;
use crate::ownership_test_support::issuer;

#[tokio::test]
async fn nested_scope_restores_outer_and_only_observes_its_first_command() {
    let fixture = Fixture::new();
    let owner = fixture.bootstrap().await;
    let outer = owner.mutation_observation();
    let inner = owner.mutation_observation();
    let result = outer
        .scope(async {
            inner
                .scope(owner.admin().enroll_issuer(
                    IssuerPurpose::Message,
                    issuer("issuer:inner", /*generation*/ 1),
                ))
                .await
                .expect("inner command");
            assert_eq!(outer.snapshot(), AuthBusMutationSnapshot::default());
            owner
                .admin()
                .enroll_issuer(
                    IssuerPurpose::Message,
                    issuer("issuer:outer", /*generation*/ 1),
                )
                .await
                .expect("first outer command");
            let recorded = outer.snapshot();
            let duplicate = owner
                .admin()
                .enroll_issuer(
                    IssuerPurpose::Message,
                    issuer("issuer:outer", /*generation*/ 1),
                )
                .await;
            assert_eq!(outer.snapshot(), recorded);
            duplicate
        })
        .await;
    assert!(matches!(result, Err(AuthBusAuthorityError::AlreadyExists)));
    assert_eq!(
        inner.snapshot().disposition,
        Some(AuthBusMutationDisposition::Committed)
    );
    assert_eq!(
        outer.snapshot().disposition,
        Some(AuthBusMutationDisposition::Committed)
    );
    assert_eq!(outer.snapshot().returned_success, Some(true));
    let diagnostics = owner.read().owner_diagnostics();
    assert_eq!(
        (
            diagnostics.attempts,
            diagnostics.committed,
            diagnostics.rejected
        ),
        (3, 2, 1)
    );
    owner.close().await.expect("close");
}

#[tokio::test]
async fn dropping_a_nested_scope_restores_the_outer_observer() {
    let fixture = Fixture::new();
    let owner = fixture.bootstrap().await;
    let outer = owner.mutation_observation();
    let inner = owner.mutation_observation();
    outer
        .scope(async {
            let mut pending = Box::pin(inner.scope(std::future::pending::<()>()));
            let mut context = Context::from_waker(Waker::noop());
            assert!(pending.as_mut().poll(&mut context).is_pending());
            drop(pending);
            owner
                .admin()
                .enroll_issuer(
                    IssuerPurpose::Message,
                    issuer("issuer:after-inner-cancel", /*generation*/ 1),
                )
                .await
        })
        .await
        .expect("outer command retains original admission");
    assert_eq!(inner.snapshot(), AuthBusMutationSnapshot::default());
    assert_eq!(
        outer.snapshot().disposition,
        Some(AuthBusMutationDisposition::Committed)
    );
    owner.close().await.expect("close");
}

#[tokio::test]
async fn spawned_operations_do_not_inherit_an_observation_scope() {
    let fixture = Fixture::new();
    let owner = Arc::new(fixture.bootstrap().await);
    let observation = owner.mutation_observation();
    let child_owner = Arc::clone(&owner);
    observation
        .scope(async move {
            tokio::spawn(async move {
                child_owner
                    .admin()
                    .enroll_issuer(
                        IssuerPurpose::Message,
                        issuer("issuer:spawned", /*generation*/ 1),
                    )
                    .await
            })
            .await
            .expect("join child")
        })
        .await
        .expect("real child command succeeds");
    assert_eq!(observation.snapshot(), AuthBusMutationSnapshot::default());
    assert_eq!(owner.read().owner_diagnostics().committed, 1);
    Arc::try_unwrap(owner)
        .ok()
        .expect("child released owner")
        .close()
        .await
        .expect("close");
}

#[tokio::test]
async fn waiter_cancellation_after_confirmed_commit_retains_that_fact() {
    let fixture = Fixture::new();
    let owner = Arc::new(fixture.bootstrap().await);
    let observation = owner.mutation_observation();
    let task_observation = observation.clone();
    let task_owner = Arc::clone(&owner);
    let (committed, ready) = oneshot::channel();
    let (release, released) = oneshot::channel();
    let caller = tokio::spawn(async move {
        task_observation
            .scope(task_owner.mutate(|| {
                move |host| async move {
                    let result = host
                        .enroll_issuer(
                            IssuerPurpose::Message,
                            issuer("issuer:cancelled-after-commit", /*generation*/ 1),
                        )
                        .await;
                    let _ = committed.send(());
                    released.await.map_err(|_| {
                        AuthBusAuthorityError::Storage("test release dropped".to_owned())
                    })?;
                    result
                }
            }))
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), ready)
        .await
        .expect("bounded commit")
        .expect("actual host returned");
    assert_eq!(observation.snapshot().phase, AuthBusMutationPhase::Running);
    assert_eq!(
        observation.snapshot().disposition,
        Some(AuthBusMutationDisposition::Committed)
    );
    caller.abort();
    assert!(caller.await.expect_err("aborted waiter").is_cancelled());
    assert!(observation.snapshot().waiter_cancelled);
    assert_eq!(
        observation.snapshot().disposition,
        Some(AuthBusMutationDisposition::Committed)
    );
    release.send(()).expect("accepted writer is still running");
    owner
        .admin()
        .enroll_issuer(
            IssuerPurpose::Message,
            issuer("issuer:after-cancel", /*generation*/ 1),
        )
        .await
        .expect("same writer completes before the next command");
    assert!(
        owner
            .read()
            .message_issuer(&id("issuer:cancelled-after-commit"), epoch(/*value*/ 1),)
            .await
            .is_ok()
    );
    assert!(!owner.read().owner_diagnostics().checkpoint_pending);
    assert_eq!(owner.read().owner_diagnostics().reconcile_required, 0);
    assert_eq!(observation.snapshot().phase, AuthBusMutationPhase::Finished);
    assert_eq!(observation.snapshot().returned_success, Some(true));
    Arc::try_unwrap(owner)
        .ok()
        .expect("waiter released owner")
        .close()
        .await
        .expect("close");
}
