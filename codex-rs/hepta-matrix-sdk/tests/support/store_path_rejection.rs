use super::*;
use codex_hepta_matrix_sdk::MatrixSidecarConfigError;
use pretty_assertions::assert_eq;

#[cfg(unix)]
#[test]
fn sdk_store_directory_links_cannot_redirect_creation_or_permissions() -> TestResult {
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::fs::symlink;

    for component in ["matrix", "matrix-sdk-0.18", "state", "cache"] {
        let temp = TempDir::new()?;
        let owner = agent(FIRST_AGENT)?;
        let agent_layout = layout(&temp, &owner)?;
        let sdk_root = agent_layout.matrix_root().join("matrix-sdk-0.18");
        let blocked = match component {
            "matrix" => agent_layout.matrix_root().to_path_buf(),
            "matrix-sdk-0.18" => sdk_root,
            "state" | "cache" => sdk_root.join(component),
            _ => unreachable!(),
        };
        fs::create_dir_all(blocked.parent().ok_or("missing parent")?)?;
        let outside = temp.path().join("other-agent-store");
        fs::create_dir(&outside)?;
        fs::set_permissions(&outside, fs::Permissions::from_mode(/*mode*/ 0o755))?;
        fs::write(outside.join("sentinel"), b"other Agent state")?;
        symlink(&outside, &blocked)?;

        assert_eq!(
            MatrixSdkPaths::prepare(&agent_layout, &sidecar_config(&owner)?),
            Err(MatrixSidecarConfigError::Unavailable),
            "must reject linked {component} before creating or chmodding targets"
        );
        assert_eq!(
            (
                fs::read(outside.join("sentinel"))?,
                fs::read_dir(&outside)?.count(),
                fs::metadata(&outside)?.permissions().mode() & 0o777
            ),
            (b"other Agent state".to_vec(), 1, 0o755)
        );
    }
    Ok(())
}

#[cfg(unix)]
#[test]
fn sdk_database_and_journal_links_are_rejected_before_sqlite_open() -> TestResult {
    use std::os::unix::fs::symlink;

    for (directory, database) in [
        ("state", "matrix-sdk-state.sqlite3"),
        ("state", "matrix-sdk-crypto.sqlite3"),
        ("cache", "matrix-sdk-event-cache.sqlite3"),
    ] {
        for suffix in ["", "-wal", "-shm", "-journal"] {
            for hard_link in [false, true] {
                let temp = TempDir::new()?;
                let owner = agent(FIRST_AGENT)?;
                let agent_layout = layout(&temp, &owner)?;
                let config = sidecar_config(&owner)?;
                let paths = MatrixSdkPaths::prepare(&agent_layout, &config)?;
                let outside = temp.path().join("other-agent.sqlite3");
                fs::write(&outside, b"other Agent database")?;
                let blocked = paths
                    .root()
                    .join(directory)
                    .join(format!("{database}{suffix}"));
                if hard_link {
                    fs::hard_link(&outside, &blocked)?;
                } else {
                    symlink(&outside, &blocked)?;
                }
                assert_eq!(
                    MatrixSdkPaths::prepare(&agent_layout, &config),
                    Err(MatrixSidecarConfigError::Unavailable),
                    "linked database/journal must not enter SQLite"
                );
                assert_eq!(fs::read(&outside)?, b"other Agent database");
            }
        }
    }
    Ok(())
}
