use super::*;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

fn workspace_roots_for(root: &Path) -> Vec<AbsolutePathBuf> {
    vec![AbsolutePathBuf::from_absolute_path(root).expect("absolute workspace root")]
}

#[test]
fn legacy_spawn_refusal_keeps_environment_unchanged() {
    let codex_home = TempDir::new().expect("tempdir");
    let cwd = TempDir::new().expect("tempdir");
    let mut env_map = HashMap::new();
    let workspace_roots = workspace_roots_for(cwd.path());

    let result = prepare_legacy_spawn_context(
        &PermissionProfile::workspace_write(),
        workspace_roots.as_slice(),
        codex_home.path(),
        cwd.path(),
        &mut env_map,
        &["cmd.exe".to_string()],
        SpawnPrepOptions {
            inherit_path: true,
            add_git_safe_directory: false,
        },
    );
    crate::legacy_admission_tests::assert_unavailable(result);
    assert!(env_map.is_empty());
    assert_eq!(
        std::fs::read_dir(codex_home.path())
            .expect("read home")
            .count(),
        0
    );
}
