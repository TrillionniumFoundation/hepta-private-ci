use super::*;
use crate::FleetInitialState;
use crate::FleetProductConfig;

#[tokio::test]
async fn contending_supervisor_cannot_initialize_or_maintain_fleet_state() {
    let temporary = tempfile::tempdir().expect("fixture root");
    let fleet_root = HeptaFleetRoot::parse(temporary.path().join("fleet")).expect("fleet path");
    let registry = FleetRegistry::initialize(fleet_root.clone()).expect("registry");
    let _sole_owner = SingleInstanceLock::acquire(registry.layout().supervisor_lock())
        .expect("actual sole-owner lease");
    let state_root = registry.layout().state_root();
    let before = std::fs::read_dir(state_root)
        .expect("state before")
        .map(|entry| entry.expect("entry").file_name())
        .collect::<std::collections::BTreeSet<_>>();
    let cancellation = CancellationToken::new();
    let result = run_supervisord_with_fleet_controls(
        fleet_root,
        cancellation.clone(),
        None,
        FleetProductConfig {
            initial_state: FleetInitialState::CreateNew,
            final_use_profile: None,
            host_identity: None,
        },
    )
    .await;
    assert!(
        matches!(result, Err(SupervisorError::Io(error)) if error.kind() == ErrorKind::AddrInUse)
    );
    let after = std::fs::read_dir(state_root)
        .expect("state after")
        .map(|entry| entry.expect("entry").file_name())
        .collect::<std::collections::BTreeSet<_>>();
    assert_eq!(
        after, before,
        "a second product start must not publish fleet state before acquiring the Supervisor lease"
    );
    assert!(!cancellation.is_cancelled());
}
