//! Configuration gates reuse the genuine signed production host and Fleet lock.
//! Path declarations are not assertions that the later runtime authentication ran.

use super::*;

fn capacity() -> crate::ObjectiveInputCapacityV1 {
    crate::ObjectiveInputCapacityV1 {
        maximum_records: 1,
        maximum_objective_bytes: 1_048_576,
    }
}

#[tokio::test]
async fn objective_memory_configuration_requires_explicit_authbus_and_profile() {
    let fixture = SnapshotFixture::new().await;
    assert!(fixture.config.objective_input_owner().is_none());
    let config = fixture
        .config
        .with_production_writer_host(Arc::clone(&fixture.host))
        .expect("real attached writer");
    let error = config
        .with_bounded_objective_input_owner(capacity())
        .err()
        .expect("missing input configuration");
    assert!(
        matches!(error, AgentdError::Invalid(message) if message.contains("AuthBus trust, checkpoint and Objective profile"))
    );
}

#[tokio::test]
async fn objective_memory_configuration_requires_production_host_and_same_identity() {
    let fixture = SnapshotFixture::new().await;
    let root = fixture.config.identity().run_root.clone();
    let config = fixture
        .config
        .with_authbus_trust_file(root.join("declared-trust.json"))
        .with_authbus_checkpoint_file(root.join("declared-checkpoint.json"))
        .with_objective_profile_file(root.join("declared-profile.json"));
    let error = config
        .with_bounded_objective_input_owner(capacity())
        .err()
        .expect("no attached production host");
    assert!(
        matches!(error, AgentdError::Invalid(message) if message.contains("attached production writer host"))
    );

    let fixture = SnapshotFixture::new().await;
    let root = fixture.config.identity().run_root.clone();
    let config = fixture
        .config
        .with_production_writer_host(Arc::clone(&fixture.host))
        .expect("signed production host")
        .with_authbus_trust_file(root.join("declared-trust.json"))
        .with_authbus_checkpoint_file(root.join("declared-checkpoint.json"))
        .with_objective_profile_file(root.join("declared-profile.json"))
        .with_bounded_objective_input_owner(capacity())
        .expect("explicit bounded configuration");
    let owner = config
        .objective_input_owner()
        .expect("configured process-local owner");
    owner
        .require_identity(config.identity())
        .expect("same locked Fleet identity");
    assert!(
        owner
            .get(&codex_hepta_types::StableId::new("unpublished").expect("ID"))
            .expect("read empty owner")
            .is_none()
    );
    let error = config
        .with_bounded_objective_input_owner(capacity())
        .err()
        .expect("single owner remains single");
    assert!(
        matches!(error, AgentdError::Invalid(message) if message.contains("already configured"))
    );
}
