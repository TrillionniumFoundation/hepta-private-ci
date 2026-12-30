use super::ProcessState;
use pretty_assertions::assert_eq;

#[test]
fn failure_and_missing_status_do_not_become_observed_exit() {
    for state in [
        ProcessState::default().failed("lost".to_string()),
        ProcessState::default().exited(/*exit_code*/ None),
    ] {
        assert!(!state.has_exited);
        assert_eq!(state.exit_code, None);
        assert!(state.failure_message.is_some());
    }
}

#[test]
fn a_real_exit_survives_later_failure_and_preserves_the_first_error() {
    let failed = ProcessState::default().failed("first".to_string());
    let observed = failed.exited(Some(-1)).failed("second".to_string());
    assert!(observed.has_exited);
    assert_eq!(observed.exit_code, Some(-1));
    assert_eq!(observed.failure_message.as_deref(), Some("first"));
}
