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

async fn three(mode: u8, start: u64) -> [u64; 10] {
    let mut result = [0u64; 10];
    result[0] = cpu() - start;
    let mut saved = None;
    for phase in 0..3 {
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
        if mode < 2 || (mode == 2 && phase == 0) {
            let evidence = HeptaEvidenceStore::open(&config).await.unwrap();
            let initial = evidence.authbus_replay_frontier_digest().await.unwrap();
            if let Some(prior) = saved.as_ref() {
                assert_eq!(prior, &initial);
            }
            saved = Some(initial);
            evidence.close().await;
        }
        tick(2);
        let base = CognitiveStore::open(&actor).await.unwrap();
        assert_eq!(base.owner_agent_id(), &agent);
        tick(3);
        let store = HeptaEvidenceStore::open(&config).await.unwrap();
        tick(4);
        let digest = store.authbus_replay_frontier_digest().await.unwrap();
        if let Some(prior) = saved.as_ref() {
            assert_eq!(prior, &digest);
        }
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

async fn group(mode: u8) -> [u64; 10] {
    let mut sums = [0u64; 10];
    for _ in 0..16 {
        let start = cpu();
        let values = match mode {
            0 => blank::run(three(1, start)).await,
            1 => three(1, start).await,
            2 => three(2, start).await,
            3 => three(3, start).await,
            _ => unreachable!(),
        };
        for (sum, v) in sums.iter_mut().zip(values) {
            *sum += v;
        }
    }
    sums
}

async fn run() {
    for batch in 0..=8 {
        let mut modes = [0u8, 1, 2, 3];
        if batch > 0 {
            modes.rotate_left((batch - 1) % 4);
            if batch > 4 {
                modes.reverse();
            }
        }
        for mode in modes {
            let start = cpu();
            let stats = if mode == 0 {
                group(mode).await
            } else {
                blank::run(group(mode)).await
            };
            let total = cpu() - start;
            println!("{batch} {mode} {total} {stats:?}");
        }
    }
}

fn main() {
    tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .unwrap()
        .block_on(SqliteConfig::with_serial_evidence_pools(run()));
}
