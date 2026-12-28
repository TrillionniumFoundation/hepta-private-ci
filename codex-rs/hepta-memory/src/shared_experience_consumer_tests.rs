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

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

struct Fixture {
    directory: tempfile::TempDir,
    store: CognitiveStore,
    access: CognitiveAccess,
    consumer: FederationConsumerAccess,
    purpose: SharedExperiencePurposeV1,
    uses: Vec<SharedExperienceUseV1>,
}

impl Fixture {
    async fn new(owner: u8, count: usize) -> TestResult<Self> {
        let directory = tempfile::tempdir()?;
        let owner = agent_id(owner);
        let store = CognitiveStore::open(&layout(&directory, &owner)).await?;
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
                .await?;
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
                .await?;
            uses.push(
                store
                    .grant_shared_experience(
                        &access,
                        &SharedExperienceGrantV1 {
                            memory_id: memory.id.memory_id,
                            memory_revision: memory.id.revision,
                            consumer: consumer.clone(),
                            purpose: purpose.clone(),
                            expires_at_unix_seconds: now()? + 60,
                        },
                        /*expected_revision*/ 0,
                    )
                    .await?,
            );
        }
        Ok(Self {
            directory,
            store,
            access,
            consumer,
            purpose,
            uses,
        })
    }
    fn batch(&self) -> SharedReplayOwnerV1<'_> {
        SharedReplayOwnerV1 {
            store: &self.store,
            expected: &self.uses,
        }
    }
    async fn no_wait_handle(&self) -> TestResult<CognitiveStore> {
        let store =
            CognitiveStore::open(&layout(&self.directory, self.store.owner_agent_id())).await?;
        // All five connections of the real production pool, not a second mutex
        // or a replacement authorization implementation. Keep them simultaneously
        // borrowed while configuring so every possible contender fails fast.
        let mut connections = Vec::new();
        for _ in 0..5 {
            let mut connection = store.pool.acquire().await?;
            sqlx::query("PRAGMA busy_timeout = 0")
                .execute(&mut *connection)
                .await?;
            connections.push(connection);
        }
        drop(connections);
        Ok(store)
    }
}

fn budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 1024 * 1024,
        maximum_elapsed_micros: 5_000_000,
    }
}

fn collect(
    entry: &SharedReplayConsumerEntryV1,
) -> Result<Vec<(SharedExperienceUseV1, Sha256Digest)>, E> {
    entry.check_current()?;
    Ok(entry
        .sources()
        .iter()
        .map(|source| (source.usage().clone(), source.citations_digest().clone()))
        .collect())
}

#[tokio::test]
async fn real_owners_reverse_input_order_share_one_transaction_per_owner() -> TestResult {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 2).await?;
    let second = Fixture::new(/*owner*/ 2, /*count*/ 1).await?;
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
    let left_outcome = left.outcome?;
    let right_outcome = right.outcome?;
    assert_eq!(left_outcome, right_outcome);
    let mut expected = first.uses.clone();
    expected.sort_by(|a, b| a.policy_id().as_str().cmp(b.policy_id().as_str()));
    expected.extend(second.uses.clone());
    assert_eq!(
        left_outcome
            .into_iter()
            .map(|row| row.0)
            .collect::<Vec<_>>(),
        expected
    );
    Ok(())
}

#[tokio::test]
async fn summary_grant_exposes_only_summary_and_owner_checked_citation_commitment() -> TestResult {
    let fixture = Fixture::new(/*owner*/ 1, /*count*/ 1).await?;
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
    let evidence = outcome.outcome?;
    // The exported evidence has no citation-body accessor or field. The only
    // textual record obtainable through its public API is the granted Memory.
    assert_eq!(evidence[0].0, *original);
    assert_eq!(evidence[0].0.memory().content, "authorized short summary");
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
    Ok(())
}

#[tokio::test]
async fn exact_consumer_purpose_policy_and_memory_revision_are_required() -> TestResult {
    let fixture = Fixture::new(/*owner*/ 1, /*count*/ 1).await?;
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
    Ok(())
}

#[tokio::test]
async fn duplicate_owners_grants_and_oversized_batches_never_enter() -> TestResult {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 1).await?;
    let copy = Fixture::new(/*owner*/ 1, /*count*/ 1).await?;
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
    Ok(())
}

#[tokio::test]
async fn original_revoke_is_excluded_until_consumer_releases_real_transaction() -> TestResult {
    let fixture = Fixture::new(/*owner*/ 1, /*count*/ 1).await?;
    let contender = fixture.no_wait_handle().await?;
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
    Ok(())
}

#[tokio::test]
async fn later_owner_failure_releases_earlier_owner_without_consuming() -> TestResult {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 1).await?;
    let second = Fixture::new(/*owner*/ 2, /*count*/ 1).await?;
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
    Ok(())
}

#[tokio::test]
async fn callback_overrun_retains_outcome_and_never_claims_no_work() -> TestResult {
    let fixture = Fixture::new(/*owner*/ 1, /*count*/ 1).await?;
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
    Ok(())
}

#[tokio::test]
async fn cancellation_while_waiting_for_later_owner_releases_acquired_transaction() -> TestResult {
    let first = Fixture::new(/*owner*/ 1, /*count*/ 1).await?;
    let second = Fixture::new(/*owner*/ 2, /*count*/ 1).await?;
    let blocker = second
        .store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .unwrap();
    let probe = first.no_wait_handle().await?;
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
    Ok(())
}

// These protocol replies are a synthetic fixed peer. The owner recovery,
// coordinated pool, read barrier, writer lock and cancellation are real SQLite.
#[cfg(unix)]
mod managed {
    use super::*;
    use crate::CognitiveRecoveryRequirement;
    use crate::ObjectiveSenderCheckpointError;
    use crate::ProductionAuthorityLease;
    use crate::ProductionAuthorityToken;
    use crate::ProductionAuthorityVerifier;
    use crate::ProductionDurableWriter;
    use crate::cognitive_checkpoint::CognitiveCheckpointTransport;
    use crate::cognitive_checkpoint::ProtectedCognitiveCheckpoint;
    use crate::cognitive_checkpoint_wire::*;
    use codex_hepta_contracts::AgentId;
    use pretty_assertions::assert_eq;
    use std::sync::Mutex;

    const LEASE: &str = "shared-replay-managed-fixture";

    struct Verifier;

    impl ProductionAuthorityVerifier for Verifier {
        fn verify(
            &self,
            authority: &ProductionAuthorityLease,
            expected: &AgentId,
        ) -> Result<(), String> {
            if authority.agent_id == *expected {
                Ok(())
            } else {
                Err("managed replay fixture owner mismatch".into())
            }
        }
    }

    struct Peer {
        receipt: Mutex<CognitiveCheckpointReceipt>,
        mutations: AtomicUsize,
    }

    fn token(
        head: &CognitiveCheckpointHead,
    ) -> Result<CognitiveCheckpointToken, serde_json::Error> {
        Ok(CognitiveCheckpointToken {
            publisher_epoch: head.publisher_epoch,
            counter: head.counter,
            head_sha256: Sha256Digest::for_bytes(&serde_json::to_vec(head)?),
        })
    }

    impl CognitiveCheckpointTransport for Peer {
        async fn exchange(&self, bytes: &[u8]) -> Result<Vec<u8>, ObjectiveSenderCheckpointError> {
            let request: CognitiveCheckpointRequest = serde_json::from_slice(bytes)
                .map_err(|_| ObjectiveSenderCheckpointError::Unavailable)?;
            let mut receipt = self
                .receipt
                .lock()
                .map_err(|_| ObjectiveSenderCheckpointError::Unavailable)?;
            if request.command != CognitiveCheckpointCommand::ReadHead {
                assert_eq!(request.expected, Some(receipt.token.clone()));
                let sequence = u64::from_str_radix(&request.request_id[16..], /*radix*/ 16)
                    .map_err(|_| ObjectiveSenderCheckpointError::Unavailable)?;
                assert!(sequence > receipt.head.last_mutation_sequence);
                assert_eq!(
                    u64::from_str_radix(&request.request_id[..16], /*radix*/ 16)
                        .map_err(|_| ObjectiveSenderCheckpointError::Unavailable)?,
                    receipt.head.publisher_epoch
                );
                let predecessor_token = receipt.token.clone();
                let head = &mut receipt.head;
                match request.command {
                    CognitiveCheckpointCommand::BeginWrites => {
                        assert_eq!(head.phase, CognitiveCheckpointPhase::Current);
                        head.phase = CognitiveCheckpointPhase::Dirty;
                    }
                    CognitiveCheckpointCommand::PreparePublication => {
                        assert_eq!(head.phase, CognitiveCheckpointPhase::Dirty);
                        let proposal = request
                            .proposal
                            .as_ref()
                            .ok_or(ObjectiveSenderCheckpointError::Unavailable)?;
                        head.phase = CognitiveCheckpointPhase::Publishing;
                        head.proposal = Some(CognitiveCheckpointRetainedProposal {
                            request_id: request.request_id.clone(),
                            cut: proposal.cut.clone(),
                            writer_fence: proposal.writer_fence.clone(),
                        });
                    }
                    CognitiveCheckpointCommand::CommitPublication => {
                        assert_eq!(head.phase, CognitiveCheckpointPhase::Publishing);
                        head.last_current = head
                            .proposal
                            .take()
                            .ok_or(ObjectiveSenderCheckpointError::Unavailable)?
                            .cut;
                        head.phase = CognitiveCheckpointPhase::Current;
                    }
                    CognitiveCheckpointCommand::FencePublisher => {
                        head.phase = CognitiveCheckpointPhase::Fenced;
                    }
                    CognitiveCheckpointCommand::ReadHead => unreachable!(),
                }
                head.counter += 1;
                head.last_mutation_sequence = sequence;
                head.last_request = Some(CognitiveCheckpointRetainedRequest {
                    request_id: request.request_id.clone(),
                    request_sha256: Sha256Digest::for_bytes(bytes),
                    command: request.command,
                    predecessor_token,
                });
                receipt.token =
                    token(head).map_err(|_| ObjectiveSenderCheckpointError::Unavailable)?;
                self.mutations.fetch_add(/*val*/ 1, Ordering::SeqCst);
            }
            serde_json::to_vec(&CognitiveCheckpointResponse {
                schema_version: 1,
                request_id: request.request_id,
                status: CognitiveCheckpointStatus::Ack,
                reason: None,
                token: Some(receipt.token.clone()),
                head: Some(receipt.head.clone()),
            })
            .map_err(|_| ObjectiveSenderCheckpointError::Unavailable)
        }
    }

    struct Managed {
        contender: sqlx::pool::PoolConnection<Sqlite>,
        fixture: Fixture,
        writer: ProductionDurableWriter,
        checkpoint: Arc<ProtectedCognitiveCheckpoint<Peer>>,
        peer: Arc<Peer>,
    }

    impl Managed {
        async fn new() -> TestResult<Self> {
            let Fixture {
                directory,
                store,
                access,
                consumer,
                purpose,
                uses,
            } = Fixture::new(/*owner*/ 1, /*count*/ 1).await?;
            let owner = store.owner_agent_id().clone();
            let cut = store.recovery_anchor().await?;
            store.close().await;
            let authority = ProductionAuthorityLease::from_verified_parts(
                owner.clone(),
                Sha256Digest::for_bytes(b"shared-replay-managed-grant"),
                /*authority_epoch*/ 7,
                /*owner_epoch*/ 11,
                /*lease_expires_at_unix_seconds*/ 4_000_000_000,
                ProductionAuthorityToken::from_verified_bytes(
                    b"shared-replay-managed-fence".to_vec(),
                )?,
            )?;
            let verifier = Arc::new(Verifier);
            let store = CognitiveStore::open_with_recovery(
                &layout(&directory, &owner),
                CognitiveRecoveryRequirement::ExactCurrentCut(&cut),
                &authority,
                verifier.as_ref(),
            )
            .await?;
            let head = CognitiveCheckpointHead {
                schema_version: 1,
                owner_agent_id: owner,
                publisher_epoch: 9,
                counter: 1,
                last_mutation_sequence: 0,
                writer_binding: CognitiveCheckpointWriterBinding {
                    lease_id: LEASE.into(),
                    generation: 1,
                    authority_epoch: authority.authority_epoch,
                    owner_epoch: authority.owner_epoch,
                    authority_grant_digest: authority.grant_digest.clone(),
                    fencing_token_digest: authority.fencing_token_digest()?,
                    expires_at_unix_seconds: authority.lease_expires_at_unix_seconds,
                },
                peer_lifetime: CognitiveCheckpointPeerLifetime {
                    uid: 1,
                    pid: 1,
                    boot_id: "shared-replay-protocol-fixture".into(),
                    process_start_ticks: 1,
                },
                phase: CognitiveCheckpointPhase::Current,
                last_current: cut,
                proposal: None,
                last_request: None,
            };
            let receipt = CognitiveCheckpointReceipt {
                token: token(&head)?,
                head,
            };
            let peer = Arc::new(Peer {
                receipt: Mutex::new(receipt.clone()),
                mutations: AtomicUsize::new(/*v*/ 0),
            });
            let (store, checkpoint) = store
                .bind_protected_checkpoint(peer.clone(), receipt, Duration::from_secs(/*secs*/ 2))
                .await?;
            let writer = ProductionDurableWriter::open_with_live_verifier(
                store.clone(),
                authority,
                verifier,
                LEASE,
                /*generation*/ 1,
            )
            .await?;
            // Retain this actual already-checked-out writer connection before
            // Current. A later probe cannot secretly acquire a new Dirty ACK.
            let mut contender = store.pool.acquire().await?;
            sqlx::query("PRAGMA busy_timeout=0")
                .execute(&mut *contender)
                .await?;
            writer.acknowledge_current().await?;
            assert!(store.commit_gate.is_managed());
            assert!(!store.commit_gate.is_fenced());
            assert!(!store.commit_gate.commit_allowed());
            Ok(Self {
                contender,
                fixture: Fixture {
                    directory,
                    store,
                    access,
                    consumer,
                    purpose,
                    uses,
                },
                writer,
                checkpoint,
                peer,
            })
        }

        async fn close(self) {
            let Self {
                contender,
                fixture,
                writer,
                checkpoint,
                peer,
            } = self;
            drop(contender);
            drop(writer);
            drop(checkpoint);
            drop(peer);
            let Fixture {
                directory, store, ..
            } = fixture;
            store.close().await;
            drop(directory);
        }
    }

    #[tokio::test]
    async fn managed_current_replay_keeps_the_read_barrier_and_reentrant_writer_excluded()
    -> TestResult {
        let mut managed = Managed::new().await?;
        let current = managed.checkpoint.observed_current_receipt().await?;
        let mutations = managed.peer.mutations.load(Ordering::SeqCst);
        let fixture = &managed.fixture;
        let contender = &mut managed.contender;
        let outcome = with_shared_replay_sources_v1(
            &fixture.consumer,
            &fixture.purpose,
            &[fixture.batch()],
            budget(),
            |entry| -> TestResult<_> {
                entry.check_current()?;
                // A real other thread attempts the same database writer lock
                // while this synchronous callback owns its read barrier.
                let attempted = std::thread::scope(|scope| {
                    scope
                        .spawn(|| -> TestResult<_> {
                            let runtime = tokio::runtime::Builder::new_current_thread()
                                .enable_all()
                                .build()?;
                            Ok(runtime
                                .block_on(sqlx::query("BEGIN IMMEDIATE").execute(&mut **contender)))
                        })
                        .join()
                        .map_err(|_| "managed contender thread panicked")
                })??;
                match attempted {
                    Err(error) => {
                        assert!(error.to_string().contains("database is locked"), "{error}")
                    }
                    Ok(_) => panic!("managed replay did not exclude the original writer"),
                }
                Ok(collect(entry)?)
            },
        )
        .await?;
        outcome.source_postcheck?;
        let evidence = outcome.outcome?;
        assert_eq!(
            evidence
                .iter()
                .map(|value| value.0.clone())
                .collect::<Vec<_>>(),
            fixture.uses
        );
        assert!(!fixture.store.commit_gate.is_fenced());
        assert!(!fixture.store.commit_gate.commit_allowed());
        assert_eq!(managed.peer.mutations.load(Ordering::SeqCst), mutations);
        assert_eq!(
            managed.checkpoint.observed_current_receipt().await?,
            current
        );
        sqlx::query("BEGIN IMMEDIATE")
            .execute(&mut *managed.contender)
            .await?;
        sqlx::query("ROLLBACK")
            .execute(&mut *managed.contender)
            .await?;
        // Normal owner revocation still uses the guarded Dirty/write path.
        fixture
            .store
            .revoke_shared_experience(&fixture.access, &fixture.uses[0])
            .await?;
        managed.writer.acknowledge_current().await?;
        assert!(matches!(
            with_shared_replay_sources_v1(
                &fixture.consumer,
                &fixture.purpose,
                &[fixture.batch()],
                budget(),
                |_| panic!("revoked managed source entered"),
            )
            .await,
            Err(E::AccessDenied(_))
        ));
        managed.close().await;
        Ok(())
    }

    #[tokio::test]
    async fn managed_replay_cancellation_releases_the_real_barrier_without_dirty_or_fence()
    -> TestResult {
        let mut managed = Managed::new().await?;
        let current = managed.checkpoint.observed_current_receipt().await?;
        let mutations = managed.peer.mutations.load(Ordering::SeqCst);
        let second = Fixture::new(/*owner*/ 2, /*count*/ 1).await?;
        let blocker = second.store.pool.begin_with("BEGIN IMMEDIATE").await?;
        let first_store = managed.fixture.store.clone();
        let second_store = second.store.clone();
        let first_uses = managed.fixture.uses.clone();
        let second_uses = second.uses.clone();
        let consumer = managed.fixture.consumer.clone();
        let purpose = managed.fixture.purpose.clone();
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
                match sqlx::query("BEGIN IMMEDIATE")
                    .execute(&mut *managed.contender)
                    .await
                {
                    Ok(_) => {
                        sqlx::query("ROLLBACK")
                            .execute(&mut *managed.contender)
                            .await?;
                    }
                    Err(error) => {
                        assert!(error.to_string().contains("database is locked"), "{error}");
                        break;
                    }
                }
                tokio::task::yield_now().await;
            }
            Ok::<_, sqlx::Error>(())
        })
        .await??;
        task.abort();
        match task.await {
            Err(error) => assert!(error.is_cancelled()),
            Ok(_) => panic!("managed waiting consumer was not cancelled"),
        }
        blocker.rollback().await?;
        // Closing the cancelled barrier connection queues SQLite cleanup. The
        // actual lock probe, not task cancellation alone, proves its release.
        tokio::time::timeout(Duration::from_secs(/*secs*/ 2), async {
            loop {
                match sqlx::query("BEGIN IMMEDIATE")
                    .execute(&mut *managed.contender)
                    .await
                {
                    Ok(_) => {
                        sqlx::query("ROLLBACK")
                            .execute(&mut *managed.contender)
                            .await?;
                        break;
                    }
                    Err(error) => {
                        assert!(error.to_string().contains("database is locked"), "{error}")
                    }
                }
                tokio::task::yield_now().await;
            }
            Ok::<_, sqlx::Error>(())
        })
        .await??;
        assert_eq!(calls.load(Ordering::SeqCst), 0);
        assert!(!managed.fixture.store.commit_gate.is_fenced());
        assert!(!managed.fixture.store.commit_gate.commit_allowed());
        assert_eq!(managed.peer.mutations.load(Ordering::SeqCst), mutations);
        assert_eq!(
            managed.checkpoint.observed_current_receipt().await?,
            current
        );
        managed.writer.acknowledge_current().await?;
        managed.close().await;
        Ok(())
    }

    #[tokio::test]
    async fn managed_readback_observation_keeps_current_without_dirty() -> TestResult {
        let managed = Managed::new().await?;
        let fixture = &managed.fixture;
        let current = managed.checkpoint.observed_current_receipt().await?;
        let mutations = managed.peer.mutations.load(Ordering::SeqCst);
        let encoded = fixture.uses[0].readback()?.to_bytes()?;
        let pin = crate::SharedExperienceReadbackV1::from_bytes(&encoded)?;
        let observed = fixture
            .store
            .read_shared_experience_pinned(&fixture.consumer, &fixture.purpose, &pin)
            .await?;
        assert_eq!(observed, fixture.uses[0]);
        fixture
            .store
            .revalidate_shared_experience(&observed)
            .await?;
        assert_eq!(managed.peer.mutations.load(Ordering::SeqCst), mutations);
        assert_eq!(
            managed.checkpoint.observed_current_receipt().await?,
            current
        );
        assert!(!fixture.store.commit_gate.is_fenced());
        assert!(!fixture.store.commit_gate.commit_allowed());

        // The same actual owner can still revoke through its guarded write
        // path. A failed readback must leave the newly acknowledged Current
        // unchanged as well.
        fixture
            .store
            .revoke_shared_experience(&fixture.access, &fixture.uses[0])
            .await?;
        managed.writer.acknowledge_current().await?;
        let revoked_current = managed.checkpoint.observed_current_receipt().await?;
        let revoked_mutations = managed.peer.mutations.load(Ordering::SeqCst);
        assert!(matches!(
            fixture
                .store
                .read_shared_experience_pinned(&fixture.consumer, &fixture.purpose, &pin,)
                .await,
            Err(E::AccessDenied(_))
        ));
        assert_eq!(
            managed.peer.mutations.load(Ordering::SeqCst),
            revoked_mutations
        );
        assert_eq!(
            managed.checkpoint.observed_current_receipt().await?,
            revoked_current
        );
        assert!(!fixture.store.commit_gate.commit_allowed());

        // A physically read-only connection does not erase the managed pool's
        // irreversible fence or supply a fresh source-use admission.
        drop(fixture.store.commit_gate.transition_attempt());
        assert!(matches!(
            fixture
                .store
                .read_shared_experience_pinned(&fixture.consumer, &fixture.purpose, &pin,)
                .await,
            Err(E::Unavailable(_))
        ));
        assert_eq!(
            managed.peer.mutations.load(Ordering::SeqCst),
            revoked_mutations
        );
        managed.close().await;
        Ok(())
    }
    #[tokio::test]
    async fn managed_composed_replay_preserves_current_and_original_generation() -> TestResult {
        let managed = Managed::new().await?;
        let second = Fixture::new(/*owner*/ 2, /*count*/ 1).await?;
        let fixture = &managed.fixture;
        let current = managed.checkpoint.observed_current_receipt().await?;
        let mutations = managed.peer.mutations.load(Ordering::SeqCst);
        let result = crate::with_shared_replay_pair_v1(
            &fixture.consumer,
            [&fixture.purpose, &second.purpose],
            [fixture.batch(), second.batch()],
            budget(),
            |left, right| -> Result<_, E> {
                left.check_source_current(
                    fixture.store.owner_agent_id(),
                    fixture.uses[0].policy_id(),
                )?;
                right.check_current()?;
                Ok((collect(left)?, collect(right)?))
            },
        )
        .await?;
        result.source_postcheck?;
        let observed = result.outcome?;
        assert_eq!(observed.0[0].0, fixture.uses[0]);
        assert_eq!(observed.1[0].0, second.uses[0]);
        assert_eq!(managed.peer.mutations.load(Ordering::SeqCst), mutations);
        assert_eq!(
            managed.checkpoint.observed_current_receipt().await?,
            current
        );
        assert!(!fixture.store.commit_gate.commit_allowed());
        assert!(!fixture.store.commit_gate.is_fenced());

        let entered = crate::with_shared_replay_pair_v1(
            &fixture.consumer,
            [&fixture.purpose, &second.purpose],
            [fixture.batch(), second.batch()],
            budget(),
            |left, right| -> Result<_, E> {
                left.check_current()?;
                right.check_current()?;
                drop(fixture.store.commit_gate.transition_attempt());
                assert!(matches!(
                    left.check_source_current(
                        fixture.store.owner_agent_id(),
                        fixture.uses[0].policy_id(),
                    ),
                    Err(E::Unavailable(_))
                ));
                right.check_source_current(
                    second.store.owner_agent_id(),
                    second.uses[0].policy_id(),
                )?;
                Ok("entered paired work is retained")
            },
        )
        .await?;
        assert_eq!(entered.outcome?, "entered paired work is retained");
        assert!(matches!(entered.source_postcheck, Err(E::Unavailable(_))));
        assert!(matches!(
            crate::with_shared_replay_pair_v1(
                &fixture.consumer,
                [&fixture.purpose, &second.purpose],
                [fixture.batch(), second.batch()],
                budget(),
                |_, _| panic!("fenced original pair entered again"),
            )
            .await,
            Err(E::Unavailable(_))
        ));
        assert_eq!(managed.peer.mutations.load(Ordering::SeqCst), mutations);
        second.store.close().await;
        managed.close().await;
        Ok(())
    }

    #[tokio::test]
    async fn managed_composed_origins_keep_metadata_separate_and_fenced() -> TestResult {
        let mut managed = Managed::new().await?;
        {
            let fixture = &mut managed.fixture;
            let purpose = SharedExperiencePurposeV1::Replay {
                parameter_scope: "managed-original-source".into(),
                artifact_consumer: fixture.store.owner_agent_id().clone(),
            };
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
                    /*expected_revision*/ 0,
                )
                .await?;
            fixture.purpose = purpose;
            fixture.uses = vec![usage];
        }
        managed.writer.acknowledge_current().await?;
        let fixture = &managed.fixture;
        let current = managed.checkpoint.observed_current_receipt().await?;
        let mutations = managed.peer.mutations.load(Ordering::SeqCst);
        let snapshot = with_shared_replay_sources_v1(
            &fixture.consumer,
            &fixture.purpose,
            &[fixture.batch()],
            budget(),
            SharedReplayConsumerEntryV1::snapshot_origin,
        )
        .await?;
        snapshot.source_postcheck?;
        let origin = snapshot.outcome?;
        let second = Fixture::new(/*owner*/ 2, /*count*/ 1).await?;
        let original = || crate::SharedOriginOwnerV1 {
            store: &fixture.store,
            access: &fixture.access,
            origin: &origin,
        };

        let one = crate::with_current_shared_origin_metadata_v1(
            &fixture.store,
            &fixture.access,
            &origin,
            budget(),
            |metadata| {
                assert_eq!(metadata.origin(), &origin);
                metadata.check_current()
            },
        )
        .await?;
        one.outcome?;
        one.metadata_postcheck?;

        let all = crate::with_current_shared_origins_metadata_v1(
            &fixture.consumer,
            &[original()],
            budget(),
            |metadata| {
                metadata
                    .iter()
                    .try_for_each(crate::CurrentSharedOriginMetadataV1::check_current)
            },
        )
        .await?;
        all.outcome?;
        for postcheck in all.metadata_postchecks {
            postcheck?;
        }
        all.release_postcheck?;

        let pair = crate::with_shared_origin_replay_pair_v1(
            &second.consumer,
            &second.purpose,
            original(),
            second.batch(),
            budget(),
            |metadata, replay| {
                metadata.check_current()?;
                replay.check_current()
            },
        )
        .await?;
        pair.outcome?;
        pair.origin_postcheck?;
        pair.replay_postcheck?;
        pair.release_postcheck?;

        let combined = crate::with_shared_origins_replay_v1(
            &second.consumer,
            &second.purpose,
            &[original()],
            second.batch(),
            budget(),
            |metadata, replay| {
                metadata[0].check_current()?;
                replay.check_current()
            },
        )
        .await?;
        combined.outcome?;
        for postcheck in combined.origin_postchecks {
            postcheck?;
        }
        combined.replay_postcheck?;
        combined.release_postcheck?;
        assert_eq!(managed.peer.mutations.load(Ordering::SeqCst), mutations);
        assert_eq!(
            managed.checkpoint.observed_current_receipt().await?,
            current
        );
        assert!(!fixture.store.commit_gate.commit_allowed());
        assert!(!fixture.store.commit_gate.is_fenced());

        let entered = crate::with_shared_origins_replay_v1(
            &second.consumer,
            &second.purpose,
            &[original()],
            second.batch(),
            budget(),
            |metadata, replay| -> Result<_, E> {
                metadata[0].check_current()?;
                replay.check_current()?;
                drop(fixture.store.commit_gate.transition_attempt());
                assert!(matches!(
                    metadata[0].check_current(),
                    Err(E::Unavailable(_))
                ));
                replay.check_current()?;
                Ok("entered origin and Replay work is retained")
            },
        )
        .await?;
        assert_eq!(
            entered.outcome?,
            "entered origin and Replay work is retained"
        );
        assert_eq!(entered.origin_postchecks.len(), 1);
        assert!(matches!(
            entered.origin_postchecks.first(),
            Some(Err(E::Unavailable(_)))
        ));
        entered.replay_postcheck?;
        entered.release_postcheck?;
        assert!(matches!(
            crate::with_current_shared_origin_metadata_v1(
                &fixture.store,
                &fixture.access,
                &origin,
                budget(),
                |_| panic!("fenced historical metadata entered again"),
            )
            .await,
            Err(E::Unavailable(_))
        ));
        assert_eq!(managed.peer.mutations.load(Ordering::SeqCst), mutations);
        second.store.close().await;
        managed.close().await;
        Ok(())
    }
}

#[cfg(unix)]
#[path = "shared_experience_consumer_pair_tests.rs"]
mod paired;
