use pretty_assertions::assert_eq;

use super::*;
use crate::durable_control::capture::native_capture_request_v1;
use codex_hepta_types::Digest32;

fn start_with_limit(
    control: &mut DurableInferenceControl,
    id: &str,
    maximum_in_flight: usize,
) -> Result<(), Error> {
    control.reserve_native(request(id), maximum_in_flight)?;
    control.dispatch_native(id, dispatch())?;
    control.native_started(id, "turn-1".to_string())?;
    Ok(())
}

#[test]
fn journal_compaction_reclaims_refinements_and_preserves_exact_replay() {
    let path = path("compaction-replay");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 16).unwrap();
    start(&mut control, "r1");
    let mut observed = output(NativeRunStatus::Completed, Some(0));
    observed.output = "x".repeat(/*n*/ 256 * 1024);
    for tokens in 0..12 {
        observed.observed_output_tokens = Some(tokens);
        control.settle_native("r1", observed.clone()).unwrap();
    }
    let expected = control.native_record("r1").unwrap().clone();
    let before = control.journal_capacity_status();
    let receipt = control.compact_journal().unwrap();
    let after = control.journal_capacity_status();
    assert_eq!(receipt.before_bytes, before.journal_bytes);
    assert_eq!(receipt.after_bytes, after.journal_bytes);
    assert!(receipt.after_bytes < receipt.before_bytes);
    assert_eq!(receipt.native_records, 1);
    assert_eq!(receipt.reserved_headroom_bytes, 0);
    assert_eq!(after.reserved_headroom_bytes, 0);
    // The replacement inode is locked before rename and remains the owner's
    // locked writer after compaction; path replacement never opens a double-writer gap.
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 16),
        Err(Error::WriterUnavailable)
    ));
    drop(control);

    let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 16).unwrap();
    assert_eq!(reopened.native_record("r1"), Some(&expected));
    let bytes_before_duplicate = reopened.journal_capacity_status().journal_bytes;
    assert_eq!(reopened.settle_native("r1", observed).unwrap(), expected);
    assert_eq!(
        reopened.journal_capacity_status().journal_bytes,
        bytes_before_duplicate
    );
    drop(reopened);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn checkpoint_roundtrips_every_reachable_native_state_shape() {
    fn compact_reopen_exact(
        path: PathBuf,
        mut control: DurableInferenceControl,
    ) -> Result<(), Box<dyn std::error::Error>> {
        let expected = control.native.records.clone();
        let expected_active = control.native.in_flight_count;
        let expected_headroom = control.journal_capacity_status().reserved_headroom_bytes;
        control.compact_journal()?;
        assert_eq!(
            control.journal_capacity_status().reserved_headroom_bytes,
            expected_headroom
        );
        drop(control);
        let reopened = DurableInferenceControl::open(&path, /*capacity*/ 64)?;
        assert_eq!(reopened.native.records, expected);
        assert_eq!(reopened.native.in_flight_count, expected_active);
        assert_eq!(
            reopened.journal_capacity_status().reserved_headroom_bytes,
            expected_headroom
        );
        drop(reopened);
        std::fs::remove_file(path)?;
        Ok(())
    }

    // Preserve all seven original active state shapes in one checkpoint.
    // The current tighter terminal bound can admit more than seven identities.
    let active_path = path("checkpoint-active-shapes");
    let mut active = DurableInferenceControl::open(&active_path, /*capacity*/ 64).unwrap();
    active
        .reserve_native(request("reserved"), /*maximum_in_flight*/ 16)
        .unwrap();

    active
        .reserve_native(request("dispatching"), /*maximum_in_flight*/ 16)
        .unwrap();
    active.dispatch_native("dispatching", dispatch()).unwrap();

    start_with_limit(&mut active, "running", /*maximum_in_flight*/ 16)
        .expect("reserve and start native shape");

    active
        .reserve_native(request("cancel-dispatching"), /*maximum_in_flight*/ 16)
        .unwrap();
    active
        .dispatch_native("cancel-dispatching", dispatch())
        .unwrap();
    active.cancel_native("cancel-dispatching").unwrap();

    start_with_limit(&mut active, "cancel-running", /*maximum_in_flight*/ 16)
        .expect("reserve and start native shape");
    active.cancel_native("cancel-running").unwrap();

    start_with_limit(
        &mut active,
        "indeterminate-observation",
        /*maximum_in_flight*/ 16,
    )
    .expect("reserve and start native shape");
    active
        .settle_native(
            "indeterminate-observation",
            output(NativeRunStatus::Indeterminate, /*tokens*/ None),
        )
        .unwrap();

    active
        .reserve_native(request("unsafe-rejection"), /*maximum_in_flight*/ 16)
        .unwrap();
    active
        .dispatch_native("unsafe-rejection", dispatch())
        .unwrap();
    active
        .reject_native_before_start(
            "unsafe-rejection",
            NativeDispatchRejection {
                status: NativeDispatchRejectionStatus::Rejected,
                reason: "provider acceptance is unknown".to_string(),
                response_digest: "7".repeat(/*n*/ 64),
                retry_safe_before_admission: false,
            },
        )
        .unwrap();
    assert_eq!(active.native.in_flight_count, 7);
    compact_reopen_exact(active_path, active).expect("exact native checkpoint replay");

    // Released variants do not consume future-terminal headroom. Include an
    // observed-then-cancelled active record plus every release construction.
    let released_path = path("checkpoint-released-shapes");
    let mut released = DurableInferenceControl::open(&released_path, /*capacity*/ 64).unwrap();

    start_with_limit(
        &mut released,
        "observed-then-cancelled",
        /*maximum_in_flight*/ 16,
    )
    .expect("reserve and start native shape");
    released
        .settle_native(
            "observed-then-cancelled",
            output(NativeRunStatus::Indeterminate, /*tokens*/ None),
        )
        .unwrap();
    released.cancel_native("observed-then-cancelled").unwrap();

    released
        .reserve_native(request("pre-dispatch-stop"), /*maximum_in_flight*/ 16)
        .unwrap();
    released
        .stop_native_before_dispatch("pre-dispatch-stop", "cancelled locally".to_string())
        .unwrap();

    released
        .reserve_native(request("pre-effect-abort"), /*maximum_in_flight*/ 16)
        .unwrap();
    let (_, token) = released
        .dispatch_native_with_pre_effect_abort("pre-effect-abort", dispatch())
        .unwrap();
    released
        .abort_native_before_effect(token, "final-use denied".to_string())
        .unwrap();

    released
        .reserve_native(request("safe-rejection"), /*maximum_in_flight*/ 16)
        .unwrap();
    released
        .dispatch_native("safe-rejection", dispatch())
        .unwrap();
    released
        .reject_native_before_start(
            "safe-rejection",
            NativeDispatchRejection {
                status: NativeDispatchRejectionStatus::Overloaded,
                reason: "rejected before admission".to_string(),
                response_digest: "8".repeat(/*n*/ 64),
                retry_safe_before_admission: true,
            },
        )
        .unwrap();

    start_with_limit(&mut released, "completed", /*maximum_in_flight*/ 16)
        .expect("reserve and start native shape");
    released
        .settle_native("completed", output(NativeRunStatus::Completed, Some(2)))
        .unwrap();

    start_with_limit(
        &mut released,
        "cancelled-terminal",
        /*maximum_in_flight*/ 16,
    )
    .expect("reserve and start native shape");
    released.cancel_native("cancelled-terminal").unwrap();
    released
        .settle_native(
            "cancelled-terminal",
            output(NativeRunStatus::Interrupted, /*tokens*/ None),
        )
        .unwrap();

    released
        .reserve_native(request("unsafe-reconciled"), /*maximum_in_flight*/ 16)
        .unwrap();
    released
        .dispatch_native("unsafe-reconciled", dispatch())
        .unwrap();
    released
        .reject_native_before_start(
            "unsafe-reconciled",
            NativeDispatchRejection {
                status: NativeDispatchRejectionStatus::Rejected,
                reason: "outcome initially unknown".to_string(),
                response_digest: "9".repeat(/*n*/ 64),
                retry_safe_before_admission: false,
            },
        )
        .unwrap();
    released
        .settle_native(
            "unsafe-reconciled",
            output(NativeRunStatus::Completed, Some(3)),
        )
        .unwrap();

    start_with_limit(&mut released, "late-usage", /*maximum_in_flight*/ 16)
        .expect("reserve and start native shape");
    released
        .settle_native(
            "late-usage",
            output(NativeRunStatus::Completed, /*tokens*/ None),
        )
        .unwrap();
    released
        .settle_native("late-usage", output(NativeRunStatus::Completed, Some(4)))
        .unwrap();

    assert_eq!(released.native.in_flight_count, 1);
    compact_reopen_exact(released_path, released).expect("exact native checkpoint replay");
}

#[test]
fn reserved_terminal_headroom_rejects_new_work_but_closes_accepted_run() {
    let path = path("terminal-headroom");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).unwrap();
    let large_output = "\0".repeat(/*n*/ 850_000);

    // Retain the original ten complete bodies, then bind the physical byte
    // boundary to the current tighter terminal headroom below.
    for index in 0..10 {
        let id = format!("history-{index}");
        control
            .reserve_native(request(&id), /*maximum_in_flight*/ 2)
            .unwrap();
        control.dispatch_native(&id, dispatch()).unwrap();
        control.native_started(&id, "turn-1".to_string()).unwrap();
        let mut terminal = output(NativeRunStatus::Completed, Some(index));
        terminal.output = large_output.clone();
        control.settle_native(&id, terminal).unwrap();
    }
    let compacted = control.compact_journal().unwrap();
    assert_eq!(compacted.reserved_headroom_bytes, 0);

    // A completed capture binds a real retained native cut. Keep it intact so
    // the existing native-only automatic archive cannot erase this WAL limit.
    start_with_limit(&mut control, "capture-owner", /*maximum_in_flight*/ 2).unwrap();
    let mut captured_output = output(NativeRunStatus::Completed, Some(0));
    captured_output.owner_authority = NativeOwnerAuthority::ObservedReady;
    let captured_native = control
        .settle_native("capture-owner", captured_output)
        .unwrap();
    let capture = native_capture_request_v1(
        &captured_native,
        Digest32::of_bytes(b"ledger"),
        Digest32::of_bytes(b"observer"),
        Digest32::of_bytes(b"predecessor"),
        "{}".to_string(),
    )
    .unwrap();
    control.begin_native_capture(capture.clone()).unwrap();
    let captured = control
        .record_native_capture_response(
            "capture-owner",
            &capture.attempt_id,
            &capture.request_digest,
            "{}".to_string(),
        )
        .unwrap();
    assert_eq!(control.capture.pending_response_bytes(), 0);
    // The old fixture used the full line-limit reserve. Current admission uses
    // the tighter bounded terminal encoding, so the same ten bodies leave more
    // than two reserves free. Add only inert newline bytes through the held File
    // to restore the original one-admits/two-reject boundary without changing
    // any retained request, terminal body, or production capacity policy.
    use std::io::Write;
    // Stay above the unchanged automatic-archive margin while retaining the
    // original strictly between one and two native terminal reservations.
    let target_free =
        COMPACTION_HEADROOM_BYTES + (2 * TERMINAL_HEADROOM_BYTES - COMPACTION_HEADROOM_BYTES) / 2;
    let padding_bytes = control
        .journal_capacity_status()
        .admissible_bytes
        .checked_sub(target_free)
        .expect("original bodies leave the current boundary available");
    let padding_bytes = usize::try_from(padding_bytes).expect("bounded journal padding");
    control.file.write_all(&vec![b'\n'; padding_bytes]).unwrap();
    control.file.flush().unwrap();
    control.file.sync_all().unwrap();
    control.journal_bytes = control.file.metadata().unwrap().len();
    let before_live = control.journal_capacity_status();
    assert!(before_live.admissible_bytes > TERMINAL_HEADROOM_BYTES);
    assert!(before_live.admissible_bytes < 2 * TERMINAL_HEADROOM_BYTES);

    control
        .reserve_native(request("live"), /*maximum_in_flight*/ 2)
        .unwrap();
    let live_reserved = control.journal_capacity_status();
    assert_eq!(
        live_reserved.reserved_headroom_bytes,
        TERMINAL_HEADROOM_BYTES
    );
    assert_eq!(
        control.reserve_native(request("blocked"), /*maximum_in_flight*/ 2),
        Err(Error::CapacityExceeded)
    );
    assert!(control.native_record("blocked").is_none());

    control.dispatch_native("live", dispatch()).unwrap();
    control
        .native_started("live", "turn-1".to_string())
        .unwrap();
    let mut terminal = output(NativeRunStatus::Completed, Some(7));
    terminal.output = "\0".repeat(/*n*/ 1024 * 1024);
    let settled = control.settle_native("live", terminal.clone()).unwrap();
    assert_eq!(settled.state, NativeReservationState::Released);
    assert_eq!(control.journal_capacity_status().reserved_headroom_bytes, 0);
    assert_eq!(control.settle_native("live", terminal).unwrap(), settled);
    drop(control);

    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 32).unwrap();
    assert_eq!(reopened.native_record("live"), Some(&settled));
    assert_eq!(
        reopened.native_capture_record("capture-owner").unwrap(),
        Some(&captured)
    );
    assert!(reopened.native_record("blocked").is_none());
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        0
    );
    drop(reopened);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn unsafe_dispatch_rejection_reconciles_to_terminal_after_reopen() {
    let path = path("unsafe-rejection-reconcile");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    control.dispatch_native("r1", dispatch()).unwrap();
    let indeterminate = control
        .reject_native_before_start(
            "r1",
            NativeDispatchRejection {
                status: NativeDispatchRejectionStatus::Rejected,
                reason: "provider may have accepted before returning the error".to_string(),
                response_digest: "9".repeat(/*n*/ 64),
                retry_safe_before_admission: false,
            },
        )
        .unwrap();
    assert_eq!(indeterminate.state, NativeReservationState::Indeterminate);
    assert_eq!(
        control.reserve_native(request("r2"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    drop(control);

    let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let terminal = output(NativeRunStatus::Completed, Some(13));
    let settled = reopened.settle_native("r1", terminal.clone()).unwrap();
    assert_eq!(settled.state, NativeReservationState::Released);
    assert_eq!(reopened.settle_native("r1", terminal).unwrap(), settled);
    reopened
        .reserve_native(request("r2"), /*maximum_in_flight*/ 1)
        .unwrap();
    drop(reopened);

    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("r1"), Some(&settled));
    assert_eq!(
        reopened.native_record("r2").unwrap().state,
        NativeReservationState::Reserved
    );
    drop(reopened);
    std::fs::remove_file(path).unwrap();
}
