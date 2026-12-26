//! Live pre-effect proofs remain tied to the owner that issued them.
use super::*;
use pretty_assertions::assert_eq;

#[derive(Clone, Copy, Debug)]
enum DispatchEntry {
    Local,
    Authorized,
    Bound,
}

fn prepare_owned_dispatch(
    control: &mut DurableInferenceControl,
    fixture: &AuthorityFixture,
    entry: DispatchEntry,
) -> (NativeRunRecord, NativePreEffectAbortToken) {
    control
        .reserve_native(request("request-1"), /*maximum_in_flight*/ 1)
        .unwrap();
    match entry {
        DispatchEntry::Local => control
            .dispatch_native_with_pre_effect_abort("request-1", dispatch("thread-1"))
            .unwrap(),
        DispatchEntry::Authorized => {
            control
                .bind_native_execution("request-1", &fixture.plan, NOW)
                .unwrap();
            control
                .dispatch_native_authorized_with_pre_effect_abort(
                    "request-1",
                    dispatch("thread-1"),
                    &fixture.plan,
                    NOW,
                )
                .unwrap()
        }
        DispatchEntry::Bound => {
            control
                .bind_native_execution("request-1", &fixture.plan, NOW)
                .unwrap();
            control
                .dispatch_native_bound_with_pre_effect_abort(
                    "request-1",
                    dispatch("thread-1"),
                    NOW,
                )
                .unwrap()
        }
    }
}

#[test]
fn pre_effect_proof_cannot_cross_live_journal_instances() {
    for entry in [
        DispatchEntry::Local,
        DispatchEntry::Authorized,
        DispatchEntry::Bound,
    ] {
        let first_paths = TestPaths::new(&format!("pre-effect-first-{entry:?}"));
        let second_paths = TestPaths::new(&format!("pre-effect-second-{entry:?}"));
        let fixture = authority_fixture("request-1");
        let mut first =
            DurableInferenceControl::open(&first_paths.journal, /*capacity*/ 8).unwrap();
        let mut second =
            DurableInferenceControl::open(&second_paths.journal, /*capacity*/ 8).unwrap();
        let (first_record, first_proof) = prepare_owned_dispatch(&mut first, &fixture, entry);
        let (second_record, second_proof) = prepare_owned_dispatch(&mut second, &fixture, entry);
        assert_eq!(first_record, second_record);
        let before = second.native.clone();
        let before_bytes =
            read_native_private_handle(&mut second.file, crate::durable_control::MAX_JOURNAL_BYTES)
                .unwrap();
        assert_eq!(
            second.abort_native_before_effect(first_proof, "other live owner".to_string()),
            Err(Error::AssignmentMismatch)
        );
        assert_eq!(second.native, before);
        assert_eq!(
            read_native_private_handle(
                &mut second.file,
                crate::durable_control::MAX_JOURNAL_BYTES
            )
            .unwrap(),
            before_bytes
        );
        let stopped = second
            .abort_native_before_effect(second_proof, "same live owner".to_string())
            .unwrap();
        assert_eq!(stopped.state, NativeReservationState::Released);
        assert_eq!(stopped.observation, None);
        assert_eq!(first.native_record("request-1"), Some(&first_record));
    }
}

#[test]
fn pre_effect_proof_does_not_survive_cold_reopen() {
    for entry in [
        DispatchEntry::Local,
        DispatchEntry::Authorized,
        DispatchEntry::Bound,
    ] {
        let paths = TestPaths::new(&format!("pre-effect-reopen-{entry:?}"));
        let fixture = authority_fixture("request-1");
        let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        let (record, proof) = prepare_owned_dispatch(&mut control, &fixture, entry);
        drop(control);

        let mut reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        assert_eq!(reopened.native_record("request-1"), Some(&record));
        let before = reopened.native.clone();
        let before_bytes =
            read_native_private_handle(&mut reopened.file, crate::durable_control::MAX_JOURNAL_BYTES)
                .unwrap();
        assert_eq!(
            reopened.abort_native_before_effect(proof, "old live owner".to_string()),
            Err(Error::AssignmentMismatch)
        );
        assert_eq!(
            reopened.stop_native_before_dispatch("request-1", "not a recovered proof".to_string()),
            Err(Error::InvalidTransition)
        );
        assert_eq!(
            reopened.reserve_native(request("request-2"), /*maximum_in_flight*/ 1),
            Err(Error::CapacityExceeded)
        );
        assert_eq!(reopened.native, before);
        assert_eq!(
            read_native_private_handle(
                &mut reopened.file,
                crate::durable_control::MAX_JOURNAL_BYTES
            )
            .unwrap(),
            before_bytes
        );
    }
}

#[test]
fn both_maintenance_formats_preserve_the_same_live_pre_effect_proof() {
    let paths = TestPaths::new("union-local-proof");
    let fixture = authority_fixture("request-1");
    let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("request-1"), /*maximum_in_flight*/ 1)
        .unwrap();
    control
        .bind_native_execution("request-1", &fixture.plan, NOW)
        .unwrap();
    let (_, token) = control
        .dispatch_native_authorized_with_pre_effect_abort(
            "request-1",
            dispatch("thread-1"),
            &fixture.plan,
            NOW,
        )
        .unwrap();
    let original = control.native_record("request-1").unwrap().clone();
    control.compact_native_journal().unwrap();
    control.compact_journal().unwrap();
    assert_eq!(control.native_record("request-1"), Some(&original));
    let stopped = control
        .abort_native_before_effect(token, "still proven before effect".to_string())
        .unwrap();
    assert_eq!(stopped.state, NativeReservationState::Released);
    drop(control);
    let reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&stopped));
    // Each modern maintenance call commits its own checkpoint generation.
    assert_eq!(reopened.native_metrics(NOW).checkpoint_generation, 2);
}
