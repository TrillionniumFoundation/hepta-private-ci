//! Deterministic publication-recovery barriers on the real migration path.
//! The injected error is a test-only parent-sync failure, not a simulated power loss.

use std::collections::HashMap;
use std::fs;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::LazyLock;
use std::sync::Mutex;

use codex_protocol::ThreadId;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::SessionMeta;
use codex_protocol::protocol::SessionMetaLine;
use codex_protocol::protocol::SessionSource;
use codex_protocol::protocol::ThreadHistoryMode;
use codex_protocol::protocol::UserMessageEvent;
use codex_rollout::RolloutConfig;
use codex_rollout::RolloutItem;
use codex_rollout::RolloutLine;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::super::LocalThreadStore;
use super::super::RolloutMigrationFailureReason;
use super::super::RolloutMigrationMode;
use super::super::RolloutMigrationOptions;
use super::super::RolloutMigrationStatus;
use super::super::migration_error;
use super::super::thread_history;
use super::migration_journal_path;
use crate::ThreadStoreResult;
use crate::local::test_support::test_config;

struct ParentSyncState {
    journal: PathBuf,
    failures_left: usize,
    journal_present_at_sync: Vec<bool>,
}

static PARENT_SYNCS: LazyLock<Mutex<HashMap<PathBuf, Arc<Mutex<ParentSyncState>>>>> =
    LazyLock::new(|| Mutex::new(HashMap::new()));

struct ParentSyncRegistration {
    path: PathBuf,
}

impl Drop for ParentSyncRegistration {
    fn drop(&mut self) {
        PARENT_SYNCS
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .remove(&self.path);
    }
}

pub(super) fn before_parent_sync(path: &Path) -> ThreadStoreResult<()> {
    let state = PARENT_SYNCS
        .lock()
        .expect("lock path-scoped parent sync fixtures")
        .get(path)
        .cloned();
    if let Some(state) = state {
        let mut state = state.lock().expect("lock parent sync observation");
        let journal_present = state.journal.exists();
        state.journal_present_at_sync.push(journal_present);
        if state.failures_left > 0 {
            state.failures_left -= 1;
            return Err(migration_error(
                "injected rollout parent directory sync failure",
            ));
        }
    }
    Ok(())
}

async fn assert_recovery_parent_sync(remove_projection: bool, compressed: bool) {
    let home = TempDir::new().expect("create Codex home");
    let thread_id = ThreadId::new();
    let directory = home.path().join("sessions/2025/01/03");
    fs::create_dir_all(&directory).expect("create rollout parent");
    let mut path = directory.join(format!("rollout-2025-01-03T12-00-00-{thread_id}.jsonl"));
    let mut source = fs::File::create(&path).expect("create legacy rollout");
    for item in [
        RolloutItem::SessionMeta(SessionMetaLine {
            meta: SessionMeta {
                session_id: thread_id.into(),
                id: thread_id,
                timestamp: "2025-01-03T12:00:00Z".to_string(),
                cwd: home.path().to_path_buf(),
                originator: "test-originator".to_string(),
                cli_version: "0.0.0".to_string(),
                source: SessionSource::Cli,
                model_provider: Some("test-provider".to_string()),
                ..SessionMeta::default()
            },
            git: None,
        }),
        RolloutItem::EventMsg(EventMsg::UserMessage(UserMessageEvent {
            message: "parent sync recovery".to_string(),
            ..UserMessageEvent::default()
        })),
    ] {
        let line = RolloutLine {
            timestamp: "2025-01-03T12:00:00Z".to_string(),
            ordinal: None,
            item,
        };
        writeln!(
            source,
            "{}",
            serde_json::to_string(&line).expect("serialize legacy line")
        )
        .expect("write legacy line");
    }
    drop(source);
    if compressed {
        let compressed_path = path.with_extension("jsonl.zst");
        let bytes = zstd::stream::encode_all(
            fs::File::open(&path).expect("open legacy rollout"),
            /*level*/ 3,
        )
        .expect("compress legacy fixture");
        fs::write(&compressed_path, bytes).expect("write compressed fixture");
        fs::remove_file(&path).expect("remove plain fixture");
        path = compressed_path;
    }

    let config = test_config(home.path());
    let rollout_config = RolloutConfig {
        codex_home: config.codex_home.clone(),
        sqlite: config.sqlite.clone(),
        cwd: home.path().to_path_buf(),
        model_provider_id: config.default_model_provider_id.clone(),
        generate_memories: false,
    };
    let state_db = codex_rollout::state_db::try_init(&rollout_config)
        .await
        .expect("index legacy metadata");
    let store = LocalThreadStore::new(config.clone(), Some(state_db.clone()));
    let journal = migration_journal_path(home.path(), thread_id);
    assert_ne!(journal.parent(), path.parent());
    let state = Arc::new(Mutex::new(ParentSyncState {
        journal: journal.clone(),
        failures_left: 2,
        journal_present_at_sync: Vec::new(),
    }));
    assert!(
        PARENT_SYNCS
            .lock()
            .expect("register parent sync failure")
            .insert(path.clone(), Arc::clone(&state))
            .is_none()
    );
    let _registration = ParentSyncRegistration { path: path.clone() };
    let options = RolloutMigrationOptions {
        mode: RolloutMigrationMode::Apply,
        ..RolloutMigrationOptions::default()
    };

    // Reach the actual rename, then fail the original publication directory barrier.
    let first = store
        .migrate_rollouts(options.clone())
        .await
        .expect("record publication failure");
    assert_eq!(first.outcomes.len(), 1);
    assert_eq!(
        (first.outcomes[0].status, first.outcomes[0].failure_reason),
        (
            RolloutMigrationStatus::Failed,
            Some(RolloutMigrationFailureReason::RolloutPublishFailed)
        )
    );
    assert!(journal.exists());
    assert_eq!(
        codex_rollout::read_session_meta_line(&path)
            .await
            .expect("read visible published header")
            .meta
            .history_mode,
        ThreadHistoryMode::Paginated
    );
    let published = fs::read(&path).expect("retain published bytes");
    let expected = thread_history::projection_state(&store, thread_id)
        .await
        .expect("read completed staged projection")
        .expect("completed projection exists");
    if remove_projection {
        thread_history::delete_thread(&store, thread_id)
            .await
            .expect("remove rebuildable projection");
    }
    // A new owner must not inherit any in-memory completion claim.
    drop(store);
    let store = LocalThreadStore::new(config, Some(state_db));

    // Recovery must hit the same original rollout path, including for compressed files.
    let second = store
        .migrate_rollouts(options.clone())
        .await
        .expect("record recovery barrier failure");
    assert_eq!(second.outcomes.len(), 1);
    assert_eq!(
        (second.outcomes[0].status, second.outcomes[0].failure_reason),
        (
            RolloutMigrationStatus::Failed,
            Some(RolloutMigrationFailureReason::InterruptedMigrationRecoveryFailed)
        )
    );
    assert!(journal.exists());
    assert_eq!(fs::read(&path).expect("read retained rollout"), published);
    assert_eq!(
        state
            .lock()
            .expect("read failed sync observations")
            .journal_present_at_sync,
        vec![true, true]
    );

    let third = store
        .migrate_rollouts(options)
        .await
        .expect("complete recovered publication");
    assert_eq!(third.outcomes.len(), 1);
    assert_eq!(third.outcomes[0].status, RolloutMigrationStatus::Migrated);
    assert!(!journal.exists());
    assert_eq!(fs::read(&path).expect("read recovered rollout"), published);
    let actual = thread_history::projection_state(&store, thread_id)
        .await
        .expect("read final projection")
        .expect("final projection exists");
    assert_eq!(actual.next_byte_offset, expected.next_byte_offset);
    assert_eq!(actual.next_ordinal, expected.next_ordinal);
    let state = state.lock().expect("read successful sync observations");
    assert_eq!(state.failures_left, 0);
    assert_eq!(state.journal_present_at_sync, vec![true, true, true]);
}

#[tokio::test]
async fn recovery_syncs_rollout_parent_with_complete_projection() {
    assert_recovery_parent_sync(/*remove_projection*/ false, /*compressed*/ false).await;
}

#[tokio::test]
async fn recovery_syncs_rollout_parent_after_projection_rebuild() {
    assert_recovery_parent_sync(/*remove_projection*/ true, /*compressed*/ false).await;
}

#[tokio::test]
async fn compressed_recovery_syncs_original_rollout_parent() {
    assert_recovery_parent_sync(/*remove_projection*/ true, /*compressed*/ true).await;
}
