use pretty_assertions::assert_eq;

use super::super::PopulationSparseError;
use super::super::Q;
use super::super::population_sparse_tick_v2;
use super::super::population_sparse_tick_v2_from_temporal_override;
use super::checked;
use super::config;
use super::projection_and_inhibition_configs;
use super::tick;

#[test]
fn borrowed_temporal_override_matches_materialized_v2_successors() {
    let config = config();
    let mut materialized_config = config.clone();
    materialized_config.temporal_decay_q24 = 0;
    let mut borrowed_previous = None;
    let mut materialized_previous = None;

    for (sequence, forwarded) in [(1, [Q / 3, Q / 4]), (2, [-Q / 2, Q])] {
        let input = tick(sequence, sequence * 10);
        let mut materialized_input = input.clone();
        materialized_input.temporal_drive_q24 = forwarded.to_vec();
        let borrowed = checked(population_sparse_tick_v2_from_temporal_override(
            &config,
            &input,
            &forwarded,
            borrowed_previous.as_ref(),
        ));
        let materialized = checked(population_sparse_tick_v2(
            &materialized_config,
            &materialized_input,
            materialized_previous.as_ref(),
        ));
        assert_eq!(borrowed, materialized);
        borrowed_previous = Some(borrowed.0);
        materialized_previous = Some(materialized.0);
    }
}

#[test]
fn temporal_override_cannot_reinterpret_projection_as_inhibition() {
    let (projection, inhibition) = projection_and_inhibition_configs();
    let forwarded = [Q, Q / 2];
    let prior = checked(population_sparse_tick_v2_from_temporal_override(
        &projection,
        &tick(/*sequence*/ 1, /*micros*/ 10),
        &forwarded,
        /*previous*/ None,
    ))
    .0;
    assert_eq!(
        population_sparse_tick_v2_from_temporal_override(
            &inhibition,
            &tick(/*sequence*/ 2, /*micros*/ 20),
            &forwarded,
            Some(&prior),
        ),
        Err(PopulationSparseError::ConfigDrift)
    );
}

#[test]
fn temporal_override_rejects_wrong_dimensions_and_unbounded_values() {
    let config = config();
    let input = tick(/*sequence*/ 1, /*micros*/ 10);
    for forwarded in [vec![Q], vec![9 * Q, 0]] {
        assert_eq!(
            population_sparse_tick_v2_from_temporal_override(
                &config, &input, &forwarded, /*previous*/ None,
            ),
            Err(PopulationSparseError::InvalidInput)
        );
    }
}
