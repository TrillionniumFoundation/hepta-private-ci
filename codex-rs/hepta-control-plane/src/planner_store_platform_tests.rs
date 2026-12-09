use std::error::Error;

use pretty_assertions::assert_eq;

use super::Fixture;
use super::PlannerStoreOptionsV1;
use super::PlannerStoreV1;
use super::decision;
use super::digest;
use super::test_key;

#[test]
fn nested_store_backup_and_restore_directories_preserve_selected_plan() -> Result<(), Box<dyn Error>>
{
    let fixture = Fixture::new()?;
    let (body, _) = decision(b"nested directory lifecycle")?;
    let root = fixture
        .directory
        .path()
        .join("nested")
        .join("owner")
        .join("store");
    let mut store = PlannerStoreV1::open(
        &root,
        digest(b"store"),
        test_key().verifying_key(),
        Box::new(fixture.anchor.clone()),
        PlannerStoreOptionsV1::default(),
    )?;
    store.record_decision(digest(b"record"), &body)?;
    store.select_plan(digest(b"select"), body.receipt_digest())?;
    store.compact()?;
    let backup = store.backup_to(
        &fixture
            .directory
            .path()
            .join("backup")
            .join("nested")
            .join("snapshots"),
    )?;
    drop(store);
    let mut restored = PlannerStoreV1::restore_to_empty(
        &fixture
            .directory
            .path()
            .join("restore")
            .join("nested")
            .join("store"),
        &backup,
        digest(b"store"),
        test_key().verifying_key(),
        Box::new(fixture.anchor.clone()),
        PlannerStoreOptionsV1::default(),
    )?;
    assert_eq!(
        restored.selected_plan_digest()?,
        Some(body.receipt_digest())
    );
    assert_eq!(restored.records()[0].body(), body.canonical_bytes());
    Ok(())
}

#[cfg(windows)]
#[test]
fn windows_retained_private_directory_allows_durable_rotation_and_reopen()
-> Result<(), Box<dyn Error>> {
    let fixture = Fixture::new()?;
    let (body, _) = decision(b"retained Windows directory")?;
    let mut store = fixture.open()?;
    let directory = codex_utils_path::open_existing_private_state_directory(&fixture.root())?;
    store.record_decision(digest(b"record"), &body)?;
    store.select_plan(digest(b"select"), body.receipt_digest())?;
    store.compact()?;
    store.record_owner_observation(
        digest(b"owner-observation"),
        body.receipt_digest(),
        b"historical receipt only",
    )?;
    drop(store);
    let mut reopened = fixture.open()?;
    assert_eq!(
        reopened.selected_plan_digest()?,
        Some(body.receipt_digest())
    );
    assert_eq!(reopened.records().len(), 3);
    drop(directory);
    Ok(())
}

#[cfg(windows)]
#[test]
fn windows_replacement_refusal_preserves_checkpoint_and_writer_lock() -> Result<(), Box<dyn Error>>
{
    use std::os::windows::fs::OpenOptionsExt;

    let fixture = Fixture::new()?;
    let (body, _) = decision(b"replacement refusal")?;
    let mut store = fixture.open()?;
    store.record_decision(digest(b"record"), &body)?;
    store.select_plan(digest(b"select"), body.receipt_digest())?;
    let checkpoint = store.checkpoint().checkpoint;
    // Allow existing read/write handles, but deliberately withhold delete
    // sharing so an external reader prevents publication on every Windows host.
    let external_reader = std::fs::OpenOptions::new()
        .read(true)
        .share_mode(0x1 | 0x2)
        .open(fixture.root().join("active.hcp"))?;
    assert!(store.compact().is_err());
    assert_eq!(store.checkpoint().checkpoint, checkpoint);
    assert!(matches!(
        store.selected_plan_digest(),
        Err(super::PlannerStoreError::Poisoned)
    ));
    assert!(matches!(
        fixture.open(),
        Err(super::PlannerStoreError::Locked)
    ));
    drop(external_reader);
    drop(store);
    let mut reopened = fixture.open()?;
    assert_eq!(
        reopened.selected_plan_digest()?,
        Some(body.receipt_digest())
    );
    assert_eq!(reopened.records().len(), 2);
    reopened.compact()?;
    assert_eq!(
        reopened.selected_plan_digest()?,
        Some(body.receipt_digest())
    );
    Ok(())
}
