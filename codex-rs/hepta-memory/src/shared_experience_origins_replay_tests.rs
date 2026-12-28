//! Real three-database mixed metadata/Replay qualification; no model authority.
use super::*;
use crate::SharedOriginOwnerV1;
use crate::SharedOriginsReplayOutcomeV1;
use crate::with_shared_origins_replay_v1;
use pretty_assertions::assert_eq;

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
fn checked<T>(result: SharedOriginsReplayOutcomeV1<T>) -> T {
    for post in result.origin_postchecks {
        post.unwrap();
    }
    result.replay_postcheck.unwrap();
    result.release_postcheck.unwrap();
    result.outcome
}

#[tokio::test]
async fn origins_replay_each_actual_source_policy_has_an_independent_veto() {
    for revoked in 0..3 {
        let a = Fixture::new().await;
        let b = Fixture::new().await;
        let c = Fixture::new().await;
        let origins = [original(&a), original(&b)];
        let result = with_shared_origins_replay_v1(
            &c.request.consumer,
            &c.request.purpose,
            &origins,
            fresh(&c),
            budget(),
            |metadata, replay| {
                assert_eq!(metadata.len(), 2);
                assert_eq!(metadata[0].origin(), &a.origin);
                assert_eq!(metadata[1].origin(), &b.origin);
                assert_eq!(replay.sources()[0].usage(), &c.usage);
                31
            },
        )
        .await
        .unwrap();
        assert_eq!(checked(result), 31);
        let target = [&a, &b, &c][revoked];
        target
            .store
            .revoke_shared_experience(&target.access, &target.usage)
            .await
            .unwrap();
        let refused = with_shared_origins_replay_v1::<()>(
            &c.request.consumer,
            &c.request.purpose,
            &origins,
            fresh(&c),
            budget(),
            |_, _| panic!("independently revoked source entered"),
        )
        .await;
        if revoked < 2 {
            assert!(
                matches!(refused,Err(E::AccessDenied(message)) if message=="derived origin policy revoked or changed")
            );
        } else {
            assert!(matches!(refused, Err(E::AccessDenied(_))));
        }
        a.store.close().await;
        b.store.close().await;
        c.store.close().await;
    }
}

#[tokio::test]
async fn origins_replay_shares_one_budget_and_refuses_alias_purpose_and_consumer() {
    let a = Fixture::new().await;
    let b = Fixture::new().await;
    let c = Fixture::new().await;
    let one = a.usage.memory().content.len() + b"authored source body".len();
    let mut combined = budget();
    combined.maximum_content_bytes = (3 * one - 1) as u64;
    let refused = with_shared_origins_replay_v1::<()>(
        &c.request.consumer,
        &c.request.purpose,
        &[original(&a), original(&b)],
        fresh(&c),
        combined,
        |_, _| panic!("three-source combined budget exceeded"),
    )
    .await;
    assert!(matches!(refused,Err(E::Invalid(message)) if message.contains("budget")));
    for fresh_alias in [false, true] {
        let origins = if fresh_alias {
            [original(&a), original(&b)]
        } else {
            [original(&a), original(&a)]
        };
        let selected = if fresh_alias { &a } else { &c };
        let refused = with_shared_origins_replay_v1::<()>(
            &c.request.consumer,
            &c.request.purpose,
            &origins,
            fresh(selected),
            budget(),
            |_, _| panic!("database alias entered"),
        )
        .await;
        assert!(
            matches!(refused,Err(E::Invalid(message)) if message=="origins/Replay canonical distinct database")
        );
    }
    let refused = with_shared_origins_replay_v1::<()>(
        &c.request.consumer,
        &SharedExperiencePurposeV1::Recall,
        &[original(&a), original(&b)],
        fresh(&c),
        budget(),
        |_, _| panic!("wrong purpose"),
    )
    .await;
    assert!(matches!(refused,Err(E::Invalid(message)) if message=="origins/Replay bounds/purpose"));
    let different = crate::FederationConsumerAccess::new(agent_id(77), workspace("wrong-consumer"));
    let refused = with_shared_origins_replay_v1::<()>(
        &different,
        &c.request.purpose,
        &[original(&a), original(&b)],
        fresh(&c),
        budget(),
        |_, _| panic!("wrong consumer"),
    )
    .await;
    assert!(matches!(refused, Err(E::AccessDenied(_))));
    let refused = with_shared_origins_replay_v1::<()>(
        &c.request.consumer,
        &c.request.purpose,
        &[],
        fresh(&c),
        budget(),
        |_, _| panic!("missing inherited source"),
    )
    .await;
    assert!(matches!(refused,Err(E::Invalid(message)) if message=="origins/Replay bounds/purpose"));
    let over: Vec<_> = (0..16).map(|_| original(&a)).collect();
    let refused = with_shared_origins_replay_v1::<()>(
        &c.request.consumer,
        &c.request.purpose,
        &over,
        fresh(&c),
        budget(),
        |_, _| panic!("too many total sources"),
    )
    .await;
    assert!(matches!(refused,Err(E::Invalid(message)) if message=="origins/Replay bounds/purpose"));
    checked(
        with_shared_origins_replay_v1(
            &c.request.consumer,
            &c.request.purpose,
            &[original(&a), original(&b)],
            fresh(&c),
            budget(),
            |_, _| (),
        )
        .await
        .unwrap(),
    );
    a.store.close().await;
    b.store.close().await;
    c.store.close().await;
}

#[tokio::test]
async fn origins_replay_opposite_roles_keep_one_actual_three_writer_order() {
    let a = Fixture::new().await;
    let b = Fixture::new().await;
    let c = Fixture::new().await;
    let first = [original(&a), original(&b)];
    let second = [original(&c), original(&b)];
    let (forward, reverse) = tokio::join!(
        with_shared_origins_replay_v1(
            &c.request.consumer,
            &c.request.purpose,
            &first,
            fresh(&c),
            budget(),
            |metadata, replay| {
                assert_eq!(metadata[0].origin(), &a.origin);
                assert_eq!(replay.sources()[0].usage(), &c.usage);
                37
            }
        ),
        with_shared_origins_replay_v1(
            &a.request.consumer,
            &a.request.purpose,
            &second,
            fresh(&a),
            budget(),
            |metadata, replay| {
                assert_eq!(metadata[0].origin(), &c.origin);
                assert_eq!(replay.sources()[0].usage(), &a.usage);
                41
            }
        ),
    );
    assert_eq!(checked(forward.unwrap()), 37);
    assert_eq!(checked(reverse.unwrap()), 41);
    a.store.close().await;
    b.store.close().await;
    c.store.close().await;
}

#[tokio::test]
async fn origins_replay_deadline_retains_entered_result_and_every_postcheck() {
    let a = Fixture::new().await;
    let b = Fixture::new().await;
    let c = Fixture::new().await;
    let mut short = budget();
    short.maximum_elapsed_micros = 100_000;
    let result = with_shared_origins_replay_v1(
        &c.request.consumer,
        &c.request.purpose,
        &[original(&a), original(&b)],
        fresh(&c),
        short,
        |metadata, replay| {
            for entry in metadata {
                entry.check_current().unwrap();
            }
            replay.check_current().unwrap();
            std::thread::sleep(Duration::from_millis(110));
            43
        },
    )
    .await
    .unwrap();
    assert_eq!(result.outcome, 43);
    assert_eq!(result.origin_postchecks.len(), 2);
    for post in result.origin_postchecks {
        assert!(
            matches!(post,Err(E::Unavailable(message)) if message=="derived origin metadata deadline")
        );
    }
    assert!(
        matches!(result.replay_postcheck,Err(E::Unavailable(message)) if message=="shared Replay consumer deadline")
    );
    result.release_postcheck.unwrap();
    a.store.close().await;
    b.store.close().await;
    c.store.close().await;
}

#[tokio::test]
async fn origins_replay_keeps_actually_expired_old_replay_historical() {
    let mut a = Fixture::new().await;
    let mut b = Fixture::new().await;
    let c = Fixture::new().await;
    let expiry = super::super::super::now().unwrap() + 2;
    for f in [&mut a, &mut b] {
        f.request.expires_at_unix_seconds = expiry;
        f.usage = f
            .store
            .grant_shared_experience(&f.access, &f.request, 1)
            .await
            .unwrap();
        let selected = [fresh(f)];
        let snapshot = with_shared_replay_sources_v1(
            &f.request.consumer,
            &f.request.purpose,
            &selected,
            budget(),
            super::super::super::consumer::SharedReplayConsumerEntryV1::snapshot_origin,
        )
        .await
        .unwrap();
        snapshot.source_postcheck.unwrap();
        f.origin = snapshot.outcome.unwrap();
    }
    let current = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_millis() as u64;
    let expiry_ms = u64::try_from(expiry).unwrap() * 1000;
    tokio::time::sleep(Duration::from_millis(
        expiry_ms.saturating_sub(current) + 20,
    ))
    .await;
    for f in [&a, &b] {
        let selected = [fresh(f)];
        let refused = with_shared_replay_sources_v1::<()>(
            &f.request.consumer,
            &f.request.purpose,
            &selected,
            budget(),
            |_| panic!("expired original Replay revived"),
        )
        .await;
        assert!(matches!(refused, Err(E::AccessDenied(_))));
    }
    let result = with_shared_origins_replay_v1(
        &c.request.consumer,
        &c.request.purpose,
        &[original(&a), original(&b)],
        fresh(&c),
        budget(),
        |metadata, replay| {
            assert_eq!(metadata[0].origin(), &a.origin);
            assert_eq!(metadata[1].origin(), &b.origin);
            replay.check_current().unwrap();
            47
        },
    )
    .await
    .unwrap();
    assert_eq!(checked(result), 47);
    a.store.close().await;
    b.store.close().await;
    c.store.close().await;
}
