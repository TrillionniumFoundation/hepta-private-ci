//! Standalone measurement of empty-owner startup using the Agentd fixture's own templates.
//! No daemon traffic or production files are involved.
use std::fs;
use std::os::unix::fs::PermissionsExt;

use codex_hepta_contracts::AgentId;
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_paths::HeptaFleetRoot;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use rustix::time::ClockId;
use rustix::time::clock_gettime;

#[path = "objective_empty_schema_tests.rs"]
mod blank;

fn cpu() -> u64 {
    let x = clock_gettime(ClockId::ProcessCPUTime);
    u64::try_from(x.tv_sec).unwrap() * 1_000_000_000 + u64::try_from(x.tv_nsec).unwrap()
}

async fn four(start: u64, anchor: Option<[u8; 32]>) -> [u64; 10] {
    let mut result = [0u64; 10];
    result[0] = cpu() - start;
    let mut saved = anchor;
    for _ in 0..4 {
        let mut t = cpu();
        let mut tick = |slot: usize| {
            let next = cpu();
            result[slot] += next - t;
            t = next;
        };
        let temp = tempfile::tempdir().unwrap();
        let root = temp.path().canonicalize().unwrap();
        fs::set_permissions(&root, fs::Permissions::from_mode(0o700)).unwrap();
        let fleet = HeptaFleetRoot::parse(root.join("fleet")).unwrap();
        let layout = fleet.layout();
        let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap();
        let other = AgentId::parse("00000000-0000-4000-8000-000000000031").unwrap();
        let actor = layout.agent(&agent);
        let witness = layout.agent(&other);
        let home = actor.home_root();
        fs::create_dir_all(home).unwrap();
        fs::set_permissions(home, fs::Permissions::from_mode(0o700)).unwrap();
        let config =
            SqliteConfig::from_sqlite_home(AbsolutePathBuf::from_absolute_path(home).unwrap());
        blank::actor(home, actor.cognitive_root());
        blank::memory(witness.cognitive_root());
        tick(1);
        if anchor.is_none() {
            let evidence = HeptaEvidenceStore::open(&config).await.unwrap();
            let initial = evidence.authbus_replay_frontier_digest().await.unwrap();
            if let Some(prior) = saved.as_ref() {
                assert_eq!(prior, initial.as_array());
            }
            saved = Some(*initial.as_array());
            evidence.close().await;
        }
        tick(2);
        let base = CognitiveStore::open(&actor).await.unwrap();
        assert_eq!(base.owner_agent_id(), &agent);
        tick(3);
        let store = HeptaEvidenceStore::open(&config).await.unwrap();
        tick(4);
        let digest = store.authbus_replay_frontier_digest().await.unwrap();
        assert_eq!(saved.as_ref().unwrap(), digest.as_array());
        assert!(store.authbus_restore_checkpoint().await.unwrap().is_none());
        tick(5);
        let observer = CognitiveStore::open(&witness).await.unwrap();
        assert_eq!(observer.owner_agent_id(), &other);
        assert_ne!(observer.path(), base.path());
        tick(6);
        observer.close().await;
        base.close().await;
        store.close().await;
        tick(7);
        drop(temp);
        tick(8);
    }
    result[9] = cpu() - start;
    result
}

async fn emit_anchor() {
    use std::io::Write;

    let temp = tempfile::tempdir().unwrap();
    let home = temp.path().canonicalize().unwrap();
    fs::set_permissions(&home, fs::Permissions::from_mode(0o700)).unwrap();
    blank::actor(&home, &home.join("memory"));
    let config = SqliteConfig::from_sqlite_home(AbsolutePathBuf::from_absolute_path(home).unwrap());
    let store = HeptaEvidenceStore::open(&config).await.unwrap();
    assert!(store.authbus_restore_checkpoint().await.unwrap().is_none());
    let anchor = store.authbus_replay_frontier_digest().await.unwrap();
    store.close().await;
    assert_ne!(anchor.as_array(), &[0; 32]);
    std::io::stdout().lock().write_all(anchor.as_array()).unwrap();
}

async fn run() {
    let mode = std::env::args().nth(1).unwrap();
    let external = std::env::args().nth(2).unwrap() == "1";
    let start = cpu();
    if mode == "emit" {
        blank::run(async {
            blank::emit();
            if external {
                emit_anchor().await;
            }
        })
        .await;
        return;
    }
    let stats = blank::shared(mode.parse().unwrap(), external, start).await;
    println!("{stats:?}");
}

fn main() {
    tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .unwrap()
        .block_on(SqliteConfig::with_serial_evidence_pools(run()));
}
