use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use super::DirectoryGuard;
use crate::AcceptanceError;
use crate::durable;
use crate::test_support::private_tempdir;

#[test]
fn retained_replacement_keeps_the_original_file_identity() -> Result<(), AcceptanceError> {
    let temporary = private_tempdir("retained replacement identity");
    let root = temporary.path().canonicalize()?;
    let target = root.join("receipt");
    let staging = root.join("receipt.next");
    durable::write_private_new(&target, b"old")?;
    durable::write_private_new(&staging, b"replacement")?;
    let original = super::open_without_following(&staging)?;
    let before = winapi_util::file::information(&original)?;
    let directory = DirectoryGuard::open(&root, /*writable*/ true)?;

    directory.replace(&staging, &target)?;
    assert!(!staging.try_exists()?);
    assert_eq!(
        durable::secure_read(&target, /*max_bytes*/ 64)?,
        b"replacement"
    );
    let published = super::open_without_following(&target)?;
    let after = winapi_util::file::information(&published)?;
    assert_eq!(after.volume_serial_number(), before.volume_serial_number());
    assert_eq!(after.file_index(), before.file_index());
    assert_eq!(after.number_of_links(), 1);
    let snapshot = super::FileSnapshot::capture(&original, "retained published replacement")?;
    super::verify_unchanged(
        &original,
        &target,
        &snapshot,
        "retained published replacement",
    )?;
    Ok(())
}

#[test]
fn replacement_refuses_a_same_byte_file_substituted_after_publication()
-> Result<(), AcceptanceError> {
    let temporary = private_tempdir("substituted replacement identity");
    let root = temporary.path().canonicalize()?;
    let target = root.join("receipt");
    let staging = root.join("receipt.next");
    let substitute = root.join("different-private-object");
    durable::write_private_new(&target, b"old")?;
    durable::write_private_new(&staging, b"replacement")?;
    durable::write_private_new(&substitute, b"replacement")?;
    let original = super::open_without_following(&staging)?;
    let before = winapi_util::file::information(&original)?;
    let directory = DirectoryGuard::open(&root, /*writable*/ true)?;
    super::REPLACEMENT_TEST_SUBSTITUTE.with(|slot| {
        assert!(slot.borrow_mut().replace(substitute.clone()).is_none());
    });

    let result = directory.replace(&staging, &target);
    assert!(result.is_err());
    assert!(super::REPLACEMENT_TEST_SUBSTITUTE.with(|slot| slot.borrow().is_none()));
    assert!(!staging.try_exists()?);
    assert!(!substitute.try_exists()?);
    assert_eq!(
        durable::secure_read(&target, /*max_bytes*/ 64)?,
        b"replacement"
    );
    let published = super::open_without_following(&target)?;
    let after = winapi_util::file::information(&published)?;
    assert_eq!(after.volume_serial_number(), before.volume_serial_number());
    assert_ne!(after.file_index(), before.file_index());
    Ok(())
}
