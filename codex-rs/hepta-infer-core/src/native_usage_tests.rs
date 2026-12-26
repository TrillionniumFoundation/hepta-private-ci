//! Original compact-usage controls using the retained-file observation API.
use super::*;
use crate::durable_control::tests::held_journal_bytes;
use pretty_assertions::assert_eq;

#[test]
fn usage_delta_rejects_stale_predecessor_and_nonmonotonic_usage_before_append() {
    let path = path("usage-predecessor");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "live");
    let terminal = output(NativeRunStatus::Completed, /*tokens*/ Some(2));
    let settled = control.settle_native("live", terminal).unwrap();
    let bytes = control
        .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
        .unwrap();
    for (revision, tokens, expected_error) in [
        (settled.revision - 1, 3, Error::StaleRevision),
        (settled.revision, 1, Error::Conflict),
        (settled.revision, 2, Error::Conflict),
    ] {
        assert_eq!(
            control.commit_native(
                "live",
                Event::RefineUsage {
                    request_id: "live".into(),
                    expected_revision: revision,
                    observed_output_tokens: tokens,
                }
            ),
            Err(expected_error)
        );
        assert_eq!(control.native_record("live"), Some(&settled));
        assert_eq!(
            control
                .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
                .unwrap(),
            bytes
        );
    }
    let delta = Event::RefineUsage {
        request_id: "live".into(),
        expected_revision: settled.revision,
        observed_output_tokens: 3,
    };
    let mut replay = control.native.clone();
    replay.apply(delta.clone()).unwrap();
    assert_eq!(replay.apply(delta), Err(Error::StaleRevision));
}

#[test]
fn usage_optimization_does_not_hide_terminal_identity_or_body_mutation() {
    let path = path("usage-body-conflict");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "live");
    let terminal = output(NativeRunStatus::Completed, /*tokens*/ None);
    let settled = control.settle_native("live", terminal.clone()).unwrap();
    let bytes = control
        .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
        .unwrap();
    for variant in 0..5 {
        let mut changed = terminal.clone();
        changed.observed_output_tokens = Some(4);
        match variant {
            0 => changed.output.push('x'),
            1 => changed.thread_id.push('x'),
            2 => changed.turn_id.push('x'),
            3 => changed.status = NativeRunStatus::Failed,
            4 => changed.codex_terminal_correlation_digest = Some("0".repeat(/*n*/ 64)),
            _ => unreachable!(),
        }
        assert!(control.settle_native("live", changed).is_err());
        assert_eq!(control.native_record("live"), Some(&settled));
        assert_eq!(
            control
                .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
                .unwrap(),
            bytes
        );
    }
}

#[test]
fn terminal_without_usage_retains_settlement_liability_across_reopen() {
    let path = path("missing-usage-liability");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "live");
    let terminal = output(NativeRunStatus::Completed, /*tokens*/ None);
    let released = control.settle_native("live", terminal).unwrap();
    assert_eq!(released.state, NativeReservationState::Released);
    assert_eq!(control.native.in_flight_count, 0);
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        4 * 1024
    );
    control.compact_journal().unwrap();
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("live"), Some(&released));
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        4 * 1024
    );
}

#[test]
fn full_journal_accepts_small_usage_delta_without_rewriting_terminal_body() {
    let path = path("usage-at-full-byte-boundary");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "live");
    let mut terminal = output(NativeRunStatus::Completed, /*tokens*/ None);
    terminal.output = "\0".repeat(/*n*/ 1024 * 1024);
    control.settle_native("live", terminal.clone()).unwrap();
    maintenance::fill_admissible_bytes(&mut control);
    let full = control.journal_capacity_status();
    assert_eq!(full.admissible_bytes, 0);
    assert_eq!(full.reserved_headroom_bytes, USAGE_HEADROOM_BYTES);
    terminal.observed_output_tokens = Some(u64::MAX);
    let settled = control.settle_native("live", terminal.clone()).unwrap();
    let after = control.journal_capacity_status();
    assert!(after.journal_bytes > full.journal_bytes);
    assert!(after.journal_bytes - full.journal_bytes < USAGE_HEADROOM_BYTES);
    assert_eq!(after.reserved_headroom_bytes, 0);
    assert_eq!(control.native.in_flight_count, 0);
    assert_eq!(control.settle_native("live", terminal).unwrap(), settled);
    assert_eq!(control.journal_capacity_status(), after);
    drop(control);
    let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("live"), Some(&settled));
    assert_eq!(reopened.native.in_flight_count, 0);
    reopened.compact_journal().unwrap();
    drop(reopened);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("live"), Some(&settled));
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        0
    );
}

#[test]
fn failed_usage_append_preserves_missing_usage_and_poisoned_owner_cannot_retry() {
    let path = path("usage-write-failure");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "live");
    let terminal = output(NativeRunStatus::Completed, /*tokens*/ None);
    let before = control.settle_native("live", terminal.clone()).unwrap();
    let bytes = held_journal_bytes(&control.file).expect("held journal bytes");
    let writable = std::mem::replace(&mut control.file, std::fs::File::open(&path).unwrap());
    let mut usage = terminal;
    usage.observed_output_tokens = Some(5);
    assert!(matches!(
        control.settle_native("live", usage.clone()),
        Err(Error::Io(_))
    ));
    assert_eq!(control.native_record("live"), Some(&before));
    assert_eq!(control.native.in_flight_count, 0);
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        USAGE_HEADROOM_BYTES
    );
    assert!(control.poisoned);
    assert_eq!(
        control.settle_native("live", usage),
        Err(Error::WriterUnavailable)
    );
    assert_eq!(
        held_journal_bytes(&writable).expect("held journal bytes"),
        bytes
    );
    drop(writable);
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("live"), Some(&before));
}

#[test]
fn legacy_full_observation_usage_refinement_replays_and_compacts() {
    let path = path("legacy-usage-frame");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "live");
    control
        .settle_native("live", output(NativeRunStatus::Completed, /*tokens*/ None))
        .unwrap();
    let usage = output(NativeRunStatus::Completed, /*tokens*/ Some(9));
    let expected = control
        .commit_native(
            "live",
            Event::Observe {
                protected_output: None,
                request_id: "live".into(),
                output: usage,
            },
        )
        .unwrap();
    drop(control);
    let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("live"), Some(&expected));
    reopened.compact_journal().unwrap();
    drop(reopened);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("live"), Some(&expected));
}
