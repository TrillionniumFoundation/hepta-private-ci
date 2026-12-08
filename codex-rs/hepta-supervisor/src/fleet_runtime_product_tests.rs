use super::*;
use codex_hepta_fleet::SystemFleetClock;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

#[test]
fn first_initialization_is_explicit_and_partial_state_is_never_recreated() {
    let directory = tempfile::tempdir().expect("fixture root");
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))
        .expect("private state");
    let root = directory.path().canonicalize().expect("physical state");
    assert!(
        open_initial_owner(
            &root,
            FleetInitialState::default(),
            Arc::new(SystemFleetClock)
        )
        .is_err()
    );
    assert_eq!(std::fs::read_dir(&root).expect("still empty").count(), 0);
    let owner = open_initial_owner(
        &root,
        FleetInitialState::CreateNew,
        Arc::new(SystemFleetClock),
    )
    .expect("explicit initial owner");
    let before = serde_json::to_vec(owner.state()).expect("exact complete state");
    drop(owner);
    assert!(
        open_initial_owner(
            &root,
            FleetInitialState::CreateNew,
            Arc::new(SystemFleetClock)
        )
        .is_err()
    );
    let reopened = open_initial_owner(
        &root,
        FleetInitialState::OpenExisting,
        Arc::new(SystemFleetClock),
    )
    .expect("strict reopen");
    assert_eq!(serde_json::to_vec(reopened.state()).expect("state"), before);
    drop(reopened);
    let core = root.join("fleet-allocation-v1");
    let retained = root.join("fixture-retained-core");
    std::fs::rename(&core, &retained).expect("retain evidence of missing core");
    assert!(
        open_initial_owner(
            &root,
            FleetInitialState::OpenExisting,
            Arc::new(SystemFleetClock)
        )
        .is_err()
    );
    assert!(
        open_initial_owner(
            &root,
            FleetInitialState::CreateNew,
            Arc::new(SystemFleetClock)
        )
        .is_err()
    );
    assert!(
        !core.exists(),
        "neither path recreates a missing core beside existing indexes"
    );
    assert!(retained.exists());
}

#[test]
fn product_configuration_preserves_legacy_and_defaults_explicit_product_to_reopen() {
    assert!(
        parse_fleet_product_config(None, None, None, None, false)
            .expect("legacy")
            .is_none()
    );
    let profile = Some(PathBuf::from("/configured/profile.json"));
    assert_eq!(
        parse_fleet_product_config(None, profile.clone(), None, None, false)
            .expect("configured")
            .expect("product")
            .initial_state,
        FleetInitialState::OpenExisting
    );
    assert_eq!(
        parse_fleet_product_config(Some("create-new"), None, None, None, false)
            .expect("create requested")
            .expect("product")
            .initial_state,
        FleetInitialState::CreateNew
    );
    assert!(parse_fleet_product_config(None, profile.clone(), None, None, true).is_err());
    assert!(parse_fleet_product_config(Some("reset"), None, None, None, false).is_err());
    assert!(parse_fleet_product_config(None, profile, Some("host".into()), None, false).is_err());
}

#[tokio::test]
async fn maintenance_error_and_join_error_cancel_and_drain_the_server() {
    for panic in [false, true] {
        let cancellation = CancellationToken::new();
        let server_cancel = cancellation.clone();
        let drained = Arc::new(AtomicBool::new(false));
        let server_drained = Arc::clone(&drained);
        let server = async move {
            server_cancel.cancelled().await;
            server_drained.store(true, Ordering::SeqCst);
            Ok(())
        };
        let maintenance = tokio::spawn(async move {
            if panic {
                panic!("owned fixture worker panic");
            }
            Err(SupervisorError::Invalid(
                "owned fixture maintenance error".into(),
            ))
        });
        let result = run_owned_services(server, maintenance, cancellation.clone()).await;
        assert!(result.is_err());
        assert!(cancellation.is_cancelled());
        assert!(
            drained.load(Ordering::SeqCst),
            "the server must finish its cancellation path before returning"
        );
    }
}

#[tokio::test]
async fn server_error_cancels_and_joins_its_owned_maintenance() {
    let cancellation = CancellationToken::new();
    let maintenance_cancel = cancellation.clone();
    let drained = Arc::new(AtomicBool::new(false));
    let maintenance_drained = Arc::clone(&drained);
    let maintenance = tokio::spawn(async move {
        maintenance_cancel.cancelled().await;
        maintenance_drained.store(true, Ordering::SeqCst);
        Ok(())
    });
    let server = async {
        Err(SupervisorError::Invalid(
            "exact fixture server failure".into(),
        ))
    };
    let result = run_owned_services(server, maintenance, cancellation.clone()).await;
    assert!(
        matches!(result, Err(SupervisorError::Invalid(message)) if message == "exact fixture server failure")
    );
    assert!(cancellation.is_cancelled());
    assert!(drained.load(Ordering::SeqCst));
}

#[test]
fn capacity_shrink_and_pressure_preserve_the_original_expiring_observation() {
    assert!(nonfatal_capacity_refresh(&DurableFleetError::Ledger(
        LeaseLedgerError::CapacityExceeded
    )));
    assert!(nonfatal_capacity_refresh(&DurableFleetError::Capacity(
        CapacityObservationError::PressureLimitExceeded {
            observed: 8_000,
            maximum: 5_000
        }
    )));
    assert!(!nonfatal_capacity_refresh(&DurableFleetError::Ledger(
        LeaseLedgerError::CorruptSnapshot
    )));
}

#[cfg(target_os = "linux")]
#[test]
fn actual_boot_uuid_uses_a_reopen_stable_monotonic_incarnation() {
    let observed =
        LocalFleetIdentityV2::discover(Some(("fixture-host".into(), "fixture-domain".into())))
            .expect("actual Linux boot observation")
            .expect("Linux identity");
    assert_eq!(
        observed.boot_id,
        std::fs::read_to_string("/proc/sys/kernel/random/boot_id")
            .expect("actual boot UUID")
            .trim()
    );
    let directory = tempfile::tempdir().expect("private fixture state");
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))
        .expect("private state");
    let mut owner = open_initial_owner(
        directory.path(),
        FleetInitialState::CreateNew,
        Arc::new(SystemFleetClock),
    )
    .expect("explicit new owner");
    let first = owner
        .observe_host_incarnation(
            &observed.host_id,
            &observed.failure_domain_id,
            &observed.boot_id,
        )
        .expect("record actual boot");
    assert_eq!(
        first, 1,
        "boot UUID hash bits are never treated as a generation"
    );
    drop(owner);
    let again =
        LocalFleetIdentityV2::discover(Some(("fixture-host".into(), "fixture-domain".into())))
            .expect("second actual observation")
            .expect("Linux identity");
    let mut owner = open_initial_owner(
        directory.path(),
        FleetInitialState::OpenExisting,
        Arc::new(SystemFleetClock),
    )
    .expect("strict reopen");
    assert_eq!(
        owner
            .observe_host_incarnation(&again.host_id, &again.failure_domain_id, &again.boot_id)
            .expect("same boot"),
        first
    );
}
