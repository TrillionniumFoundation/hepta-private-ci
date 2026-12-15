//! Original compact-usage controls using the retained-file observation API.
use super::*;

#[test]
fn usage_delta_rejects_stale_predecessor_and_nonmonotonic_usage_before_append() {
    let path = path("usage-predecessor");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "live");
    let terminal = output(NativeRunStatus::Completed, Some(2));
    let settled = control.settle_native("live", terminal).unwrap();
    let bytes = control
        .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
        .unwrap();
    for (revision, tokens) in [
        (settled.revision - 1, 3),
        (settled.revision, 1),
        (settled.revision, 2),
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
            Err(Error::Conflict)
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
    assert_eq!(replay.apply(delta), Err(Error::Conflict));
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
