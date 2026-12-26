use super::canonical_path_without_redirection;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::canonical_workspace_binding;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::source;
use codex_hepta_paths::HeptaFleetRoot;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

#[tokio::test]
async fn native_and_os_canonical_roots_share_store_identity_and_source_replay() {
    let temp = TempDir::new().expect("temporary directory");
    let native = AbsolutePathBuf::from_absolute_path(temp.path())
        .expect("absolute temporary directory")
        .canonicalize()
        .expect("native canonical directory")
        .join("fleet")
        .into_path_buf();
    #[cfg(not(windows))]
    std::fs::create_dir(&native).expect("create fleet");
    #[cfg(windows)]
    let _private_fleet =
        codex_utils_path::create_private_state_directory(&native).expect("create fleet");
    let canonical = native.canonicalize().expect("OS canonical fleet");
    #[cfg(windows)]
    assert_ne!(native, canonical, "exercise ordinary and verbatim prefixes");
    assert_eq!(
        canonical_workspace_binding(&native).expect("native workspace identity"),
        Some(canonical.clone())
    );
    assert_eq!(
        canonical_workspace_binding(&canonical).expect("canonical workspace identity"),
        Some(canonical.clone())
    );
    let owner = agent_id(/*suffix*/ 230);
    let first = CognitiveStore::open(
        &HeptaFleetRoot::parse(&native)
            .expect("native root")
            .layout()
            .agent(&owner),
    )
    .await
    .expect("open native root");
    let second = CognitiveStore::open(
        &HeptaFleetRoot::parse(&canonical)
            .expect("OS root")
            .layout()
            .agent(&owner),
    )
    .await
    .expect("open OS canonical root");
    assert_eq!(first.path(), second.path());
    assert!(first.is_same_local_store(&second));
    assert_eq!(
        first.path(),
        first.path().canonicalize().expect("canonical database")
    );
    assert_eq!(
        canonical_workspace_binding(first.path()).expect("database is not a workspace"),
        None
    );
    let access = CognitiveAccess::agent_private(owner);
    let draft = source(CognitiveScope::AgentPrivate, "namespace-replay", "one fact");
    let receipt = first
        .append_source(&access, &draft)
        .await
        .expect("append source");
    assert_eq!(
        second
            .append_source(&access, &draft)
            .await
            .expect("replay source"),
        receipt
    );
}

#[cfg(unix)]
#[tokio::test]
async fn symlinked_fleet_and_database_are_rejected() {
    let temp = TempDir::new().expect("temporary directory");
    let root = temp.path().canonicalize().expect("canonical root");
    let real = root.join("real");
    let alias = root.join("alias");
    std::fs::create_dir(&real).expect("real fleet");
    std::os::unix::fs::symlink(&real, &alias).expect("fleet symlink");
    assert_eq!(
        canonical_path_without_redirection(&alias).expect("inspect alias"),
        None
    );
    assert_eq!(
        canonical_workspace_binding(&alias).expect("inspect workspace alias"),
        None
    );
    let layout = HeptaFleetRoot::parse(&alias)
        .expect("absolute alias")
        .layout()
        .agent(&agent_id(/*suffix*/ 231));
    assert!(matches!(
        CognitiveStore::open(&layout).await,
        Err(crate::CognitiveStoreError::Invalid(_))
    ));
    assert!(!layout.cognitive_root().join("cognitive_1.sqlite3").exists());

    let database = real.join("data.sqlite3");
    let database_alias = real.join("alias.sqlite3");
    std::fs::write(&database, b"unchanged").expect("seed file");
    std::os::unix::fs::symlink(&database, &database_alias).expect("file symlink");
    assert_eq!(
        canonical_path_without_redirection(&database_alias).expect("inspect file alias"),
        None
    );
    assert_eq!(std::fs::read(database).expect("read source"), b"unchanged");
}

#[cfg(windows)]
#[tokio::test]
async fn junction_and_its_descendants_are_rejected() {
    let temp = TempDir::new().expect("temporary directory");
    let real = temp.path().join("real");
    let alias = temp.path().join("alias");
    std::fs::create_dir(&real).expect("real fleet");
    std::fs::write(real.join("retained"), b"unchanged").expect("seed file");
    // Directory junctions exercise reparse rejection without requiring the
    // optional Windows symbolic-link privilege or Developer Mode.
    let output = std::process::Command::new("cmd.exe")
        .args(["/d", "/c", "mklink", "/J"])
        .arg(&alias)
        .arg(&real)
        .output()
        .expect("create junction");
    assert!(
        output.status.success(),
        "junction creation failed: {output:?}"
    );
    for path in [&alias, &alias.join("retained")] {
        assert_eq!(
            canonical_path_without_redirection(path).expect("inspect junction"),
            None
        );
        assert_eq!(
            canonical_workspace_binding(path).expect("inspect workspace junction"),
            None
        );
    }
    let layout = HeptaFleetRoot::parse(&alias)
        .expect("absolute alias")
        .layout()
        .agent(&agent_id(/*suffix*/ 231));
    assert!(matches!(
        CognitiveStore::open(&layout).await,
        Err(crate::CognitiveStoreError::Invalid(_))
    ));
    assert!(!layout.cognitive_root().join("cognitive_1.sqlite3").exists());
    assert_eq!(
        std::fs::read(real.join("retained")).expect("read source"),
        b"unchanged"
    );
    std::fs::remove_dir(alias).expect("remove junction");
}

#[cfg(windows)]
#[tokio::test]
async fn windows_native_temp_and_case_aliases_share_store_identity_and_source_replay() {
    let temp = TempDir::new().expect("temporary directory");
    // Keep the actual native TEMP spelling, including any 8.3 ancestor. The
    // existing canonical-root control deliberately normalizes it first.
    let native = temp.path().join("MiXeD-Fleet-Identity");
    let _private_fleet =
        codex_utils_path::create_private_state_directory(&native).expect("native fleet");
    let case_alias = temp.path().join("mixed-fleet-identity");
    let canonical = native.canonicalize().expect("actual canonical fleet");
    eprintln!("native={native:?} case_alias={case_alias:?} canonical={canonical:?}");
    for path in [&native, &case_alias, &canonical] {
        assert_eq!(
            canonical_path_without_redirection(path).expect("actual object identity"),
            Some(canonical.clone())
        );
    }
    let owner = agent_id(/*suffix*/ 232);
    let first = CognitiveStore::open(
        &HeptaFleetRoot::parse(&native)
            .expect("native root")
            .layout()
            .agent(&owner),
    )
    .await
    .expect("open native root");
    let second = CognitiveStore::open(
        &HeptaFleetRoot::parse(&case_alias)
            .expect("case alias")
            .layout()
            .agent(&owner),
    )
    .await
    .expect("open same actual root");
    assert_eq!(first.path(), second.path());
    assert!(first.is_same_local_store(&second));
    let access = CognitiveAccess::agent_private(owner);
    let draft = source(
        CognitiveScope::AgentPrivate,
        "native-alias-replay",
        "one fact",
    );
    let receipt = first.append_source(&access, &draft).await.expect("append");
    assert_eq!(
        second.append_source(&access, &draft).await.expect("replay"),
        receipt
    );
}

#[cfg(windows)]
#[test]
fn windows_recovery_root_normalizes_only_the_namespace_spelling() {
    let temp = TempDir::new().expect("temporary directory");
    let native = AbsolutePathBuf::from_absolute_path(temp.path())
        .expect("absolute temporary directory")
        .canonicalize()
        .expect("reviewed native directory")
        .into_path_buf();
    let os_canonical = canonical_path_without_redirection(&native)
        .expect("identity and reparse checks")
        .expect("real directory, not a redirection");
    assert_ne!(
        native, os_canonical,
        "verify Windows verbatim prefix exercise"
    );
    let normalized = AbsolutePathBuf::try_from(os_canonical.clone())
        .expect("AbsolutePathBuf Windows spelling")
        .to_path_buf();
    assert_eq!(normalized, native);
    assert_eq!(
        canonical_path_without_redirection(&normalized).expect("repeat identity check"),
        Some(os_canonical)
    );
}
