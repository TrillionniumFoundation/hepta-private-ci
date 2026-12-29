use super::*;
use codex_protocol::models::PermissionProfile;
use pretty_assertions::assert_eq;

#[test]
fn path_pin_supports_identity_proof_without_opening_for_read() -> io::Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("file.txt");
    std::fs::write(&path, b"authorized")?;
    let mut original = pin_file(&path)?;
    let mut bytes = Vec::new();
    let error = std::io::Read::read_to_end(&mut original, &mut bytes)
        .expect_err("the initial path pin must not permit reads");
    file_identity(&original, Arc::new(MountNamespace::capture()?))?;
    assert_eq!(
        (
            error.raw_os_error(),
            bytes,
            stable_file_path(&original)?.into_path_buf()
        ),
        (Some(libc::EBADF), Vec::new(), std::fs::canonicalize(path)?)
    );
    Ok(())
}

#[tokio::test]
async fn kernel_probe_and_advertised_capability_support_the_real_bounded_read() -> io::Result<()> {
    assert!(
        available(),
        "Linux qualification requires the actual kernel probe to succeed"
    );
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("file.txt");
    std::fs::write(&path, b"authorized")?;
    let sandbox = FileSystemSandboxContext::from_permission_profile_with_cwd(
        PermissionProfile::read_only(),
        PathUri::from_host_native_path(directory.path())?,
    );
    let bytes = read_bounded_authorized(
        &PathUri::from_host_native_path(&path)?,
        &sandbox,
        /*max_bytes*/ 10,
    )
    .await?;
    assert_eq!(
        (
            crate::local_environment_info()
                .capabilities
                .stable_handle_authorized_read,
            bytes
        ),
        (true, b"authorized".to_vec())
    );
    Ok(())
}

#[test]
fn secure_reopen_rejects_namespace_and_mount_identity_mismatches() -> io::Result<()> {
    assert!(
        available(),
        "Linux qualification requires the actual kernel probe to succeed"
    );
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("file.txt");
    std::fs::write(&path, b"authorized")?;
    let original = File::open(&path)?;
    let identity = file_identity(&original, Arc::new(MountNamespace::capture()?))?;
    let physical = stable_file_path(&original)?;
    let mut wrong_mount = identity.clone();
    wrong_mount.mount = wrong_mount.mount.wrapping_add(/*rhs*/ 1);
    let mount_error = secure_reopen(physical.as_path(), &wrong_mount)
        .expect_err("a different mount cannot supply the authorized descriptor");

    let mut namespace = MountNamespace::capture()?;
    namespace.inode = namespace.inode.wrapping_add(/*rhs*/ 1);
    let wrong_namespace = UniqueFileIdentity {
        namespace: Arc::new(namespace),
        ..identity
    };
    let namespace_error = secure_reopen(physical.as_path(), &wrong_namespace)
        .expect_err("a different namespace cannot supply the authorized descriptor");
    assert_eq!(
        (mount_error.kind(), namespace_error.kind()),
        (
            io::ErrorKind::PermissionDenied,
            io::ErrorKind::PermissionDenied
        )
    );
    Ok(())
}

#[test]
fn secure_reopen_reads_only_the_same_regular_file_from_a_private_pin() -> io::Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("file.txt");
    std::fs::write(&path, b"authorized")?;
    let original = pin_file(&path)?;
    let identity = file_identity(&original, Arc::new(MountNamespace::capture()?))?;
    let physical = stable_file_path(&original)?;
    let mut readable = secure_reopen(physical.as_path(), &identity)?;
    let mut bytes = Vec::new();
    std::io::Read::read_to_end(&mut readable, &mut bytes)?;
    let actual = file_identity(&readable, Arc::clone(&identity.namespace))?;
    assert_eq!(
        (
            bytes,
            actual.device,
            actual.inode,
            actual.mount,
            stable_file_path(&readable)?
        ),
        (
            b"authorized".to_vec(),
            identity.device,
            identity.inode,
            identity.mount,
            physical
        )
    );
    Ok(())
}

pub(crate) async fn unique_file_identity(file: &tokio::fs::File) -> io::Result<UniqueFileIdentity> {
    let namespace = Arc::new(MountNamespace::capture()?);
    let file = file.try_clone().await?.into_std().await;
    file_identity(&file, namespace)
}

pub(crate) async fn secure_reopen_matching_identity(
    path: &Path,
    expected: UniqueFileIdentity,
) -> io::Result<tokio::fs::File> {
    let path = path.to_path_buf();
    let file = tokio::task::spawn_blocking(move || secure_reopen(&path, &expected))
        .await
        .map_err(|_| authorized_read_error(io::ErrorKind::PermissionDenied))??;
    Ok(tokio::fs::File::from_std(file))
}

#[tokio::test]
async fn live_file_name_with_deleted_suffix_supports_authorized_read() -> io::Result<()> {
    assert!(
        available(),
        "Linux qualification requires the actual kernel probe to succeed"
    );
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let path = root.join("file (deleted)");
    std::fs::write(&path, b"authorized")?;
    let original = pin_file(&path)?;
    let physical = stable_file_path(&original)?;
    let sandbox = FileSystemSandboxContext::from_permission_profile_with_cwd(
        PermissionProfile::read_only(),
        PathUri::from_host_native_path(&root)?,
    );
    let bytes = read_bounded_authorized(
        &PathUri::from_host_native_path(&path)?,
        &sandbox,
        /*max_bytes*/ 10,
    )
    .await?;
    assert_eq!(
        (
            physical.into_path_buf(),
            original.metadata()?.nlink(),
            bytes
        ),
        (path, 1, b"authorized".to_vec())
    );
    Ok(())
}

#[test]
fn unlinked_pin_is_rejected_despite_a_live_proc_spelling_decoy() -> io::Result<()> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let path = root.join("file");
    let decoy_path = root.join("file (deleted)");
    std::fs::write(&path, b"authorized")?;
    let original = pin_file(&path)?;
    std::fs::remove_file(&path)?;
    std::fs::write(&decoy_path, b"decoy")?;
    let fd = original.as_raw_fd();
    let proc_path = std::fs::read_link(format!("/proc/thread-self/fd/{fd}"))?;
    let error = stable_file_path(&original)
        .expect_err("a live path matching proc text must not authorize an unlinked descriptor");
    assert_eq!(
        (
            proc_path,
            original.metadata()?.nlink(),
            std::fs::read(&decoy_path)?,
            error.kind(),
            error.to_string(),
        ),
        (
            decoy_path,
            0,
            b"decoy".to_vec(),
            io::ErrorKind::PermissionDenied,
            "Permission denied".to_string(),
        )
    );
    Ok(())
}

#[test]
fn secure_reopen_rejects_unlink_and_same_name_replacement() -> io::Result<()> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let path = root.join("file (deleted)");
    std::fs::write(&path, b"authorized")?;
    let original = pin_file(&path)?;
    let identity = file_identity(&original, Arc::new(MountNamespace::capture()?))?;
    let physical = stable_file_path(&original)?;
    std::fs::remove_file(&path)?;
    let unlinked_error = stable_file_path(&original)
        .expect_err("an unlinked descriptor must not provide an authorized path");
    std::fs::write(&path, b"replacement")?;
    let replacement = pin_file(&path)?;
    let replaced_error = stable_file_path(&original)
        .expect_err("recreating the name must not restore the original descriptor's link");
    let reopen_error = secure_reopen(physical.as_path(), &identity)
        .expect_err("a new inode at the same name must not replace the authorized identity");
    assert_eq!(
        (
            original.metadata()?.nlink(),
            stable_file_path(&replacement)?.into_path_buf(),
            std::fs::read(&path)?,
            unlinked_error.kind(),
            replaced_error.kind(),
            reopen_error.kind(),
        ),
        (
            0,
            path,
            b"replacement".to_vec(),
            io::ErrorKind::PermissionDenied,
            io::ErrorKind::PermissionDenied,
            io::ErrorKind::PermissionDenied,
        )
    );
    Ok(())
}
