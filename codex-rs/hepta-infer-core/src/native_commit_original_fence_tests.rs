use pretty_assertions::assert_eq;

use super::*;
use crate::durable_control::tests::held_journal_bytes;

#[test]
fn commit_rejects_foreign_and_global_events_before_the_journal_changes() {
    let path = path("commit-original-request-fence");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("one"), /*maximum_in_flight*/ 2)
        .unwrap();
    let before = control.native.records.clone();
    let slots = control.native.in_flight_count;
    let liability = control.native.required_headroom_bytes().unwrap();
    let bytes = held_journal_bytes(&control.file).unwrap();
    for event in [
        Event::Reserve {
            request: request("foreign"),
            maximum_in_flight: 2,
        },
        Event::CheckpointReference {
            generation: 1,
            checkpoint_path: path.with_extension("never-opened").display().to_string(),
            checkpoint_digest: "1".repeat(/*n*/ 64),
            archive_segment_digest: "2".repeat(/*n*/ 64),
            archive_chain_digest: "3".repeat(/*n*/ 64),
        },
    ] {
        assert_eq!(
            control.commit_native("one", event),
            Err(Error::AssignmentMismatch)
        );
        assert_eq!(control.native.records, before);
        assert_eq!(control.native.in_flight_count, slots);
        assert_eq!(control.native.required_headroom_bytes().unwrap(), liability);
        assert_eq!(held_journal_bytes(&control.file).unwrap(), bytes);
    }
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native.records, before);
    assert_eq!(reopened.native.in_flight_count, slots);
    assert_eq!(
        reopened.native.required_headroom_bytes().unwrap(),
        liability
    );
    drop(reopened);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn failed_append_fences_commit_before_transition_validation() {
    let path = path("commit-original-poison-fence");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("one"), /*maximum_in_flight*/ 2)
        .unwrap();
    let before = control.native.records.clone();
    let slots = control.native.in_flight_count;
    let liability = control.native.required_headroom_bytes().unwrap();
    let bytes = held_journal_bytes(&control.file).unwrap();
    let locked = std::mem::replace(&mut control.file, std::fs::File::open(&path).unwrap());
    assert!(matches!(
        control.stop_native_before_dispatch("one", "original read-only append failure".to_string()),
        Err(Error::Io(_))
    ));
    assert!(control.poisoned);
    control.file = locked;
    assert_eq!(
        control.commit_native(
            "one",
            Event::Started {
                request_id: "one".to_string(),
                turn_id: "turn-never-dispatched".to_string(),
            },
        ),
        Err(Error::WriterUnavailable)
    );
    assert_eq!(control.native.records, before);
    assert_eq!(control.native.in_flight_count, slots);
    assert_eq!(control.native.required_headroom_bytes().unwrap(), liability);
    assert_eq!(held_journal_bytes(&control.file).unwrap(), bytes);
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native.records, before);
    assert_eq!(reopened.native.in_flight_count, slots);
    assert_eq!(
        reopened.native.required_headroom_bytes().unwrap(),
        liability
    );
    drop(reopened);
    std::fs::remove_file(path).unwrap();
}
