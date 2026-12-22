//! Source-only regressions until root runs the real patched Rust consumer.
use super::*;
use codex_utils_hia_native::sqlite_error_capture::Effect;
use codex_utils_hia_native::sqlite_error_capture::ErrorFacts;
use codex_utils_hia_native::sqlite_error_capture::durable::DurableOpenFacts;
use pretty_assertions::assert_eq;

fn facts(returned: i32, extended: i32, message: &[u8]) -> ErrorFacts {
    ErrorFacts {
        capture_status: 1,
        returned,
        extended,
        message: message.to_vec(),
    }
}

fn configured_failure(stage: i32, rc: i32, extended: i32) -> DurableOpenEffect {
    let mut errors = std::array::from_fn(|_| ErrorFacts {
        capture_status: 0,
        returned: -1,
        extended: 0,
        message: Vec::new(),
    });
    errors[0] = facts(rc, extended, b"original initializer failure");
    errors[2] = facts(
        /*returned*/ 5,
        /*extended*/ 5,
        b"separate close failure",
    );
    let profile = DurableOpenFacts {
        version: 1,
        status: 1,
        open_had_handle: 1,
        extended_codes_called: 1,
        extended_codes_rc: 0,
        busy_timeout_called: 1,
        busy_timeout_rc: if stage == 2 { rc } else { 0 },
        pragmas_called: if stage == 3 { 1 } else { 0 },
        pragmas_rc: if stage == 3 { rc } else { -1 },
        first_failure_stage: stage,
        first_failure_rc: rc,
        ..Default::default()
    };
    let result = ResultSnapshot {
        bridge_status: 0,
        sqlite_rc: 0,
        cleanup_sqlite_rc: 5,
        request_event: 1,
        acknowledgement_event: 25,
        physical_slots_known: 1,
        connection_slot_live: 1,
        ..Default::default()
    };
    DurableOpenEffect {
        effect: Effect {
            returned: 0,
            result: Some(result),
            errors: Ok(errors),
            row: None,
        },
        profile,
    }
}

#[test]
fn pragma_failure_keeps_original_error_when_open_succeeded_and_close_failed() {
    let opened = configured_failure(/*stage*/ 3, /*rc*/ 787, /*extended*/ 787);
    let captured = initializer_error(&opened, UnlockNotify::Disabled)
        .unwrap()
        .unwrap();
    assert_eq!(captured.stage, Some(InitializerStage::Pragmas));
    assert_eq!(captured.effect.sqlite_rc, 0);
    assert_eq!(captured.effect.cleanup_sqlite_rc, 5);
    let database = captured.error.as_database_error().unwrap();
    assert_eq!(database.code().as_deref(), Some("787"));
    assert_eq!(database.message(), "original initializer failure");
}

#[test]
fn busy_timeout_is_not_misclassified_as_successful_open() {
    let opened = configured_failure(/*stage*/ 2, /*rc*/ 7, /*extended*/ 7);
    let captured = initializer_error(&opened, UnlockNotify::Enabled)
        .unwrap()
        .unwrap();
    assert_eq!(captured.stage, Some(InitializerStage::BusyTimeout));
    assert_eq!(
        captured
            .error
            .as_database_error()
            .unwrap()
            .code()
            .as_deref(),
        Some("7")
    );
    assert!(
        initializer_store_error(&opened, UnlockNotify::Disabled)
            .unwrap()
            .is_some()
    );
}

#[test]
fn null_open_handle_preserves_original_oom_even_when_raw_open_rc_is_zero() {
    let mut opened = configured_failure(/*stage*/ 2, /*rc*/ 7, /*extended*/ 7);
    opened.profile = DurableOpenFacts {
        version: 1,
        status: 1,
        first_failure_stage: 1,
        first_failure_rc: 0,
        ..Default::default()
    };
    let result = opened.effect.result.as_mut().unwrap();
    result.acknowledgement_event = 3;
    result.connection_slot_live = 0;
    let captured = initializer_error(&opened, UnlockNotify::Disabled)
        .unwrap()
        .unwrap();
    let sqlx::Error::Io(error) = captured.error else {
        panic!("expected original OOM");
    };
    assert_eq!(error.kind(), std::io::ErrorKind::OutOfMemory);
    assert_eq!(
        error.to_string(),
        "SQLite is unable to allocate memory to hold the sqlite3 object"
    );
}

#[test]
fn ambiguous_pragma_substage_cannot_invent_original_worker_behavior() {
    let misuse = configured_failure(/*stage*/ 3, /*rc*/ 21, /*extended*/ 21);
    assert!(matches!(
        initializer_error(&misuse, UnlockNotify::Disabled),
        Err(ConsumerIssue::Boundary(_))
    ));
    let locked = configured_failure(/*stage*/ 3, /*rc*/ 262, /*extended*/ 262);
    assert!(matches!(
        initializer_error(&locked, UnlockNotify::Enabled),
        Err(ConsumerIssue::Boundary(_))
    ));
}

#[test]
fn incomplete_primary_cannot_be_replaced_by_the_cleanup_error() {
    let mut opened = configured_failure(/*stage*/ 3, /*rc*/ 5, /*extended*/ 5);
    opened.effect.errors.as_mut().unwrap()[0].capture_status = 5;
    assert!(matches!(
        initializer_error(&opened, UnlockNotify::Disabled),
        Err(ConsumerIssue::Boundary(_))
    ));
}

#[test]
fn no_initializer_failure_does_not_claim_opened_or_resolve_quarantine() {
    let mut opened = configured_failure(/*stage*/ 3, /*rc*/ 5, /*extended*/ 5);
    opened.profile.first_failure_stage = 0;
    opened.profile.first_failure_rc = -1;
    opened.profile.busy_timeout_rc = 0;
    opened.profile.pragmas_rc = 0;
    opened.profile.configuration_calls_succeeded = 1;
    assert!(
        initializer_error(&opened, UnlockNotify::Disabled)
            .unwrap()
            .is_none()
    );
    assert_eq!(
        opened.effect.result.as_ref().unwrap().acknowledgement_event,
        25
    );
}
