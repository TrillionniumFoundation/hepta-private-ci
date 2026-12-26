use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_paths::HeptaFleetRoot;
use tempfile::TempDir;

use crate::CognitiveScope;
use crate::LedgerSourceKind;
use crate::MemoryLifecycleState;
use crate::MemoryRevisionDraft;
use crate::MemoryVerification;
use crate::SourceDraft;

pub(crate) fn agent_id(suffix: u8) -> AgentId {
    AgentId::parse(format!("00000000-0000-4000-8000-{suffix:012x}")).expect("valid agent id")
}

pub(crate) fn workspace(value: &str) -> Sha256Digest {
    Sha256Digest::for_bytes(value.as_bytes())
}

// Establish only the host-owned fleet parent. CognitiveStore still creates
// its own per-agent directory and database through the public open path.
#[cfg(windows)]
pub(crate) fn prepare_private_fleet_root(path: &std::path::Path) -> std::io::Result<()> {
    let _directory = codex_utils_path::open_private_state_directory(path)?;
    Ok(())
}

pub(crate) fn layout(temp: &TempDir, agent_id: &AgentId) -> codex_hepta_paths::HeptaAgentLayout {
    let fleet = temp.path().join("fleet");
    #[cfg(not(windows))]
    std::fs::create_dir_all(&fleet).expect("create fleet root");
    #[cfg(windows)]
    prepare_private_fleet_root(&fleet).expect("create fleet root");
    let fleet = fleet.canonicalize().expect("canonical fleet root");
    HeptaFleetRoot::parse(fleet)
        .expect("fleet root")
        .layout()
        .agent(agent_id)
}

pub(crate) fn source(scope: CognitiveScope, event_key: &str, content: &str) -> SourceDraft {
    SourceDraft {
        scope,
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: event_key.to_string(),
        content: content.as_bytes().to_vec(),
        observed_at_unix_seconds: 100,
    }
}

pub(crate) fn memory_revision(
    scope: CognitiveScope,
    content: &str,
    citation: crate::SourceRevisionId,
) -> MemoryRevisionDraft {
    MemoryRevisionDraft {
        scope,
        content: content.to_string(),
        verification: MemoryVerification::Verified,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: 100,
        valid_to_unix_seconds: None,
        citations: vec![citation],
    }
}

tokio::task_local! {
    // Test-only time is local to the scoped future, not the process or thread.
    static LEASE_TEST_UNIX_SECONDS: std::cell::Cell<u64>;
}

pub(crate) fn lease_test_unix_seconds() -> Option<u64> {
    LEASE_TEST_UNIX_SECONDS.try_with(std::cell::Cell::get).ok()
}

pub(crate) async fn with_lease_test_unix_seconds<T>(
    seconds: u64,
    future: impl std::future::Future<Output = T>,
) -> T {
    LEASE_TEST_UNIX_SECONDS
        .scope(std::cell::Cell::new(seconds), future)
        .await
}

pub(crate) fn advance_lease_test_unix_seconds_to(seconds: u64) {
    LEASE_TEST_UNIX_SECONDS.with(|current| {
        assert!(
            seconds >= current.get(),
            "test lease clock must not move backwards"
        );
        current.set(seconds);
    });
}

#[tokio::test]
async fn lease_test_clock_is_scoped_restored_and_not_inherited_by_spawn() {
    assert_eq!(lease_test_unix_seconds(), None);
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        assert_eq!(lease_test_unix_seconds(), Some(100));
        assert_eq!(
            tokio::spawn(async { lease_test_unix_seconds() })
                .await
                .expect("independent task joins"),
            None
        );
        with_lease_test_unix_seconds(/*seconds*/ 200, async {
            assert_eq!(lease_test_unix_seconds(), Some(200));
        })
        .await;
        assert_eq!(lease_test_unix_seconds(), Some(100));
        advance_lease_test_unix_seconds_to(/*seconds*/ 102);
        assert_eq!(lease_test_unix_seconds(), Some(102));
    })
    .await;
    assert_eq!(lease_test_unix_seconds(), None);
}
