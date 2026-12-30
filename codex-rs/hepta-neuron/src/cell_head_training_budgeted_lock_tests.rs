use super::*;
use crate::cell_test_support::d;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::mem::ManuallyDrop;
use std::process::Command;

const DIRECTORY: &str = "HEPTA_TRAINING_LOCK_CONTENDER_DIRECTORY";
const CONTENDER_TEST: &str = "cell_head_training::budgeted::tests::lock_owner::contender_child";

#[test]
fn contender_child() -> TestResult {
    let Some(root) = std::env::var_os(DIRECTORY) else {
        return Ok(());
    };
    // This child does not own removal of the original parent's fixture directory.
    let temp = ManuallyDrop::new(Temp(root.into()));
    let witness = FileAnchorWitnessStore::open(
        temp.file("independent-contender-witness")?,
        JournalScope {
            scope_digest: Digest32::of_bytes(&codec::owners_bytes(&owners())?),
            objective_digest: d("original-training-attempt-fixture"),
        },
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 2,
    )?;
    // A separately opened valid witness cannot bypass the original file lock.
    // This deliberately is not an ownership transfer or a copied live permit.
    assert!(matches!(
        CellHeadTrainingJournalV1::open(temp.file("training")?, witness, owners()),
        Err(E::OwnerUnavailable)
    ));
    Ok(())
}

#[test]
fn separate_process_and_witness_cannot_steal_or_release_the_original_training_lock() -> TestResult {
    let temp = Temp::new()?;
    let (numerical, _) = numerical(&temp, "candidate")?;
    let learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let mut journal = temp.open()?;
    let before = crate::journal_lock::snapshot_bytes(&mut journal.store.file)?;
    for _ in 0..2 {
        let child = Command::new(std::env::current_exe()?)
            .args(["--exact", CONTENDER_TEST, "--nocapture"])
            .env(DIRECTORY, &temp.0)
            .output()?;
        assert_eq!(
            child.status.code(),
            Some(0),
            "{}",
            String::from_utf8_lossy(&child.stderr)
        );
        let stdout = String::from_utf8_lossy(&child.stdout);
        assert!(
            stdout.contains("running 1 test")
                && stdout.contains(CONTENDER_TEST)
                && stdout.contains("1 passed"),
            "{stdout}"
        );
        assert_eq!(journal.readback(&request)?, CellHeadTrainingStatusV1::Empty);
        assert_eq!(
            crate::journal_lock::snapshot_bytes(&mut journal.store.file)?,
            before
        );
    }
    assert!(learner.attempt_receipt().is_none());
    drop(journal);
    assert_eq!(
        temp.open()?.readback(&request)?,
        CellHeadTrainingStatusV1::Empty
    );
    Ok(())
}
