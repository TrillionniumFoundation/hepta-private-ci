//! Authored numeric data, actual Memory grants and the original file witness.

use super::numerical::*;
use codex_hepta_agentd::CellHeadMemoryPayloadGroupV1;
use codex_hepta_agentd::CellHeadMemoryReplayTargetV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use serde::Serialize;
use sqlx::SqlitePool;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

pub fn consumer() -> TestResult<FederationConsumerAccess> {
    Ok(FederationConsumerAccess::new(
        AgentId::parse("00000000-0000-4000-8000-000000000090")?,
        Sha256Digest::for_bytes(b"strict-memory-test-workspace"),
    ))
}

pub fn numerical() -> TestResult<Numerical> {
    let mut n = Numerical::new(Q / 7)?;
    n.data.scope.agent_id = id(consumer()?.agent_id().as_str());
    Ok(n)
}

pub fn budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 1_048_576,
        maximum_elapsed_micros: 5_000_000,
    }
}

// Split actual exported bytes into two canonical transport fragments so every
// test has two independently required policies for each complete owner payload.
fn documents(rows: &CellHeadSourceRowsViewV1) -> TestResult<Vec<String>> {
    #[derive(Serialize)]
    struct Shard<'a> {
        profile: &'a str,
        payload_digest: [u8; 32],
        payload_bytes: usize,
        part_index: usize,
        part_count: usize,
        fragment: &'a str,
    }
    let bytes = rows.to_payload_bytes(/*maximum_bytes*/ 1_048_576)?;
    let text = std::str::from_utf8(&bytes)?;
    let mut middle = text.len() / 2;
    while !text.is_char_boundary(middle) {
        middle -= 1;
    }
    [text.get(..middle), text.get(middle..)]
        .into_iter()
        .enumerate()
        .map(|(i, fragment)| {
            Ok(serde_json::to_string(&Shard {
                profile: "hepta.cell.action-only.source-rows.memory-shard.v1",
                payload_digest: d(text).into_array(),
                payload_bytes: bytes.len(),
                part_index: i,
                part_count: 2,
                fragment: fragment.ok_or("fragment boundary")?,
            })?)
        })
        .collect()
}

pub struct MemoryFixture {
    pub stores: Vec<CognitiveStore>,
    pub access: Vec<CognitiveAccess>,
    pub uses: Vec<Vec<SharedExperienceUseV1>>,
    pub groups: Vec<CellHeadMemoryPayloadGroupV1>,
    pub consumer: FederationConsumerAccess,
    pub probe_pools: Vec<SqlitePool>,
}

impl MemoryFixture {
    pub async fn new(
        root: &Path,
        target: &CellHeadMemoryReplayTargetV1,
        rows: &CellHeadSourceRowsViewV1,
    ) -> TestResult<Self> {
        let consumer = consumer()?;
        let sqlite = SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(root)?);
        let path = root.join("memory-fleet");
        std::fs::create_dir_all(&path)?;
        let fleet = HeptaFleetRoot::parse(path)?.layout();
        let now = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)?
            .as_secs() as i64;
        let mut result = Self {
            stores: Vec::new(),
            access: Vec::new(),
            uses: Vec::new(),
            groups: Vec::new(),
            consumer,
            probe_pools: Vec::new(),
        };
        for owner in [
            "00000000-0000-4000-8000-000000000001",
            "00000000-0000-4000-8000-000000000002",
        ] {
            let owner = AgentId::parse(owner)?;
            let access = CognitiveAccess::agent_private(owner.clone());
            let store = CognitiveStore::open(&fleet.agent(&owner)).await?;
            // The original fixture already owns this existing database. The shim
            // is opened before any live consumer; refuse file replacement.
            let before = std::fs::symlink_metadata(store.path())?;
            if !before.file_type().is_file() {
                return Err("probe database is not an existing regular file".into());
            }
            let probe_pool = sqlite.open_durable_evidence_pool(store.path()).await?;
            let after = std::fs::symlink_metadata(store.path())?;
            if !after.file_type().is_file()
                || (before.dev(), before.ino()) != (after.dev(), after.ino())
            {
                return Err("probe database identity changed".into());
            }
            let mut uses = Vec::new();
            for (part, content) in documents(rows)?.into_iter().enumerate() {
                let key = format!("original-row-part-{part}");
                let citation = store
                    .append_source(
                        &access,
                        &SourceDraft {
                            scope: CognitiveScope::AgentPrivate,
                            kind: LedgerSourceKind::ExplicitMemoryDirective,
                            event_key: key.clone(),
                            content: content.as_bytes().to_vec(),
                            observed_at_unix_seconds: now,
                        },
                    )
                    .await?;
                let memory = store
                    .remember_memory(
                        &access,
                        &MemoryDraft {
                            stable_key: key,
                            revision: MemoryRevisionDraft {
                                scope: CognitiveScope::AgentPrivate,
                                content,
                                verification: MemoryVerification::Verified,
                                lifecycle: MemoryLifecycleState::Active,
                                valid_from_unix_seconds: now,
                                valid_to_unix_seconds: None,
                                citations: vec![citation],
                            },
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
                                consumer: result.consumer.clone(),
                                purpose: target.purpose(&result.consumer)?,
                                expires_at_unix_seconds: now + 60,
                            },
                            /*expected_revision*/ 0,
                        )
                        .await?,
                );
            }
            result.groups.push(CellHeadMemoryPayloadGroupV1 {
                owner_id: owner,
                policy_ids: uses.iter().map(|u| u.policy_id().clone()).collect(),
            });
            result.stores.push(store);
            result.probe_pools.push(probe_pool);
            result.access.push(access);
            result.uses.push(uses);
        }
        Ok(result)
    }
    pub fn owners(&self) -> Vec<SharedReplayOwnerV1<'_>> {
        self.stores
            .iter()
            .zip(&self.uses)
            .map(|(store, expected)| SharedReplayOwnerV1 { store, expected })
            .collect()
    }
    pub async fn renew_first(&mut self) -> TestResult {
        let old = &self.uses[0][0];
        self.uses[0][0] = self.stores[0]
            .grant_shared_experience(
                &self.access[0],
                &SharedExperienceGrantV1 {
                    memory_id: old.memory().id.memory_id.clone(),
                    memory_revision: old.memory().id.revision,
                    consumer: old.consumer().clone(),
                    purpose: old.purpose().clone(),
                    expires_at_unix_seconds: old.expires_at_unix_seconds() + 1,
                },
                old.policy_revision(),
            )
            .await?;
        Ok(())
    }
}

// Observe the real original SQLite write exclusion at both durable journal
// commits. No alternative source policy or replacement model owner is used.
pub struct WatchedWitness {
    pub original: FileAnchorWitnessStore,
    pub probe_pools: Vec<SqlitePool>,
    pub checks: Arc<AtomicUsize>,
}
impl AnchorWitnessStore for WatchedWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.original.current()
    }
    fn compare_and_swap(
        &mut self,
        previous: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        for pool in &self.probe_pools {
            let pool = pool.clone();
            let locked = std::thread::spawn(move || -> Result<bool, String> {
                let runtime = tokio::runtime::Builder::new_current_thread()
                    .enable_all()
                    .build()
                    .map_err(|e| e.to_string())?;
                runtime.block_on(async {
                    let mut connection = pool.acquire().await.map_err(|e| e.to_string())?;
                    sqlx::query("PRAGMA busy_timeout = 0")
                        .execute(&mut *connection)
                        .await
                        .map_err(|e| e.to_string())?;
                    let result = match sqlx::query("BEGIN IMMEDIATE")
                        .execute(&mut *connection)
                        .await
                    {
                        Ok(_) => {
                            sqlx::query("ROLLBACK")
                                .execute(&mut *connection)
                                .await
                                .map_err(|e| e.to_string())?;
                            Ok(false)
                        }
                        Err(error)
                            if error
                                .as_database_error()
                                .and_then(sqlx::error::DatabaseError::code)
                                .as_deref()
                                == Some("5") =>
                        {
                            Ok(true)
                        }
                        Err(error) => Err(error.to_string()),
                    };
                    // Finish the pool return on this runtime before it is dropped.
                    connection.return_to_pool().await;
                    result
                })
            })
            .join()
            .map_err(|_| WitnessStoreError::Indeterminate)?
            .map_err(|_| WitnessStoreError::Indeterminate)?;
            if !locked {
                return Err(WitnessStoreError::Indeterminate);
            }
            self.checks.fetch_add(1, Ordering::SeqCst);
        }
        self.original.compare_and_swap(previous, next)
    }
}
