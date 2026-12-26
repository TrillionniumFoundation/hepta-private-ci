#![allow(clippy::expect_used)]

use pretty_assertions::assert_eq;

use super::Fixture;
use super::maintenance;
use crate::AuthBusAuthorityError;
use crate::AuthBusMutationDisposition;
use crate::ReservationState;

#[tokio::test]
async fn partial_maintenance_commit_remains_reconcile_required_after_checkpoint_success() {
    let fixture = Fixture::new().await;
    let reservations = fixture.reservations().await;
    let setup_time = fixture
        .owner
        .effects()
        .observe_trusted_time_attestation(
            &fixture.signed(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await
        .expect("same actual trusted setup time");
    fixture
        .owner
        .effects()
        .cancel_reservation(
            &reservations[0].reservation_id,
            reservations[0].revision,
            setup_time,
        )
        .await
        .expect("a prior terminal reservation");
    sqlx::query(
        "CREATE TRIGGER inject_maintenance_compaction_failure
         BEFORE DELETE ON authbus_quota_reservation
         WHEN OLD.state = 'cancelled'
         BEGIN SELECT RAISE(ABORT, 'injected compaction failure'); END",
    )
    .execute(&fixture.owner.host.store.pool)
    .await
    .expect("compaction-only fault");
    let time = fixture
        .owner
        .effects()
        .observe_trusted_time_attestation(
            &fixture.signed(/*wall_time_ms*/ 3_000, /*source_revision*/ 2),
        )
        .await
        .expect("independently verified later time");
    let mut config = maintenance();
    config.terminal_compaction_before_ms = 3_000;
    let before = fixture.owner.read().owner_diagnostics().reconcile_required;
    let observation = fixture.owner.mutation_observation();
    let result = observation
        .scope(fixture.owner.admin().run_maintenance(&config, time))
        .await;
    assert!(matches!(result, Err(AuthBusAuthorityError::Storage(_))));
    let observed = observation.snapshot();
    assert_eq!(
        observed.disposition,
        Some(AuthBusMutationDisposition::ReconcileRequired)
    );
    assert_eq!(observed.returned_success, Some(false));
    assert!(!observed.checkpoint_pending);
    assert_eq!(
        fixture
            .owner
            .read()
            .reservation(&reservations[0].reservation_id)
            .await
            .expect("prior terminal")
            .state,
        ReservationState::Cancelled
    );
    assert_eq!(
        fixture
            .owner
            .read()
            .reservation(&reservations[1].reservation_id)
            .await
            .expect("committed first phase")
            .state,
        ReservationState::Expired
    );
    assert_eq!(
        fixture
            .owner
            .read()
            .quota_snapshot(&reservations[2].quota_key)
            .await
            .expect("live reservation remains held")
            .reserved,
        1
    );
    let snapshot = fixture
        .owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 3_000)
        .await
        .expect("published actual partial frontier");
    assert!(!snapshot.checkpoint_dirty);
    assert_eq!(snapshot.checkpoint.digest, snapshot.frontier_digest);
    assert_eq!(
        fixture.owner.read().owner_diagnostics().reconcile_required,
        before + 1
    );
    sqlx::query("DROP TRIGGER inject_maintenance_compaction_failure")
        .execute(&fixture.owner.host.store.pool)
        .await
        .expect("remove owned test fault");
    fixture.owner.close().await.expect("orderly close");
}

#[tokio::test]
async fn maintenance_input_rejection_is_not_a_domain_commit() {
    let fixture = Fixture::new().await;
    let time = fixture
        .owner
        .effects()
        .observe_trusted_time_attestation(
            &fixture.signed(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await
        .expect("actual trusted time");
    let before = fixture
        .owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
        .await
        .expect("before");
    let mut config = maintenance();
    config.sweep_limit = 0;
    let observation = fixture.owner.mutation_observation();
    let result = observation
        .scope(fixture.owner.admin().run_maintenance(&config, time))
        .await;
    assert!(matches!(
        result,
        Err(AuthBusAuthorityError::InvalidInput(_))
    ));
    assert_eq!(
        observation.snapshot().disposition,
        Some(AuthBusMutationDisposition::Rejected)
    );
    assert_eq!(
        fixture
            .owner
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
            .await
            .expect("after"),
        before
    );
    fixture.owner.close().await.expect("close");
}
