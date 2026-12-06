use super::CellSplitExecutionPlanV1;
use crate::durable::canonical_json;
use crate::durable::sha256;

use pretty_assertions::assert_eq;

fn plan() -> CellSplitExecutionPlanV1 {
    CellSplitExecutionPlanV1 {
        split_id: "split-42".into(),
        scope_digest: "11".repeat(32),
        parent_generation: 3,
        child_generation: 4,
        parent_artifact_digest: "22".repeat(32),
        child_artifact_digest: "33".repeat(32),
        ndu_snapshot_digest: "44".repeat(32),
        route_fence_digest: "55".repeat(32),
        owner_ids: [
            "artifact-cas-owner".into(),
            "state-migration-owner".into(),
            "cns-owner".into(),
            "supervisor-owner".into(),
        ],
    }
}

#[test]
fn frozen_split_plan_rejects_noncanonical_split_and_owner_ids() {
    assert!(plan().digest().is_ok());
    for invalid_id in ["../other", "parent/child", "line\nspoof", "nul\0id"] {
        let mut invalid_split = plan();
        invalid_split.split_id = invalid_id.into();
        assert!(
            invalid_split.digest().is_err(),
            "invalid split ID: {invalid_id:?}"
        );

        let mut invalid_owner = plan();
        invalid_owner.owner_ids[2] = invalid_id.into();
        assert!(
            invalid_owner.digest().is_err(),
            "invalid owner ID: {invalid_id:?}"
        );
    }
}

#[test]
fn invalid_frozen_plans_cannot_derive_a_trusted_effect_digest() {
    let original = plan();
    assert_eq!(
        original.digest().expect("validated plan"),
        sha256(&canonical_json(&original).expect("canonical plan"))
    );

    let mut invalid = original.clone();
    invalid.owner_ids[1] = invalid.owner_ids[0].clone();
    assert!(invalid.digest().is_err());

    invalid = original.clone();
    invalid.scope_digest = "00".repeat(32);
    assert!(invalid.digest().is_err());

    invalid = original.clone();
    invalid.child_generation = invalid.parent_generation;
    assert!(invalid.digest().is_err());

    invalid = original;
    invalid.split_id.clear();
    assert!(invalid.digest().is_err());
}
