//! Ordinary lifecycle checks for the prepared pointer file, without authority fixtures.

use std::error::Error;
use std::fs;

use pretty_assertions::assert_eq;

use super::PreparedActiveDatabase;
use super::super::COGNITIVE_ACTIVE_DB_POINTER;

const CANDIDATE_NAME: &str =
    "cognitive_recovered_v1_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.sqlite3";
const PREVIOUS_NAME: &str =
    "cognitive_recovered_v1_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb.sqlite3";

#[test]
fn prepared_pointer_becomes_active_only_when_published() -> Result<(), Box<dyn Error>> {
    let directory = tempfile::tempdir()?;
    let root = directory.path();
    let candidate = root.join(CANDIDATE_NAME);
    fs::write(&candidate, b"candidate")?;
    let pointer = root.join(COGNITIVE_ACTIVE_DB_POINTER);
    let prepared = PreparedActiveDatabase::prepare(root, &candidate)?;
    let temporary = prepared.temporary.clone();
    let expected_pointer = format!("{CANDIDATE_NAME}\n").into_bytes();

    assert_eq!(
        (pointer.exists(), fs::read(&temporary)?),
        (false, expected_pointer.clone())
    );
    prepared.publish()?;
    assert_eq!(
        (
            fs::read(&pointer)?,
            fs::read(&candidate)?,
            temporary.exists(),
        ),
        (expected_pointer, b"candidate".to_vec(), false)
    );
    Ok(())
}

#[test]
fn dropping_prepared_pointer_keeps_the_previous_generation() -> Result<(), Box<dyn Error>> {
    let directory = tempfile::tempdir()?;
    let root = directory.path();
    let candidate = root.join(CANDIDATE_NAME);
    fs::write(&candidate, b"candidate")?;
    let pointer = root.join(COGNITIVE_ACTIVE_DB_POINTER);
    let previous = root.join(PREVIOUS_NAME);
    fs::write(&previous, b"previous")?;
    let previous_pointer = format!("{PREVIOUS_NAME}\n").into_bytes();
    fs::write(&pointer, &previous_pointer)?;
    let prepared = PreparedActiveDatabase::prepare(root, &candidate)?;
    let temporary = prepared.temporary.clone();

    assert_eq!(fs::read(&pointer)?, previous_pointer);
    drop(prepared);
    assert_eq!(
        (
            fs::read(&pointer)?,
            fs::read(&candidate)?,
            fs::read(&previous)?,
            temporary.exists(),
        ),
        (
            previous_pointer,
            b"candidate".to_vec(),
            b"previous".to_vec(),
            false,
        )
    );
    Ok(())
}
