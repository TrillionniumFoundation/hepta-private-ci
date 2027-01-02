//! Original SQLx lineage + production admission integration with a strict
//! test-only protected protocol peer. This does not qualify an external issuer
//! or the deployed protected service's filesystem durability.

use super::*;
use crate::CognitiveRecoveryError;
use crate::LocalLeaseHeadDisposition;
use crate::ObjectiveSenderCheckpointError;
use crate::ProductionAuthorityLease;
use crate::ProductionAuthorityToken;
use crate::ProductionAuthorityVerifier;
use crate::cognitive_checkpoint::CognitiveCheckpointTransport;
use crate::cognitive_checkpoint_wire::*;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

const LEASE: &str = "legacy-transition-original-writer";

struct LiveVerifier {
    owner: AgentId,
    grant: Sha256Digest,
    lease_generation: u64,
    spawn_generation: u64,
    revoked: AtomicBool,
}

impl ProductionAuthorityVerifier for LiveVerifier {
    fn verify(&self, authority: &ProductionAuthorityLease, owner: &AgentId) -> Result<(), String> {
        if self.revoked.load(Ordering::SeqCst)
            || *owner != self.owner
            || authority.agent_id != self.owner
            || authority.grant_digest != self.grant
        {
            return Err("fixture live authority was rejected".into());
        }
        Ok(())
    }

    fn verify_sender_process_binding(
        &self,
        authority: &ProductionAuthorityLease,
        owner: &AgentId,
        lease_id: &str,
        lease_generation: u64,
        spawn_generation: u64,
    ) -> Result<(), String> {
        self.verify(authority, owner)?;
        if lease_id != LEASE
            || lease_generation != self.lease_generation
            || spawn_generation != self.spawn_generation
        {
            return Err("fixture registered process/lease binding differs".into());
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Failure {
    None,
    LostDirtyAck,
    LostPrepareAck,
    LostCurrentAck,
    HoldCurrentAck,
    BeforePointerRename,
    AfterPointerRename,
    RevokeAfterCurrent,
}

struct PeerState {
    receipt: CognitiveCheckpointReceipt,
    requests: Vec<CognitiveCheckpointRequest>,
    failure: Failure,
}

struct Peer {
    published: tokio::sync::Notify,
    probe_writer_lock: AtomicBool,
    writer_lock_probes: AtomicUsize,
    state: Mutex<PeerState>,
    root: PathBuf,
    verifier: Arc<LiveVerifier>,
}

fn token(head: &CognitiveCheckpointHead) -> CognitiveCheckpointToken {
    CognitiveCheckpointToken {
        publisher_epoch: head.publisher_epoch,
        counter: head.counter,
        head_sha256: Sha256Digest::for_bytes(&serde_json::to_vec(head).unwrap()),
    }
}

impl Peer {
    async fn require_actual_writer_lock(&self) {
        use codex_state::SqliteConfig;
        use sqlx::ConnectOptions;
        use sqlx::sqlite::SqliteConnectOptions;
        use sqlx::sqlite::SqlitePoolOptions;

        let paths = std::fs::read_dir(&self.root)
            .unwrap()
            .map(|entry| entry.unwrap().path())
            .filter(|path| {
                path.file_name()
                    .unwrap()
                    .to_string_lossy()
                    .starts_with(COGNITIVE_RECOVERED_DB_PREFIX)
                    && path.extension().is_some_and(|ext| ext == "sqlite3")
            })
            .collect::<Vec<_>>();
        let mut locked = 0;
        for path in paths {
            let url = SqliteConnectOptions::new().filename(path).to_url_lossy();
            let pool = SqliteConfig::open_existing_lazy_durable_evidence_url(
                url.as_str(),
                SqlitePoolOptions::new().max_connections(/*max*/ 1),
            )
            .unwrap();
            let mut connection = pool.acquire().await.unwrap();
            sqlx::query("PRAGMA busy_timeout = 0")
                .execute(&mut *connection)
                .await
                .unwrap();
            match sqlx::query("BEGIN IMMEDIATE")
                .execute(&mut *connection)
                .await
            {
                Ok(_) => {
                    sqlx::query("ROLLBACK")
                        .execute(&mut *connection)
                        .await
                        .unwrap();
                }
                Err(sqlx::Error::Database(error)) if error.code().as_deref() == Some("5") => {
                    locked += 1;
                }
                Err(error) => panic!("unexpected competing SQLite writer result: {error}"),
            }
            connection.close().await.unwrap();
            pool.close().await;
        }
        assert_eq!(
            locked, 1,
            "exactly the publication candidate must hold the actual writer lock"
        );
        self.writer_lock_probes.fetch_add(1, Ordering::SeqCst);
    }
    fn receipt(&self) -> CognitiveCheckpointReceipt {
        self.state.lock().unwrap().receipt.clone()
    }

    fn fail(&self, failure: Failure) {
        self.state.lock().unwrap().failure = failure;
    }

    fn mutation_count(&self, command: CognitiveCheckpointCommand) -> usize {
        self.state
            .lock()
            .unwrap()
            .requests
            .iter()
            .filter(|request| request.command == command)
            .count()
    }
}

impl CognitiveCheckpointTransport for Peer {
    async fn exchange(&self, bytes: &[u8]) -> Result<Vec<u8>, ObjectiveSenderCheckpointError> {
        let request: CognitiveCheckpointRequest =
            serde_json::from_slice(bytes).map_err(|_| ObjectiveSenderCheckpointError::Refused)?;
        if self.probe_writer_lock.load(Ordering::SeqCst)
            && matches!(
                request.command,
                CognitiveCheckpointCommand::PreparePublication
                    | CognitiveCheckpointCommand::CommitPublication
            )
        {
            self.require_actual_writer_lock().await;
        }
        let (receipt, failure) = {
            let mut state = self
                .state
                .lock()
                .map_err(|_| ObjectiveSenderCheckpointError::Unavailable)?;
            state.requests.push(request.clone());
            if request.command == CognitiveCheckpointCommand::ReadHead {
                if state.failure == Failure::AfterPointerRename
                    && self.root.join(COGNITIVE_ACTIVE_DB_POINTER).is_file()
                {
                    return Err(ObjectiveSenderCheckpointError::Unavailable);
                }
            } else {
                if request.expected.as_ref() != Some(&state.receipt.token) {
                    return Err(ObjectiveSenderCheckpointError::Refused);
                }
                let epoch = u64::from_str_radix(&request.request_id[..16], 16)
                    .map_err(|_| ObjectiveSenderCheckpointError::Refused)?;
                let sequence = u64::from_str_radix(&request.request_id[16..], 16)
                    .map_err(|_| ObjectiveSenderCheckpointError::Refused)?;
                if epoch != state.receipt.head.publisher_epoch
                    || sequence <= state.receipt.head.last_mutation_sequence
                {
                    return Err(ObjectiveSenderCheckpointError::Refused);
                }
                let predecessor_token = state.receipt.token.clone();
                let head = &mut state.receipt.head;
                match request.command {
                    CognitiveCheckpointCommand::BeginWrites => {
                        assert_eq!(head.phase, CognitiveCheckpointPhase::Current);
                        head.phase = CognitiveCheckpointPhase::Dirty;
                    }
                    CognitiveCheckpointCommand::PreparePublication => {
                        assert_eq!(head.phase, CognitiveCheckpointPhase::Dirty);
                        let proposal = request.proposal.as_ref().unwrap();
                        assert!(head.writer_binding.matches(&proposal.writer_fence));
                        head.phase = CognitiveCheckpointPhase::Publishing;
                        head.proposal = Some(CognitiveCheckpointRetainedProposal {
                            request_id: request.request_id.clone(),
                            cut: proposal.cut.clone(),
                            writer_fence: proposal.writer_fence.clone(),
                        });
                    }
                    CognitiveCheckpointCommand::CommitPublication => {
                        assert_eq!(head.phase, CognitiveCheckpointPhase::Publishing);
                        head.last_current = head.proposal.take().unwrap().cut;
                        head.phase = CognitiveCheckpointPhase::Current;
                    }
                    CognitiveCheckpointCommand::FencePublisher
                    | CognitiveCheckpointCommand::ReadHead => {
                        return Err(ObjectiveSenderCheckpointError::Refused);
                    }
                }
                head.counter += 1;
                head.last_mutation_sequence = sequence;
                head.last_request = Some(CognitiveCheckpointRetainedRequest {
                    request_id: request.request_id.clone(),
                    request_sha256: Sha256Digest::for_bytes(bytes),
                    command: request.command,
                    predecessor_token,
                });
                state.receipt.token = token(&state.receipt.head);
                if (request.command == CognitiveCheckpointCommand::BeginWrites
                    && state.failure == Failure::LostDirtyAck)
                    || (request.command == CognitiveCheckpointCommand::PreparePublication
                        && state.failure == Failure::LostPrepareAck)
                    || (request.command == CognitiveCheckpointCommand::CommitPublication
                        && state.failure == Failure::LostCurrentAck)
                {
                    return Err(ObjectiveSenderCheckpointError::Unavailable);
                }
                if request.command == CognitiveCheckpointCommand::CommitPublication {
                    if state.failure == Failure::BeforePointerRename {
                        std::fs::create_dir(self.root.join(COGNITIVE_ACTIVE_DB_POINTER)).unwrap();
                    }
                    if state.failure == Failure::RevokeAfterCurrent {
                        self.verifier.revoked.store(true, Ordering::SeqCst);
                    }
                }
            }
            (state.receipt.clone(), state.failure)
        };
        if request.command == CognitiveCheckpointCommand::CommitPublication
            && failure == Failure::HoldCurrentAck
        {
            self.published.notify_one();
            std::future::pending::<()>().await;
        }
        serde_json::to_vec(&CognitiveCheckpointResponse {
            schema_version: 1,
            request_id: request.request_id,
            status: CognitiveCheckpointStatus::Ack,
            reason: None,
            token: Some(receipt.token),
            head: Some(receipt.head),
        })
        .map_err(|_| ObjectiveSenderCheckpointError::Unavailable)
    }
}

#[derive(Clone, Copy)]
enum LeaseFixture {
    Active,
    Missing,
    ForeignGrant,
}

struct Fixture {
    layout: HeptaAgentLayout,
    authority: ProductionAuthorityLease,
    verifier: Arc<LiveVerifier>,
    peer: Arc<Peer>,
    original: CognitiveCheckpointReceipt,
    original_ledger: Vec<LedgerRow>,
    original_business: BusinessSnapshot,
    original_local_rows: LocalRows,
    original_files: Vec<(String, Option<Vec<u8>>)>,
    original_lease: Option<crate::LocalLease>,
    _temp: tempfile::TempDir,
}

fn grant(owner: &AgentId, label: &[u8]) -> ProductionAuthorityLease {
    ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(label),
        /*authority_epoch*/ 9,
        /*owner_epoch*/ 11,
        /*lease_expires_at_unix_seconds*/ 4_102_444_800,
        ProductionAuthorityToken::from_verified_bytes(b"test-only-verified-legacy-token".to_vec())
            .unwrap(),
    )
    .unwrap()
}

fn source_files(layout: &HeptaAgentLayout) -> Vec<(String, Option<Vec<u8>>)> {
    ["", "-wal", "-shm", "-journal"]
        .into_iter()
        .map(|suffix| {
            let name = format!("{COGNITIVE_DB_FILENAME}{suffix}");
            let data = match std::fs::read(layout.cognitive_root().join(&name)) {
                Ok(data) => Some(data),
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => None,
                Err(error) => panic!("source snapshot: {error}"),
            };
            (name, data)
        })
        .collect()
}

type LocalRows = (Vec<(i64, String, String)>, Vec<(i64, String, String)>);

async fn local_rows(pool: &SqlitePool) -> LocalRows {
    (
        sqlx::query_as(
            "SELECT event_sequence, event_sha256, payload_json
            FROM cognitive_local_events ORDER BY lease_id, event_sequence",
        )
        .fetch_all(pool)
        .await
        .unwrap(),
        sqlx::query_as(
            "SELECT outbox_sequence, outbox_sha256, payload_json
            FROM cognitive_local_outbox ORDER BY lease_id, outbox_sequence",
        )
        .fetch_all(pool)
        .await
        .unwrap(),
    )
}

impl Fixture {
    async fn new(prefix: i64, lease: LeaseFixture, corrupt_ledger: bool) -> Self {
        let (temp, layout, pool) = fixture(prefix, /*suffix*/ 249).await;
        let owner = layout.agent_id().clone();
        let authority = grant(&owner, b"test-only-current-legacy-grant");
        let raw_store = CognitiveStore {
            pool: pool.clone(),
            observation_pool: None,
            checkpoint_barrier: None,
            bound_publication: None,
            owner_agent_id: owner.clone(),
            path: layout.cognitive_root().join(COGNITIVE_DB_FILENAME),
            commit_gate: CognitiveCommitGate::default(),
            federation_peer_pools: std::sync::Arc::default(),
            _open_guard: None,
            local_lease_clock: crate::cognitive_store::lease_clock::LocalLeaseClock::default(),
        };
        let original_lease = if matches!(lease, LeaseFixture::Missing) {
            None
        } else {
            let source_grant = match lease {
                LeaseFixture::ForeignGrant => grant(&owner, b"test-only-other-original-grant"),
                LeaseFixture::Active => authority.clone(),
                LeaseFixture::Missing => unreachable!(),
            };
            let acquired = raw_store
                .acquire_host_bound_lease(
                    LEASE,
                    source_grant.authority_epoch,
                    source_grant.owner_epoch,
                    /*generation*/ 1,
                    source_grant.fencing_token_digest().unwrap().as_str(),
                    source_grant.lease_expires_at_unix_seconds,
                )
                .await
                .unwrap();
            let handle = acquired.into_handle();
            handle
                .admit(
                    "original-unresolved-occurrence",
                    "legacy-test",
                    r#"{"retained":"original nonempty outbox"}"#,
                )
                .await
                .unwrap();
            drop(handle);
            raw_store
                .inspect_local_lease_head(LEASE)
                .await
                .unwrap()
                .head
        };
        drop(raw_store);
        if corrupt_ledger {
            sqlx::query("UPDATE _sqlx_migrations SET description = 'foreign original description' WHERE version = 18")
                .execute(&pool).await.unwrap();
        }
        let original_ledger = ledger(&pool).await;
        let original_business = business(&pool).await;
        let original_local_rows = local_rows(&pool).await;
        let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
        let prefix = legacy_lineage::LegacyPrefix::from_schema_digest(match prefix {
            18 => "e846e183f76661fea81aaf57c135d0cc7b7dab28a68edba836927f39274ea865",
            19 => "671f11ffb2885d55c549a33a7aeead91f5ba0daf0301026d9ee7790825e314cb",
            20 => "67e37483d8290390cd8e47d2e0f8aff300cdf0621cb7e71183b354e9dec5747d",
            21 => "9aba39d2c5eebd144332806cd0307fc64bf357003056cd3a955a88884abd9f44",
            22 => legacy_lineage::LegacyPrefix::Reconciled22.schema_digest(),
            23 => legacy_lineage::LegacyPrefix::Reconciled23.schema_digest(),
            24 => legacy_lineage::LegacyPrefix::Reconciled24.schema_digest(),
            _ => unreachable!(),
        })
        .unwrap();
        let cut = recovery::capture_legacy(&mut transaction, &owner, prefix)
            .await
            .unwrap();
        transaction.rollback().await.unwrap();
        pool.close().await;
        if prefix.requires_retained_image() {
            let config = SqliteConfig::from_sqlite_home(
                AbsolutePathBuf::try_from(layout.cognitive_root().to_path_buf()).unwrap(),
            );
            let guard = config
                .bind_existing_recovery_database(
                    &layout.cognitive_root().join(COGNITIVE_DB_FILENAME),
                )
                .unwrap();
            let image = layout.cognitive_root().join(format!(
                ".hepta-legacy-current-{}.sqlite3",
                cut.state_digest.as_str(),
            ));
            config
                .materialize_identity_bound_recovery_copy(&guard, &image)
                .unwrap();
        }
        let verifier = Arc::new(LiveVerifier {
            owner: owner.clone(),
            grant: authority.grant_digest.clone(),
            lease_generation: 1,
            // Deliberately distinct from lease generation; the verifier binds both.
            spawn_generation: 7,
            revoked: AtomicBool::new(false),
        });
        let head = CognitiveCheckpointHead {
            schema_version: 1,
            owner_agent_id: owner,
            publisher_epoch: 4,
            counter: 1,
            last_mutation_sequence: 0,
            writer_binding: CognitiveCheckpointWriterBinding {
                lease_id: LEASE.to_string(),
                generation: 1,
                authority_epoch: authority.authority_epoch,
                owner_epoch: authority.owner_epoch,
                authority_grant_digest: authority.grant_digest.clone(),
                fencing_token_digest: authority.fencing_token_digest().unwrap(),
                expires_at_unix_seconds: authority.lease_expires_at_unix_seconds,
            },
            peer_lifetime: CognitiveCheckpointPeerLifetime {
                uid: 1,
                pid: 1,
                boot_id: "test-only-protected-peer".to_string(),
                process_start_ticks: 1,
            },
            phase: CognitiveCheckpointPhase::Current,
            last_current: cut,
            proposal: None,
            last_request: None,
        };
        let original = CognitiveCheckpointReceipt {
            token: token(&head),
            head,
        };
        let peer = Arc::new(Peer {
            published: tokio::sync::Notify::new(),
            probe_writer_lock: AtomicBool::new(false),
            writer_lock_probes: AtomicUsize::new(0),
            state: Mutex::new(PeerState {
                receipt: original.clone(),
                requests: Vec::new(),
                failure: Failure::None,
            }),
            root: layout.cognitive_root().to_path_buf(),
            verifier: Arc::clone(&verifier),
        });
        let original_files = source_files(&layout);
        Self {
            layout,
            authority,
            verifier,
            peer,
            original,
            original_ledger,
            original_business,
            original_local_rows,
            original_files,
            original_lease,
            _temp: temp,
        }
    }

    async fn admit(
        &self,
        current: CognitiveCheckpointReceipt,
        spawn_generation: u64,
    ) -> Result<
        (
            CognitiveStore,
            Arc<crate::ProtectedCognitiveCheckpoint<Peer>>,
        ),
        CognitiveRecoveryError,
    > {
        CognitiveStore::open_with_legacy_transition(
            &self.layout,
            &self.authority,
            self.verifier.clone(),
            spawn_generation,
            Arc::clone(&self.peer),
            current,
            Duration::from_secs(2),
        )
        .await
    }

    fn assert_source_untouched(&self) {
        assert_eq!(source_files(&self.layout), self.original_files);
    }

    async fn assert_completed(&self, store: &CognitiveStore) {
        let after = ledger(&store.pool).await;
        assert_eq!(
            &after[..self.original_ledger.len()],
            self.original_ledger.as_slice()
        );
        assert_eq!(after.len(), 24);
        assert_eq!(business(&store.pool).await, self.original_business);
        assert_eq!(local_rows(&store.pool).await, self.original_local_rows);
        assert_eq!(
            store.recovery_anchor().await.unwrap(),
            self.peer.receipt().head.last_current
        );
        assert_eq!(
            resolve_active_database_path(self.layout.cognitive_root()).unwrap(),
            store.path()
        );
        assert!(store.commit_gate.is_managed());
        assert!(!store.commit_gate.is_fenced());
        assert_eq!(
            self.peer.receipt().head.last_current.schema_digest.as_str(),
            REQUIRED_SCHEMA_ORACLE_SHA256
        );
        let actual = store.inspect_local_lease_head(LEASE).await.unwrap();
        assert_eq!(actual.disposition, LocalLeaseHeadDisposition::Active);
        if let Some(original) = &self.original_lease {
            assert_eq!(actual.head.as_ref(), Some(original));
        }
        let state = self.peer.state.lock().unwrap();
        let publication = state
            .requests
            .iter()
            .find_map(|request| request.proposal.as_ref())
            .unwrap();
        assert_eq!(
            publication.writer_fence.lease_sha256,
            actual.head.unwrap().lease_sha256
        );
        self.assert_source_untouched();
    }
}

#[tokio::test]
async fn legacy_current_transition_preserves_all_four_original_prefixes_and_exact_lease() {
    for prefix in 18..=21 {
        let fixture = Fixture::new(prefix, LeaseFixture::Active, false).await;
        let (store, coordinator) = fixture.admit(fixture.original.clone(), 7).await.unwrap();
        fixture.assert_completed(&store).await;
        assert_eq!(
            fixture
                .peer
                .mutation_count(CognitiveCheckpointCommand::PreparePublication),
            1
        );
        assert_eq!(
            fixture
                .peer
                .mutation_count(CognitiveCheckpointCommand::CommitPublication),
            1
        );
        drop(coordinator);
        store.close().await;
    }
}

#[tokio::test]
async fn legacy_reconciled22_current_appends_23_and_24_only_from_exact_retained_image() {
    for missing_image in [false, true] {
        let fixture = Fixture::new(22, LeaseFixture::Active, false).await;
        assert_eq!(fixture.original_ledger.len(), 22);
        assert_eq!(
            fixture.original.head.last_current.schema_digest.as_str(),
            legacy_lineage::LegacyPrefix::Reconciled22.schema_digest()
        );
        let image = fixture.layout.cognitive_root().join(format!(
            ".hepta-legacy-current-{}.sqlite3",
            fixture.original.head.last_current.state_digest.as_str(),
        ));
        let original_image = std::fs::read(&image).unwrap();
        if missing_image {
            std::fs::remove_file(&image).unwrap();
            assert!(fixture.admit(fixture.original.clone(), 7).await.is_err());
            assert_eq!(
                fixture
                    .peer
                    .mutation_count(CognitiveCheckpointCommand::BeginWrites),
                0
            );
            assert!(
                !fixture
                    .layout
                    .cognitive_root()
                    .join(COGNITIVE_ACTIVE_DB_POINTER)
                    .exists()
            );
            assert_eq!(
                fixture.peer.receipt().head.last_current,
                fixture.original.head.last_current
            );
            fixture.assert_source_untouched();
        } else {
            let (store, coordinator) = fixture.admit(fixture.original.clone(), 7).await.unwrap();
            fixture.assert_completed(&store).await;
            assert_eq!(
                ledger(&store.pool).await.len(),
                fixture.original_ledger.len() + 2
            );
            assert_eq!(std::fs::read(&image).unwrap(), original_image);
            assert_eq!(
                fixture
                    .peer
                    .mutation_count(CognitiveCheckpointCommand::PreparePublication),
                1
            );
            assert_eq!(
                fixture
                    .peer
                    .mutation_count(CognitiveCheckpointCommand::CommitPublication),
                1
            );
            drop(coordinator);
            store.close().await;
        }
    }
}

#[tokio::test]
async fn legacy_reconciled23_current_appends_24_only_from_exact_retained_image() {
    for missing_image in [false, true] {
        let fixture = Fixture::new(23, LeaseFixture::Active, false).await;
        assert_eq!(fixture.original_ledger.len(), 23);
        assert_eq!(
            fixture.original.head.last_current.schema_digest.as_str(),
            legacy_lineage::LegacyPrefix::Reconciled23.schema_digest()
        );
        let image = fixture.layout.cognitive_root().join(format!(
            ".hepta-legacy-current-{}.sqlite3",
            fixture.original.head.last_current.state_digest.as_str(),
        ));
        let original_image = std::fs::read(&image).unwrap();
        if missing_image {
            std::fs::remove_file(&image).unwrap();
            assert!(fixture.admit(fixture.original.clone(), 7).await.is_err());
            assert_eq!(
                fixture
                    .peer
                    .mutation_count(CognitiveCheckpointCommand::BeginWrites),
                0
            );
            assert!(
                !fixture
                    .layout
                    .cognitive_root()
                    .join(COGNITIVE_ACTIVE_DB_POINTER)
                    .exists()
            );
            assert_eq!(
                fixture.peer.receipt().head.last_current,
                fixture.original.head.last_current
            );
            fixture.assert_source_untouched();
        } else {
            let (store, coordinator) = fixture.admit(fixture.original.clone(), 7).await.unwrap();
            fixture.assert_completed(&store).await;
            assert_eq!(
                ledger(&store.pool).await.len(),
                fixture.original_ledger.len() + 1
            );
            assert_eq!(std::fs::read(&image).unwrap(), original_image);
            assert_eq!(
                fixture
                    .peer
                    .mutation_count(CognitiveCheckpointCommand::PreparePublication),
                1
            );
            assert_eq!(
                fixture
                    .peer
                    .mutation_count(CognitiveCheckpointCommand::CommitPublication),
                1
            );
            drop(coordinator);
            store.close().await;
        }
    }
}

#[tokio::test]
async fn legacy_current_transition_uses_existing_verified_first_lease_acquisition() {
    let fixture = Fixture::new(18, LeaseFixture::Missing, false).await;
    let (store, coordinator) = fixture.admit(fixture.original.clone(), 7).await.unwrap();
    fixture.assert_completed(&store).await;
    assert!(
        store
            .inspect_local_lease_head(LEASE)
            .await
            .unwrap()
            .head
            .is_some()
    );
    drop(coordinator);
    store.close().await;
}

#[tokio::test]
async fn legacy_current_transition_rejects_wrong_process_or_active_grant_without_source_writes() {
    let fixture = Fixture::new(21, LeaseFixture::Active, false).await;
    assert!(fixture.admit(fixture.original.clone(), 1).await.is_err());
    assert!(fixture.peer.state.lock().unwrap().requests.is_empty());
    fixture.assert_source_untouched();
    let fixture = Fixture::new(21, LeaseFixture::ForeignGrant, false).await;
    assert!(fixture.admit(fixture.original.clone(), 7).await.is_err());
    assert_eq!(
        fixture
            .peer
            .mutation_count(CognitiveCheckpointCommand::BeginWrites),
        0
    );
    assert!(
        !fixture
            .layout
            .cognitive_root()
            .join(COGNITIVE_ACTIVE_DB_POINTER)
            .exists()
    );
    fixture.assert_source_untouched();
}

#[tokio::test]
async fn legacy_current_transition_rejects_unknown_ledger_even_when_its_cut_was_supplied() {
    let fixture = Fixture::new(21, LeaseFixture::Active, true).await;
    assert!(fixture.admit(fixture.original.clone(), 7).await.is_err());
    assert_eq!(
        fixture
            .peer
            .mutation_count(CognitiveCheckpointCommand::BeginWrites),
        0
    );
    fixture.assert_source_untouched();
}

#[tokio::test]
async fn legacy_current_transition_rejects_foreign_owner_and_nonmatching_authenticated_cut() {
    let fixture = Fixture::new(19, LeaseFixture::Active, false).await;
    let mut foreign = fixture.original.clone();
    foreign.head.owner_agent_id = agent_id(250);
    foreign.head.last_current.owner_agent_id = agent_id(250);
    foreign.token = token(&foreign.head);
    assert!(fixture.admit(foreign, 7).await.is_err());
    fixture.assert_source_untouched();
    let mut mismatched = fixture.original.clone();
    mismatched.head.last_current.state_digest = Sha256Digest::for_bytes(b"different current state");
    mismatched.token = token(&mismatched.head);
    fixture.peer.state.lock().unwrap().receipt = mismatched.clone();
    assert!(fixture.admit(mismatched, 7).await.is_err());
    assert_eq!(
        fixture
            .peer
            .mutation_count(CognitiveCheckpointCommand::BeginWrites),
        0
    );
    fixture.assert_source_untouched();
}

#[tokio::test]
async fn legacy_current_transition_lost_current_ack_resumes_from_exact_retained_image() {
    let fixture = Fixture::new(20, LeaseFixture::Active, false).await;
    fixture.peer.fail(Failure::LostCurrentAck);
    let error = fixture
        .admit(fixture.original.clone(), 7)
        .await
        .err()
        .unwrap();
    assert!(matches!(error, CognitiveRecoveryError::Indeterminate(_)));
    let current = fixture.peer.receipt();
    assert_eq!(current.head.phase, CognitiveCheckpointPhase::Current);
    assert_ne!(
        current.head.last_current,
        fixture.original.head.last_current
    );
    assert!(
        !fixture
            .layout
            .cognitive_root()
            .join(COGNITIVE_ACTIVE_DB_POINTER)
            .exists()
    );
    fixture.assert_source_untouched();
    fixture.peer.fail(Failure::None);
    let (store, coordinator) = fixture.admit(current, 7).await.unwrap();
    fixture.assert_completed(&store).await;
    assert_eq!(
        fixture
            .peer
            .mutation_count(CognitiveCheckpointCommand::CommitPublication),
        1
    );
    drop(coordinator);
    store.close().await;
}

#[tokio::test]
async fn legacy_current_transition_recovers_current_before_and_after_active_pointer_publication() {
    for failure in [Failure::BeforePointerRename, Failure::AfterPointerRename] {
        let fixture = Fixture::new(21, LeaseFixture::Active, false).await;
        fixture.peer.fail(failure);
        let error = fixture
            .admit(fixture.original.clone(), 7)
            .await
            .err()
            .unwrap();
        assert!(
            matches!(error, CognitiveRecoveryError::Indeterminate(_)),
            "{error}"
        );
        let current = fixture.peer.receipt();
        assert_eq!(current.head.phase, CognitiveCheckpointPhase::Current);
        let pointer = fixture
            .layout
            .cognitive_root()
            .join(COGNITIVE_ACTIVE_DB_POINTER);
        if failure == Failure::BeforePointerRename {
            assert!(pointer.is_dir());
            std::fs::remove_dir(pointer).unwrap();
        } else {
            assert!(pointer.is_file());
            assert!(
                resolve_active_database_path(fixture.layout.cognitive_root())
                    .unwrap()
                    .is_file()
            );
        }
        fixture.assert_source_untouched();
        fixture.peer.fail(Failure::None);
        let (store, coordinator) = fixture.admit(current, 7).await.unwrap();
        fixture.assert_completed(&store).await;
        assert_eq!(
            fixture
                .peer
                .mutation_count(CognitiveCheckpointCommand::CommitPublication),
            1
        );
        drop(coordinator);
        store.close().await;
    }
}

#[tokio::test]
async fn legacy_current_transition_unknown_dirty_or_publishing_cannot_fall_back() {
    for failure in [Failure::LostDirtyAck, Failure::LostPrepareAck] {
        let fixture = Fixture::new(18, LeaseFixture::Active, false).await;
        fixture.peer.fail(failure);
        assert!(fixture.admit(fixture.original.clone(), 7).await.is_err());
        assert_eq!(
            fixture.peer.receipt().head.phase,
            match failure {
                Failure::LostDirtyAck => CognitiveCheckpointPhase::Dirty,
                Failure::LostPrepareAck => CognitiveCheckpointPhase::Publishing,
                _ => unreachable!(),
            }
        );
        fixture.peer.fail(Failure::None);
        assert!(fixture.admit(fixture.original.clone(), 7).await.is_err());
        assert!(
            !fixture
                .layout
                .cognitive_root()
                .join(COGNITIVE_ACTIVE_DB_POINTER)
                .exists()
        );
        fixture.assert_source_untouched();
    }
}

#[tokio::test]
async fn legacy_current_transition_revoked_after_real_current_does_not_activate_a_writer() {
    let fixture = Fixture::new(21, LeaseFixture::Active, false).await;
    fixture.peer.fail(Failure::RevokeAfterCurrent);
    assert!(fixture.admit(fixture.original.clone(), 7).await.is_err());
    let current = fixture.peer.receipt();
    assert_eq!(current.head.phase, CognitiveCheckpointPhase::Current);
    assert_ne!(
        current.head.last_current,
        fixture.original.head.last_current
    );
    assert!(fixture.admit(current, 7).await.is_err());
    assert!(
        !fixture
            .layout
            .cognitive_root()
            .join(COGNITIVE_ACTIVE_DB_POINTER)
            .exists()
    );
    fixture.assert_source_untouched();
}

#[tokio::test]
async fn legacy_current_transition_missing_retained_image_refuses_old_pointer_fallback() {
    let fixture = Fixture::new(19, LeaseFixture::Active, false).await;
    fixture.peer.fail(Failure::LostCurrentAck);
    assert!(fixture.admit(fixture.original.clone(), 7).await.is_err());
    let current = fixture.peer.receipt();
    let image = fixture.layout.cognitive_root().join(format!(
        ".hepta-legacy-current-{}.sqlite3",
        current.head.last_current.state_digest.as_str(),
    ));
    assert!(image.is_file());
    std::fs::remove_file(image).unwrap();
    fixture.peer.fail(Failure::None);
    assert!(fixture.admit(current, 7).await.is_err());
    assert!(
        !fixture
            .layout
            .cognitive_root()
            .join(COGNITIVE_ACTIVE_DB_POINTER)
            .exists()
    );
    fixture.assert_source_untouched();
}

#[tokio::test]
async fn legacy_current_publication_holds_the_actual_sqlite_writer_lock() {
    let fixture = Fixture::new(21, LeaseFixture::Active, false).await;
    fixture.peer.probe_writer_lock.store(true, Ordering::SeqCst);
    let (store, coordinator) = fixture.admit(fixture.original.clone(), 7).await.unwrap();
    fixture.assert_completed(&store).await;
    assert_eq!(fixture.peer.writer_lock_probes.load(Ordering::SeqCst), 2);
    drop(coordinator);
    store.close().await;
}

#[tokio::test]
async fn legacy_current_cancellation_after_publication_keeps_exact_resume_image() {
    let fixture = Arc::new(Fixture::new(20, LeaseFixture::Active, false).await);
    fixture.peer.fail(Failure::HoldCurrentAck);
    let pending = {
        let fixture = Arc::clone(&fixture);
        tokio::spawn(async move { fixture.admit(fixture.original.clone(), 7).await })
    };
    tokio::time::timeout(Duration::from_secs(5), fixture.peer.published.notified())
        .await
        .unwrap();
    pending.abort();
    assert!(pending.await.is_err_and(|error| error.is_cancelled()));
    let current = fixture.peer.receipt();
    assert_eq!(current.head.phase, CognitiveCheckpointPhase::Current);
    assert!(
        !fixture
            .layout
            .cognitive_root()
            .join(COGNITIVE_ACTIVE_DB_POINTER)
            .exists()
    );
    fixture.assert_source_untouched();
    fixture.peer.fail(Failure::None);
    let (store, coordinator) = fixture.admit(current, 7).await.unwrap();
    fixture.assert_completed(&store).await;
    assert_eq!(
        fixture
            .peer
            .mutation_count(CognitiveCheckpointCommand::CommitPublication),
        1
    );
    drop(coordinator);
    store.close().await;
}
