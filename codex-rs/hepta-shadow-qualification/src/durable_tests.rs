use pretty_assertions::assert_eq;

#[test]
fn writes_are_readable_after_directory_sync_without_overwriting()
-> Result<(), crate::QualificationError> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().join("runtime");
    super::durable::create_private_directory(&root)?;
    let path = root.join("artifact.json");
    super::durable::write_private_new(&path, b"original")?;
    assert_eq!(
        super::durable::read_private_bounded(&path, /*max_bytes*/ 64)?,
        b"original"
    );
    assert!(super::durable::write_private_new(&path, b"must not overwrite").is_err());
    assert_eq!(
        super::durable::read_private_bounded(&path, /*max_bytes*/ 64)?,
        b"original"
    );
    Ok(())
}

#[test]
fn missing_directory_sync_rejects_without_creating_state() -> Result<(), crate::QualificationError>
{
    let temporary = tempfile::tempdir()?;
    let path = temporary.path().join("absent");
    assert!(
        matches!(super::durable::sync_directory(&path), Err(crate::QualificationError::Io(error)) if error.kind() == std::io::ErrorKind::NotFound)
    );
    assert!(!path.exists());
    assert_eq!(std::fs::read_dir(temporary.path())?.count(), 0);
    Ok(())
}

#[cfg(windows)]
#[test]
fn directory_sharing_failure_is_not_reported_as_success() -> Result<(), crate::QualificationError> {
    use std::os::windows::fs::OpenOptionsExt;

    let temporary = tempfile::tempdir()?;
    let blocker = std::fs::OpenOptions::new()
        .read(true)
        .share_mode(/*share_mode*/ 0)
        .custom_flags(/*flags*/ 0x0200_0000)
        .open(temporary.path())?;
    assert!(matches!(
        super::durable::sync_directory(temporary.path()),
        Err(crate::QualificationError::Io(_))
    ));
    drop(blocker);
    super::durable::sync_directory(temporary.path())?;
    Ok(())
}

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
        let private = root.path().join("private");
        crate::durable::create_private_directory(&private)?;
        let artifact = private.join("evidence.json");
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

#[test]
fn synchronizes_new_file_and_directory_without_replacing_existing_bytes()
-> Result<(), crate::QualificationError> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().join("runtime");
    super::durable::create_private_directory(&root)?;
    super::durable::sync_directory(temp.path())?;
    let artifact = root.join("artifact.json");
    super::durable::write_private_new(&artifact, b"original")?;
    assert!(super::durable::write_private_new(&artifact, b"replacement").is_err());
    super::durable::sync_directory(&root)?;
    assert_eq!(std::fs::read(&artifact)?, b"original");
    assert!(super::durable::sync_directory(&root.join("missing")).is_err());
    Ok(())
}

#[cfg(windows)]
#[test]
fn windows_directory_flush_uses_write_access_and_propagates_sharing_failure()
-> Result<(), crate::QualificationError> {
    use std::fs::OpenOptions;
    use std::os::windows::fs::OpenOptionsExt;

    use windows_sys::Win32::Foundation::ERROR_ACCESS_DENIED;
    use windows_sys::Win32::Foundation::ERROR_SHARING_VIOLATION;
    use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_BACKUP_SEMANTICS;
    use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;

    let temp = tempfile::tempdir()?;
    let read_only = OpenOptions::new()
        .read(true)
        .custom_flags(FILE_FLAG_BACKUP_SEMANTICS)
        .open(temp.path())?;
    let Err(error) = read_only.sync_all() else {
        panic!("read-only flush must fail")
    };
    assert_eq!(error.raw_os_error(), Some(ERROR_ACCESS_DENIED as i32));
    super::durable::sync_directory(temp.path())?;
    drop(read_only);
    let held = OpenOptions::new()
        .read(true)
        .share_mode(FILE_SHARE_READ)
        .custom_flags(FILE_FLAG_BACKUP_SEMANTICS)
        .open(temp.path())?;
    let Err(crate::QualificationError::Io(error)) = super::durable::sync_directory(temp.path())
    else {
        panic!("sharing error must preserve the original IO failure")
    };
    assert_eq!(error.raw_os_error(), Some(ERROR_SHARING_VIOLATION as i32));
    drop(held);
    super::durable::sync_directory(temp.path())?;
    let file = temp.path().join("not-a-directory");
    std::fs::write(&file, b"untouched")?;
    assert!(super::durable::sync_directory(&file).is_err());
    assert_eq!(std::fs::read(file)?, b"untouched");
    Ok(())
}

#[cfg(windows)]
#[test]
fn windows_directory_sync_refuses_a_real_junction() -> Result<(), crate::QualificationError> {
    let temp = tempfile::tempdir()?;
    let target = temp.path().join("target");
    super::durable::create_private_directory(&target)?;
    let junction = temp.path().join("junction");
    let output = std::process::Command::new("cmd.exe")
        .args(["/D", "/C", "mklink", "/J"])
        .arg(&junction)
        .arg(&target)
        .output()?;
    assert!(
        output.status.success(),
        "junction creation failed: {output:?}"
    );
    assert!(super::durable::sync_directory(&junction).is_err());
    super::durable::sync_directory(&target)?;
    std::fs::remove_dir(junction)?;
    Ok(())
}
