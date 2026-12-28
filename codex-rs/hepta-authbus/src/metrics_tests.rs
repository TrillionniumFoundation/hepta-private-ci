#![cfg(test)]

use super::*;
use pretty_assertions::assert_eq;

fn fixture() -> AuthBusOperationalSnapshot {
    AuthBusOperationalSnapshot {
        observed_at_ms: 1_700_000_000_000,
        checkpoint_generation: 7,
        checkpoint_dirty: true,
        recovery_required: false,
        active_reservations: 9,
        expired_active_reservations: 2,
        indeterminate_reservations: 3,
        oldest_active_reservation_age_ms: 12_000,
        quota_available: 70,
        quota_reserved: 20,
        quota_consumed: 10,
        quota_utilization_basis_points: 3_000,
        active_issuer_epochs: 4,
        revoked_issuer_epochs: 5,
        retired_issuer_epochs: 6,
    }
}

#[test]
fn exports_all_gauges_without_identity_labels() {
    let text = fixture().prometheus_text().expect("snapshot exposition");
    assert_eq!(
        text.lines()
            .filter(|line| line.starts_with("# TYPE "))
            .count(),
        15
    );
    assert_eq!(
        text.lines().filter(|line| !line.starts_with('#')).count(),
        15
    );
    assert!(text.contains("hepta_authbus_checkpoint_dirty 1\n"));
    assert!(text.contains("hepta_authbus_recovery_required 0\n"));
    assert!(text.contains("hepta_authbus_quota_reserved 20\n"));
    assert!(!text.contains('{'));
    assert!(!text.contains("up "));
}

#[test]
fn rendering_an_old_snapshot_does_not_refresh_its_observation_time() {
    let snapshot = fixture();
    assert_eq!(
        snapshot.prometheus_text().expect("first render"),
        snapshot.prometheus_text().expect("second render")
    );
    assert!(
        snapshot
            .prometheus_text()
            .expect("render")
            .contains("hepta_authbus_observed_at_ms 1700000000000\n")
    );
}
