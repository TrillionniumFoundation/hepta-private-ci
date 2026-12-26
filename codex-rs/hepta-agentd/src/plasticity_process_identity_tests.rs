use std::error::Error;
use std::io::Write;
use std::path::Path;

use pretty_assertions::assert_eq;

use super::ParentSync;
use super::PathExpectation;
use super::ProcessIdentityGuard;
use super::capture_path;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;

fn guard(path: &Path, expectation: PathExpectation) -> TestResult<ProcessIdentityGuard> {
    Ok(ProcessIdentityGuard {
        paths: vec![capture_path(path, expectation, ParentSync::Required)?],
    })
}

#[test]
fn unchanged_existing_identity_finishes_without_rewriting_contents() -> TestResult {
    let directory = tempfile::tempdir()?;
    let path = directory.path().canonicalize()?.join("existing");
    std::fs::write(&path, b"original")?;
    let retained = guard(&path, PathExpectation::Existing)?;
    assert!(retained.verify().is_ok());
    assert_eq!(std::fs::read(&path)?, b"original");
    Ok(())
}

#[test]
fn replacement_after_capture_is_rejected_and_both_files_are_preserved() -> TestResult {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let path = root.join("existing");
    let original = root.join("retained-original");
    std::fs::write(&path, b"original")?;
    let retained = guard(&path, PathExpectation::Existing)?;
    std::fs::rename(&path, &original)?;
    std::fs::write(&path, b"replacement")?;
    assert!(retained.verify().is_err());
    assert_eq!(std::fs::read(&original)?, b"original");
    assert_eq!(std::fs::read(&path)?, b"replacement");
    Ok(())
}

#[test]
fn removed_existing_identity_is_not_recreated_by_verification() -> TestResult {
    let directory = tempfile::tempdir()?;
    let path = directory.path().canonicalize()?.join("existing");
    std::fs::write(&path, b"original")?;
    let retained = guard(&path, PathExpectation::Existing)?;
    std::fs::remove_file(&path)?;
    assert!(retained.verify().is_err());
    assert!(!path.exists());
    Ok(())
}

#[test]
fn replaced_parent_cannot_substitute_a_same_named_leaf() -> TestResult {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let parent = root.join("parent");
    let original = root.join("retained-parent");
    std::fs::create_dir(&parent)?;
    let path = parent.join("existing");
    std::fs::write(&path, b"original")?;
    let retained = guard(&path, PathExpectation::Existing)?;
    std::fs::rename(&parent, &original)?;
    std::fs::create_dir(&parent)?;
    std::fs::write(&path, b"replacement")?;
    assert!(retained.verify().is_err());
    assert_eq!(std::fs::read(original.join("existing"))?, b"original");
    assert_eq!(std::fs::read(&path)?, b"replacement");
    Ok(())
}

#[test]
fn new_owner_must_be_created_by_the_actual_opener_before_verification() -> TestResult {
    let directory = tempfile::tempdir()?;
    let path = directory.path().canonicalize()?.join("new-owner");
    let retained = guard(&path, PathExpectation::MayBeCreated)?;
    assert!(!path.exists());
    let mut file = super::super::create_new_rw(&path, "new owner")?;
    file.write_all(b"owner-selected bytes")?;
    file.sync_all()?;
    assert!(retained.verify().is_ok());
    assert_eq!(std::fs::read(&path)?, b"owner-selected bytes");
    Ok(())
}

#[test]
fn missing_required_or_uncreated_owner_never_receives_fresh_history() -> TestResult {
    let directory = tempfile::tempdir()?;
    let path = directory.path().canonicalize()?.join("missing");
    assert!(guard(&path, PathExpectation::Existing).is_err());
    let retained = guard(&path, PathExpectation::MayBeCreated)?;
    assert!(retained.verify().is_err());
    assert!(!path.exists());
    Ok(())
}

#[test]
fn hard_link_added_during_bootstrap_is_rejected_without_unlinking_it() -> TestResult {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let path = root.join("existing");
    let alias = root.join("alias");
    std::fs::write(&path, b"original")?;
    let retained = guard(&path, PathExpectation::Existing)?;
    std::fs::hard_link(&path, &alias)?;
    assert!(retained.verify().is_err());
    assert!(guard(&path, PathExpectation::Existing).is_err());
    assert_eq!(std::fs::read(&path)?, b"original");
    assert_eq!(std::fs::read(&alias)?, b"original");
    Ok(())
}
