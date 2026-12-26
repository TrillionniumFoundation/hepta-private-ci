//! Lifecycle controls for the real observation state machine. Authored events
//! here do not replace the separate live-transport bridge tests.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn stopped_owner_keeps_pending_slot_until_settle_and_drops_old_material() {
    let owner = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
    let request = request("actual submitted input");
    owner.record_submitted_input("thread", "turn", &request[1]);
    let capture = pending(
        &owner,
        &request,
        ModelProviderRequestKind::Turn,
        /*ephemeral*/ false,
    )
    .unwrap();
    capture.observe_body(&input(&request));
    capture.observe_event(&final_item("late answer"));
    assert_eq!(owner.pending_count().unwrap(), 1);
    owner.stop().unwrap();
    assert!(owner.restart().is_err());
    owner.record_submitted_input("thread", "turn", &request[1]);
    assert!(owner.state.lock().unwrap().source.is_none());
    assert!(
        pending(
            &owner,
            &request,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false
        )
        .is_none()
    );
    capture.complete("response", Some(true));
    assert_eq!(owner.completed_count(), 0);
    assert_eq!(owner.pending_count().unwrap(), 0);
    owner.restart().unwrap();
    assert!(
        pending(
            &owner,
            &request,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false
        )
        .is_none()
    );
    owner.record_submitted_input("thread", "turn", &request[1]);
    let newer = pending(
        &owner,
        &request,
        ModelProviderRequestKind::Turn,
        /*ephemeral*/ false,
    )
    .unwrap();
    capture.complete("response", Some(true));
    drop(capture);
    assert_eq!(owner.pending_count().unwrap(), 1);
    drop(newer);
    assert_eq!(owner.pending_count().unwrap(), 0);
}

#[test]
fn stopping_discards_retained_record_but_cannot_revoke_an_exported_arc() {
    let owner = VisibleProviderCaptureV1::new(/*capacity*/ 2).unwrap();
    let request = request("actual submitted input");
    owner.record_submitted_input("thread", "turn", &request[1]);
    for _ in 0..2 {
        let capture = pending(
            &owner,
            &request,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false,
        )
        .unwrap();
        capture.observe_body(&input(&request));
        capture.observe_event(&final_item("final"));
        capture.complete("response", Some(true));
    }
    let exported = owner.take().unwrap();
    assert_eq!(owner.completed_count(), 1);
    owner.stop().unwrap();
    assert!(owner.take().is_none());
    assert_eq!(exported.final_text(), &["final".to_owned()]);
    owner.restart().unwrap();
    assert!(owner.state.lock().unwrap().source.is_none());
}
