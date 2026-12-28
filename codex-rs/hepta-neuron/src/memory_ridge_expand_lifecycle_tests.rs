use super::*;
use pretty_assertions::assert_eq;

#[test]
fn f05_disjoint_merge_commutes_with_expansion_but_old_import_retry_is_overlap() {
    let _scope = TraceScope::begin("F05");
    let anchor = artifact(/*shape*/ (1, 1, 1), &[Q as i16, 0], &[0, 0]);
    let mut left = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 8)).unwrap();
    let mut right = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 8)).unwrap();
    observe(
        &mut left,
        row(
            /*identity*/ 1,
            &[Q as i16],
            &[4 * Q],
            /*weight*/ 1,
        ),
    );
    observe(
        &mut right,
        row(
            /*identity*/ 2,
            &[-(Q as i16)],
            &[-4 * Q],
            /*weight*/ 1,
        ),
    );
    let mut combined = left.clone();
    assert_eq!(
        combined
            .merge_disjoint(combined.epoch_binding, combined.revision, &right)
            .unwrap(),
        MemoryCellRidgeMutationV1::Applied
    );
    let old_combined = combined.clone();
    let columns = [2048, 128];
    let left_expansion = left
        .expand_features(
            &anchor,
            &request(&left, &anchor, &columns, /*additional*/ 1),
        )
        .unwrap();
    let mut imported_left = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 8)).unwrap();
    assert_eq!(
        imported_left
            .merge_disjoint(imported_left.epoch_binding, imported_left.revision, &left)
            .unwrap(),
        MemoryCellRidgeMutationV1::Applied
    );
    assert_eq!(left.snapshot(), imported_left.snapshot());
    let imported_expansion = imported_left
        .expand_features(
            &anchor,
            &request(&imported_left, &anchor, &columns, /*additional*/ 1),
        )
        .unwrap();
    assert_eq!(
        left_expansion.state.statistics,
        imported_expansion.state.statistics
    );
    assert_ne!(
        left_expansion.receipt.historical_imports_digest,
        imported_expansion.receipt.historical_imports_digest
    );
    assert_ne!(
        left_expansion.receipt.request_digest,
        imported_expansion.receipt.request_digest
    );
    let mut expanded_left = left_expansion.state;
    let expanded_right = right
        .expand_features(
            &anchor,
            &request(&right, &anchor, &columns, /*additional*/ 1),
        )
        .unwrap()
        .state;
    let mut expanded_combined = combined
        .expand_features(
            &anchor,
            &request(&combined, &anchor, &columns, /*additional*/ 1),
        )
        .unwrap()
        .state;
    assert_eq!(
        expanded_left
            .merge_disjoint(
                expanded_left.epoch_binding,
                expanded_left.revision,
                &expanded_right
            )
            .unwrap(),
        MemoryCellRidgeMutationV1::Applied
    );
    assert_eq!(expanded_left.statistics, expanded_combined.statistics);
    assert_eq!(
        expanded_left.snapshot().contribution_set,
        expanded_combined.snapshot().contribution_set
    );
    assert_eq!(
        expanded_left
            .merge_disjoint(
                expanded_left.epoch_binding,
                expanded_left.revision,
                &expanded_right
            )
            .unwrap(),
        MemoryCellRidgeMutationV1::AlreadyMerged
    );
    let before = expanded_combined.clone();
    assert_eq!(
        expanded_combined.merge_disjoint(
            expanded_combined.epoch_binding,
            expanded_combined.revision,
            &expanded_right
        ),
        Err(MemoryCellRidgeErrorV1::Overlap)
    );
    unchanged(&expanded_combined, &before);
    assert_eq!(
        expanded_left.merge_disjoint(expanded_left.epoch_binding, expanded_left.revision, &right),
        Err(MemoryCellRidgeErrorV1::EpochMismatch)
    );
    assert_eq!(expanded_combined.imported, combined.imported);
    unchanged(&combined, &old_combined);
    emit(
        "F05",
        serde_json::json!({"exact_statistics_equal":true,"new_epoch_retry":"AlreadyMerged",
        "cross_expansion_historical_retry":"Overlap","old_epoch_shard":"EpochMismatch",
        "historical_imports_retained":1,"source_unchanged":true,"distinct_import_history_binds_distinct_request":true}),
    );
}

#[test]
fn f06_tombstone_zero_weight_retry_and_lifetime_capacity_survive() {
    let _scope = TraceScope::begin("F06");
    let anchor = artifact(/*shape*/ (1, 1, 1), &[Q as i16, 0], &[0, 0]);
    let mut state = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 3)).unwrap();
    let positive = row(
        /*identity*/ 1,
        &[Q as i16],
        &[4 * Q],
        /*weight*/ 1,
    );
    let zero = row(
        /*identity*/ 2,
        &[-(Q as i16)],
        &[-4 * Q],
        /*weight*/ 0,
    );
    let removed = row(/*identity*/ 3, &[0], &[Q], /*weight*/ 1);
    for observation in [positive, zero.clone(), removed.clone()] {
        observe(&mut state, observation);
    }
    assert_eq!(
        state
            .remove(state.epoch_binding, state.revision, removed.identity)
            .unwrap(),
        MemoryCellRidgeMutationV1::Applied
    );
    let before = state.clone();
    let mut expanded = state
        .expand_features(
            &anchor,
            &request(&state, &anchor, &[Q as i16, -1024], /*additional*/ 1),
        )
        .unwrap();
    assert_eq!(
        (
            expanded.receipt.reextracted_active_rows,
            expanded.receipt.retained_zero_weight_rows,
            expanded.receipt.retained_removed_identities
        ),
        (2, 1, 1)
    );
    assert_eq!(
        (
            expanded.state.snapshot().active_identities,
            expanded.state.snapshot().lifetime_identities,
            expanded.state.revision
        ),
        (2, 3, 5)
    );
    let IdentityRecord::Active(old_row) = state.identities.get(&zero.identity).unwrap() else {
        panic!("old active row");
    };
    let IdentityRecord::Active(new_row) = expanded.state.identities.get(&zero.identity).unwrap()
    else {
        panic!("new active row");
    };
    assert_eq!(old_row.observation, new_row.observation);
    assert_ne!(old_row.content_digest, new_row.content_digest);
    assert_eq!(
        expanded
            .state
            .observe(expanded.state.epoch_binding, expanded.state.revision, zero)
            .unwrap(),
        MemoryCellRidgeMutationV1::AlreadyPresent
    );
    assert_eq!(
        expanded.state.observe(
            expanded.state.epoch_binding,
            expanded.state.revision,
            removed
        ),
        Err(MemoryCellRidgeErrorV1::RemovedIdentity)
    );
    assert_eq!(
        expanded.state.observe(
            expanded.state.epoch_binding,
            expanded.state.revision,
            row(/*identity*/ 4, &[0], &[0], /*weight*/ 1)
        ),
        Err(MemoryCellRidgeErrorV1::Capacity)
    );
    unchanged(&state, &before);
    emit(
        "F06",
        serde_json::json!({"active":2,"lifetime":3,"zero_weight":1,"removed":1,
        "new_revision":5,"new_epoch_content_digest":true,"retry":"AlreadyPresent","capacity_reset":false}),
    );
}

fn expect_early_refusal(
    state: &MemoryCellRidgeStateV1,
    active: &MemoryCellArtifactV1,
    request: MemoryCellRidgeExpansionRequestV1,
    expected: MemoryCellRidgeExpansionErrorV1,
) {
    let before = state.clone();
    assert_eq!(
        state.expand_features(active, &request).unwrap_err(),
        expected
    );
    unchanged(state, &before);
}

#[test]
fn f07_invalid_bindings_dimensions_epoch_and_revision_refuse_before_feature_work() {
    let _scope = TraceScope::begin("F07");
    let anchor = artifact(/*shape*/ (1, 1, 1), &[Q as i16, 0], &[0, 0]);
    let mut state = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 8)).unwrap();
    observe(
        &mut state,
        row(
            /*identity*/ 1,
            &[Q as i16],
            &[4 * Q],
            /*weight*/ 1,
        ),
    );
    let base = request(&state, &anchor, &[Q as i16, 0], /*additional*/ 1);
    use MemoryCellRidgeExpansionErrorV1 as E;
    let mut changed = base.clone();
    changed.expected_epoch = digest(b"wrong");
    expect_early_refusal(
        &state,
        &anchor,
        changed,
        E::State(MemoryCellRidgeErrorV1::EpochMismatch),
    );
    let mut changed = base.clone();
    changed.expected_revision += 1;
    expect_early_refusal(
        &state,
        &anchor,
        changed,
        E::State(MemoryCellRidgeErrorV1::StaleRevision),
    );
    let mut changed = base.clone();
    changed.expected_active_digest = Digest32::ZERO;
    expect_early_refusal(&state, &anchor, changed, E::ActiveBinding);
    let mut changed = base.clone();
    changed.active_generation = 0;
    expect_early_refusal(&state, &anchor, changed, E::InvalidRequest);
    let mut changed = base.clone();
    changed.new_epoch = Digest32::ZERO;
    expect_early_refusal(&state, &anchor, changed, E::InvalidRequest);
    let mut changed = base.clone();
    changed.new_epoch = state.epoch.epoch;
    expect_early_refusal(&state, &anchor, changed, E::InvalidRequest);
    let mut changed = base.clone();
    changed.additional_hidden_width = 0;
    changed.first_layer_columns.clear();
    expect_early_refusal(&state, &anchor, changed, E::InvalidRequest);
    let mut changed = base.clone();
    changed.additional_hidden_width = 256;
    expect_early_refusal(&state, &anchor, changed, E::InvalidRequest);
    let mut changed = base.clone();
    changed.additional_hidden_width = usize::MAX;
    expect_early_refusal(&state, &anchor, changed, E::InvalidRequest);
    let mut changed = base.clone();
    changed.first_layer_columns.pop();
    expect_early_refusal(&state, &anchor, changed, E::InvalidRequest);
    let other = artifact(/*shape*/ (1, 1, 1), &[Q as i16 - 1, 0], &[0, 0]);
    let mut changed = base.clone();
    changed.expected_active_digest = other.digest;
    expect_early_refusal(
        &state,
        &other,
        changed,
        E::FeatureMap(MemoryCellHeadEditErrorV1::FeatureMapChanged),
    );
    let wider = artifact(/*shape*/ (1, 2, 1), &[0, 0, 0, 0], &[0, 0, 0]);
    let mut changed = base.clone();
    changed.expected_active_digest = wider.digest;
    expect_early_refusal(
        &state,
        &wider,
        changed,
        E::FeatureMap(MemoryCellHeadEditErrorV1::DimensionsDiffer),
    );
    // Internal finite test state, not a public statistics/deserialization entry.
    let mut overflow = state.clone();
    overflow.revision = u64::MAX;
    let mut changed = base;
    changed.expected_revision = u64::MAX;
    expect_early_refusal(
        &overflow,
        &anchor,
        changed,
        E::State(MemoryCellRidgeErrorV1::ArithmeticOverflow),
    );
    emit(
        "F07",
        serde_json::json!({"registered_refusals":13,"migration_hidden_calls":0,
        "migration_artifact_decodes":0,"source_unchanged":true,"private_revision_fault_labelled":true}),
    );
}

#[test]
fn f08_private_statistic_and_zero_weight_feature_corruption_are_detected() {
    let _scope = TraceScope::begin("F08");
    let anchor = artifact(/*shape*/ (1, 1, 1), &[0, 0], &[0, 0]);
    let mut state = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 8)).unwrap();
    observe(
        &mut state,
        row(
            /*identity*/ 1,
            &[Q as i16],
            &[4 * Q],
            /*weight*/ 0,
        ),
    );
    observe(
        &mut state,
        row(
            /*identity*/ 2,
            &[-(Q as i16)],
            &[-4 * Q],
            /*weight*/ 0,
        ),
    );
    use MemoryCellRidgeExpansionErrorV1 as E;
    for field in ["s", "b", "c", "shape", "cached_hidden"] {
        let mut corrupt = state.clone();
        match field {
            "s" => corrupt.statistics.s[0] += 1,
            "b" => corrupt.statistics.b[0] += 1,
            "c" => corrupt.statistics.c += 1,
            "shape" => {
                corrupt.statistics.s.pop();
            }
            "cached_hidden" => {
                let IdentityRecord::Active(row) = corrupt.identities.values_mut().next().unwrap()
                else {
                    panic!("active row");
                };
                assert_eq!(row.observation.weight, 0);
                row.hidden_q12[0] += 1;
            }
            _ => unreachable!(),
        }
        let before = corrupt.clone();
        let expected = match field {
            "shape" => E::State(MemoryCellRidgeErrorV1::InvalidStatistics),
            "cached_hidden" => E::RetainedFeaturesChanged,
            _ => E::StatisticsBlockChanged,
        };
        assert_eq!(
            corrupt
                .expand_features(
                    &anchor,
                    &request(&corrupt, &anchor, &[Q as i16, 0], /*additional*/ 1)
                )
                .unwrap_err(),
            expected
        );
        unchanged(&corrupt, &before);
    }
    emit(
        "F08",
        serde_json::json!({"internal_test_faults":["s","b","c","shape","cached_hidden"],
        "all_refused":true,"source_unchanged":true,"public_arbitrary_statistics_constructor":false}),
    );
}

#[test]
fn f09_removal_after_expansion_matches_exact_remaining_rows_and_one_anchor() {
    let _scope = TraceScope::begin("F09");
    let anchor = artifact(/*shape*/ (1, 1, 1), &[Q as i16, 0], &[0, 0]);
    let mut state = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 8)).unwrap();
    let first = row(
        /*identity*/ 1,
        &[Q as i16],
        &[4 * Q],
        /*weight*/ 2,
    );
    let second = row(
        /*identity*/ 2,
        &[-(Q as i16)],
        &[-4 * Q],
        /*weight*/ 3,
    );
    observe(&mut state, first.clone());
    observe(&mut state, second.clone());
    let source = state.clone();
    let mut expanded = state
        .expand_features(
            &anchor,
            &request(&state, &anchor, &[Q as i16, 2048], /*additional*/ 1),
        )
        .unwrap()
        .state;
    assert_eq!(
        expanded
            .remove(expanded.epoch_binding, expanded.revision, first.identity)
            .unwrap(),
        MemoryCellRidgeMutationV1::Applied
    );
    let mut rebuilt =
        MemoryCellRidgeStateV1::new(&expanded.anchor, expanded.epoch.clone()).unwrap();
    observe(&mut rebuilt, second);
    assert_eq!(expanded.statistics, rebuilt.statistics);
    assert_eq!(
        expanded
            .remove(expanded.epoch_binding, expanded.revision, first.identity)
            .unwrap(),
        MemoryCellRidgeMutationV1::AlreadyRemoved
    );
    assert_eq!(
        expanded.observe(expanded.epoch_binding, expanded.revision, first),
        Err(MemoryCellRidgeErrorV1::RemovedIdentity)
    );
    assert_eq!(
        (
            expanded.snapshot().active_identities,
            expanded.snapshot().lifetime_identities
        ),
        (1, 2)
    );
    unchanged(&state, &source);
    emit(
        "F09",
        serde_json::json!({"exact_statistics_equal_to_fresh_retained_rows":true,
        "anchor_count":1,"active":1,"lifetime":2,"remove_retry":"AlreadyRemoved","resurrection_refused":true}),
    );
}

#[test]
fn f10_maximum_expanded_shape_retains_checked_integer_statistics_without_solving() {
    let _scope = TraceScope::begin("F10");
    let anchor = artifact(
        /*shape*/ (512, 255, 16),
        &vec![32767; 513 * 255],
        &vec![32767; 256 * 16],
    );
    let mut config = epoch(/*capacity*/ 4096);
    config.lambda_raw = 1_u64 << 48;
    let mut state = MemoryCellRidgeStateV1::new(&anchor, config).unwrap();
    observe(
        &mut state,
        row(
            /*identity*/ 1,
            &vec![4096; 512],
            &[1_i64 << 38; 16],
            /*weight*/ u16::MAX,
        ),
    );
    let source = state.clone();
    let expanded = state
        .expand_features(
            &anchor,
            &request(&state, &anchor, &vec![32767; 513], /*additional*/ 1),
        )
        .unwrap();
    assert_eq!(expanded.state.anchor.hidden_width, 256);
    assert_eq!(expanded.state.snapshot().statistics_bytes, 596256);
    assert_eq!(expanded.receipt.added_parameter_words, 529);
    assert!(
        expanded
            .state
            .statistics
            .s
            .iter()
            .all(|value| value.abs() < (1_i128 << 53))
    );
    assert!(
        expanded
            .state
            .statistics
            .b
            .iter()
            .all(|value| value.abs() < (1_i128 << 79))
    );
    assert!(expanded.state.statistics.c.abs() < (1_i128 << 109));
    let old_j = state.statistics.objective(head(&anchor)).unwrap();
    let new_j = expanded
        .state
        .statistics
        .objective(head(&expanded.state.anchor))
        .unwrap();
    assert_eq!(old_j, new_j);
    unchanged(&state, &source);
    emit(
        "F10",
        serde_json::json!({"input_dimension":512,"old_hidden":255,"new_hidden":256,
        "outputs":16,"observations":1,"lifetime_capacity":4096,"statistics_bytes":596256,
        "added_parameter_words":529,"maximum_shape_solve_calls":0,"full_predict_calls":0,
        "exact_objective_preserved":true,"source_unchanged":true}),
    );
}
