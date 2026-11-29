use std::fs;
use std::fs::OpenOptions;
use std::io::Write;

use pretty_assertions::assert_eq;
use serde_json::json;

use super::*;

fn opened(path: &std::path::Path) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(path)
        .expect("owned data file")
}

fn open_journal(path: &std::path::Path, pin: Digest32) -> Result<TaskDataJournal, Error> {
    TaskDataJournal::open(
        opened(path),
        opened(&path.with_extension("witness")),
        pin,
        Generation::new(1).expect("epoch"),
    )
}

#[test]
fn reservation_survives_both_ack_boundaries_and_is_never_recreated() {
    let root = tempfile::tempdir().expect("directory");
    let path = root.path().join("source");
    let witness_path = path.with_extension("witness");
    let pin = Digest32::of_bytes(b"reserved-profile");
    let future = BTreeMap::from([("result".to_string(), 512)]);
    let mut journal = open_journal(&path, pin).expect("owner");
    let witness_before = fs::read(&witness_path).expect("initial witness");
    journal
        .retain_reserving("input".into(), json!([7, 8]), future.clone())
        .expect("input and result space atomically retained");
    drop(journal);
    fs::write(&witness_path, witness_before).expect("crash before input witness ACK");
    let mut journal = open_journal(&path, pin).expect("recover complete input frame");
    assert_eq!(journal.reserved, future);
    let original = fs::read(&path).expect("input frame");
    assert!(
        journal
            .retain("result".into(), json!("x".repeat(700)))
            .is_err()
    );
    assert_eq!(journal.reserved, future);
    assert_eq!(
        fs::read(&path).expect("no oversized result write"),
        original
    );
    let witness_before_result = fs::read(&witness_path).expect("input witness");
    journal
        .retain("result".into(), json!([1, 2, 3]))
        .expect("own allowance consumed");
    let complete = fs::read(&path).expect("complete result frame");
    drop(journal);
    fs::write(&witness_path, witness_before_result).expect("crash before result witness ACK");
    let mut journal = open_journal(&path, pin).expect("recover complete result frame");
    assert!(journal.reserved.is_empty());
    journal
        .retain_reserving("input".into(), json!([7, 8]), future.clone())
        .expect("same original request plan is idempotent");
    journal
        .retain("result".into(), json!([1, 2, 3]))
        .expect("same original result");
    assert!(journal.reserved.is_empty());
    assert_eq!(fs::read(&path).expect("no replay"), complete);
    assert!(
        journal
            .retain_reserving(
                "input".into(),
                json!([7, 8]),
                BTreeMap::from([("result".to_string(), 1024)])
            )
            .is_err()
    );
    assert_eq!(
        fs::read(&path).expect("no changed reservation plan"),
        complete
    );
}

#[test]
fn old_v1_journal_and_witness_are_rejected_without_appending() {
    let root = tempfile::tempdir().expect("directory");
    let path = root.path().join("old-v1");
    let witness_path = path.with_extension("witness");
    let pin = Digest32::of_bytes(b"original-v1-profile");
    // A genuine baseline withdrawal Entry: V1 had only key and value.
    let body = serde_json::to_vec(&json!({
        "key": "withdrawn:run-1", "value": true,
    }))
    .expect("original V1 entry");
    let mut legacy_bytes = b"HEPTCTD1".to_vec();
    legacy_bytes.extend_from_slice(pin.as_array());
    let previous = Digest32::of_bytes(&legacy_bytes);
    let mut checksum_input = b"hepta.circuit.task-data-frame.v1\0".to_vec();
    checksum_input.extend_from_slice(previous.as_array());
    checksum_input.extend_from_slice(&(body.len() as u32).to_be_bytes());
    checksum_input.extend_from_slice(&body);
    let checksum = Digest32::of_bytes(&checksum_input);
    legacy_bytes.extend_from_slice(&(body.len() as u32).to_be_bytes());
    legacy_bytes.extend_from_slice(&body);
    legacy_bytes.extend_from_slice(checksum.as_array());
    fs::write(&path, &legacy_bytes).expect("complete original V1 frame");
    // Use the original witness implementation and V1 context, with a real ACK.
    let mut legacy_witness = FileAnchorWitnessStore::open(
        opened(&witness_path),
        JournalScope {
            scope_digest: pin,
            objective_digest: Digest32::of_bytes(b"hepta.circuit.task-data-retention.v1"),
        },
        Generation::new(/*value*/ 1).expect("epoch"),
        MAX_ENTRIES,
    )
    .expect("original V1 witness");
    let anchor = JournalAnchor {
        sequence: 1,
        checkpoint_digest: checksum,
    };
    legacy_witness
        .compare_and_swap(/*expected*/ None, anchor)
        .expect("original V1 acknowledgement");
    assert_eq!(
        legacy_witness.current().expect("old witness readback"),
        Some(anchor)
    );
    drop(legacy_witness);
    let witnessed = fs::read(&witness_path).expect("original acknowledged witness");

    assert!(matches!(
        open_journal(&path, pin),
        Err(Error::ReconciliationRequired)
    ));
    assert_eq!(
        fs::read(&path).expect("old data remains intact"),
        legacy_bytes
    );
    assert_eq!(
        fs::read(&witness_path).expect("old witness remains intact"),
        witnessed
    );
}
