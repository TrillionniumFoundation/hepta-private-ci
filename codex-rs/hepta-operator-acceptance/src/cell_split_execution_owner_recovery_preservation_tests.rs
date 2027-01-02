//! Preserve failed recovery evidence in the current canonical owner.
//!
//! The historical Supervisor ledger repaired an append-only tail. This owner
//! uses immutable files; neither a wrong plan nor a corrupt committed prefix
//! may remove or rewrite a later incomplete file.

use super::*;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::path::Path;

fn frozen_frame_bytes(root: &Path) -> BTreeMap<String, Vec<u8>> {
    fs::read_dir(root)
        .expect("read frozen owner directory")
        .map(|entry| entry.expect("owner directory entry"))
        .filter_map(|entry| {
            let name = entry
                .file_name()
                .into_string()
                .expect("fixture uses Unicode names");
            name.starts_with("cell-split-").then(|| {
                let bytes = fs::read(entry.path()).expect("read original frame");
                (name, bytes)
            })
        })
        .collect()
}

#[test]
fn wrong_plan_recovery_keeps_committed_prefix_and_incomplete_successor_bytes() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    {
        let mut owner = CellSplitExecutionOwnerV1::open(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("original canonical owner");
        owner
            .advance()
            .expect("first effect")
            .expect("original receipt");
    }
    let incomplete = root.path().join("cell-split-01-prepared.json");
    crate::durable::write_private_new(&incomplete, b"{\"schema\":")
        .expect("retain interrupted next frame");
    let before = frozen_frame_bytes(root.path());
    let mut other = plan();
    other.child_artifact_digest = "aa".repeat(32);

    assert!(matches!(
        CellSplitExecutionOwnerV1::open(
            root.path(),
            other.clone(),
            trust_for(&other),
            FixturePort::new(state.clone()),
        ),
        Err(CellSplitExecutionErrorV1::Invalid("frozen plan changed"))
    ));
    assert_eq!(frozen_frame_bytes(root.path()), before);
    assert_eq!(state.borrow().executions, 1);
    assert!(!root.path().join("cell-split-01-committed.json").exists());
}

#[test]
fn corrupt_committed_prefix_recovery_keeps_incomplete_successor_bytes() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    {
        let mut owner = CellSplitExecutionOwnerV1::open(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("original canonical owner");
        owner
            .advance()
            .expect("first effect")
            .expect("original receipt");
    }
    fs::write(root.path().join("cell-split-00-committed.json"), b"{}\n")
        .expect("inject malformed complete receipt");
    crate::durable::write_private_new(
        &root.path().join("cell-split-01-prepared.json"),
        b"{\"schema\":",
    )
    .expect("retain interrupted next frame");
    let before = frozen_frame_bytes(root.path());

    assert!(matches!(
        CellSplitExecutionOwnerV1::open(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        ),
        Err(CellSplitExecutionErrorV1::Codec(_))
    ));
    assert_eq!(frozen_frame_bytes(root.path()), before);
    assert_eq!(state.borrow().executions, 1);
    assert!(!root.path().join("cell-split-01-committed.json").exists());
}
