//! Test-only protocol peer. This exercises original SQLite/owner integration;
//! it does not qualify a protected service, filesystem durability, or restart.

use super::test_support::*;
use super::*;
use crate::cognitive_checkpoint::*;
use crate::cognitive_checkpoint_wire::*;
use codex_hepta_contracts::AgentId;
use pretty_assertions::assert_eq;
use sha2::Digest;
use sha2::Sha256;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use tokio::sync::Notify;

struct ProtocolPeer {
    receipt: Mutex<CognitiveCheckpointReceipt>,
    commands: Mutex<Vec<CognitiveCheckpointCommand>>,
    hold_current_reply: AtomicBool,
    hold_prepare_reply: AtomicBool,
    hold_dirty_reply: AtomicBool,
    dirty_reply_waiting: Notify,
    release_dirty_reply: Notify,
    wrong_owner_reply: AtomicBool,
    published: Notify,
    prepared: Notify,
    resume_prepare: Notify,
    began_writes: Notify,
    revoke_after_publication: AtomicBool,
    verifier: Arc<TestVerifier>,
}

impl CognitiveCheckpointTransport for ProtocolPeer {
    async fn exchange(&self, bytes: &[u8]) -> Result<Vec<u8>, ObjectiveSenderCheckpointError> {
        let request: CognitiveCheckpointRequest =
            serde_json::from_slice(bytes).map_err(|_| ObjectiveSenderCheckpointError::Refused)?;
        self.commands
            .lock()
            .map_err(|_| ObjectiveSenderCheckpointError::Unavailable)?
            .push(request.command);
        let current = {
            let mut current = self
                .receipt
                .lock()
                .map_err(|_| ObjectiveSenderCheckpointError::Unavailable)?;
            if request.command != CognitiveCheckpointCommand::ReadHead {
                assert_eq!(
                    u64::from_str_radix(&request.request_id[..16], /*radix*/ 16)
                        .map_err(|_| ObjectiveSenderCheckpointError::Refused)?,
                    current.head.publisher_epoch
                );
                assert!(
                    u64::from_str_radix(&request.request_id[16..], /*radix*/ 16)
                        .map_err(|_| ObjectiveSenderCheckpointError::Refused)?
                        > current.head.last_mutation_sequence
                );
                assert_eq!(request.expected, Some(current.token.clone()));
                let predecessor_token = current.token.clone();
                let head = &mut current.head;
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
                            .ok_or(ObjectiveSenderCheckpointError::Refused)?;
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
                            .ok_or(ObjectiveSenderCheckpointError::Refused)?
                            .cut;
                        head.phase = CognitiveCheckpointPhase::Current;
                    }
                    CognitiveCheckpointCommand::FencePublisher => {
                        head.phase = CognitiveCheckpointPhase::Fenced;
                    }
                    CognitiveCheckpointCommand::ReadHead => unreachable!(),
                }
                head.counter += 1;
                head.last_mutation_sequence =
                    u64::from_str_radix(&request.request_id[16..], /*radix*/ 16)
                        .map_err(|_| ObjectiveSenderCheckpointError::Refused)?;
                head.last_request = Some(CognitiveCheckpointRetainedRequest {
                    request_id: request.request_id.clone(),
                    request_sha256: Sha256Digest::from_sha256_output(Sha256::digest(bytes)),
                    command: request.command,
                    predecessor_token,
                });
                current.token = token_for(head)?;
            }
            current.clone()
        };
        if request.command == CognitiveCheckpointCommand::BeginWrites {
            self.began_writes.notify_waiters();
        }
        if request.command == CognitiveCheckpointCommand::BeginWrites
            && self.hold_dirty_reply.load(Ordering::SeqCst)
        {
            self.dirty_reply_waiting.notify_one();
            self.release_dirty_reply.notified().await;
        }
        if request.command == CognitiveCheckpointCommand::CommitPublication
            && self.revoke_after_publication.load(Ordering::SeqCst)
        {
            self.verifier.revoked.store(/*val*/ true, Ordering::SeqCst);
        }
        if request.command == CognitiveCheckpointCommand::CommitPublication
            && self.hold_current_reply.load(Ordering::SeqCst)
        {
            self.published.notify_one();
            std::future::pending::<()>().await;
        }
        if request.command == CognitiveCheckpointCommand::PreparePublication
            && self.hold_prepare_reply.load(Ordering::SeqCst)
        {
            self.prepared.notify_one();
            self.resume_prepare.notified().await;
        }
        let mut head = current.head;
        if self.wrong_owner_reply.load(Ordering::SeqCst) {
            head.owner_agent_id = AgentId::parse("fe4d9e62-67be-4ca8-bfed-8080d473e6a9")
                .map_err(|_| ObjectiveSenderCheckpointError::Refused)?;
        }
        serde_json::to_vec(&CognitiveCheckpointResponse {
            schema_version: 1,
            request_id: request.request_id,
            status: CognitiveCheckpointStatus::Ack,
            reason: None,
            token: Some(current.token),
            head: Some(head),
        })
        .map_err(|_| ObjectiveSenderCheckpointError::Unavailable)
    }
}

fn token_for(
    head: &CognitiveCheckpointHead,
) -> Result<CognitiveCheckpointToken, ObjectiveSenderCheckpointError> {
    Ok(CognitiveCheckpointToken {
        publisher_epoch: head.publisher_epoch,
        counter: head.counter,
        head_sha256: Sha256Digest::from_sha256_output(Sha256::digest(
            serde_json::to_vec(head).map_err(|_| ObjectiveSenderCheckpointError::Unavailable)?,
        )),
    })
}

struct ManagedFixture {
    store: crate::CognitiveStore,
    writer: Arc<ProductionDurableWriter>,
    checkpoint: Arc<ProtectedCognitiveCheckpoint<ProtocolPeer>>,
    peer: Arc<ProtocolPeer>,
    // Keep the owned temporary directory after all original handles.
    _temp: tempfile::TempDir,
}

impl ManagedFixture {
    async fn new() -> TestResult<Self> {
        Self::in_directory(tempfile::TempDir::new()?).await
    }

    async fn in_directory(temp: tempfile::TempDir) -> TestResult<Self> {
        let owner = crate::cognitive_test_support::agent_id(OWNER);
        let layout = crate::cognitive_test_support::layout(&temp, &owner);
        let genesis = crate::CognitiveStore::open(&layout).await?;
        let cut = genesis.recovery_anchor().await?;
        genesis.close().await;
        let verifier = Arc::new(TestVerifier::new());
        let grant = authority(&owner, /*owner_epoch*/ 87)?;
        let store = crate::CognitiveStore::open_with_recovery(
            &layout,
            crate::CognitiveRecoveryRequirement::ExactCurrentCut(&cut),
            &grant,
            verifier.as_ref(),
        )
        .await?;
        let head = CognitiveCheckpointHead {
            schema_version: 1,
            owner_agent_id: owner,
            publisher_epoch: 9,
            counter: 7,
            last_mutation_sequence: 41,
            writer_binding: CognitiveCheckpointWriterBinding {
                lease_id: LEASE.to_string(),
                generation: 1,
                authority_epoch: grant.authority_epoch,
                owner_epoch: grant.owner_epoch,
                authority_grant_digest: grant.grant_digest.clone(),
                fencing_token_digest: grant.fencing_token_digest()?,
                expires_at_unix_seconds: grant.lease_expires_at_unix_seconds,
            },
            peer_lifetime: CognitiveCheckpointPeerLifetime {
                uid: 1,
                pid: 1,
                boot_id: "test-protocol-peer".to_string(),
                process_start_ticks: 1,
            },
            phase: CognitiveCheckpointPhase::Current,
            last_current: cut,
            proposal: None,
            last_request: Some(CognitiveCheckpointRetainedRequest {
                request_id: format!("{:016x}{:016x}", 9, 41),
                request_sha256: Sha256Digest::from_sha256_output(Sha256::digest(
                    b"prior fixture transition",
                )),
                command: CognitiveCheckpointCommand::CommitPublication,
                predecessor_token: CognitiveCheckpointToken {
                    publisher_epoch: 9,
                    counter: 6,
                    head_sha256: Sha256Digest::from_sha256_output(Sha256::digest(
                        b"prior fixture head",
                    )),
                },
            }),
        };
        let receipt = CognitiveCheckpointReceipt {
            token: token_for(&head)?,
            head,
        };
        let peer = Arc::new(ProtocolPeer {
            receipt: Mutex::new(receipt.clone()),
            commands: Mutex::new(Vec::new()),
            hold_current_reply: AtomicBool::new(/*v*/ false),
            hold_prepare_reply: AtomicBool::new(/*v*/ false),
            hold_dirty_reply: AtomicBool::new(/*v*/ false),
            dirty_reply_waiting: Notify::new(),
            release_dirty_reply: Notify::new(),
            wrong_owner_reply: AtomicBool::new(/*v*/ false),
            published: Notify::new(),
            prepared: Notify::new(),
            resume_prepare: Notify::new(),
            began_writes: Notify::new(),
            revoke_after_publication: AtomicBool::new(/*v*/ false),
            verifier: verifier.clone(),
        });
        let (store, checkpoint) = store
            .bind_protected_checkpoint(peer.clone(), receipt, Duration::from_secs(/*secs*/ 2))
            .await?;
        let writer = Arc::new(
            ProductionDurableWriter::open_with_live_verifier(
                store.clone(),
                grant,
                verifier,
                LEASE,
                /*generation*/ 1,
            )
            .await?,
        );
        Ok(Self {
            _temp: temp,
            store,
            writer,
            checkpoint,
            peer,
        })
    }

    fn sender(
        &self,
    ) -> Result<
        ProductionObjectiveSender<ProtectedCognitiveCheckpoint<ProtocolPeer>>,
        ObjectiveSenderError,
    > {
        self.writer
            .objective_sender(self.checkpoint.clone(), Duration::from_secs(/*secs*/ 2))
    }
}

#[cfg(test)]
#[path = "cognitive_checkpoint_barrier_tests.rs"]
mod barrier_tests;

#[cfg(test)]
#[path = "cognitive_checkpoint_native_owner_tests.rs"]
mod native_owner_tests;

#[tokio::test]
async fn protected_checkpoint_invalidates_current_before_normal_owner_writes_and_can_republish() {
    let fixture = ManagedFixture::new()
        .await
        .expect("original fixture initialization");
    let mut prior_connection = fixture.store.pool.acquire().await.unwrap();
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Dirty
    );
    let sender = fixture.sender().expect("original sender capability");
    let ticket = sender
        .retain_before_send(request().expect("valid original fixture input"))
        .await
        .unwrap();
    let current = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(current.head.phase, CognitiveCheckpointPhase::Current);
    assert!(!fixture.store.commit_gate.commit_allowed());
    // A connection checked out during the preceding Dirty interval cannot
    // commit behind the newly acknowledged Current head without a new Dirty ACK.
    assert!(
        sqlx::query("CREATE TABLE stale_dirty_permission_probe (v INTEGER)")
            .execute(&mut *prior_connection)
            .await
            .is_err()
    );
    drop(prior_connection);

    fixture
        .writer
        .admit("after-current", "test", "{}")
        .await
        .unwrap();
    let dirty = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(dirty.head.phase, CognitiveCheckpointPhase::Dirty);
    assert_eq!(dirty.head.last_current, current.head.last_current);
    let changed = fixture.store.recovery_anchor().await.unwrap();
    assert_ne!(changed, current.head.last_current);
    sender.snapshot_acknowledged(&ticket).await.unwrap();
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.last_current,
        changed
    );
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Current
    );
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(!fixture.writer.checkpoint_fenced());
    assert_eq!(
        fixture.peer.commands.lock().unwrap().as_slice(),
        &[
            CognitiveCheckpointCommand::ReadHead,
            CognitiveCheckpointCommand::BeginWrites,
            CognitiveCheckpointCommand::PreparePublication,
            CognitiveCheckpointCommand::CommitPublication,
            CognitiveCheckpointCommand::BeginWrites,
            CognitiveCheckpointCommand::PreparePublication,
            CognitiveCheckpointCommand::CommitPublication,
        ]
    );
}

#[tokio::test]
async fn protected_checkpoint_lost_current_ack_fences_waiting_and_previously_checked_out_connections()
 {
    let fixture = ManagedFixture::new()
        .await
        .expect("original fixture initialization");
    let mut prior_connection = fixture.store.pool.acquire().await.unwrap();
    fixture
        .peer
        .hold_current_reply
        .store(/*val*/ true, Ordering::SeqCst);
    let sender = fixture.sender().expect("original sender capability");
    let sending = tokio::spawn(async move {
        sender
            .retain_before_send(request().expect("valid original fixture input"))
            .await
    });
    fixture.peer.published.notified().await;
    let checkout = fixture.store.pool.acquire();
    tokio::pin!(checkout);
    assert!(
        tokio::time::timeout(Duration::from_millis(/*millis*/ 20), &mut checkout)
            .await
            .is_err()
    );
    sending.abort();
    assert!(matches!(sending.await, Err(error) if error.is_cancelled()));
    assert!(fixture.writer.checkpoint_fenced());
    let mut later_connection = checkout.await.unwrap();
    for connection in [&mut prior_connection, &mut later_connection] {
        assert!(
            sqlx::query("CREATE TABLE checkpoint_bypass_probe (v INTEGER)")
                .execute(&mut **connection)
                .await
                .is_err()
        );
    }
    drop(prior_connection);
    drop(later_connection);
    let retained = fixture
        .peer
        .receipt
        .lock()
        .unwrap()
        .head
        .last_current
        .clone();
    assert_eq!(fixture.store.recovery_anchor().await.unwrap(), retained);
    assert!(
        fixture
            .writer
            .admit("after-unknown", "test", "{}")
            .await
            .is_err()
    );
    fixture
        .peer
        .hold_current_reply
        .store(/*val*/ false, Ordering::SeqCst);
    let sender = fixture.sender().expect("original sender capability");
    let recovered = sender
        .recover_pending(request().expect("valid original fixture input"))
        .await
        .unwrap();
    assert!(sender.snapshot_acknowledged(&recovered).await.is_ok());
    assert!(sender.mark_send_started(&recovered).await.is_err());
    assert!(fixture.writer.checkpoint_fenced());
}

#[tokio::test]
async fn protected_checkpoint_mismatched_dirty_ack_never_opens_commit_permission() {
    let fixture = ManagedFixture::new()
        .await
        .expect("original fixture initialization");
    let sender = fixture.sender().expect("original sender capability");
    let ticket = sender
        .retain_before_send(request().expect("valid original fixture input"))
        .await
        .unwrap();
    fixture
        .peer
        .wrong_owner_reply
        .store(/*val*/ true, Ordering::SeqCst);
    assert!(
        fixture
            .writer
            .admit("wrong-host-owner", "test", "{}")
            .await
            .is_err()
    );
    assert!(fixture.writer.checkpoint_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(sender.snapshot(&ticket).await.is_ok());
    assert!(sender.mark_send_started(&ticket).await.is_err());
}

#[path = "cognitive_checkpoint_observation_tests.rs"]
mod observation_tests;

#[path = "cognitive_checkpoint_owner_readback_tests.rs"]
mod owner_readback_tests;

#[path = "cognitive_checkpoint_notes_retirement_tests.rs"]
mod notes_retirement_tests;

#[path = "cognitive_checkpoint_notes_fence_tests.rs"]
mod notes_fence_tests;

#[path = "cognitive_checkpoint_gate_interleaving_tests.rs"]
mod gate_interleaving_tests;

#[path = "cognitive_checkpoint_binding_tests.rs"]
mod binding_tests;

#[cfg(unix)]
#[path = "cognitive_checkpoint_effect_entry_tests.rs"]
mod effect_entry_tests;

#[cfg(unix)]
#[path = "cognitive_checkpoint_streaming_entry_tests.rs"]
mod streaming_entry_tests;

#[path = "cognitive_checkpoint_retained_operation_tests.rs"]
mod retained_operation_tests;

#[path = "cognitive_checkpoint_hos2_retirement_tests.rs"]
mod hos2_retirement_tests;

#[path = "cognitive_checkpoint_owner_settlement_tests.rs"]
mod owner_settlement_tests;

#[cfg(unix)]
#[path = "cognitive_checkpoint_internal_entry_tests.rs"]
mod internal_entry_tests;

#[path = "cognitive_checkpoint_calculator_retirement_tests.rs"]
mod calculator_retirement_tests;

#[cfg(unix)]
#[path = "cognitive_checkpoint_calculator_entry_tests.rs"]
mod calculator_entry_tests;
