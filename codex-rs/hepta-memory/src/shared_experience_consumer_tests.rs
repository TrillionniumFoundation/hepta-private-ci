use super::*;
use crate::MemoryDraft;
use crate::SharedExperienceGrantV1;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::memory_revision;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

struct Fixture {
    directory: tempfile::TempDir,
    store: CognitiveStore,
    access: CognitiveAccess,
    consumer: FederationConsumerAccess,
    purpose: SharedExperiencePurposeV1,
    uses: Vec<SharedExperienceUseV1>,
}

impl Fixture {
    async fn new(owner: u8, count: usize) -> Self {
        let directory = tempfile::tempdir().unwrap();
        let owner = agent_id(owner);
        let store = CognitiveStore::open(&layout(&directory, &owner))
            .await
            .unwrap();
        let access = CognitiveAccess::agent_private(owner);
        let consumer =
            FederationConsumerAccess::new(agent_id(/*suffix*/ 90), workspace("replay.consumer"));
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope: "domain.action-head".into(),
            artifact_consumer: consumer.agent_id().clone(),
        };
        let mut uses = Vec::new();
        for i in 0..count {
            let raw = format!(
                "PRIVATE CITATION {i}: {}",
                "unshared context ".repeat(/*n*/ 256)
            );
            let citation = store
                .append_source(
                    &access,
                    &source(CognitiveScope::AgentPrivate, &format!("source.{i}"), &raw),
                )
                .await
                .unwrap();
            let memory = store
                .remember_memory(
                    &access,
                    &MemoryDraft {
                        stable_key: format!("summary.{i}"),
                        revision: memory_revision(
                            CognitiveScope::AgentPrivate,
                            "authorized short summary",
                            citation,
                        ),
                    },
                )
                .await
                .unwrap();
            uses.push(
                store
                    .grant_shared_experience(
                        &access,
                        &SharedExperienceGrantV1 {
                            memory_id: memory.id.memory_id,
                            memory_revision: memory.id.revision,
                            consumer: consumer.clone(),
                            purpose: purpose.clone(),
                            expires_at_unix_seconds: now().unwrap() + 60,
                        },
                        /*expected_revision*/ 0,
                    )
                    .await
                    .unwrap(),
            );
        }
        Self {
            directory,
            store,
            access,
            consumer,
            purpose,
            uses,
        }
    }
    fn batch(&self) -> SharedReplayOwnerV1<'_> {
        SharedReplayOwnerV1 {
            store: &self.store,
            expected: &self.uses,
        }
    }
    async fn no_wait_handle(&self) -> CognitiveStore {
        let store = CognitiveStore::open(&layout(&self.directory, self.store.owner_agent_id()))
            .await
            .unwrap();
        // All five connections of the real production pool, not a second mutex
        // or a replacement authorization implementation. Keep them simultaneously
        // borrowed while configuring so every possible contender fails fast.
        let mut connections = Vec::new();
        for _ in 0..5 {
            let mut connection = store.pool.acquire().await.unwrap();
            sqlx::query("PRAGMA busy_timeout = 0")
                .execute(&mut *connection)
                .await
                .unwrap();
            connections.push(connection);
        }
        // Dropping a connection only queues its return on this runtime. Finish
        // each real return before a synchronous consumer can block this thread
        // while the independent contender waits for an available connection.
        for mut connection in connections {
            connection.return_to_pool().await;
        }
        assert_eq!(store.pool.num_idle(), 5);
        store
    }
}

fn budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 1024 * 1024,
        maximum_elapsed_micros: 5_000_000,
    }
}

fn collect(entry: &SharedReplayConsumerEntryV1) -> Vec<(SharedExperienceUseV1, Sha256Digest)> {
    entry.check_current().unwrap();
    entry
        .sources()
        .iter()
        .map(|source| (source.usage().clone(), source.citations_digest().clone()))
        .collect()
}

#[tokio::test]
async fn real_owners_reverse_input_order_share_one_transaction_per_owner() {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 2).await;
    let second = Fixture::new(/*owner*/ 2, /*count*/ 1).await;
    let left = [second.batch(), first.batch()];
    let right = [first.batch(), second.batch()];
    let (left, right) = tokio::join!(
        with_shared_replay_sources_v1(&first.consumer, &first.purpose, &left, budget(), collect),
        with_shared_replay_sources_v1(&first.consumer, &first.purpose, &right, budget(), collect),
    );
    let left = left.unwrap();
    let right = right.unwrap();
    left.source_postcheck.unwrap();
    right.source_postcheck.unwrap();
    assert_eq!(left.outcome, right.outcome);
    let mut expected = first.uses.clone();
    expected.sort_by(|a, b| a.policy_id().as_str().cmp(b.policy_id().as_str()));
    expected.extend(second.uses.clone());
    assert_eq!(
        left.outcome
            .into_iter()
            .map(|row| row.0)
            .collect::<Vec<_>>(),
        expected
    );
}

#[tokio::test]
async fn summary_grant_exposes_only_summary_and_owner_checked_citation_commitment() {
    let fixture = Fixture::new(/*owner*/ 1, /*count*/ 1).await;
    let original = &fixture.uses[0];
    let citation = fixture
        .store
        .read_citation(&fixture.access, &original.memory().citations[0])
        .await
        .unwrap();
    assert!(citation.content.len() > original.memory().content.len());
    assert!(
        String::from_utf8(citation.content.clone())
            .unwrap()
            .starts_with("PRIVATE CITATION")
    );
    let exact = SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: (original.memory().content.len() + citation.content.len()) as u64,
        ..budget()
    };
    let outcome = with_shared_replay_sources_v1(
        &fixture.consumer,
        &fixture.purpose,
        &[fixture.batch()],
        exact,
        collect,
    )
    .await
    .unwrap();
    outcome.source_postcheck.unwrap();
    // The exported evidence has no citation-body accessor or field. The only
    // textual record obtainable through its public API is the granted Memory.
    assert_eq!(outcome.outcome[0].0, *original);
    assert_eq!(
        outcome.outcome[0].0.memory().content,
        "authorized short summary"
    );
    let short = SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: exact.maximum_content_bytes - 1,
        ..exact
    };
    assert!(matches!(
        with_shared_replay_sources_v1(
            &fixture.consumer,
            &fixture.purpose,
            &[fixture.batch()],
            short,
            |_| panic!("underbudget source entered")
        )
        .await,
        Err(E::Invalid(_))
    ));
    sqlx::query("DROP TRIGGER source_ledger_no_update")
        .execute(&fixture.store.pool)
        .await
        .unwrap();
    sqlx::query("UPDATE source_ledger SET content = ? WHERE source_id = ?")
        .bind(b"changed without changing the source hash".as_slice())
        .bind(citation.id.source_id.as_str())
        .execute(&fixture.store.pool)
        .await
        .unwrap();
    assert!(matches!(
        with_shared_replay_sources_v1(
            &fixture.consumer,
            &fixture.purpose,
            &[fixture.batch()],
            budget(),
            |_| panic!("corrupt citation entered")
        )
        .await,
        Err(E::Corrupt(_))
    ));
}

#[tokio::test]
async fn exact_consumer_purpose_policy_and_memory_revision_are_required() {
    let fixture = Fixture::new(/*owner*/ 1, /*count*/ 1).await;
    let other_workspace =
        FederationConsumerAccess::new(fixture.consumer.agent_id().clone(), workspace("other"));
    let other_agent = FederationConsumerAccess::new(
        agent_id(/*suffix*/ 91),
        fixture.consumer.workspace_sha256().clone(),
    );
    for consumer in [&other_workspace, &other_agent] {
        assert!(matches!(
            with_shared_replay_sources_v1(
                consumer,
                &fixture.purpose,
                &[fixture.batch()],
                budget(),
                |_| panic!("wrong consumer entered")
            )
            .await,
            Err(E::AccessDenied(_))
        ));
    }
    for purpose in [
        SharedExperiencePurposeV1::Recall,
        SharedExperiencePurposeV1::Replay {
            parameter_scope: "global.unbounded".into(),
            artifact_consumer: fixture.consumer.agent_id().clone(),
        },
        SharedExperiencePurposeV1::Replay {
            parameter_scope: "domain.action-head".into(),
            artifact_consumer: agent_id(/*suffix*/ 91),
        },
    ] {
        assert!(
            with_shared_replay_sources_v1(
                &fixture.consumer,
                &purpose,
                &[fixture.batch()],
                budget(),
                |_| panic!("wrong purpose entered")
            )
            .await
            .is_err()
        );
    }
    let old = &fixture.uses[0];
    let renewed = fixture
        .store
        .grant_shared_experience(
            &fixture.access,
            &SharedExperienceGrantV1 {
                memory_id: old.memory().id.memory_id.clone(),
                memory_revision: old.memory().id.revision,
                consumer: fixture.consumer.clone(),
                purpose: fixture.purpose.clone(),
                expires_at_unix_seconds: old.expires_at_unix_seconds() + 1,
            },
            old.policy_revision(),
        )
        .await
        .unwrap();
    assert!(matches!(
        with_shared_replay_sources_v1(
            &fixture.consumer,
            &fixture.purpose,
            &[fixture.batch()],
            budget(),
            |_| panic!("stale policy revision entered")
        )
        .await,
        Err(E::Conflict(_))
    ));
    fixture
        .store
        .correct_memory(
            &fixture.access,
            &old.memory().id.memory_id,
            old.memory().id.revision,
            &memory_revision(
                CognitiveScope::AgentPrivate,
                "new current summary",
                old.memory().citations[0].clone(),
            ),
        )
        .await
        .unwrap();
    let renewals = [renewed];
    assert!(matches!(
        with_shared_replay_sources_v1(
            &fixture.consumer,
            &fixture.purpose,
            &[SharedReplayOwnerV1 {
                store: &fixture.store,
                expected: &renewals
            }],
            budget(),
            |_| panic!("stale Memory revision entered")
        )
        .await,
        Err(E::Conflict(_))
    ));
}

#[tokio::test]
async fn duplicate_owners_grants_and_oversized_batches_never_enter() {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 1).await;
    let copy = Fixture::new(/*owner*/ 1, /*count*/ 1).await;
    assert_ne!(first.store.path(), copy.store.path());
    for owners in [
        [first.batch(), copy.batch()],
        [first.batch(), first.batch()],
    ] {
        assert!(matches!(
            with_shared_replay_sources_v1(
                &first.consumer,
                &first.purpose,
                &owners,
                budget(),
                |_| panic!("duplicate owner entered")
            )
            .await,
            Err(E::Invalid(_))
        ));
    }
    let duplicates = [first.uses[0].clone(), first.uses[0].clone()];
    assert!(matches!(
        with_shared_replay_sources_v1(
            &first.consumer,
            &first.purpose,
            &[SharedReplayOwnerV1 {
                store: &first.store,
                expected: &duplicates
            }],
            budget(),
            |_| panic!("duplicate grant entered")
        )
        .await,
        Err(E::AccessDenied(_))
    ));
    let oversized = vec![first.uses[0].clone(); 17];
    assert!(matches!(
        with_shared_replay_sources_v1(
            &first.consumer,
            &first.purpose,
            &[SharedReplayOwnerV1 {
                store: &first.store,
                expected: &oversized
            }],
            budget(),
            |_| panic!("oversized grant list entered")
        )
        .await,
        Err(E::Invalid(_))
    ));
}

#[tokio::test]
async fn original_revoke_is_excluded_until_consumer_releases_real_transaction() {
    let fixture = Fixture::new(/*owner*/ 1, /*count*/ 1).await;
    let contender = fixture.no_wait_handle().await;
    let access = fixture.access.clone();
    let receipt = fixture.uses[0].clone();
    let (command, commands) = std::sync::mpsc::channel();
    let (result, results) = std::sync::mpsc::channel();
    let worker = std::thread::spawn(move || {
        let runtime = tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()
            .unwrap();
        for _ in 0..2 {
            commands
                .recv_timeout(Duration::from_secs(/*secs*/ 5))
                .unwrap();
            let outcome = runtime.block_on(contender.revoke_shared_experience(&access, &receipt));
            result.send(outcome).unwrap();
        }
    });
    let calls = AtomicUsize::new(/*v*/ 0);
    let outcome = with_shared_replay_sources_v1(
        &fixture.consumer,
        &fixture.purpose,
        &[fixture.batch()],
        budget(),
        |entry| {
            entry.check_current().unwrap();
            calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
            command.send(()).unwrap();
            let error = results
                .recv_timeout(Duration::from_secs(/*secs*/ 2))
                .unwrap()
                .unwrap_err();
            assert!(
                matches!(error, E::Unavailable(ref text) if text.contains("database is locked")),
                "{error}"
            );
            "original entered outcome"
        },
    )
    .await
    .unwrap();
    outcome.source_postcheck.unwrap();
    assert_eq!(
        (calls.load(Ordering::SeqCst), outcome.outcome),
        (1, "original entered outcome")
    );
    command.send(()).unwrap();
    results
        .recv_timeout(Duration::from_secs(/*secs*/ 2))
        .unwrap()
        .unwrap();
    worker.join().unwrap();
    assert!(
        with_shared_replay_sources_v1(
            &fixture.consumer,
            &fixture.purpose,
            &[fixture.batch()],
            budget(),
            |_| panic!("revoked source entered")
        )
        .await
        .is_err()
    );
}

#[tokio::test]
async fn later_owner_failure_releases_earlier_owner_without_consuming() {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 1).await;
    let second = Fixture::new(/*owner*/ 2, /*count*/ 1).await;
    second
        .store
        .revoke_shared_experience(&second.access, &second.uses[0])
        .await
        .unwrap();
    assert!(
        with_shared_replay_sources_v1(
            &first.consumer,
            &first.purpose,
            &[second.batch(), first.batch()],
            budget(),
            |_| panic!("partial authorization entered")
        )
        .await
        .is_err()
    );
    tokio::time::timeout(
        Duration::from_secs(/*secs*/ 2),
        first
            .store
            .revoke_shared_experience(&first.access, &first.uses[0]),
    )
    .await
    .unwrap()
    .unwrap();
}

#[tokio::test]
async fn callback_overrun_retains_outcome_and_never_claims_no_work() {
    let fixture = Fixture::new(/*owner*/ 1, /*count*/ 1).await;
    let bounded = SharedReplayConsumerBudgetV1 {
        maximum_elapsed_micros: 1_000_000,
        ..budget()
    };
    let calls = AtomicUsize::new(/*v*/ 0);
    let outcome = with_shared_replay_sources_v1(
        &fixture.consumer,
        &fixture.purpose,
        &[fixture.batch()],
        bounded,
        |entry| {
            calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
            // A synchronous callback is deliberately not preempted. This one actual
            // elapsed-time test waits at most the admitted one-second interval.
            std::thread::sleep(
                entry.deadline.saturating_duration_since(Instant::now())
                    + Duration::from_millis(/*millis*/ 1),
            );
            "completion already happened"
        },
    )
    .await
    .unwrap();
    assert_eq!(
        (calls.load(Ordering::SeqCst), outcome.outcome),
        (1, "completion already happened")
    );
    assert!(matches!(outcome.source_postcheck, Err(E::Unavailable(_))));
    fixture
        .store
        .revoke_shared_experience(&fixture.access, &fixture.uses[0])
        .await
        .unwrap();
}

#[tokio::test]
async fn cancellation_while_waiting_for_later_owner_releases_acquired_transaction() {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 1).await;
    let second = Fixture::new(/*owner*/ 2, /*count*/ 1).await;
    let blocker = second
        .store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .unwrap();
    let probe = first.no_wait_handle().await;
    let first_store = first.store.clone();
    let second_store = second.store.clone();
    let first_uses = first.uses.clone();
    let second_uses = second.uses.clone();
    let consumer = first.consumer.clone();
    let purpose = first.purpose.clone();
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let entered = calls.clone();
    let task = tokio::spawn(async move {
        with_shared_replay_sources_v1(
            &consumer,
            &purpose,
            &[
                SharedReplayOwnerV1 {
                    store: &second_store,
                    expected: &second_uses,
                },
                SharedReplayOwnerV1 {
                    store: &first_store,
                    expected: &first_uses,
                },
            ],
            budget(),
            |_| {
                entered.fetch_add(/*val*/ 1, Ordering::SeqCst);
            },
        )
        .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 2), async {
        loop {
            match probe.pool.begin_with("BEGIN IMMEDIATE").await {
                Ok(tx) => tx.rollback().await.unwrap(),
                Err(error) => {
                    assert!(error.to_string().contains("database is locked"), "{error}");
                    break;
                }
            }
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    task.abort();
    match task.await {
        Err(error) => assert!(error.is_cancelled()),
        Ok(_) => panic!("waiting consumer was not cancelled"),
    }
    blocker.rollback().await.unwrap();
    // Drop queues rollback, so wait for actual SQLite release rather than
    // assuming it happened synchronously with cancellation.
    tokio::time::timeout(Duration::from_secs(/*secs*/ 2), async {
        loop {
            match probe.pool.begin_with("BEGIN IMMEDIATE").await {
                Ok(tx) => {
                    tx.rollback().await.unwrap();
                    break;
                }
                Err(error) => assert!(error.to_string().contains("database is locked"), "{error}"),
            }
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}
