use std::cell::Cell;
use std::fs::File;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;

use pretty_assertions::assert_eq;

use super::*;

fn companion(attempts: u32) -> Result<RestartBudgetJournal, Box<dyn std::error::Error>> {
    Ok(RestartBudgetJournal::new(
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
        ReleaseId::parse("release-a")?,
        DurableRestartWindow::empty(),
        DurableRestartWindow {
            attempts,
            window_started_unix_millis: (attempts > 0).then_some(2_000),
        },
    )?)
}

fn identity(file: &File) -> std::io::Result<(u64, u64, i64, i64, u64)> {
    let metadata = file.metadata()?;
    Ok((
        metadata.dev(),
        metadata.ino(),
        metadata.mtime(),
        metadata.mtime_nsec(),
        metadata.len(),
    ))
}

#[test]
fn identical_canonical_records_preserve_inode_and_mtime_without_losing_main_state()
-> Result<(), Box<dyn std::error::Error>> {
    let dir = tempfile::tempdir()?;
    let journal = companion(/*attempts*/ 0)?;
    write_restart_journal(dir.path(), &journal)?;
    let path = dir.path().join(RESTART_JOURNAL_FILE);
    let original = File::open(&path)?;
    let original_identity = identity(&original)?;
    for _ in 0..8 {
        write_restart_journal(dir.path(), &journal)?;
        assert_eq!(identity(&File::open(&path)?)?, original_identity);
    }

    let main = RestartBudgetState {
        schema_version: 1,
        window_started_unix_ms: 2_000,
        attempts: 2,
        pending: true,
        next_eligible_unix_ms: 2_050,
    };
    write_main_restart_budget(dir.path(), &main)?;
    let with_main = File::open(&path)?;
    let with_main_identity = identity(&with_main)?;
    assert_ne!(with_main_identity.1, original_identity.1);
    write_restart_journal(dir.path(), &journal)?;
    assert_eq!(identity(&File::open(&path)?)?, with_main_identity);
    assert_eq!(read_main_restart_budget(dir.path())?, Some(main));

    let changed = companion(/*attempts*/ 1)?;
    write_restart_journal(dir.path(), &changed)?;
    assert_ne!(identity(&File::open(&path)?)?.1, with_main_identity.1);
    assert_eq!(read_restart_journal(dir.path())?, Some(changed));
    Ok(())
}

#[test]
fn legacy_equivalent_projection_is_still_migrated_to_canonical_bytes()
-> Result<(), Box<dyn std::error::Error>> {
    let dir = tempfile::tempdir()?;
    let journal = companion(/*attempts*/ 1)?;
    let path = dir.path().join(RESTART_JOURNAL_FILE);
    std::fs::write(&path, serde_json::to_vec(&journal)?)?;
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600))?;
    let legacy = File::open(&path)?;
    write_restart_journal(dir.path(), &journal)?;
    assert_ne!(identity(&File::open(&path)?)?.1, identity(&legacy)?.1);
    let canonical: RestartRecord = serde_json::from_slice(&std::fs::read(path)?)?;
    canonical.validate()?;
    assert_eq!(canonical.companion, Some(journal));
    Ok(())
}

#[test]
fn corrupt_existing_record_is_not_repaired_by_an_unchanged_write()
-> Result<(), Box<dyn std::error::Error>> {
    let dir = tempfile::tempdir()?;
    let journal = companion(/*attempts*/ 0)?;
    write_restart_journal(dir.path(), &journal)?;
    let path = dir.path().join(RESTART_JOURNAL_FILE);
    let corrupt = b"{\"schema_version\":2,\"record_sha256\":\"invalid\"}";
    std::fs::write(&path, corrupt)?;
    assert!(write_restart_journal(dir.path(), &journal).is_err());
    assert_eq!(std::fs::read(path)?, corrupt);
    Ok(())
}

#[test]
fn descriptor_binding_rejects_a_file_replaced_after_path_validation()
-> Result<(), Box<dyn std::error::Error>> {
    let dir = tempfile::tempdir()?;
    write_restart_journal(dir.path(), &companion(/*attempts*/ 0)?)?;
    let path = dir.path().join(RESTART_JOURNAL_FILE);
    let validated = std::fs::symlink_metadata(&path)?;
    let original = File::open(&path)?;
    let replacement = dir.path().join("replacement.json");
    let bytes = std::fs::read(&path)?;
    std::fs::write(&replacement, &bytes)?;
    std::fs::rename(replacement, &path)?;

    assert!(open_record_file(&path, &validated).is_err());
    assert_eq!(std::fs::read(&path)?, bytes);
    assert_ne!(identity(&original)?.1, identity(&File::open(path)?)?.1);
    Ok(())
}

#[test]
fn descriptor_binding_rejects_symlink_to_identical_canonical_bytes()
-> Result<(), Box<dyn std::error::Error>> {
    let dir = tempfile::tempdir()?;
    let journal = companion(/*attempts*/ 0)?;
    write_restart_journal(dir.path(), &journal)?;
    let path = dir.path().join(RESTART_JOURNAL_FILE);
    let validated = std::fs::symlink_metadata(&path)?;
    let outside = dir.path().join("different-record.json");
    std::fs::rename(&path, &outside)?;
    let original = File::open(&outside)?;
    let original_identity = identity(&original)?;
    std::os::unix::fs::symlink(&outside, &path)?;

    assert!(open_record_file(&path, &validated).is_err());
    assert!(write_restart_journal(dir.path(), &journal).is_err());
    assert_eq!(identity(&original)?, original_identity);
    assert!(std::fs::symlink_metadata(path)?.is_symlink());
    Ok(())
}

#[test]
fn visible_rename_after_directory_sync_failure_is_not_a_durable_acknowledgement()
-> Result<(), Box<dyn std::error::Error>> {
    let dir = tempfile::tempdir()?;
    let journal = companion(/*attempts*/ 0)?;
    write_restart_journal(dir.path(), &journal)?;
    let mut changed = read_record(dir.path())?.ok_or("missing restart record")?;
    changed.companion = Some(companion(/*attempts*/ 1)?);

    let unknown = write_record_with_io(
        dir.path(),
        changed.clone(),
        |staging, destination| {
            // The original staging file has already been synchronized. Model
            // the real publication cut after rename but before directory ACK.
            std::fs::rename(staging, destination)?;
            Err(std::io::Error::other("injected directory sync failure"))
        },
        |_, _| panic!("changed record cannot use unchanged synchronization"),
    );
    assert!(unknown.is_err());
    let path = dir.path().join(RESTART_JOURNAL_FILE);
    let visible = File::open(&path)?;
    let visible_identity = identity(&visible)?;
    assert_eq!(
        read_restart_journal(dir.path())?,
        Some(companion(/*attempts*/ 1)?)
    );

    let sync_attempted = Cell::new(false);
    let still_unknown = write_record_with_io(
        dir.path(),
        changed.clone(),
        |_, _| panic!("identical bytes must not be republished"),
        |file, parent| {
            assert_eq!(identity(file)?, visible_identity);
            assert!(parent.metadata()?.is_dir());
            file.sync_all()?;
            sync_attempted.set(true);
            Err(std::io::Error::other(
                "injected repeated directory sync failure",
            ))
        },
    );
    assert!(still_unknown.is_err());
    assert!(sync_attempted.get());
    write_record(dir.path(), changed)?;
    assert_eq!(identity(&File::open(path)?)?, visible_identity);
    Ok(())
}
