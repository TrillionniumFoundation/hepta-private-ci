use super::super::with_shared_replay_pair_v1;
use super::*;
use pretty_assertions::assert_eq;

// The current fixture propagates setup errors; keep the original pair tests'
// concrete collection shape after the same checked Replay observation.
fn collect(entry: &SharedReplayConsumerEntryV1) -> Vec<(SharedExperienceUseV1, Sha256Digest)> {
    super::collect(entry).expect("current Replay collection")
}

async fn different_purpose() -> Fixture {
    let mut fixture = Fixture::new(/*owner*/ 1, /*count*/ 1)
        .await
        .expect("original fixture");
    let purpose = SharedExperiencePurposeV1::Replay {
        parameter_scope: "domain.next-action-head".into(),
        artifact_consumer: fixture.consumer.agent_id().clone(),
    };
    // A separately issued policy, never a relabeling of the existing grant.
    let original = &fixture.uses[0];
    let usage = fixture
        .store
        .grant_shared_experience(
            &fixture.access,
            &SharedExperienceGrantV1 {
                memory_id: original.memory().id.memory_id.clone(),
                memory_revision: original.memory().id.revision,
                consumer: fixture.consumer.clone(),
                purpose: purpose.clone(),
                expires_at_unix_seconds: original.expires_at_unix_seconds(),
            },
            0,
        )
        .await
        .unwrap();
    fixture.purpose = purpose;
    fixture.uses = vec![usage];
    fixture
}

#[tokio::test]
async fn paired_replay_same_agent_distinct_purposes_reverse_order() {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 1)
        .await
        .expect("original fixture");
    let second = different_purpose().await;
    assert_eq!(first.store.owner_agent_id(), second.store.owner_agent_id());
    let (forward, reverse) = tokio::join!(
        with_shared_replay_pair_v1(
            &first.consumer,
            [&first.purpose, &second.purpose],
            [first.batch(), second.batch()],
            budget(),
            |a, b| (collect(a), collect(b)),
        ),
        with_shared_replay_pair_v1(
            &first.consumer,
            [&second.purpose, &first.purpose],
            [second.batch(), first.batch()],
            budget(),
            |a, b| (collect(a), collect(b)),
        ),
    );
    let forward = forward.unwrap();
    let reverse = reverse.unwrap();
    forward.source_postcheck.unwrap();
    reverse.source_postcheck.unwrap();
    assert_eq!(forward.outcome.0, reverse.outcome.1);
    assert_eq!(forward.outcome.1, reverse.outcome.0);
    assert_eq!(forward.outcome.0[0].0, first.uses[0]);
    assert_eq!(forward.outcome.1[0].0, second.uses[0]);
}

#[tokio::test]
async fn paired_replay_refuses_alias_wrong_purpose_and_combined_budget() {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 1)
        .await
        .expect("original fixture");
    let second = different_purpose().await;
    assert!(
        with_shared_replay_pair_v1(
            &first.consumer,
            [&first.purpose, &first.purpose],
            [first.batch(), first.batch()],
            budget(),
            |_, _| panic!("same database entered"),
        )
        .await
        .is_err()
    );
    assert!(
        with_shared_replay_pair_v1(
            &first.consumer,
            [&first.purpose, &first.purpose],
            [first.batch(), second.batch()],
            budget(),
            |_, _| panic!("changed purpose entered"),
        )
        .await
        .is_err()
    );
    let other =
        FederationConsumerAccess::new(first.consumer.agent_id().clone(), workspace("other"));
    assert!(
        with_shared_replay_pair_v1(
            &other,
            [&first.purpose, &second.purpose],
            [first.batch(), second.batch()],
            budget(),
            |_, _| panic!("wrong consumer entered"),
        )
        .await
        .is_err()
    );
    let sizes = [(&first, &first.uses[0]), (&second, &second.uses[0])];
    let mut bytes = 0;
    for (fixture, usage) in sizes {
        let citation = fixture
            .store
            .read_citation(&fixture.access, &usage.memory().citations[0])
            .await
            .unwrap();
        bytes += usage.memory().content.len() + citation.content.len();
    }
    assert!(
        with_shared_replay_pair_v1(
            &first.consumer,
            [&first.purpose, &second.purpose],
            [first.batch(), second.batch()],
            SharedReplayConsumerBudgetV1 {
                maximum_content_bytes: bytes as u64 - 1,
                ..budget()
            },
            |_, _| panic!("underbudget joint read entered"),
        )
        .await
        .is_err()
    );
    let exact = with_shared_replay_pair_v1(
        &first.consumer,
        [&first.purpose, &second.purpose],
        [first.batch(), second.batch()],
        SharedReplayConsumerBudgetV1 {
            maximum_content_bytes: bytes as u64,
            ..budget()
        },
        |a, b| (collect(a), collect(b)),
    )
    .await
    .unwrap();
    exact.source_postcheck.unwrap();
    assert_eq!(exact.outcome.0.len() + exact.outcome.1.len(), 2);
}

#[tokio::test]
async fn paired_replay_later_revocation_releases_both_without_callback() {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 1)
        .await
        .expect("original fixture");
    let second = different_purpose().await;
    let (earlier, later) = if first.store.path() < second.store.path() {
        (&first, &second)
    } else {
        (&second, &first)
    };
    later
        .store
        .revoke_shared_experience(&later.access, &later.uses[0])
        .await
        .unwrap();
    assert!(
        with_shared_replay_pair_v1(
            &first.consumer,
            [&first.purpose, &second.purpose],
            [first.batch(), second.batch()],
            budget(),
            |_, _| panic!("revoked pair entered"),
        )
        .await
        .is_err()
    );
    tokio::time::timeout(
        Duration::from_secs(2),
        earlier
            .store
            .revoke_shared_experience(&earlier.access, &earlier.uses[0]),
    )
    .await
    .unwrap()
    .unwrap();
}

#[tokio::test]
async fn paired_replay_callback_overrun_preserves_entered_outcome() {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 1)
        .await
        .expect("original fixture");
    let second = different_purpose().await;
    let calls = AtomicUsize::new(0);
    let result = with_shared_replay_pair_v1(
        &first.consumer,
        [&first.purpose, &second.purpose],
        [first.batch(), second.batch()],
        SharedReplayConsumerBudgetV1 {
            maximum_elapsed_micros: 500_000,
            ..budget()
        },
        |a, b| {
            a.check_current().unwrap();
            b.check_current().unwrap();
            calls.fetch_add(1, Ordering::SeqCst);
            std::thread::sleep(Duration::from_millis(550));
            "entered paired outcome"
        },
    )
    .await
    .unwrap();
    assert_eq!(
        (calls.load(Ordering::SeqCst), result.outcome),
        (1, "entered paired outcome")
    );
    assert!(result.source_postcheck.is_err());
}

#[tokio::test]
async fn paired_replay_excludes_both_actual_writers_until_release() {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 1)
        .await
        .expect("original fixture");
    let second = different_purpose().await;
    let contenders = [
        first.no_wait_handle().await.expect("original contender"),
        second.no_wait_handle().await.expect("original contender"),
    ];
    let access = [first.access.clone(), second.access.clone()];
    let uses = [first.uses[0].clone(), second.uses[0].clone()];
    let (command, commands) = std::sync::mpsc::channel();
    let (result, results) = std::sync::mpsc::channel();
    let worker = std::thread::spawn(move || {
        let runtime = tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()
            .unwrap();
        for _ in 0..2 {
            commands.recv_timeout(Duration::from_secs(5)).unwrap();
            for index in 0..2 {
                let outcome = runtime.block_on(
                    contenders[index].revoke_shared_experience(&access[index], &uses[index]),
                );
                result.send(outcome).unwrap();
            }
        }
    });
    let outcome = with_shared_replay_pair_v1(
        &first.consumer, [&first.purpose, &second.purpose],
        [first.batch(), second.batch()], budget(), |_, _| {
            command.send(()).unwrap();
            for _ in 0..2 {
                let error = results.recv_timeout(Duration::from_secs(2)).unwrap().unwrap_err();
                assert!(matches!(error, E::Unavailable(ref text) if text.contains("database is locked")), "{error}");
            }
            "both original writers held"
        },
    ).await.unwrap();
    outcome.source_postcheck.unwrap();
    assert_eq!(outcome.outcome, "both original writers held");
    command.send(()).unwrap();
    for _ in 0..2 {
        results
            .recv_timeout(Duration::from_secs(2))
            .unwrap()
            .unwrap();
    }
    worker.join().unwrap();
}
