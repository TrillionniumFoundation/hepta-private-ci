//! Sample-only construction of independent, empty SQLite files. No user store
//! or prior sample supplies bytes. Every ordinary open still runs its migrator,
//! identity checks, schema checks and recovery checks.

use std::fs::DirBuilder;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;

use codex_hepta_cognitive_store::DURABLE_DATABASE_BASENAME;
use codex_hepta_evidence::EVIDENCE_DATABASE_LINEAGE;
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_hepta_types::Digest32;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use sqlx::migrate::Migrator;

static MEMORY: Migrator = sqlx::migrate!("../hepta-memory/migrations");
static EVIDENCE: Migrator = sqlx::migrate!("../hepta-evidence/migrations");

struct Templates {
    memory: Vec<u8>,
    evidence: Vec<u8>,
    frontier: Digest32,
}

tokio::task_local! {
    static CURRENT: Templates;
}

async fn empty(migrations: &Migrator, memory: bool) -> Vec<u8> {
    let temp = tempfile::tempdir().expect("fresh schema directory");
    let root = temp.path().canonicalize().unwrap();
    std::fs::set_permissions(&root, std::fs::Permissions::from_mode(0o700)).unwrap();
    let config =
        SqliteConfig::from_sqlite_home(AbsolutePathBuf::from_absolute_path(&root).unwrap());
    let path = root.join("initial.sqlite");
    config.prepare_private_bootstrap_database(&path).unwrap();
    let pool = config.open_durable_evidence_pool(&path).await.unwrap();
    migrations.run(&pool).await.unwrap();
    if memory {
        let assigned: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_meta")
            .fetch_one(&pool)
            .await
            .unwrap();
        assert_eq!(assigned, 0);
    }
    let checkpoint: (i64, i64, i64) = sqlx::query_as("PRAGMA wal_checkpoint(TRUNCATE)")
        .fetch_one(&pool)
        .await
        .unwrap();
    assert_eq!(checkpoint, (0, 0, 0));
    pool.close().await;
    assert!(!root.join("initial.sqlite-wal").try_exists().unwrap());
    std::fs::read(path).unwrap()
}

pub(super) async fn run<F: std::future::Future>(work: F) -> F::Output {
    let memory = empty(&MEMORY, /*memory*/ true).await;
    let evidence = empty(&EVIDENCE, /*memory*/ false).await;
    // Derive the initial witness from an independent copy, before creating any owner.
    let frontier = Box::pin(template_frontier(&evidence)).await;
    let images = Templates {
        memory,
        evidence,
        frontier,
    };
    CURRENT.scope(images, work).await
}

// Only called in fresh private fixture directories before starting any owner.
// create_new prevents an existing main file from being replaced.
fn install(root: &Path, name: &str, bytes: &[u8]) {
    assert_eq!(root.canonicalize().unwrap(), root);
    assert_eq!(root.metadata().unwrap().permissions().mode() & 0o777, 0o700);
    for suffix in ["-wal", "-shm", "-journal"] {
        assert!(!root.join(format!("{name}{suffix}")).try_exists().unwrap());
    }
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(root.join(name))
        .expect("private, empty fixture path");
    file.write_all(bytes).unwrap();
    file.sync_all().unwrap();
    drop(file);
    File::open(root).unwrap().sync_all().unwrap();
}

async fn template_frontier(evidence: &[u8]) -> Digest32 {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path().canonicalize().unwrap();
    std::fs::set_permissions(&root, std::fs::Permissions::from_mode(0o700)).unwrap();
    install(&root, EVIDENCE_DATABASE_LINEAGE, evidence);
    let config = SqliteConfig::from_sqlite_home(AbsolutePathBuf::from_absolute_path(root).unwrap());
    let store = HeptaEvidenceStore::open(&config).await.unwrap();
    assert!(store.authbus_restore_checkpoint().await.unwrap().is_none());
    let frontier = store.authbus_replay_frontier_digest().await.unwrap();
    store.close().await;
    assert!(!frontier.is_zero());
    frontier
}

pub(super) fn actor(home: &Path, memory_root: &Path) -> Option<Digest32> {
    let frontier = CURRENT
        .try_with(|templates| {
            install(home, EVIDENCE_DATABASE_LINEAGE, &templates.evidence);
            templates.frontier
        })
        .ok();
    memory(memory_root);
    frontier
}

pub(super) fn memory(root: &Path) {
    let _ = CURRENT.try_with(|templates| {
        DirBuilder::new()
            .recursive(true)
            .mode(0o700)
            .create(root)
            .unwrap();
        assert!(root.read_dir().unwrap().next().is_none());
        install(root, DURABLE_DATABASE_BASENAME, &templates.memory);
    });
}

#[tokio::test]
async fn fresh_owners_check_the_same_external_frontier_independently() {
    use codex_hepta_evidence::AuthBusRecoveryError;
    use codex_hepta_evidence::ReplayCheckpoint;

    let temp = tempfile::tempdir().unwrap();
    let root = temp.path().canonicalize().unwrap();
    assert!(actor(&root, &root.join("unused")).is_none());
    assert!(root.read_dir().unwrap().next().is_none());
    run(async {
        let mut expected = None;
        for name in ["first", "second"] {
            let home = root.join(name);
            DirBuilder::new().mode(0o700).create(&home).unwrap();
            let digest = actor(&home, &home.join("memory")).expect("empty template scope");
            let checkpoint = ReplayCheckpoint {
                generation: 1,
                digest,
            };
            assert_eq!(*expected.get_or_insert(checkpoint), checkpoint);
            let config =
                SqliteConfig::from_sqlite_home(AbsolutePathBuf::from_absolute_path(home).unwrap());
            let store = HeptaEvidenceStore::open(&config).await.unwrap();
            assert_eq!(store.authbus_restore_checkpoint().await.unwrap(), None);
            assert_eq!(
                store.authbus_replay_frontier_digest().await.unwrap(),
                digest
            );
            let wrong = ReplayCheckpoint {
                digest: Digest32::of_bytes(b"different initial frontier"),
                ..checkpoint
            };
            assert!(matches!(
                store.initialize_authbus_restore_checkpoint(wrong).await,
                Err(AuthBusRecoveryError::RollbackDetected)
            ));
            assert_eq!(store.authbus_restore_checkpoint().await.unwrap(), None);
            store
                .initialize_authbus_restore_checkpoint(checkpoint)
                .await
                .unwrap();
            assert_eq!(
                store.authbus_restore_checkpoint().await.unwrap(),
                Some(checkpoint)
            );
            store.close().await;
        }
    })
    .await;
    assert!(actor(&root, &root.join("unused")).is_none());
}
