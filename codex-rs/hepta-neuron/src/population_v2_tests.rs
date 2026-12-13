use super::*;
use pretty_assertions::assert_eq;

#[path = "population_temporal_override_tests.rs"]
mod temporal_override;

fn checked<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

fn generation(value: u64) -> Generation {
    checked(Generation::new(value))
}

fn config() -> PopulationSparseConfigV2 {
    PopulationSparseConfigV2 {
        model_digest: Digest32::of_bytes(b"population-head"),
        normalization_digest: Digest32::of_bytes(b"population-normalization"),
        generation: generation(/*value*/ 7),
        temporal_width: 2,
        activation_width: 6,
        global_top_k: 1,
        temporal_decay_q24: Q / 2,
        projection: vec![
            TemporalProjectionEdgeV2 {
                source_temporal: 0,
                target_activation: 0,
                weight_q24: Q,
            },
            TemporalProjectionEdgeV2 {
                source_temporal: 1,
                target_activation: 1,
                weight_q24: Q,
            },
            TemporalProjectionEdgeV2 {
                source_temporal: 0,
                target_activation: 2,
                weight_q24: Q / 2,
            },
            TemporalProjectionEdgeV2 {
                source_temporal: 1,
                target_activation: 3,
                weight_q24: Q,
            },
            TemporalProjectionEdgeV2 {
                source_temporal: 0,
                target_activation: 4,
                weight_q24: Q / 4,
            },
            TemporalProjectionEdgeV2 {
                source_temporal: 1,
                target_activation: 5,
                weight_q24: Q / 2,
            },
        ],
        inhibition_gain_q24: Q,
        inhibition: Vec::new(),
        populations: vec![
            ActivationPopulationV2 {
                start: 0,
                len: 3,
                top_k: 1,
            },
            ActivationPopulationV2 {
                start: 3,
                len: 3,
                top_k: 1,
            },
        ],
        activity_decay_q24: Q / 2,
        target_activity_q24: Q / 2,
        threshold_rate_q24: Q / 16,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    }
}

fn tick(sequence: u64, micros: u64) -> PopulationSparseTickV2 {
    PopulationSparseTickV2 {
        scope_digest: Digest32::of_bytes(b"scope"),
        objective_digest: Digest32::of_bytes(b"objective"),
        ndu_digest: Digest32::of_bytes(b"ndu"),
        body_digest: Digest32::of_bytes(b"body"),
        input_digest: Digest32::of_bytes(format!("input:{sequence}").as_bytes()),
        sequence,
        monotonic_micros: micros,
        temporal_drive_q24: vec![Q, Q / 2],
        prediction_q24: vec![0; 6],
    }
}

#[test]
fn distinct_temporal_and_activation_dimensions_use_population_then_global_competition() {
    let config = config();
    let (checkpoint, receipt) = checked(population_sparse_tick_v2(
        &config,
        &tick(/*sequence*/ 1, /*micros*/ 10),
        /*previous*/ None,
    ));
    assert_eq!(checkpoint.temporal_q24().len(), 2);
    assert_eq!(checkpoint.activation_q24().len(), 6);
    assert_eq!(receipt.population_candidate_counts, vec![1, 1]);
    assert_eq!(
        receipt
            .activation_q24
            .iter()
            .enumerate()
            .filter(|(_, value)| **value > 0)
            .map(|(index, _)| index)
            .collect::<Vec<_>>(),
        vec![0]
    );
    assert!(receipt.requires_calibration);
    assert!(!receipt.authority.grants_any());
}

#[test]
fn population_profile_is_deterministic_and_supports_recurrent_successors() {
    let config = config();
    let first = checked(population_sparse_tick_v2(
        &config,
        &tick(/*sequence*/ 1, /*micros*/ 10),
        /*previous*/ None,
    ));
    assert_eq!(
        checked(population_sparse_tick_v2(
            &config,
            &tick(/*sequence*/ 1, /*micros*/ 10),
            /*previous*/ None
        )),
        first
    );
    let second = checked(population_sparse_tick_v2(
        &config,
        &tick(/*sequence*/ 2, /*micros*/ 20),
        Some(&first.0),
    ));
    assert_eq!(second.0.sequence(), 2);
    assert_eq!(second.1.checkpoint_before, first.0.digest());
}

#[test]
fn population_partition_must_be_complete_and_non_overlapping() {
    let mut invalid = config();
    invalid.populations[1].start = 2;
    assert_eq!(
        invalid.digest().err(),
        Some(PopulationSparseError::InvalidConfig)
    );
}

#[test]
fn every_activation_requires_a_registered_temporal_projection() {
    let mut invalid = config();
    invalid
        .projection
        .retain(|edge| edge.target_activation != 5);
    assert_eq!(
        invalid.digest().err(),
        Some(PopulationSparseError::InvalidConfig)
    );
}

fn projection_and_inhibition_configs() -> (PopulationSparseConfigV2, PopulationSparseConfigV2) {
    let mut projection = config();
    projection.projection = (0..projection.activation_width)
        .map(|target_activation| TemporalProjectionEdgeV2 {
            source_temporal: 0,
            target_activation,
            weight_q24: Q / 2,
        })
        .collect();
    let mut inhibition = projection.clone();
    projection.projection.push(TemporalProjectionEdgeV2 {
        source_temporal: 1,
        target_activation: 0,
        weight_q24: Q / 4,
    });
    inhibition.inhibition.push(InhibitoryEdge {
        source: 1,
        target: 0,
        weight_q24: Q / 4,
    });
    (projection, inhibition)
}

#[test]
fn projection_and_inhibition_parameters_have_distinct_identities() {
    let (projection, inhibition) = projection_and_inhibition_configs();
    let projection_digest = checked(projection.digest());
    let inhibition_digest = checked(inhibition.digest());
    let projected = checked(population_sparse_tick_v2(
        &projection,
        &tick(/*sequence*/ 1, /*micros*/ 10),
        /*previous*/ None,
    ));
    let inhibited = checked(population_sparse_tick_v2(
        &inhibition,
        &tick(/*sequence*/ 1, /*micros*/ 10),
        /*previous*/ None,
    ));
    assert_ne!(projected.1.activation_q24, inhibited.1.activation_q24);
    assert_ne!(projection_digest, inhibition_digest);
}

#[test]
fn a_projection_cannot_be_reinterpreted_as_inhibition_on_resume() {
    let (projection, inhibition) = projection_and_inhibition_configs();
    let prior = checked(population_sparse_tick_v2(
        &projection,
        &tick(/*sequence*/ 1, /*micros*/ 10),
        /*previous*/ None,
    ))
    .0;
    assert_eq!(
        population_sparse_tick_v2(
            &inhibition,
            &tick(/*sequence*/ 2, /*micros*/ 20),
            Some(&prior)
        ),
        Err(PopulationSparseError::ConfigDrift)
    );
}

#[test]
fn edge_order_does_not_change_parameter_identity_or_execution() {
    let (mut projection, _) = projection_and_inhibition_configs();
    projection.inhibition = vec![
        InhibitoryEdge {
            source: 0,
            target: 1,
            weight_q24: Q / 2,
        },
        InhibitoryEdge {
            source: 1,
            target: 0,
            weight_q24: Q / 4,
        },
    ];
    let mut reordered = projection.clone();
    reordered.projection.reverse();
    reordered.inhibition.reverse();
    assert_eq!(checked(projection.digest()), checked(reordered.digest()));
    let prior = checked(population_sparse_tick_v2(
        &projection,
        &tick(/*sequence*/ 1, /*micros*/ 10),
        /*previous*/ None,
    ))
    .0;
    assert_eq!(
        checked(population_sparse_tick_v2(
            &projection,
            &tick(/*sequence*/ 2, /*micros*/ 20),
            Some(&prior)
        )),
        checked(population_sparse_tick_v2(
            &reordered,
            &tick(/*sequence*/ 2, /*micros*/ 20),
            Some(&prior)
        ))
    );
}

#[test]
fn unframed_v2_checkpoint_requires_explicit_migration() {
    let (projection, _) = projection_and_inhibition_configs();
    let mut old = checked(population_sparse_tick_v2(
        &projection,
        &tick(/*sequence*/ 1, /*micros*/ 10),
        /*previous*/ None,
    ))
    .0;
    // This is the actual identity of both parameter configurations on the
    // unframed implementation. The numerical state is unchanged by framing.
    old.config =
        checked("8108423dcf9407431c342d50601065c43864520b88d6dfaa6272d8f51cb9fb67".parse());
    old.digest = checked(old.calculate_digest());
    assert_eq!(
        population_sparse_tick_v2(
            &projection,
            &tick(/*sequence*/ 2, /*micros*/ 20),
            Some(&old)
        ),
        Err(PopulationSparseError::ConfigDrift)
    );
}

#[test]
fn cell_split_supports_distinct_temporal_and_activation_partitions() {
    let config = config();
    let (checkpoint, _) = checked(population_sparse_tick_v2(
        &config,
        &tick(/*sequence*/ 1, /*micros*/ 10),
        /*previous*/ None,
    ));
    let plan = checked(CellStateSplitPlanV1::new(
        checked(codex_hepta_types::StableId::new("cell.parent")),
        vec![
            checked(codex_hepta_types::StableId::new("cell.child.a")),
            checked(codex_hepta_types::StableId::new("cell.child.b")),
        ],
        vec![
            Digest32::of_bytes(b"population-scope-a"),
            Digest32::of_bytes(b"population-scope-b"),
        ],
        generation(/*value*/ 7),
        generation(/*value*/ 8),
        vec![vec![0], vec![1]],
        vec![vec![0, 2, 4], vec![1, 3, 5]],
    ));
    let children = checked(checkpoint.split_state_v1(&plan));
    assert_eq!(children.len(), 2);
    assert_eq!(children[0].temporal_q24.len(), 1);
    assert_eq!(children[1].temporal_q24.len(), 1);
    assert_eq!(children[0].activation_q24.len(), 3);
    assert_eq!(children[1].activation_q24.len(), 3);
    assert!(
        children
            .iter()
            .all(crate::CellStateSplitChildV1::verify_digest)
    );
}
