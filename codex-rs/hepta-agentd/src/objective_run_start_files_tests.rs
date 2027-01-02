use std::fs;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::fs::symlink;
use std::path::PathBuf;

use pretty_assertions::assert_eq;

use super::RUN_START_DIRECTORY;
use super::RUN_START_FILE;
use super::open;

fn private_home() -> std::io::Result<(tempfile::TempDir, PathBuf)> {
    let temporary = tempfile::tempdir()?;
    let home = temporary.path().canonicalize()?.join("home");
    fs::create_dir(&home)?;
    fs::set_permissions(&home, fs::Permissions::from_mode(/*mode*/ 0o700))?;
    Ok((temporary, home))
}

#[test]
fn directory_symlink_is_rejected_before_target_chmod() -> anyhow::Result<()> {
    let (_temporary, home) = private_home()?;
    let outside = home
        .parent()
        .ok_or_else(|| anyhow::anyhow!("home parent"))?
        .join("outside");
    fs::create_dir(&outside)?;
    fs::set_permissions(&outside, fs::Permissions::from_mode(/*mode*/ 0o750))?;
    symlink(&outside, home.join(RUN_START_DIRECTORY))?;

    assert!(open(&home).is_err());
    assert_eq!(fs::metadata(&outside)?.permissions().mode() & 0o777, 0o750);
    assert!(!outside.join(RUN_START_FILE).exists());
    Ok(())
}

#[test]
fn regular_file_cannot_become_the_run_start_directory() -> anyhow::Result<()> {
    let (_temporary, home) = private_home()?;
    let root = home.join(RUN_START_DIRECTORY);
    fs::write(&root, b"preserved")?;
    fs::set_permissions(&root, fs::Permissions::from_mode(/*mode*/ 0o640))?;

    assert!(open(&home).is_err());
    assert_eq!(fs::read(&root)?, b"preserved");
    assert_eq!(fs::metadata(&root)?.permissions().mode() & 0o777, 0o640);
    Ok(())
}

#[test]
fn journal_symlinks_are_rejected_without_touching_targets() -> anyhow::Result<()> {
    for dangling in [false, true] {
        let (_temporary, home) = private_home()?;
        let root = home.join(RUN_START_DIRECTORY);
        fs::create_dir(&root)?;
        let outside = home
            .parent()
            .ok_or_else(|| anyhow::anyhow!("home parent"))?
            .join("outside.bin");
        if !dangling {
            fs::write(&outside, b"outside bytes")?;
            fs::set_permissions(&outside, fs::Permissions::from_mode(/*mode*/ 0o640))?;
        }
        symlink(&outside, root.join(RUN_START_FILE))?;

        assert!(open(&home).is_err());
        if dangling {
            assert!(!outside.exists());
        } else {
            assert_eq!(fs::read(&outside)?, b"outside bytes");
            assert_eq!(fs::metadata(&outside)?.permissions().mode() & 0o777, 0o640);
        }
    }
    Ok(())
}

#[test]
fn linked_regular_journal_is_rejected_without_modifying_its_alias() -> anyhow::Result<()> {
    let (_temporary, home) = private_home()?;
    let root = home.join(RUN_START_DIRECTORY);
    fs::create_dir(&root)?;
    let outside = home
        .parent()
        .ok_or_else(|| anyhow::anyhow!("home parent"))?
        .join("outside.bin");
    fs::write(&outside, b"outside bytes")?;
    fs::set_permissions(&outside, fs::Permissions::from_mode(/*mode*/ 0o640))?;
    fs::hard_link(&outside, root.join(RUN_START_FILE))?;

    assert!(open(&home).is_err());
    assert_eq!(fs::read(&outside)?, b"outside bytes");
    assert_eq!(fs::metadata(&outside)?.permissions().mode() & 0o777, 0o640);
    Ok(())
}

#[test]
fn new_files_have_private_modes_on_the_returned_descriptors() -> anyhow::Result<()> {
    let (_temporary, home) = private_home()?;
    let files = open(&home)?;

    assert_eq!(
        files.directory.metadata()?.permissions().mode() & 0o777,
        0o700
    );
    assert_eq!(
        files.journal.metadata()?.permissions().mode() & 0o777,
        0o600
    );
    assert_eq!(files.journal.metadata()?.len(), 0);
    assert_eq!(
        files.journal.metadata()?.ino(),
        fs::metadata(home.join(RUN_START_DIRECTORY).join(RUN_START_FILE))?.ino()
    );
    Ok(())
}

#[test]
fn existing_regular_journal_keeps_its_bytes_mode_and_identity() -> anyhow::Result<()> {
    let (_temporary, home) = private_home()?;
    let root = home.join(RUN_START_DIRECTORY);
    fs::create_dir(&root)?;
    let journal = root.join(RUN_START_FILE);
    fs::write(&journal, b"existing journal")?;
    fs::set_permissions(&journal, fs::Permissions::from_mode(/*mode*/ 0o640))?;
    let before = fs::metadata(&journal)?;

    let mut files = open(&home)?;
    let mut contents = Vec::new();
    files.journal.read_to_end(&mut contents)?;
    let after = files.journal.metadata()?;
    assert_eq!(contents, b"existing journal");
    assert_eq!(after.permissions().mode() & 0o777, 0o640);
    assert_eq!((after.dev(), after.ino()), (before.dev(), before.ino()));
    Ok(())
}

#[test]
fn held_journal_does_not_follow_a_replaced_root_path() -> anyhow::Result<()> {
    let (_temporary, home) = private_home()?;
    let root = home.join(RUN_START_DIRECTORY);
    let mut files = open(&home)?;
    let moved = home.join("held-run-start");
    fs::rename(&root, &moved)?;
    let outside = home
        .parent()
        .ok_or_else(|| anyhow::anyhow!("home parent"))?
        .join("outside");
    fs::create_dir(&outside)?;
    fs::write(outside.join(RUN_START_FILE), b"outside bytes")?;
    symlink(&outside, &root)?;

    files.journal.write_all(b"held bytes")?;
    files.journal.sync_all()?;
    files.directory.sync_all()?;
    assert_eq!(fs::read(moved.join(RUN_START_FILE))?, b"held bytes");
    assert_eq!(fs::read(outside.join(RUN_START_FILE))?, b"outside bytes");
    Ok(())
}

#[cfg(target_os = "linux")]
#[test]
fn search_only_ancestor_keeps_private_readable_run_start_descriptors() -> anyhow::Result<()> {
    let (_temporary, home) = private_home()?;
    let search_only = home.join("search-only");
    let nested_home = search_only.join("nested-home");
    fs::create_dir(&search_only)?;
    fs::create_dir(&nested_home)?;
    fs::set_permissions(&nested_home, fs::Permissions::from_mode(0o700))?;
    fs::set_permissions(&search_only, fs::Permissions::from_mode(0o111))?;

    let listing = fs::File::open(&search_only);
    let opened = open(&nested_home);
    // Restore only the test-owned ancestor before propagating a failure.
    fs::set_permissions(&search_only, fs::Permissions::from_mode(0o700))?;
    // SAFETY: geteuid observes this test process without changing credentials.
    if unsafe { libc::geteuid() } != 0 {
        assert_eq!(
            listing
                .expect_err("the ancestor does not grant listing access")
                .kind(),
            std::io::ErrorKind::PermissionDenied
        );
    }
    let mut files = opened?;
    assert_eq!(
        files.directory.metadata()?.permissions().mode() & 0o777,
        0o700
    );
    assert_eq!(
        files.journal.metadata()?.permissions().mode() & 0o777,
        0o600
    );
    files.journal.write_all(b"original private owner")?;
    files.journal.sync_all()?;
    files.directory.sync_all()?;
    assert_eq!(
        fs::read(nested_home.join(RUN_START_DIRECTORY).join(RUN_START_FILE))?,
        b"original private owner"
    );
    Ok(())
}

#[cfg(target_os = "linux")]
#[test]
fn traversal_only_ancestor_never_follows_a_directory_symlink() -> anyhow::Result<()> {
    let (_temporary, home) = private_home()?;
    let outside = home.join("outside");
    let nested_home = outside.join("nested-home");
    fs::create_dir(&outside)?;
    fs::create_dir(&nested_home)?;
    fs::set_permissions(&outside, fs::Permissions::from_mode(0o750))?;
    fs::set_permissions(&nested_home, fs::Permissions::from_mode(0o700))?;
    let before = fs::metadata(&nested_home)?;
    let alias = home.join("alias");
    symlink(&outside, &alias)?;

    assert!(open(&alias.join("nested-home")).is_err());
    let after = fs::metadata(&nested_home)?;
    assert_eq!((after.dev(), after.ino()), (before.dev(), before.ino()));
    assert_eq!(fs::metadata(&outside)?.permissions().mode() & 0o777, 0o750);
    assert_eq!(after.permissions().mode() & 0o777, 0o700);
    assert!(!nested_home.join(RUN_START_DIRECTORY).exists());
    Ok(())
}

#[cfg(target_os = "linux")]
struct RestoreDirectoryPermissions {
    path: PathBuf,
    permissions: fs::Permissions,
}

#[cfg(target_os = "linux")]
impl Drop for RestoreDirectoryPermissions {
    fn drop(&mut self) {
        let _ = fs::set_permissions(&self.path, self.permissions.clone());
    }
}

#[cfg(target_os = "linux")]
#[test]
fn execute_only_ancestor_keeps_readable_final_directory_and_journal_durable() -> anyhow::Result<()>
{
    let (_temporary, root) = private_home()?;
    let control = open(&root)?;
    control.journal.sync_all()?;
    control.directory.sync_all()?;
    let ancestor = root.join("search-only-ancestor");
    fs::create_dir(&ancestor)?;
    fs::set_permissions(&ancestor, fs::Permissions::from_mode(0o700))?;
    let home = ancestor.join("readable-home");
    fs::create_dir(&home)?;
    fs::set_permissions(&home, fs::Permissions::from_mode(0o700))?;
    let _restore = RestoreDirectoryPermissions {
        path: ancestor.clone(),
        permissions: fs::metadata(&ancestor)?.permissions(),
    };
    fs::set_permissions(&ancestor, fs::Permissions::from_mode(0o100))?;

    // Creating the run-start directory also syncs the final home descriptor.
    let mut files = open(&home)?;
    files
        .journal
        .write_all(b"durable through search-only ancestor")?;
    files.journal.sync_all()?;
    files.directory.sync_all()?;

    pretty_assertions::assert_eq!(
        (
            fs::metadata(&ancestor)?.permissions().mode() & 0o777,
            files.directory.metadata()?.permissions().mode() & 0o777,
            files.journal.metadata()?.permissions().mode() & 0o777,
        ),
        (0o100, 0o700, 0o600),
    );
    pretty_assertions::assert_eq!(
        fs::read(home.join(RUN_START_DIRECTORY).join(RUN_START_FILE))?,
        b"durable through search-only ancestor",
    );
    Ok(())
}

#[cfg(target_os = "linux")]
#[test]
fn unreadable_final_directory_obeys_original_os_read_permission() -> anyhow::Result<()> {
    let (_temporary, home) = private_home()?;
    let mut control = open(&home)?;
    control.journal.write_all(b"original journal")?;
    control.journal.sync_all()?;
    control.directory.sync_all()?;
    let journal = home.join(RUN_START_DIRECTORY).join(RUN_START_FILE);
    let before = fs::metadata(&journal)?;
    let _restore = RestoreDirectoryPermissions {
        path: home.clone(),
        permissions: fs::metadata(&home)?.permissions(),
    };
    fs::set_permissions(&home, fs::Permissions::from_mode(0o300))?;

    match fs::File::open(&home) {
        Err(expected) => {
            pretty_assertions::assert_eq!(expected.kind(), std::io::ErrorKind::PermissionDenied,);
            let actual = open(&home)
                .err()
                .ok_or_else(|| anyhow::anyhow!("unreadable final directory was accepted"))?;
            pretty_assertions::assert_eq!(
                (actual.kind(), actual.raw_os_error()),
                (expected.kind(), expected.raw_os_error()),
            );
        }
        Ok(_readable_with_os_privileges) => {
            // Privileged callers must follow the same OS result, without skipping
            // the application open, descriptor syncs, or unchanged-file assertions.
            let files = open(&home)?;
            files.journal.sync_all()?;
            files.directory.sync_all()?;
        }
    }

    let after = fs::metadata(&journal)?;
    pretty_assertions::assert_eq!(
        (after.dev(), after.ino(), after.mode(), after.len()),
        (before.dev(), before.ino(), before.mode(), before.len()),
    );
    pretty_assertions::assert_eq!(fs::read(&journal)?, b"original journal");
    pretty_assertions::assert_eq!(fs::metadata(&home)?.permissions().mode() & 0o777, 0o300,);
    Ok(())
}

#[cfg(target_os = "linux")]
#[test]
fn intermediate_directory_symlink_is_rejected_without_modifying_target() -> anyhow::Result<()> {
    let (_temporary, root) = private_home()?;
    let ancestor = root.join("ancestor");
    let home = ancestor.join("owner-home");
    fs::create_dir_all(&home)?;
    let mut control = open(&home)?;
    control.journal.write_all(b"held original journal")?;
    control.journal.sync_all()?;
    control.directory.sync_all()?;
    let held = root.join("held-ancestor");
    fs::rename(&ancestor, &held)?;
    let outside = root.join("outside-ancestor");
    let outside_directory = outside.join("owner-home").join(RUN_START_DIRECTORY);
    fs::create_dir_all(&outside_directory)?;
    fs::set_permissions(&outside_directory, fs::Permissions::from_mode(0o750))?;
    let outside_journal = outside_directory.join(RUN_START_FILE);
    fs::write(&outside_journal, b"outside journal")?;
    fs::set_permissions(&outside_journal, fs::Permissions::from_mode(0o640))?;
    let before_directory = fs::metadata(&outside_directory)?;
    let before_journal = fs::metadata(&outside_journal)?;
    symlink(&outside, &ancestor)?;

    let rejected = open(&home).err();

    let after_directory = fs::metadata(&outside_directory)?;
    let after_journal = fs::metadata(&outside_journal)?;
    pretty_assertions::assert_eq!(
        (
            after_directory.dev(),
            after_directory.ino(),
            after_directory.mode(),
            after_journal.dev(),
            after_journal.ino(),
            after_journal.mode(),
            after_journal.len(),
        ),
        (
            before_directory.dev(),
            before_directory.ino(),
            before_directory.mode(),
            before_journal.dev(),
            before_journal.ino(),
            before_journal.mode(),
            before_journal.len(),
        ),
    );
    pretty_assertions::assert_eq!(fs::read(&outside_journal)?, b"outside journal");
    pretty_assertions::assert_eq!(
        fs::read(
            held.join("owner-home")
                .join(RUN_START_DIRECTORY)
                .join(RUN_START_FILE)
        )?,
        b"held original journal",
    );
    pretty_assertions::assert_eq!(fs::read_link(&ancestor)?, outside);
    let rejected = rejected.ok_or_else(|| anyhow::anyhow!("intermediate symlink was followed"))?;
    pretty_assertions::assert_eq!(rejected.raw_os_error(), Some(libc::ENOTDIR));
    Ok(())
}

#[cfg(target_os = "linux")]
#[test]
fn intermediate_regular_file_is_rejected_without_modifying_its_bytes() -> anyhow::Result<()> {
    let (_temporary, root) = private_home()?;
    let ancestor = root.join("ancestor");
    let home = ancestor.join("owner-home");
    fs::create_dir_all(&home)?;
    let mut control = open(&home)?;
    control.journal.write_all(b"held original journal")?;
    control.journal.sync_all()?;
    control.directory.sync_all()?;
    let held = root.join("held-ancestor");
    fs::rename(&ancestor, &held)?;
    fs::write(&ancestor, b"intermediate regular file")?;
    fs::set_permissions(&ancestor, fs::Permissions::from_mode(0o640))?;
    let before = fs::metadata(&ancestor)?;

    let rejected = open(&home).err();

    let after = fs::metadata(&ancestor)?;
    pretty_assertions::assert_eq!(
        (after.dev(), after.ino(), after.mode(), after.len()),
        (before.dev(), before.ino(), before.mode(), before.len()),
    );
    pretty_assertions::assert_eq!(fs::read(&ancestor)?, b"intermediate regular file");
    pretty_assertions::assert_eq!(
        fs::read(
            held.join("owner-home")
                .join(RUN_START_DIRECTORY)
                .join(RUN_START_FILE)
        )?,
        b"held original journal",
    );
    let rejected =
        rejected.ok_or_else(|| anyhow::anyhow!("intermediate regular file was accepted"))?;
    pretty_assertions::assert_eq!(rejected.raw_os_error(), Some(libc::ENOTDIR));
    Ok(())
}
