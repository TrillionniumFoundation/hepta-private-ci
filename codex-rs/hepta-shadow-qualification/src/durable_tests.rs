#[cfg(unix)]
#[test]
fn rejects_group_or_other_runtime_permissions() -> Result<(), crate::QualificationError> {
    use std::os::unix::fs::PermissionsExt;

    let temp = tempfile::tempdir()?;
    let root = temp.path().join("runtime");
    super::durable::create_private_directory(&root)?;
    let artifact = root.join("artifact.json");
    super::durable::write_private_new(&artifact, b"{}")?;
    super::durable::verify_private_tree(&root)?;
    std::fs::set_permissions(&artifact, std::fs::Permissions::from_mode(0o644))?;
    assert!(super::durable::verify_private_tree(&root).is_err());
    Ok(())
}

#[cfg(windows)]
mod windows_directory_sync_tests {
    use crate::QualificationError;
    use crate::durable::read_private_bounded;
    use crate::durable::sync_directory;
    use crate::durable::write_private_new;
    use pretty_assertions::assert_eq;

    #[test]
    fn directory_flush_persists_a_private_artifact() -> Result<(), QualificationError> {
        let root = tempfile::tempdir()?;
        sync_directory(root.path())?;
        let artifact = root.path().join("evidence.json");
        write_private_new(&artifact, b"{}")?;
        assert_eq!(read_private_bounded(&artifact, /*max_bytes*/ 2)?, b"{}");
        Ok(())
    }

    #[test]
    fn directory_flush_rejects_a_regular_file() -> Result<(), QualificationError> {
        let root = tempfile::tempdir()?;
        let artifact = root.path().join("evidence.json");
        std::fs::write(&artifact, b"{}")?;
        assert!(sync_directory(&artifact).is_err());
        Ok(())
    }
}
