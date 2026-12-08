use super::*;
use crate::runtime::test_support::unique_temp_dir;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use std::io::Write;
use std::os::unix::fs::DirBuilderExt;
use std::process::Command;
struct BootstrapRoot(PathBuf);

impl Drop for BootstrapRoot {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn private_home() -> (BootstrapRoot, SqliteConfig, PathBuf) {
    let root = unique_temp_dir();
    std::fs::DirBuilder::new()
        .mode(/*mode*/ 0o700)
        .create(&root)
        .expect("private bootstrap test root");
    let root = BootstrapRoot(root);
    let home = root.0.join("home");
    std::fs::DirBuilder::new()
        .mode(/*mode*/ 0o700)
        .create(&home)
        .expect("private test home");
    let home = home.canonicalize().expect("canonical test home");
    let config = SqliteConfig::from_sqlite_home(
        AbsolutePathBuf::from_absolute_path(&home).expect("absolute home"),
    );
    (root, config, home)
}

fn identity(path: &Path) -> (u64, u64, u32, u32, u64, u64) {
    let value = std::fs::symlink_metadata(path).expect("fixture metadata");
    (
        value.dev(),
        value.ino(),
        value.mode(),
        value.uid(),
        value.nlink(),
        value.len(),
    )
}

#[test]
fn fresh_bootstrap_is_private_and_existing_bytes_and_identity_are_preserved() {
    let (_root, config, home) = private_home();
    let path = home.join("authority.sqlite");
    config
        .prepare_private_bootstrap_database(&path)
        .expect("new private database");
    assert_eq!(identity(&path).2 & 0o7777, 0o600);
    std::fs::write(&path, b"existing main-file bytes").expect("existing bytes");
    let before = identity(&path);
    let bytes = std::fs::read(&path).expect("before bytes");
    config
        .prepare_private_bootstrap_database(&path)
        .expect("metadata-only existing file");
    assert_eq!(identity(&path), before);
    assert_eq!(std::fs::read(&path).expect("after bytes"), bytes);
}

#[test]
fn unsafe_existing_modes_links_and_fifo_are_rejected_without_normalization() {
    let (_root, config, home) = private_home();
    let target = home.join("retained");
    let mut file = create_bootstrap_file_at(
        &File::open(&home).expect("parent"),
        target.file_name().expect("name"),
    )
    .expect("exclusive target");
    file.write_all(b"retained target").expect("target bytes");
    file.sync_all().expect("target sync");
    drop(file);
    std::fs::set_permissions(&target, std::fs::Permissions::from_mode(/*mode*/ 0o644))
        .expect("deliberately unsafe fixture");
    let before = identity(&target);
    let bytes = std::fs::read(&target).expect("target bytes");
    assert_eq!(
        config.prepare_private_bootstrap_database(&target),
        Err(SqliteRecoveryError::Indeterminate),
    );
    assert_eq!(identity(&target), before);
    assert_eq!(std::fs::read(&target).expect("unchanged target"), bytes);

    std::fs::set_permissions(&target, std::fs::Permissions::from_mode(/*mode*/ 0o600))
        .expect("make only this owned fixture private");
    let symbolic = home.join("symbolic");
    std::os::unix::fs::symlink(&target, &symbolic).expect("fixture symlink");
    let linked = home.join("linked");
    std::fs::hard_link(&target, &linked).expect("fixture hard link");
    let linked_before = identity(&target);
    for path in [&symbolic, &linked] {
        assert_eq!(
            config.prepare_private_bootstrap_database(path),
            Err(SqliteRecoveryError::Indeterminate),
        );
        assert_eq!(identity(&target), linked_before);
        assert_eq!(
            std::fs::read(&target).expect("unchanged linked target"),
            bytes
        );
    }

    let fifo = home.join("fifo");
    let name = CString::new(fifo.as_os_str().as_bytes()).expect("fifo name");
    // SAFETY: the NUL-terminated owned-fixture path is valid; no FIFO is opened.
    assert_eq!(
        unsafe {
            libc::mkfifo(name.as_ptr(), /*mode*/ 0o600)
        },
        0
    );
    let fifo_before = identity(&fifo);
    assert_eq!(
        config.prepare_private_bootstrap_database(&fifo),
        Err(SqliteRecoveryError::Indeterminate),
    );
    assert_eq!(identity(&fifo), fifo_before);
}

#[test]
fn created_descriptor_rejects_same_bytes_symlink_hardlink_and_fifo_replacements() {
    enum Replacement {
        SameBytes,
        Symlink,
        Hardlink,
        Fifo,
    }
    for replacement in [
        Replacement::SameBytes,
        Replacement::Symlink,
        Replacement::Hardlink,
        Replacement::Fifo,
    ] {
        let (_root, _config, home) = private_home();
        let parent = RetainedObject::bind_parent(&home).expect("retained parent");
        let path = home.join("main.sqlite");
        let file =
            create_bootstrap_file_at(&parent.descriptor, path.file_name().expect("database name"))
                .expect("new descriptor");
        let parked = home.join("retained-new-inode");
        std::fs::rename(&path, &parked).expect("retain the first inode with one link");
        let target = home.join("substitution-target");
        let target_file =
            create_bootstrap_file_at(&parent.descriptor, target.file_name().expect("target name"))
                .expect("target");
        drop(target_file);
        match replacement {
            Replacement::SameBytes => {
                drop(
                    create_bootstrap_file_at(
                        &parent.descriptor,
                        path.file_name().expect("replacement name"),
                    )
                    .expect("same empty bytes in another inode"),
                );
            }
            Replacement::Symlink => {
                std::os::unix::fs::symlink(&target, &path).expect("replacement symlink");
            }
            Replacement::Hardlink => {
                std::fs::hard_link(&target, &path).expect("replacement hard link");
            }
            Replacement::Fifo => {
                let name = CString::new(path.as_os_str().as_bytes()).expect("fifo name");
                // SAFETY: this is the new path inside this test's private home.
                assert_eq!(
                    unsafe {
                        libc::mkfifo(name.as_ptr(), /*mode*/ 0o600)
                    },
                    0
                );
            }
        }
        let before = (identity(&path), identity(&target), identity(&parked));
        assert_eq!(
            initialize_created_bootstrap_file(&parent, &path, file),
            Err(SqliteRecoveryError::Indeterminate),
        );
        assert_eq!(
            (identity(&path), identity(&target), identity(&parked)),
            before,
        );
        assert!(
            std::fs::read(&target)
                .expect("target remains empty")
                .is_empty()
        );
        assert!(
            std::fs::read(&parked)
                .expect("created inode remains empty")
                .is_empty()
        );
    }
}

#[test]
fn creation_uses_retained_directory_and_rejects_replaced_parent_path() {
    let (root, _config, home) = private_home();
    let parent = RetainedObject::bind_parent(&home).expect("retained parent");
    validate_bootstrap_parent(&parent).expect("pre-creation parent");
    let moved = root.0.join("retained-home");
    std::fs::rename(&home, &moved).expect("replace directory after validation");
    std::fs::create_dir(&home).expect("replacement directory");
    std::fs::set_permissions(&home, std::fs::Permissions::from_mode(/*mode*/ 0o700))
        .expect("same private mode");
    let path = home.join("main.sqlite");
    let file = create_bootstrap_file_at(&parent.descriptor, path.file_name().expect("name"))
        .expect("create through retained parent");
    assert!(moved.join("main.sqlite").is_file());
    assert!(!path.exists());
    assert_eq!(
        validate_bootstrap_parent(&parent),
        Err(SqliteRecoveryError::Indeterminate),
    );
    assert_eq!(
        initialize_created_bootstrap_file(&parent, &path, file),
        Err(SqliteRecoveryError::Indeterminate),
    );
    assert!(!path.exists());
}

fn try_posix_write_lock(file: &File) -> std::io::Result<()> {
    // SAFETY: flock is an integer-only C record; zero initializes its reserved fields.
    let mut lock: libc::flock = unsafe { std::mem::zeroed() };
    lock.l_type = libc::F_WRLCK as _;
    lock.l_whence = libc::SEEK_SET as _;
    lock.l_start = 0;
    lock.l_len = 0;
    // SAFETY: the owned descriptor and initialized lock record remain valid.
    let result = unsafe { libc::fcntl(file.as_raw_fd(), libc::F_SETLK, &lock) };
    if result == 0 {
        Ok(())
    } else {
        Err(std::io::Error::last_os_error())
    }
}

#[test]
fn existing_bootstrap_preserves_posix_lock_against_an_independent_process() {
    const CHILD_PATH: &str = "HEPTA_SQLITE_BOOTSTRAP_LOCK_CHILD_PATH";
    const COMPLETED: &str = "hepta-bootstrap-posix-lock-child-verified";
    const CASE: &str = "sqlite_recovery::bootstrap::tests::existing_bootstrap_preserves_posix_lock_against_an_independent_process";
    if let Some(path) = std::env::var_os(CHILD_PATH) {
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW | libc::O_NONBLOCK)
            .open(PathBuf::from(path))
            .expect("existing parent-owned fixture");
        let error = try_posix_write_lock(&file).expect_err("parent POSIX lock must remain held");
        assert!(
            error.raw_os_error() == Some(libc::EAGAIN)
                || error.raw_os_error() == Some(libc::EACCES),
            "unexpected lock error: {error}",
        );
        println!("{COMPLETED}");
        return;
    }
    let (_root, config, home) = private_home();
    let path = home.join("main.sqlite");
    config
        .prepare_private_bootstrap_database(&path)
        .expect("private initial inode");
    let held = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&path)
        .expect("parent descriptor");
    try_posix_write_lock(&held).expect("parent lock");
    config
        .prepare_private_bootstrap_database(&path)
        .expect("existing metadata-only bootstrap");
    let output = Command::new(std::env::current_exe().expect("test executable"))
        .args(["--exact", CASE, "--nocapture"])
        .env(CHILD_PATH, &path)
        .output()
        .expect("independent lock contender");
    assert!(
        output.status.success(),
        "child failed: stdout={} stderr={}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr),
    );
    assert!(
        String::from_utf8_lossy(&output.stdout).contains(COMPLETED),
        "exact child test was not executed",
    );
    drop(held);
}

#[test]
fn restrictive_umask_only_normalizes_the_exclusively_created_descriptor() {
    const CHILD_HOME: &str = "HEPTA_SQLITE_BOOTSTRAP_MASK_CHILD_HOME";
    const COMPLETED: &str = "hepta-bootstrap-restrictive-mask-child-verified";
    const CASE: &str = "sqlite_recovery::bootstrap::tests::restrictive_umask_only_normalizes_the_exclusively_created_descriptor";
    if let Some(home) = std::env::var_os(CHILD_HOME) {
        let home = PathBuf::from(home);
        let config = SqliteConfig::from_sqlite_home(
            AbsolutePathBuf::from_absolute_path(&home).expect("absolute existing private home"),
        );
        let parent = RetainedObject::bind_parent(&home).expect("private pre-existing parent");
        let probe = home.join("mask-probe");
        let file =
            create_bootstrap_file_at(&parent.descriptor, probe.file_name().expect("probe name"))
                .expect("mode-zero descriptor under child umask");
        assert_eq!(file.metadata().expect("masked mode").mode() & 0o7777, 0);
        initialize_created_bootstrap_file(&parent, &probe, file)
            .expect("only the exclusive created descriptor is normalized");
        assert_eq!(identity(&probe).2 & 0o7777, 0o600);
        let database = home.join("main.sqlite");
        config
            .prepare_private_bootstrap_database(&database)
            .expect("public fresh bootstrap under restrictive umask");
        assert_eq!(identity(&database).2 & 0o7777, 0o600);
        let before = identity(&database);
        config
            .prepare_private_bootstrap_database(&database)
            .expect("existing private database is metadata-only");
        assert_eq!(identity(&database), before);
        println!("{COMPLETED}");
        return;
    }
    let (_root, _config, home) = private_home();
    // The fixed script changes only this owned child process's umask. The
    // executable and its arguments are separate, quoted argv values.
    let output = Command::new("/bin/sh")
        .args([
            "-c",
            "umask 777 || exit; exec \"$@\"",
            "sqlite-bootstrap-restrictive-mask",
        ])
        .arg(std::env::current_exe().expect("test executable"))
        .args(["--exact", CASE, "--nocapture"])
        .env(CHILD_HOME, &home)
        .output()
        .expect("restrictive-mask child");
    assert!(
        output.status.success(),
        "child failed: stdout={} stderr={}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr),
    );
    assert!(
        String::from_utf8_lossy(&output.stdout).contains(COMPLETED),
        "exact child test was not executed",
    );
}
