use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use pretty_assertions::assert_eq;

#[test]
fn split_genesis_preserves_literal_five_vector_values_and_rebinds_complete_context() {
    let mut config = definition().native;
    config.width = 10;
    config.top_k = 2;
    let mut drive = vec![0; 10];
    drive[0] = Q;
    drive[5] = Q / 2;
    let (parent, _) = checked(sparse_tick(
        &config,
        &SparseTick {
            scope_digest: d("parent-scope"),
            objective_digest: d("objective"),
            ndu_digest: d("ndu"),
            body_digest: d("parent-bundle"),
            input_digest: d("parent-input"),
            sequence: 1,
            monotonic_micros: 10,
            drive_q24: drive,
            prediction_q24: vec![0; 10],
        },
        /*previous*/ None,
    ));
    let plan = checked(CellStateSplitPlanV1::shared_partition(
        id("parent"),
        vec![id("left"), id("right")],
        vec![d("left-scope"), d("right-scope")],
        config.generation,
        checked(config.generation.next()),
        vec![(0..5).collect(), (5..10).collect()],
    ));
    let projected = checked(parent.split_state_v1(&plan));
    for (index, projected) in projected.into_iter().enumerate() {
        let mut child_config = config.clone();
        child_config.width = 5;
        child_config.top_k = 1;
        child_config.generation = checked(config.generation.next());
        child_config.model_digest = d(&format!("child-{index}-head"));
        checked(config.validate_partition_child(&child_config, &plan.temporal_partitions[index]));
        let body = d(&format!("child-{index}-bundle"));
        let migration = d("checked-migration-input");
        let seed = checked(parent.checked_split_seed(projected, &child_config, body, migration));
        let active = if index == 0 { Q } else { Q / 2 };
        let eligible = if index == 0 { Q } else { Q / 4 };
        let mut expected = SparseCheckpoint {
            config: checked(child_config.digest()),
            scope: plan.child_scopes[index],
            objective: d("objective"),
            body,
            projection_count: 0,
            sequence: 0,
            monotonic_micros: 10,
            predecessor: parent.digest(),
            input: migration,
            temporal: vec![active, 0, 0, 0, 0],
            activation: vec![active, 0, 0, 0, 0],
            activity: vec![Q, 0, 0, 0, 0],
            threshold: vec![7 * Q / 64, -Q / 64, -Q / 64, -Q / 64, -Q / 64],
            eligibility: vec![eligible, 0, 0, 0, 0],
            digest: Digest32::ZERO,
        };
        expected.digest = expected.calculate_digest();
        assert_eq!(seed, expected);
        let mut changed_body = seed.clone();
        changed_body.body = d("different-bundle");
        let mut changed_projection = seed.clone();
        changed_projection.projection_count = 1;
        assert_eq!(seed.digest(), changed_body.digest());
        assert_eq!(seed.digest(), changed_projection.digest());
        assert_ne!(seed, changed_body);
        assert_ne!(seed, changed_projection);
        assert_ne!(
            seed.split_context_digest(),
            changed_body.split_context_digest()
        );
        assert_ne!(
            seed.split_context_digest(),
            changed_projection.split_context_digest()
        );
    }
}
