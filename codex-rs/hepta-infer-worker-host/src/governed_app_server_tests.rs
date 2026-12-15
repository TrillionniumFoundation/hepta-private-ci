use super::*;

#[test]
fn reconciliation_policy_is_bounded() {
    assert!(HostedReconcilePolicy::new(Duration::ZERO, Duration::ZERO).is_err());
    assert!(
        HostedReconcilePolicy::new(Duration::from_secs(31), Duration::from_millis(20)).is_err()
    );
    assert!(HostedReconcilePolicy::new(Duration::from_secs(2), Duration::from_secs(3)).is_err());
    assert!(HostedReconcilePolicy::new(Duration::from_secs(2), Duration::from_millis(100)).is_ok());
}

#[test]
fn metric_snapshot_preserves_unknown_usage() {
    let metrics = HostedWorkerMetrics::default();
    metrics.observe_output(&NativeRunOutput {
        thread_id: "thread".to_string(),
        turn_id: String::new(),
        model: "model".to_string(),
        model_provider: "provider".to_string(),
        status: crate::native_app_server::NativeRunStatus::Indeterminate,
        boundary_status: crate::native_app_server::NativeBoundaryStatus::Indeterminate,
        output: String::new(),
        observed_output_tokens: None,
        terminal_observed: false,
        stop_reason: Some("unknown".to_string()),
        owner_authority: crate::native_app_server::NativeOwnerAuthority::Unverified,
        codex_terminal_correlation_digest: None,
    });
    let snapshot = metrics.snapshot();
    assert_eq!(snapshot.indeterminate_returns, 1);
    assert_eq!(snapshot.held_reservations, 1);
    assert_eq!(snapshot.missing_usage, 1);
}
