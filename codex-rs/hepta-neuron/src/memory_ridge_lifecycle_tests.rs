use super::*;
use pretty_assertions::assert_eq;

#[test]
fn c02_zero_weight_retry_raw_identity_and_lifetime_capacity() {
    let _trace = TraceScope::begin("C02");
    let anchor = artifact(Feature::Zero, &[0, 0]);
    let mut config = epoch();
    config.identity_capacity = 2;
    let mut state = MemoryCellRidgeStateV1::new(&anchor, config).unwrap();
    let original_statistics = state.statistics.clone();
    let original_set = state.snapshot().contribution_set;
    let mut first = row(/*identity*/ 1, Q as i16, &[Q]);
    first.weight = 0;
    assert_eq!(
        observe(&mut state, first.clone()),
        Ok(MemoryCellRidgeMutationV1::Applied)
    );
    let before = state.clone();
    assert_eq!(
        observe(&mut state, first.clone()),
        Ok(MemoryCellRidgeMutationV1::AlreadyPresent)
    );
    unchanged(&state, &before);
    first.input_q12[0] = -(Q as i16);
    assert_eq!(
        observe(&mut state, first),
        Err(MemoryCellRidgeErrorV1::IdentityConflict)
    );
    unchanged(&state, &before);
    let mut second = row(/*identity*/ 2, /*input*/ 0, &[Q]);
    second.weight = 0;
    observe(&mut state, second).unwrap();
    let full = state.clone();
    assert_eq!(
        observe(&mut state, row(/*identity*/ 3, /*input*/ 0, &[Q])),
        Err(MemoryCellRidgeErrorV1::Capacity)
    );
    unchanged(&state, &full);
    assert_eq!(state.statistics, original_statistics);
    assert_ne!(state.snapshot().contribution_set, original_set);
    emit(
        "C02",
        serde_json::json!({"active":state.snapshot().active_identities,"lifetime":state.identities.len(),"revision":state.revision,"contribution_set":state.snapshot().contribution_set.to_string()}),
    );
}

#[test]
fn c03_disjoint_merge_matches_sequential_exact_statistics_and_one_anchor() {
    let _trace = TraceScope::begin("C03");
    let anchor = artifact(Feature::Identity, &[1, -2, 3, 4]);
    let mut config = epoch();
    config.lambda_raw = 17;
    let empty = MemoryCellRidgeStateV1::new(&anchor, config).unwrap();
    let mut sequential = empty.clone();
    let mut left = empty.clone();
    let mut right = empty.clone();
    let inputs = [-(Q as i16), 0, Q as i16, (Q / 2) as i16];
    let targets = [[Q, -Q], [2 * Q, 3 * Q], [-Q, 4 * Q], [9 * Q, -2 * Q]];
    let weights = [1, 2, 3, 0];
    for index in 0..4 {
        let mut value = row(index as u8 + 1, inputs[index], &targets[index]);
        value.weight = weights[index];
        observe(&mut sequential, value.clone()).unwrap();
        observe(if index < 2 { &mut left } else { &mut right }, value).unwrap();
    }
    left.merge_disjoint(left.epoch_binding, left.revision, &right)
        .unwrap();
    assert_eq!(left.statistics, sequential.statistics);
    assert_eq!(
        left.snapshot().contribution_set,
        sequential.snapshot().contribution_set
    );
    assert_eq!(
        left.statistics.s,
        vec![
            4 * i128::from(Q * Q) + 17,
            2 * i128::from(Q * Q),
            6 * i128::from(Q * Q) + 17
        ]
    );
    let mut owner = empty;
    owner
        .merge_disjoint(owner.epoch_binding, owner.revision, &left)
        .unwrap();
    assert_eq!(owner.statistics, sequential.statistics);
    emit(
        "C03",
        serde_json::json!({"s":owner.statistics.s.iter().map(i128::to_string).collect::<Vec<_>>(),"b":owner.statistics.b.iter().map(i128::to_string).collect::<Vec<_>>(),"c":owner.statistics.c.to_string(),"canonical_set":owner.snapshot().contribution_set.to_string()}),
    );
}

#[test]
fn c04_removal_original_shard_replay_and_no_identity_resurrection() {
    let _trace = TraceScope::begin("C04");
    let anchor = artifact(Feature::Identity, &[0, 0]);
    let mut config = epoch();
    config.identity_capacity = 2;
    let empty = MemoryCellRidgeStateV1::new(&anchor, config).unwrap();
    let first = row(/*identity*/ 1, Q as i16, &[4 * Q]);
    let second = row(/*identity*/ 2, /*input*/ 0, &[Q]);
    let mut shard = empty.clone();
    observe(&mut shard, first.clone()).unwrap();
    let mut owner = empty.clone();
    assert_eq!(
        owner.merge_disjoint(owner.epoch_binding, owner.revision, &shard),
        Ok(MemoryCellRidgeMutationV1::Applied)
    );
    let imported = owner.clone();
    assert_eq!(
        owner.merge_disjoint(owner.epoch_binding, owner.revision, &shard),
        Ok(MemoryCellRidgeMutationV1::AlreadyMerged)
    );
    unchanged(&owner, &imported);
    assert_eq!(
        owner.remove(owner.epoch_binding, owner.revision, first.identity),
        Ok(MemoryCellRidgeMutationV1::Applied)
    );
    let removed = owner.clone();
    assert_eq!(
        owner.merge_disjoint(owner.epoch_binding, owner.revision, &shard),
        Err(MemoryCellRidgeErrorV1::RemovedIdentity)
    );
    assert_eq!(
        observe(&mut owner, first.clone()),
        Err(MemoryCellRidgeErrorV1::RemovedIdentity)
    );
    assert_eq!(
        owner.remove(owner.epoch_binding, owner.revision, first.identity),
        Ok(MemoryCellRidgeMutationV1::AlreadyRemoved)
    );
    assert_eq!(
        owner.remove(owner.epoch_binding, owner.revision, digest(b"absent")),
        Err(MemoryCellRidgeErrorV1::MissingIdentity)
    );
    unchanged(&owner, &removed);
    assert_eq!(owner.statistics, empty.statistics);
    observe(&mut owner, second.clone()).unwrap();
    let full = owner.clone();
    assert_eq!(
        observe(&mut owner, row(/*identity*/ 3, /*input*/ 0, &[Q])),
        Err(MemoryCellRidgeErrorV1::Capacity)
    );
    unchanged(&owner, &full);
    let mut clean = empty.clone();
    observe(&mut clean, second.clone()).unwrap();
    assert_eq!(owner.statistics, clean.statistics);
    assert_ne!(
        owner.snapshot().contribution_set,
        clean.snapshot().contribution_set
    );
    let mut together = empty;
    observe(&mut together, first.clone()).unwrap();
    observe(&mut together, second).unwrap();
    together
        .remove(together.epoch_binding, together.revision, first.identity)
        .unwrap();
    assert_eq!(together.statistics, clean.statistics);
    emit(
        "C04",
        serde_json::json!({"remaining":owner.snapshot().active_identities,"lifetime":owner.identities.len(),"c":owner.statistics.c.to_string()}),
    );
}

#[test]
fn c05_overlap_epoch_and_revision_refusals_preserve_every_state_component() {
    let _trace = TraceScope::begin("C05");
    let anchor = artifact(Feature::Identity, &[0, 0]);
    let mut owner = MemoryCellRidgeStateV1::new(&anchor, epoch()).unwrap();
    let empty = owner.clone();
    let first = row(/*identity*/ 1, Q as i16, &[Q]);
    observe(&mut owner, first.clone()).unwrap();
    let mut overlap = empty.clone();
    observe(&mut overlap, first.clone()).unwrap();
    let before = owner.clone();
    assert_eq!(
        owner.merge_disjoint(owner.epoch_binding, owner.revision, &overlap),
        Err(MemoryCellRidgeErrorV1::Overlap)
    );
    assert_eq!(
        owner.merge_disjoint(owner.epoch_binding, owner.revision, &empty),
        Err(MemoryCellRidgeErrorV1::EmptyShard)
    );
    assert_eq!(
        owner.observe(
            owner.epoch_binding,
            /*expected_revision*/ 0,
            first.clone()
        ),
        Err(MemoryCellRidgeErrorV1::StaleRevision)
    );
    assert_eq!(
        owner.observe(digest(b"wrong-epoch"), owner.revision, first),
        Err(MemoryCellRidgeErrorV1::EpochMismatch)
    );
    for index in 0..6 {
        let mut config = epoch();
        let field = match index {
            0 => &mut config.epoch,
            1 => &mut config.encoder,
            2 => &mut config.preprocessor,
            3 => &mut config.target_projection,
            4 => &mut config.objective,
            _ => &mut config.source_scope,
        };
        *field = digest(b"different-binding");
        let mut shard = MemoryCellRidgeStateV1::new(&anchor, config).unwrap();
        observe(&mut shard, row(/*identity*/ 2, /*input*/ 0, &[Q])).unwrap();
        assert_eq!(
            owner.merge_disjoint(owner.epoch_binding, owner.revision, &shard),
            Err(MemoryCellRidgeErrorV1::EpochMismatch)
        );
    }
    let changed = artifact(Feature::Identity, &[1, 0]);
    let mut shard = MemoryCellRidgeStateV1::new(&changed, epoch()).unwrap();
    observe(&mut shard, row(/*identity*/ 2, /*input*/ 0, &[Q])).unwrap();
    assert_eq!(
        owner.merge_disjoint(owner.epoch_binding, owner.revision, &shard),
        Err(MemoryCellRidgeErrorV1::EpochMismatch)
    );
    unchanged(&owner, &before);
    emit(
        "C05",
        serde_json::json!({"preserved_revision":owner.revision,"contribution_set":owner.snapshot().contribution_set.to_string()}),
    );
}

#[test]
fn c06_observation_and_configuration_bounds_do_not_expand_hard_guard_range() {
    let _trace = TraceScope::begin("C06");
    let anchor = artifact(Feature::Identity, &[0, 0]);
    let mut state = MemoryCellRidgeStateV1::new(&anchor, epoch()).unwrap();
    let before = state.clone();
    for index in 0..7 {
        let mut value = row(/*identity*/ 1, /*input*/ 0, &[Q]);
        match index {
            0 => value.input_q12.clear(),
            1 => value.input_q12[0] = 4097,
            2 => value.target_logits_q24.clear(),
            3 => value.target_logits_q24[0] = (1_i64 << 38) + 1,
            4 => value.identity = Digest32::ZERO,
            5 => value.source_binding = Digest32::ZERO,
            _ => value.target_logits_q24[0] = -(1_i64 << 38) - 1,
        }
        let expected = if index < 2 {
            MemoryCellRidgeErrorV1::Input(MemoryCellModelError::InvalidInput)
        } else {
            MemoryCellRidgeErrorV1::InvalidObservation
        };
        assert_eq!(observe(&mut state, value), Err(expected));
        unchanged(&state, &before);
    }
    for index in 0..5 {
        let mut config = epoch();
        match index {
            0 => config.lambda_raw = 0,
            1 => config.lambda_raw = (1_u64 << 48) + 1,
            2 => config.identity_capacity = 0,
            3 => config.identity_capacity = 4097,
            _ => config.source_scope = Digest32::ZERO,
        }
        assert!(matches!(
            MemoryCellRidgeStateV1::new(&anchor, config),
            Err(MemoryCellRidgeErrorV1::InvalidConfiguration)
        ));
    }
    let mut extreme = row(/*identity*/ 2, /*input*/ 0, &[1_i64 << 38]);
    extreme.weight = 0;
    observe(&mut state, extreme).unwrap();
    let mut hard = request(&state, &anchor);
    hard.hard_guards.constraints[0].goal =
        MemoryCellEditGoalV1::ReplaceLogitsQ24(vec![1_i64 << 38]);
    let retained = state.clone();
    assert_eq!(
        state.propose(&anchor, &hard),
        Err(MemoryCellRidgeProposalErrorV1::Integer(
            MemoryCellWeightEditErrorV1::InvalidRequest
        ))
    );
    unchanged(&state, &retained);
    emit(
        "C06",
        serde_json::json!({"accepted_soft_target":1_i64 << 38,"lifetime":state.identities.len(),"hard_guard_result":"InvalidRequest"}),
    );
}

fn shaped_artifact(hidden: usize, bits: usize) -> MemoryCellArtifactV1 {
    let count = 2 * hidden + (hidden + 1) * bits;
    let mut bytes = b"HMCELL3\0".to_vec();
    for word in [1_u16, 1, hidden as u16, bits as u16] {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    bytes.extend_from_slice(&(Q as u32).to_le_bytes());
    bytes.extend_from_slice(&(count as u32).to_le_bytes());
    bytes.resize(24 + 2 * count, 0);
    MemoryCellArtifactV1::from_bytes(&bytes).unwrap()
}

#[test]
fn c07_maximum_numeric_shape_uses_one_real_feature_row() {
    let _trace = TraceScope::begin("C07");
    let anchor = shaped_artifact(/*hidden*/ 256, /*bits*/ 16);
    let mut config = epoch();
    config.lambda_raw = 1_u64 << 48;
    config.identity_capacity = 4096;
    let mut state = MemoryCellRidgeStateV1::new(&anchor, config).unwrap();
    let mut value = row(/*identity*/ 1, /*input*/ 0, &[1_i64 << 38; 16]);
    value.weight = u16::MAX;
    observe(&mut state, value).unwrap();
    assert_eq!(state.snapshot().statistics_bytes, 596256);
    assert_eq!(state.identities.len(), 1);
    assert_eq!(
        state.statistics.c,
        16 * i128::from(u16::MAX) * (1_i128 << 76)
    );
    assert_eq!(
        state.statistics.s.last(),
        Some(&((1_i128 << 48) + i128::from(u16::MAX) * i128::from(Q * Q)))
    );
    assert_eq!(
        state.statistics.objective(&vec![0; 257 * 16]).unwrap(),
        state.statistics.c
    );
    assert!(matches!(
        MemoryCellRidgeStateV1::new(&shaped_artifact(/*hidden*/ 257, /*bits*/ 1), epoch()),
        Err(MemoryCellRidgeErrorV1::UnsupportedShape)
    ));
    assert!(matches!(
        MemoryCellRidgeStateV1::new(&shaped_artifact(/*hidden*/ 1, /*bits*/ 17), epoch()),
        Err(MemoryCellRidgeErrorV1::UnsupportedShape)
    ));
    emit(
        "C07",
        serde_json::json!({"numeric_bytes":state.statistics.numeric_bytes(),"rows":state.identities.len(),"c":state.statistics.c.to_string()}),
    );
}
