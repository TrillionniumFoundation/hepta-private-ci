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
fn full_inputs_reopen_identically_and_conflicting_replays_do_not_write() {
    let root = tempfile::tempdir().expect("directory");
    let path = root.path().join("source");
    let pin = Digest32::of_bytes(b"profile");
    let input = crate::circuit_cell::tests::support::input("run-1");
    let value = serde_json::to_value(super::super::codec::InputWire::from(&input)).expect("wire");
    let mut journal = open_journal(&path, pin).expect("owner");
    journal
        .retain("input:run-1:1".into(), value.clone())
        .expect("retained");
    let bytes = fs::read(&path).expect("durable bytes");
    journal
        .retain("input:run-1:1".into(), value.clone())
        .expect("idempotent");
    assert!(matches!(
        journal.retain("input:run-1:1".into(), json!({"deadline": 999})),
        Err(Error::InvalidBinding)
    ));
    assert_eq!(fs::read(&path).expect("original bytes"), bytes);
    drop(journal);
    let journal = open_journal(&path, pin).expect("cold reopen");
    let stored = journal
        .get("input:run-1:1")
        .expect("read")
        .expect("input")
        .clone();
    let decoded: super::super::codec::InputWire =
        serde_json::from_value(stored).expect("full input");
    assert_eq!(
        CellStepInputV1::try_from(decoded).expect("validated input"),
        input
    );
}

use codex_hepta_neuron::CellStepInputV1;

#[test]
fn lock_scope_partial_tail_and_corruption_refuse_without_repair() {
    let root = tempfile::tempdir().expect("directory");
    let path = root.path().join("source");
    let pin = Digest32::of_bytes(b"profile");
    let mut journal = open_journal(&path, pin).expect("owner");
    journal
        .retain("request:run-1".into(), json!([1, 2, 3]))
        .expect("retain");
    assert!(matches!(open_journal(&path, pin), Err(Error::Unavailable)));
    drop(journal);
    let bytes = fs::read(&path).expect("original");
    assert!(open_journal(&path, Digest32::of_bytes(b"other profile")).is_err());
    assert_eq!(fs::read(&path).expect("unchanged"), bytes);
    for tail in [1, 4, 32, bytes.len() - HEADER] {
        let partial = &bytes[..bytes.len() - tail];
        fs::write(&path, partial).expect("isolated crash tail");
        let result = open_journal(&path, pin);
        assert!(
            result.is_err(),
            "the independent witness also detects a valid old prefix"
        );
        drop(result);
        assert_eq!(fs::read(&path).expect("tail retained"), partial);
    }
    let mut damaged = bytes;
    damaged[HEADER + 5] ^= 1;
    fs::write(&path, &damaged).expect("isolated byte damage");
    assert!(open_journal(&path, pin).is_err());
    assert_eq!(fs::read(&path).expect("damage retained"), damaged);
}

#[test]
fn an_external_append_fences_the_live_view_and_never_overwrites_bytes() {
    let root = tempfile::tempdir().expect("directory");
    let path = root.path().join("source");
    let pin = Digest32::of_bytes(b"profile");
    let mut journal = open_journal(&path, pin).expect("owner");
    journal.retain("original".into(), json!(1)).expect("first");
    let mut external = OpenOptions::new()
        .append(true)
        .open(&path)
        .expect("damage fixture");
    external
        .write_all(b"partial external tail")
        .expect("damage");
    let bytes = fs::read(&path).expect("damaged bytes");
    assert!(matches!(
        journal.retain("next".into(), json!(2)),
        Err(Error::ReconciliationRequired)
    ));
    assert!(matches!(
        journal.get("original"),
        Err(Error::ReconciliationRequired)
    ));
    assert_eq!(fs::read(&path).expect("retained"), bytes);
}

#[test]
fn complete_unacknowledged_frame_is_observed_once_before_returning_data() {
    let root = tempfile::tempdir().expect("directory");
    let path = root.path().join("source");
    let pin = Digest32::of_bytes(b"profile");
    let mut journal = open_journal(&path, pin).expect("owner");
    let before = fs::read(path.with_extension("witness")).expect("prior acknowledgement");
    journal
        .retain("original".into(), json!({"exact": [4,5,6]}))
        .expect("retained");
    let bytes = fs::read(&path).expect("complete frame");
    drop(journal);
    // Isolated crash boundary: original data reached disk before its witness.
    fs::write(path.with_extension("witness"), before).expect("prior witness fixture");
    let journal = open_journal(&path, pin).expect("observe original frame");
    assert_eq!(
        journal.get("original").expect("read"),
        Some(&json!({"exact": [4,5,6]}))
    );
    let acknowledged = fs::read(path.with_extension("witness")).expect("new acknowledgement");
    drop(journal);
    let journal = open_journal(&path, pin).expect("second cold observation");
    assert_eq!(
        journal.get("original").expect("read"),
        Some(&json!({"exact": [4,5,6]}))
    );
    assert_eq!(
        fs::read(path.with_extension("witness")).expect("unchanged witness"),
        acknowledged
    );
    assert_eq!(fs::read(&path).expect("no data replay"), bytes);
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
fn record_capacity_preserves_withdrawal_and_terminal_slots() {
    let root = tempfile::tempdir().expect("directory");
    let path = root.path().join("source");
    let pin = Digest32::of_bytes(b"slot-profile");
    let future = BTreeMap::from([
        ("published".to_string(), 512),
        ("withdrawn".to_string(), 512),
    ]);
    let mut journal = open_journal(&path, pin).expect("owner");
    journal
        .retain_reserving("request".into(), json!(1), future.clone())
        .expect("request");
    for index in 0..MAX_ENTRIES - 3 {
        journal
            .retain(format!("earlier:{index}"), json!(index))
            .expect("prior bounded data");
    }
    let before = fs::read(&path).expect("full logical slot budget");
    assert!(
        journal
            .retain_reserving(
                "new-input".into(),
                json!(2),
                BTreeMap::from([("new-result".to_string(), 512)])
            )
            .is_err()
    );
    assert_eq!(
        fs::read(&path).expect("no input ACK before computation"),
        before
    );
    journal
        .retain("withdrawn".into(), json!(true))
        .expect("withdrawal still fits");
    journal
        .retain("published".into(), json!({"count": 0}))
        .expect("terminal still fits");
    let complete = fs::read(&path).expect("full journal");
    drop(journal);
    let mut journal = open_journal(&path, pin).expect("cold complete journal");
    journal
        .retain_reserving("request".into(), json!(1), future)
        .expect("no revived allowance");
    assert!(journal.reserved.is_empty());
    assert_eq!(fs::read(&path).expect("no new frame"), complete);
}

#[test]
fn byte_capacity_cannot_be_consumed_by_an_unrelated_record() {
    let root = tempfile::tempdir().expect("directory");
    let path = root.path().join("source");
    let pin = Digest32::of_bytes(b"byte-profile");
    let mut journal = open_journal(&path, pin).expect("owner");
    let future = BTreeMap::from([("result".to_string(), MAX_FRAME)]);
    journal
        .retain_reserving("input".into(), json!(1), future.clone())
        .expect("input");
    let large = json!("x".repeat(MAX_FRAME - 256));
    for index in 0..31 {
        journal
            .retain(format!("prior:{index}"), large.clone())
            .expect("bounded prior bytes");
    }
    let before = fs::read(&path).expect("retained prefix");
    assert!(journal.retain("unrelated".into(), large.clone()).is_err());
    assert_eq!(fs::read(&path).expect("reserved space unchanged"), before);
    drop(journal);
    let mut journal = open_journal(&path, pin).expect("cold reservation");
    assert_eq!(journal.reserved, future);
    journal
        .retain("result".into(), large)
        .expect("reserved result still fits");
    assert!(journal.reserved.is_empty());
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
