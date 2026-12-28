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
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use sqlx::migrate::Migrator;

static MEMORY: Migrator = sqlx::migrate!("../hepta-memory/migrations");
static EVIDENCE: Migrator = sqlx::migrate!("../hepta-evidence/migrations");

struct Templates {
    memory: Vec<u8>,
    evidence: Vec<u8>,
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
    let images = Templates {
        memory: empty(&MEMORY, /*memory*/ true).await,
        evidence: empty(&EVIDENCE, /*memory*/ false).await,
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

pub(super) fn actor(home: &Path, memory_root: &Path) {
    let _ = CURRENT.try_with(|templates| {
        install(home, EVIDENCE_DATABASE_LINEAGE, &templates.evidence);
    });
    memory(memory_root);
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
