//! Actual two-database mixed identity/permission boundaries.
use super::*;
use pretty_assertions::assert_eq;
use crate::SharedOriginOwnerV1;
use crate::SharedOriginReplayOutcomeV1;
use crate::with_shared_origin_replay_pair_v1;

fn original(f: &Fixture) -> SharedOriginOwnerV1<'_> {
    SharedOriginOwnerV1 {
        store: &f.store,
        access: &f.access,
        origin: &f.origin,
    }
}
fn fresh(f: &Fixture) -> SharedReplayOwnerV1<'_> {
    SharedReplayOwnerV1 {
        store: &f.store,
        expected: std::slice::from_ref(&f.usage),
    }
}
fn checked<T>(result: SharedOriginReplayOutcomeV1<T>) -> T {
    result.origin_postcheck.unwrap();
    result.replay_postcheck.unwrap();
    result.release_postcheck.unwrap();
    result.outcome
}

#[tokio::test]
async fn mixed_owner_pair_uses_both_original_databases_and_one_budget() {
    let old = Fixture::new().await;
    let new = Fixture::new().await;
    let result = with_shared_origin_replay_pair_v1(
        &new.request.consumer,
        &new.request.purpose,
        original(&old),
        fresh(&new),
        budget(),
        |metadata, replay| {
            metadata.check_current().unwrap();
            replay.check_current().unwrap();
            assert_eq!(metadata.origin(), &old.origin);
            assert_eq!(replay.sources()[0].usage(), &new.usage);
            29
        },
    )
    .await
    .unwrap();
    assert_eq!(checked(result), 29);
    let refused = with_shared_origin_replay_pair_v1::<()>(
        &old.request.consumer,
        &old.request.purpose,
        original(&old),
        fresh(&old),
        budget(),
        |_, _| panic!("duplicate database entered"),
    )
    .await;
    assert!(matches!(refused,Err(E::Invalid(message)) if message=="origin/Replay database alias"));
    let one = old.usage.memory().content.len() + b"authored source body".len();
    let mut combined = budget();
    combined.maximum_content_bytes = (one * 2 - 1) as u64;
    let refused = with_shared_origin_replay_pair_v1::<()>(
        &new.request.consumer,
        &new.request.purpose,
        original(&old),
        fresh(&new),
        combined,
        |_, _| panic!("combined content budget exceeded"),
    )
    .await;
    assert!(matches!(refused,Err(E::Invalid(message)) if message.contains("budget")));
    let refused = with_shared_origin_replay_pair_v1::<()>(
        &new.request.consumer,
        &SharedExperiencePurposeV1::Recall,
        original(&old),
        fresh(&new),
        budget(),
        |_, _| panic!("Recall entered fresh Replay"),
    )
    .await;
    assert!(
        matches!(refused,Err(E::Invalid(message)) if message=="origin/Replay pair bounds/purpose")
    );
    old.store.close().await;
    new.store.close().await;
}

#[tokio::test]
async fn mixed_pair_either_real_original_policy_revocation_refuses_clean_other_side() {
    for revoke_old in [true, false] {
        let old = Fixture::new().await;
        let new = Fixture::new().await;
        checked(
            with_shared_origin_replay_pair_v1(
                &new.request.consumer,
                &new.request.purpose,
                original(&old),
                fresh(&new),
                budget(),
                |_, _| (),
            )
            .await
            .unwrap(),
        );
        if revoke_old {
            old.store
                .revoke_shared_experience(&old.access, &old.usage)
                .await
                .unwrap();
        } else {
            new.store
                .revoke_shared_experience(&new.access, &new.usage)
                .await
                .unwrap();
        }
        let refused = with_shared_origin_replay_pair_v1::<()>(
            &new.request.consumer,
            &new.request.purpose,
            original(&old),
            fresh(&new),
            budget(),
            |_, _| panic!("revoked side entered mixed pair"),
        )
        .await;
        if revoke_old {
            assert!(
                matches!(refused,Err(E::AccessDenied(message)) if message=="derived origin policy revoked or changed")
            );
        } else {
            assert!(matches!(refused, Err(E::AccessDenied(_))));
        }
        old.store.close().await;
        new.store.close().await;
    }
}

#[tokio::test]
async fn opposite_mixed_orders_share_actual_writer_order() {
    let a = Fixture::new().await;
    let b = Fixture::new().await;
    let (forward, reverse) = tokio::join!(
        with_shared_origin_replay_pair_v1(
            &b.request.consumer,
            &b.request.purpose,
            original(&a),
            fresh(&b),
            budget(),
            |_, _| 17
        ),
        with_shared_origin_replay_pair_v1(
            &a.request.consumer,
            &a.request.purpose,
            original(&b),
            fresh(&a),
            budget(),
            |_, _| 19
        ),
    );
    assert_eq!(checked(forward.unwrap()), 17);
    assert_eq!(checked(reverse.unwrap()), 19);
    a.store.close().await;
    b.store.close().await;
}

#[tokio::test]
async fn mixed_deadline_preserves_entered_result_and_each_failed_postcheck() {
    let old = Fixture::new().await;
    let new = Fixture::new().await;
    let mut short = budget();
    short.maximum_elapsed_micros = 100_000;
    // Keep the clock fixed while the original SQLite workers acquire and read.
    let (release_clock, clock_task) = pause_without_auto_advance().await;
    let result = with_shared_origin_replay_pair_v1(
        &new.request.consumer,
        &new.request.purpose,
        original(&old),
        fresh(&new),
        short,
        |metadata, replay| {
            metadata.check_current().unwrap();
            replay.check_current().unwrap();
            // Resume the same clock only after this post-entry case has entered.
            tokio::time::resume();
            std::thread::sleep(Duration::from_millis(110));
            23
        },
    )
    .await
    .unwrap();
    release_clock.send(()).unwrap();
    clock_task.await.unwrap();
    assert_eq!(result.outcome, 23);
    assert!(
        matches!(result.origin_postcheck,Err(E::Unavailable(message)) if message=="derived origin metadata deadline")
    );
    assert!(
        matches!(result.replay_postcheck,Err(E::Unavailable(message)) if message=="shared Replay consumer deadline")
    );
    result.release_postcheck.unwrap();
    old.store.close().await;
    new.store.close().await;
}


// A live blocking task inhibits automatic time advancement in Tokio 1.55.
// The channel also releases it if a failed assertion unwinds this test.
async fn pause_without_auto_advance() -> (
    std::sync::mpsc::Sender<()>,
    tokio::task::JoinHandle<()>,
) {
    let (release, wait) = std::sync::mpsc::channel();
    let (entered, ready) = tokio::sync::oneshot::channel();
    let task = tokio::task::spawn_blocking(move || {
        entered.send(()).unwrap();
        let _ = wait.recv();
    });
    ready.await.unwrap();
    tokio::time::pause();
    (release, task)
}


#[tokio::test]
async fn mixed_acquisition_deadline_refuses_two_held_writers_without_entering() {
    let old = Fixture::new().await;
    let new = Fixture::new().await;
    let old_writer = old.store.begin_checkpoint_barrier().await.unwrap();
    let new_writer = new.store.begin_checkpoint_barrier().await.unwrap();
    let mut short = budget();
    short.maximum_elapsed_micros = 100_000;
    let (release_clock, clock_task) = pause_without_auto_advance().await;
    let result = {
        let acquire = with_shared_origin_replay_pair_v1::<()>(
            &new.request.consumer,
            &new.request.purpose,
            original(&old),
            fresh(&new),
            short,
            |_, _| panic!("held original writers admitted a callback"),
        );
        tokio::pin!(acquire);
        std::future::poll_fn(|cx| {
            assert!(std::future::Future::poll(acquire.as_mut(), cx).is_pending());
            std::task::Poll::Ready(())
        })
        .await;
        tokio::time::advance(Duration::from_millis(99)).await;
        std::future::poll_fn(|cx| {
            assert!(std::future::Future::poll(acquire.as_mut(), cx).is_pending());
            std::task::Poll::Ready(())
        })
        .await;
        // Only permit automatic clock advancement after observing the live
        // blocked acquisition at 99 ms. Its original 100 ms timer must refuse
        // entry while both actual SQLite writers remain held.
        release_clock.send(()).unwrap();
        clock_task.await.unwrap();
        acquire.await
    };
    tokio::time::resume();
    assert!(
        matches!(result,Err(E::Unavailable(message)) if message=="origin/Replay acquisition deadline")
    );
    old_writer.rollback().await.unwrap();
    new_writer.rollback().await.unwrap();
    old.store.close().await;
    new.store.close().await;
}
