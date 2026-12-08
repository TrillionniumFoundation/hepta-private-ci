use super::*;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|_| panic!("id"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn lane() -> CoherentLaneFSnapshotV1 {
    CoherentLaneFSnapshotV1 {
        objective_revision: 1,
        authority_epoch: 2,
        body_generation: 3,
        model_artifact_digest: digest("model"),
        ndu_artifact_digest: digest("ndu"),
        neuron_checkpoint_digest: digest("neuron"),
        prompt_registry_generation: 4,
        learning_artifact_generation: 5,
        context_schema_revision: 6,
    }
}

fn reference(now: u64) -> NduSnapshotRefV1 {
    NduSnapshotRefV1::from_lane_snapshot(
        &lane(),
        id("subject:1"),
        /*subject_revision*/ 7,
        digest("objective"),
        digest("fence"),
        digest("ndu-snapshot"),
        /*ndu_generation*/ 8,
        digest("preference"),
        digest("utility"),
        digest("risk"),
        digest("baseline"),
        /*valid_until_unix_ms*/ 100,
        now,
    )
    .unwrap_or_else(|error| panic!("reference: {error}"))
}

#[test]
fn binds_all_lane_fields_and_owner_digests() {
    let value = reference(/*now*/ 1);
    assert!(
        value
            .validate_against_lane(&lane(), /*now_unix_ms*/ 1)
            .is_ok()
    );
    assert_eq!(
        value.lane_snapshot_digest,
        lane().digest().unwrap_or_else(|_| panic!("lane"))
    );
    assert_eq!(value.snapshot_digest, value.canonical_digest());
}

#[test]
fn lane_drift_is_rejected() {
    let value = reference(/*now*/ 1);
    let mut drifted = lane();
    drifted.authority_epoch = 9;
    assert_eq!(
        value.validate_against_lane(&drifted, /*now_unix_ms*/ 1),
        Err(NduSnapshotRefError::LaneMismatch)
    );
}

#[test]
fn expiry_and_digest_mutation_fail_closed() {
    let mut value = reference(/*now*/ 1);
    assert_eq!(
        value.validate(/*now_unix_ms*/ 100),
        Err(NduSnapshotRefError::Expired)
    );
    value.subject_revision = 8;
    assert_eq!(
        value.validate(/*now_unix_ms*/ 1),
        Err(NduSnapshotRefError::DigestMismatch)
    );
}
