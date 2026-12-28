use super::*;
use pretty_assertions::assert_eq;
use std::os::unix::fs::FileTypeExt;
use std::process::Command;
use tempfile::TempDir;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

const ROLE_GID: u32 = 60001;

fn root_directory() -> TestResult<TempDir> {
    // SAFETY: geteuid only observes this fixture process's actual identity.
    assert_eq!(unsafe { libc::geteuid() }, 0);
    let parent = std::env::var_os("HEPTA_SOCKET_TEST_ROOT")
        .ok_or("explicit Root-owned, non-shared traversable test parent")?;
    let directory = tempfile::Builder::new()
        .prefix("hepta-g2-socket-")
        .tempdir_in(parent)?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o755))?;
    Ok(directory)
}

fn pending(directory: &Path) -> TestResult<(UnixListener, SocketName)> {
    let path = directory.join(".control.sock.pending");
    let listener = UnixListener::bind(&path)?;
    owner_socket(&path, ROLE_GID)?;
    let directory = File::open(directory)?;
    let name = CString::new(".control.sock.pending")?;
    let metadata = metadata_at(&directory, &name)?;
    let name = SocketName {
        directory,
        name,
        device: metadata.st_dev,
        inode: metadata.st_ino,
    };
    Ok((listener, name))
}

#[test]
#[ignore = "requires Root to exercise the actual native socket owner"]
fn configured_inode_is_published_and_accepts_the_dedicated_role() -> TestResult {
    let directory = root_directory()?;
    let path = directory.path().join("control.sock");
    let listener = listener(&path, ROLE_GID)?;
    let metadata = std::fs::symlink_metadata(&path)?;
    assert_eq!(
        (
            metadata.dev(),
            metadata.ino(),
            metadata.uid(),
            metadata.gid(),
            metadata.mode() & 0o7777,
            metadata.file_type().is_socket()
        ),
        (
            listener._name.device,
            listener._name.inode,
            0,
            ROLE_GID,
            0o660,
            true
        )
    );
    assert_eq!(
        std::fs::symlink_metadata(directory.path().join(".control.sock.pending"))
            .err()
            .ok_or("the operation unexpectedly succeeded")?
            .kind(),
        io::ErrorKind::NotFound
    );
    let status = Command::new("/usr/bin/setpriv")
        .args([
            "--reuid=60001",
            "--regid=60001",
            "--clear-groups",
            "--no-new-privs",
            "--inh-caps=-all",
            "--ambient-caps=-all",
            "--bounding-set=-all",
            "/usr/bin/python3",
            "-I",
            "-c",
            "import os,socket,sys; assert os.getresuid()==(60001,60001,60001) and os.getresgid()==(60001,60001,60001) and os.getgroups()==[]; s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM); s.settimeout(2); s.connect(sys.argv[1])",
        ])
        .arg(&path)
        .env_clear()
        .env("PATH", "/usr/bin:/bin")
        .current_dir("/")
        .status()
        ?;
    assert!(status.success());
    let (_stream, _) = listener.accept()?;
    drop(listener);
    assert_eq!(
        std::fs::symlink_metadata(path)
            .err()
            .ok_or("the operation unexpectedly succeeded")?
            .kind(),
        io::ErrorKind::NotFound
    );
    Ok(())
}

#[test]
#[ignore = "requires Root to exercise the actual native socket owner"]
fn pending_collision_is_preserved_without_publishing() -> TestResult {
    let directory = root_directory()?;
    let path = directory.path().join("control.sock");
    let pending = directory.path().join(".control.sock.pending");
    std::fs::write(&pending, b"foreign pending")?;
    let before = std::fs::symlink_metadata(&pending)?;
    let error = listener(&path, ROLE_GID)
        .err()
        .ok_or("the operation unexpectedly succeeded")?;
    assert_eq!(error.raw_os_error(), Some(libc::EADDRINUSE));
    let after = std::fs::symlink_metadata(&pending)?;
    assert_eq!((after.dev(), after.ino()), (before.dev(), before.ino()));
    assert_eq!(std::fs::read(pending)?, b"foreign pending");
    assert_eq!(
        std::fs::symlink_metadata(path)
            .err()
            .ok_or("the operation unexpectedly succeeded")?
            .kind(),
        io::ErrorKind::NotFound
    );
    Ok(())
}

#[test]
#[ignore = "requires Root to exercise the actual native socket owner"]
fn existing_final_is_not_replaced_and_own_pending_is_removed() -> TestResult {
    let directory = root_directory()?;
    let path = directory.path().join("control.sock");
    std::fs::write(&path, b"foreign final")?;
    let before = std::fs::symlink_metadata(&path)?;
    let error = listener(&path, ROLE_GID)
        .err()
        .ok_or("the operation unexpectedly succeeded")?;
    assert_eq!(error.raw_os_error(), Some(libc::EEXIST));
    let after = std::fs::symlink_metadata(&path)?;
    assert_eq!((after.dev(), after.ino()), (before.dev(), before.ino()));
    assert_eq!(std::fs::read(path)?, b"foreign final");
    assert_eq!(
        std::fs::symlink_metadata(directory.path().join(".control.sock.pending"))
            .err()
            .ok_or("the operation unexpectedly succeeded")?
            .kind(),
        io::ErrorKind::NotFound
    );
    Ok(())
}

#[test]
#[ignore = "requires Root to exercise the actual native socket owner"]
fn final_replacement_inode_survives_listener_drop() -> TestResult {
    let directory = root_directory()?;
    let path = directory.path().join("control.sock");
    let listener = listener(&path, ROLE_GID)?;
    std::fs::remove_file(&path)?;
    std::fs::write(&path, b"replacement final")?;
    let replacement = std::fs::symlink_metadata(&path)?;
    assert_ne!(replacement.ino(), listener._name.inode);
    drop(listener);
    let retained = std::fs::symlink_metadata(&path)?;
    assert_eq!(
        (retained.dev(), retained.ino()),
        (replacement.dev(), replacement.ino())
    );
    assert_eq!(std::fs::read(path)?, b"replacement final");
    Ok(())
}

#[test]
#[ignore = "requires Root to exercise the actual native socket owner"]
fn pending_replacement_inode_survives_failed_publication_cleanup() -> TestResult {
    let directory = root_directory()?;
    let (_listener, name) = pending(directory.path())?;
    let path = directory.path().join(".control.sock.pending");
    std::fs::remove_file(&path)?;
    std::fs::write(&path, b"replacement pending")?;
    assert_ne!(std::fs::symlink_metadata(&path)?.ino(), name.inode);
    assert!(
        name.publish(CString::new("control.sock")?, ROLE_GID)
            .is_err()
    );
    assert_eq!(std::fs::read(path)?, b"replacement pending");
    assert_eq!(
        std::fs::symlink_metadata(directory.path().join("control.sock"))
            .err()
            .ok_or("the operation unexpectedly succeeded")?
            .kind(),
        io::ErrorKind::NotFound
    );
    Ok(())
}

#[test]
#[ignore = "requires Root to exercise the actual native socket owner"]
fn preexisting_same_inode_alias_is_rejected_without_removing_final() -> TestResult {
    let directory = root_directory()?;
    let (_listener, name) = pending(directory.path())?;
    let source = directory.path().join(".control.sock.pending");
    let final_path = directory.path().join("control.sock");
    std::fs::hard_link(&source, &final_path)?;
    let identity = (name.device, name.inode);
    assert!(
        name.publish(CString::new("control.sock")?, ROLE_GID)
            .is_err()
    );
    let final_metadata = std::fs::symlink_metadata(final_path)?;
    assert_eq!((final_metadata.dev(), final_metadata.ino()), identity);
    assert_eq!(
        std::fs::symlink_metadata(source)
            .err()
            .ok_or("the operation unexpectedly succeeded")?
            .kind(),
        io::ErrorKind::NotFound
    );
    Ok(())
}
