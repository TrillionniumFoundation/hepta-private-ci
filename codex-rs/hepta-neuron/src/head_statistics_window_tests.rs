use super::*;
use crate::AnchoredHeadPriorV1;
use crate::CellHeadLearningDeclarationV1;
use crate::CellHeadV1;
use crate::HeadTrainingRowV1;
use crate::anchored_head_ridge_objective_v1;
use crate::canonical_cell_head_digest_v1;
use crate::propose_cell_head_ridge_v1;
use crate::solve_anchored_head_ridge_v1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn must<T, E: fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

fn fixture() -> (HeadLearningContractV1, AnchoredHeadPriorV1) {
    let actions = vec![must(StableId::new("action:one"))];
    let prior = must(AnchoredHeadPriorV1::new(
        /*feature_width*/ 1,
        actions.clone(),
        Q,
        vec![Q / 2, -Q / 4],
    ));
    let contract = HeadLearningContractV1 {
        encoder_digest: Digest32::of_bytes(b"fixed-encoder"),
        feature_schema_digest: Digest32::of_bytes(b"one-feature"),
        normalization_digest: Digest32::of_bytes(b"identity"),
        target_units_digest: Digest32::of_bytes(b"action:q24"),
        objective_digest: anchored_head_ridge_objective_v1(),
        prior_digest: prior.digest(),
        generation: must(Generation::new(/*value*/ 7)),
        feature_width: 1,
        action_ids: actions,
    };
    (contract, prior)
}

fn row(sample: u64, x: i64, y: i64) -> HeadTrainingRowV1 {
    HeadTrainingRowV1 {
        sample_id: Digest32::of_bytes(&sample.to_be_bytes()),
        features_q24: vec![x * Q],
        targets_q24: vec![y * Q],
    }
}

fn partition(
    id: &str,
    contract: &HeadLearningContractV1,
    rows: &[HeadTrainingRowV1],
) -> HeadStatisticsPartitionV1 {
    must(HeadStatisticsPartitionV1::new(
        must(StableId::new(id)),
        Digest32::of_bytes(id.as_bytes()),
        must(HeadStatisticsV1::from_rows(contract.clone(), rows)),
    ))
}

fn removal(partition: &HeadStatisticsPartitionV1) -> HeadStatisticsPartitionRemovalV1 {
    HeadStatisticsPartitionRemovalV1 {
        partition_id: partition.partition_id().clone(),
        expected_partition_digest: partition.digest(),
    }
}

fn window(contract: HeadLearningContractV1, maximum_partitions: usize) -> HeadStatisticsWindowV1 {
    must(HeadStatisticsWindowV1::new(
        must(StableId::new("window:test")),
        contract,
        maximum_partitions,
    ))
}

#[test]
fn withdrawal_equals_remaining_pooled_statistics_and_independent_rational_solution() {
    let (contract, prior) = fixture();
    let left = partition(
        "left",
        &contract,
        &[
            row(/*sample*/ 1, /*x*/ -1, /*y*/ 0),
            row(/*sample*/ 2, /*x*/ 0, /*y*/ 1),
        ],
    );
    let right = partition(
        "right",
        &contract,
        &[
            row(/*sample*/ 3, /*x*/ 1, /*y*/ 2),
            row(/*sample*/ 4, /*x*/ 2, /*y*/ 1),
        ],
    );
    let empty = window(contract.clone(), /*maximum_partitions*/ 2);
    let full = must(empty.revise(empty.digest(), &[], &[left.clone(), right.clone()]));
    let reversed = must(empty.revise(empty.digest(), &[], &[right.clone(), left.clone()]));
    assert_eq!(full, reversed);
    let snapshot = full.clone();
    let retained = must(full.revise(full.digest(), &[removal(&left)], &[]));
    let expected = must(HeadStatisticsV1::from_rows(
        contract,
        &[
            row(/*sample*/ 3, /*x*/ 1, /*y*/ 2),
            row(/*sample*/ 4, /*x*/ 2, /*y*/ 1),
        ],
    ));
    assert_eq!(retained.statistics(), Some(&expected));
    let solution = must(solve_anchored_head_ridge_v1(
        &expected,
        &prior,
        8 * Q as u64,
    ));
    assert_eq!(
        retained
            .statistics()
            .map(|stats| must(solve_anchored_head_ridge_v1(stats, &prior, 8 * Q as u64))),
        Some(solution.clone())
    );
    // Independent normal equations: [[6,3],[3,3]] w = [9/2,11/4].
    // Their exact solution is [7/12,1/3], rounded to nearest Q24 words.
    assert_eq!(solution.action_parameters_q24, vec![9_786_709, 5_592_405]);
    assert_eq!(retained.partition(left.partition_id()), None);
    assert_eq!(retained.partition(right.partition_id()), Some(&right));
    // Feed the retained union through the existing actual-head successor bridge.
    let cell = must(StableId::new("cell:window"));
    let weights = vec![Q / 2, 0, 0];
    let bias = vec![-Q / 4, 0, 0];
    let contract = retained.contract();
    let head_digest = canonical_cell_head_digest_v1(
        &cell,
        contract.generation,
        contract.encoder_digest,
        /*input_width*/ 1,
        /*action_width*/ 1,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ 0,
    );
    let source = must(CellHeadV1::new(
        cell,
        contract.generation,
        contract.encoder_digest,
        head_digest,
        /*input_width*/ 1,
        /*action_width*/ 1,
        weights,
        bias,
        /*abstain_threshold_q24*/ 0,
    ));
    let declaration = CellHeadLearningDeclarationV1 {
        semantic_owner_record_digest: Digest32::of_bytes(b"fixture:owner"),
        source_head_digest: source.head_digest(),
        contract: contract.clone(),
    };
    let Some(statistics) = retained.statistics() else {
        panic!("retained observations missing")
    };
    let candidate = must(propose_cell_head_ridge_v1(
        &source,
        &declaration,
        statistics,
        Q,
        8 * Q as u64,
    ));
    assert_eq!(candidate.solution(), &solution);
    assert_eq!(candidate.head().generation().get(), 8);
    assert_eq!(full, snapshot);
}

#[test]
fn empty_window_and_return_to_previous_data_keep_distinct_history() {
    let (contract, _) = fixture();
    let part = partition("one", &contract, &[row(/*sample*/ 1, /*x*/ 0, /*y*/ 1)]);
    let empty = window(contract, /*maximum_partitions*/ 1);
    let full = must(empty.revise(empty.digest(), &[], std::slice::from_ref(&part)));
    let cleared = must(full.revise(full.digest(), &[removal(&part)], &[]));
    assert_eq!(cleared.statistics(), None);
    assert_eq!(cleared.partition_count(), 0);
    assert_eq!(cleared.contract(), empty.contract());
    assert_eq!(
        (cleared.revision(), cleared.parent_digest()),
        (2, full.digest())
    );
    assert_ne!(cleared.digest(), empty.digest());
    let restored = must(cleared.revise(cleared.digest(), &[], std::slice::from_ref(&part)));
    assert_eq!(restored.statistics(), full.statistics());
    assert_ne!(restored.digest(), full.digest());
    assert_eq!(restored.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(
        restored.revise(full.digest(), &[removal(&part)], &[]),
        Err(HeadStatisticsWindowErrorV1::StaleWindow)
    );
}

#[test]
fn stale_unknown_duplicate_and_overlapping_changes_preserve_original_window() {
    use HeadStatisticsWindowErrorV1 as E;
    let (contract, _) = fixture();
    let part = partition("one", &contract, &[row(/*sample*/ 1, /*x*/ 0, /*y*/ 1)]);
    let overlap = partition("two", &contract, &[row(/*sample*/ 1, /*x*/ 0, /*y*/ 1)]);
    let empty = window(contract, /*maximum_partitions*/ 3);
    let full = must(empty.revise(empty.digest(), &[], std::slice::from_ref(&part)));
    let before = full.clone();
    let mut stale = removal(&part);
    stale.expected_partition_digest = overlap.digest();
    assert_eq!(
        full.revise(empty.digest(), &[], std::slice::from_ref(&overlap)),
        Err(E::StaleWindow)
    );
    assert_eq!(
        full.revise(full.digest(), &[stale], &[]),
        Err(E::StalePartition)
    );
    assert_eq!(
        full.revise(full.digest(), &[removal(&overlap)], &[]),
        Err(E::UnknownPartition)
    );
    assert_eq!(
        full.revise(full.digest(), &[removal(&part), removal(&part)], &[]),
        Err(E::DuplicatePartition)
    );
    assert_eq!(
        full.revise(full.digest(), &[], &[part]),
        Err(E::DuplicatePartition)
    );
    assert_eq!(
        full.revise(full.digest(), &[], &[overlap.clone(), overlap.clone()]),
        Err(E::DuplicatePartition)
    );
    assert_eq!(
        full.revise(full.digest(), &[], &[overlap]),
        Err(E::Statistics(HeadLearningErrorV1::DuplicateSample))
    );
    assert_eq!(full.revise(full.digest(), &[], &[]), Err(E::EmptyChange));
    assert_eq!(full, before);
}

#[test]
fn replacement_cannot_change_any_semantic_pin_even_when_all_old_blocks_are_removed() {
    let (contract, _) = fixture();
    let part = partition("one", &contract, &[row(/*sample*/ 1, /*x*/ 0, /*y*/ 1)]);
    let empty = window(contract.clone(), /*maximum_partitions*/ 1);
    let full = must(empty.revise(empty.digest(), &[], std::slice::from_ref(&part)));
    let before = full.clone();
    for pin in 0..8 {
        let mut changed = contract.clone();
        let other = Digest32::of_bytes(b"other-meaning");
        match pin {
            0 => changed.encoder_digest = other,
            1 => changed.feature_schema_digest = other,
            2 => changed.normalization_digest = other,
            3 => changed.target_units_digest = other,
            4 => changed.objective_digest = other,
            5 => changed.prior_digest = other,
            6 => changed.generation = must(Generation::new(/*value*/ 8)),
            7 => changed.action_ids = vec![must(StableId::new("other-action"))],
            _ => unreachable!(),
        }
        let replacement = partition("one", &changed, &[row(/*sample*/ 2, /*x*/ 1, /*y*/ 2)]);
        assert_eq!(
            full.revise(full.digest(), &[removal(&part)], &[replacement]),
            Err(HeadStatisticsWindowErrorV1::Statistics(
                HeadLearningErrorV1::ContractMismatch
            ))
        );
    }
    assert_eq!(full, before);
}

#[test]
fn full_row_window_accepts_atomic_replacement_and_rejects_intermediate_overflow() {
    let (contract, _) = fixture();
    let rows = (0..65_536)
        .map(|sample| row(sample, /*x*/ 0, /*y*/ 1))
        .collect::<Vec<_>>();
    let large = partition("old", &contract, &rows);
    let fresh = partition(
        "new",
        &contract,
        &[row(/*sample*/ 65_536, /*x*/ 1, /*y*/ 2)],
    );
    let empty = window(contract, /*maximum_partitions*/ 2);
    let full = must(empty.revise(empty.digest(), &[], std::slice::from_ref(&large)));
    let before_digest = full.digest();
    assert_eq!(
        full.revise(full.digest(), &[], std::slice::from_ref(&fresh)),
        Err(HeadStatisticsWindowErrorV1::Statistics(
            HeadLearningErrorV1::Capacity
        ))
    );
    let rolled = must(full.revise(
        full.digest(),
        &[removal(&large)],
        std::slice::from_ref(&fresh),
    ));
    assert_eq!(rolled.statistics(), Some(fresh.statistics()));
    assert_eq!(full.digest(), before_digest);
    assert_eq!(
        full.statistics().map(HeadStatisticsV1::sample_count),
        Some(65_536)
    );
}

#[test]
fn source_identity_and_partition_capacity_are_bound_before_adoption() {
    let (contract, _) = fixture();
    let one = partition("one", &contract, &[row(/*sample*/ 1, /*x*/ 0, /*y*/ 1)]);
    let two = partition("two", &contract, &[row(/*sample*/ 2, /*x*/ 1, /*y*/ 2)]);
    let renamed_source = must(HeadStatisticsPartitionV1::new(
        one.partition_id().clone(),
        Digest32::of_bytes(b"other-provenance"),
        one.statistics().clone(),
    ));
    assert_ne!(one.digest(), renamed_source.digest());
    assert_eq!(
        HeadStatisticsPartitionV1::new(
            one.partition_id().clone(),
            Digest32::ZERO,
            one.statistics().clone()
        ),
        Err(HeadStatisticsWindowErrorV1::InvalidSourceBinding)
    );
    let empty = window(contract.clone(), /*maximum_partitions*/ 1);
    assert_eq!(
        empty.revise(empty.digest(), &[], &[one.clone(), two.clone()]),
        Err(HeadStatisticsWindowErrorV1::PartitionCapacity)
    );
    let full = must(empty.revise(empty.digest(), &[], std::slice::from_ref(&one)));
    assert_eq!(
        full.revise(full.digest(), &[], std::slice::from_ref(&two)),
        Err(HeadStatisticsWindowErrorV1::PartitionCapacity)
    );
    let replacement =
        must(full.revise(full.digest(), &[removal(&one)], std::slice::from_ref(&two)));
    assert_eq!(replacement.statistics(), Some(two.statistics()));
    assert_eq!(
        HeadStatisticsWindowV1::new(
            must(StableId::new("window:invalid")),
            contract,
            /*maximum_partitions*/ 0
        ),
        Err(HeadStatisticsWindowErrorV1::InvalidCapacity)
    );
}
