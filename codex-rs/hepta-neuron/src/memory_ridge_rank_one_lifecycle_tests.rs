use super::*;
use pretty_assertions::assert_eq;

#[test]
fn r02_removal_through_last_positive_row_preserves_exact_anchor_and_tombstones() {
    let _trace = TraceScope::begin("R02");
    let _rank_trace = RankTraceScope::begin("R02");
    let (anchor, mut fresh, mut cached) = standard_pair();
    let original_statistics = fresh.statistics.clone();
    let mut setup = Vec::new();
    for observation in sequence() {
        observe_exact(&mut fresh, observation.clone());
        setup.push(mutation_record(
            &observe_cached(&mut cached, observation).unwrap(),
        ));
    }
    let mut removals = Vec::new();
    for (identity, words) in [(2_u8, [1, 4]), (3, [2, 2]), (1, [0, 0])] {
        assert_eq!(
            fresh.remove(fresh.epoch_binding, fresh.revision, digest(&[identity])),
            Ok(MemoryCellRidgeMutationV1::Applied)
        );
        let mutation = cached
            .remove(
                cached.state.epoch_binding,
                cached.state.revision,
                digest(&[identity]),
            )
            .unwrap();
        assert_eq!(
            (
                mutation.removal,
                mutation.factor_updated,
                mutation.diagonal_steps,
                mutation.off_diagonal_steps
            ),
            (true, true, 2, 1)
        );
        exact_unchanged(&cached.state, &fresh);
        let hard = request(&fresh, &anchor);
        let a = cached.propose(&anchor, &hard).unwrap();
        let b = fresh.propose(&anchor, &hard).unwrap();
        if identity == 1 {
            assert!(matches!(&a, MemoryCellRidgeProposalV1::NoUpdate(_)));
            assert!(matches!(&b, MemoryCellRidgeProposalV1::NoUpdate(_)));
        }
        removals.push(serde_json::json!({"identity_byte":identity,
            "mutation":mutation_record(&mutation),
            "comparison":compare_proposals(&anchor,&a,&b,&[vec![Q as i16]],&words)}));
    }
    assert_eq!(fresh.statistics, original_statistics);
    assert_eq!(cached.state.snapshot().active_identities, 0);
    assert_eq!(cached.state.snapshot().lifetime_identities, 3);
    for identity in [1_u8, 2, 3] {
        assert_eq!(
            cached.state.identities.get(&digest(&[identity])),
            Some(&IdentityRecord::Removed)
        );
    }
    emit(
        "R02",
        serde_json::json!({"setup":setup,"removals":removals,
        "final_revision":cached.state.revision,"encoder_anchor_unlearning":false}),
    );
}

#[test]
fn r03_zero_weight_retries_conflicts_and_capacity_keep_monotone_identities() {
    let _trace = TraceScope::begin("R03");
    let _rank_trace = RankTraceScope::begin("R03");
    let anchor = artifact((1, 1, 1), &[Q as i16, 0], &[0, 0]);
    let mut configuration = epoch();
    configuration.identity_capacity = 2;
    let mut cached = MemoryCellRidgeRankOneStateV1::from_state(
        MemoryCellRidgeStateV1::new(&anchor, configuration).unwrap(),
    )
    .unwrap();
    let original_bits = lower_bits(&cached);
    let original_identity = cached.factor_identity().unwrap();
    let zero = row(/*identity*/ 1, &[0], &[9 * Q], /*weight*/ 0);
    let added = observe_cached(&mut cached, zero.clone()).unwrap();
    assert_eq!(
        (
            added.mutation,
            added.factor_updated,
            added.diagonal_steps,
            added.off_diagonal_steps
        ),
        (MemoryCellRidgeMutationV1::Applied, false, 0, 0)
    );
    assert_eq!(lower_bits(&cached), original_bits);
    assert_ne!(cached.factor_identity().unwrap(), original_identity);
    let before = cached.clone();
    let counts = (
        ridge_trace::snapshot_counts(),
        rank_one_trace::snapshot_counts(),
    );
    let retry = observe_cached(&mut cached, zero.clone()).unwrap();
    assert_eq!(retry.mutation, MemoryCellRidgeMutationV1::AlreadyPresent);
    assert_eq!(
        (
            retry.factor_updated,
            retry.diagonal_steps,
            retry.off_diagonal_steps
        ),
        (false, 0, 0)
    );
    unchanged(&cached, &before);
    assert_eq!(
        (
            ridge_trace::snapshot_counts(),
            rank_one_trace::snapshot_counts()
        ),
        counts
    );
    let mut refusals = Vec::new();
    for label in ["target", "source-binding"] {
        let mut conflict = zero.clone();
        if label == "target" {
            conflict.target_logits_q24[0] += 1;
        } else {
            conflict.source_binding = digest(b"other-source");
        }
        let actual = observe_cached(&mut cached, conflict);
        assert_eq!(
            actual,
            Err(MemoryCellRidgeRankOneErrorV1::State(
                MemoryCellRidgeErrorV1::IdentityConflict
            ))
        );
        unchanged(&cached, &before);
        refusals.push(serde_json::json!({"fixture":label,"actual":format!("{actual:?}")}));
    }
    let removed = cached
        .remove(
            cached.state.epoch_binding,
            cached.state.revision,
            zero.identity,
        )
        .unwrap();
    assert_eq!(
        (
            removed.mutation,
            removed.factor_updated,
            removed.diagonal_steps,
            removed.off_diagonal_steps
        ),
        (MemoryCellRidgeMutationV1::Applied, false, 0, 0)
    );
    assert_eq!(lower_bits(&cached), original_bits);
    let before = cached.clone();
    let counts = (
        ridge_trace::snapshot_counts(),
        rank_one_trace::snapshot_counts(),
    );
    let removal_retry = cached
        .remove(
            cached.state.epoch_binding,
            cached.state.revision,
            zero.identity,
        )
        .unwrap();
    assert_eq!(
        removal_retry.mutation,
        MemoryCellRidgeMutationV1::AlreadyRemoved
    );
    unchanged(&cached, &before);
    let actual = observe_cached(&mut cached, zero);
    assert_eq!(
        actual,
        Err(MemoryCellRidgeRankOneErrorV1::State(
            MemoryCellRidgeErrorV1::RemovedIdentity
        ))
    );
    unchanged(&cached, &before);
    assert_eq!(
        (
            ridge_trace::snapshot_counts(),
            rank_one_trace::snapshot_counts()
        ),
        counts
    );
    refusals.push(serde_json::json!({"fixture":"tombstone","actual":format!("{actual:?}")}));
    let positive = observe_cached(
        &mut cached,
        row(
            /*identity*/ 2,
            &[Q as i16],
            &[6 * Q],
            /*weight*/ 1,
        ),
    )
    .unwrap();
    assert!(positive.factor_updated);
    let before = cached.clone();
    let actual = observe_cached(&mut cached, row(/*identity*/ 3, &[0], &[0], /*weight*/ 0));
    assert_eq!(
        actual,
        Err(MemoryCellRidgeRankOneErrorV1::State(
            MemoryCellRidgeErrorV1::Capacity
        ))
    );
    unchanged(&cached, &before);
    refusals
        .push(serde_json::json!({"fixture":"lifetime-capacity","actual":format!("{actual:?}")}));
    emit(
        "R03",
        serde_json::json!({
            "mutations":[mutation_record(&added),mutation_record(&retry),mutation_record(&removed),
                mutation_record(&removal_retry),mutation_record(&positive)],
            "refusals":refusals,"lifetime_identities":cached.state.snapshot().lifetime_identities,
            "active_identities":cached.state.snapshot().active_identities,
            "original_factor_identity":original_identity.to_string(),
            "current_factor_identity":cached.factor_identity().unwrap().to_string()
        }),
    );
}

#[test]
fn r04_stale_and_incompatible_requests_refuse_before_numerical_work() {
    let _trace = TraceScope::begin("R04");
    let _rank_trace = RankTraceScope::begin("R04");
    let (anchor, _, mut cached) = standard_pair();
    let setup = observe_cached(
        &mut cached,
        row(
            /*identity*/ 1,
            &[Q as i16],
            &[6 * Q],
            /*weight*/ 1,
        ),
    )
    .unwrap();
    let changed_feature = artifact((1, 1, 1), &[0, 0], &[0, 0]);
    let before = cached.clone();
    let mut refusals = Vec::new();
    for label in [
        "epoch",
        "revision",
        "active",
        "generation",
        "encoder",
        "objective",
        "negative-improvement",
        "feature-map",
    ] {
        let active = if label == "feature-map" {
            &changed_feature
        } else {
            &anchor
        };
        let mut hard = request(&cached.state, active);
        let expected = match label {
            "epoch" => {
                hard.expected_epoch = digest(b"wrong-epoch");
                MemoryCellRidgeProposalErrorV1::State(MemoryCellRidgeErrorV1::EpochMismatch)
            }
            "revision" => {
                hard.expected_revision = 0;
                MemoryCellRidgeProposalErrorV1::State(MemoryCellRidgeErrorV1::StaleRevision)
            }
            "active" => {
                hard.expected_active_digest = digest(b"wrong-active");
                MemoryCellRidgeProposalErrorV1::ActiveBinding
            }
            "generation" => {
                hard.active_generation = 0;
                MemoryCellRidgeProposalErrorV1::InvalidRequest
            }
            "encoder" => {
                hard.hard_guards.encoder_digest = digest(b"wrong-encoder");
                MemoryCellRidgeProposalErrorV1::InvalidRequest
            }
            "objective" => {
                hard.hard_guards.objective_digest = digest(b"wrong-objective");
                MemoryCellRidgeProposalErrorV1::InvalidRequest
            }
            "negative-improvement" => {
                hard.minimum_objective_improvement = -1;
                MemoryCellRidgeProposalErrorV1::InvalidRequest
            }
            "feature-map" => MemoryCellRidgeProposalErrorV1::FeatureMap(
                MemoryCellHeadEditErrorV1::FeatureMapChanged,
            ),
            _ => unreachable!(),
        };
        let counts = (
            ridge_trace::snapshot_counts(),
            rank_one_trace::snapshot_counts(),
        );
        assert_eq!(
            cached.propose(active, &hard),
            Err(MemoryCellRidgeRankOneErrorV1::Proposal(expected.clone()))
        );
        assert_eq!(
            (
                ridge_trace::snapshot_counts(),
                rank_one_trace::snapshot_counts()
            ),
            counts
        );
        unchanged(&cached, &before);
        refusals.push(serde_json::json!({"fixture":label,"actual":format!("{expected:?}")}));
    }
    for label in [
        "observe-epoch",
        "observe-revision",
        "remove-epoch",
        "remove-revision",
        "observe-source-binding",
    ] {
        let counts = (
            ridge_trace::snapshot_counts(),
            rank_one_trace::snapshot_counts(),
        );
        let mut observation = row(
            /*identity*/ 2,
            &[Q as i16],
            &[6 * Q],
            /*weight*/ 1,
        );
        let expected_epoch = if label.ends_with("epoch") {
            digest(b"wrong-epoch")
        } else {
            cached.state.epoch_binding
        };
        let expected_revision = if label.ends_with("revision") {
            0
        } else {
            cached.state.revision
        };
        let expected = if label.ends_with("epoch") {
            MemoryCellRidgeErrorV1::EpochMismatch
        } else if label.ends_with("revision") {
            MemoryCellRidgeErrorV1::StaleRevision
        } else {
            observation.source_binding = Digest32::ZERO;
            MemoryCellRidgeErrorV1::InvalidObservation
        };
        let actual = if label.starts_with("remove") {
            cached.remove(expected_epoch, expected_revision, digest(&[1]))
        } else {
            cached.observe(expected_epoch, expected_revision, observation)
        };
        assert_eq!(
            actual,
            Err(MemoryCellRidgeRankOneErrorV1::State(expected.clone()))
        );
        assert_eq!(
            (
                ridge_trace::snapshot_counts(),
                rank_one_trace::snapshot_counts()
            ),
            counts
        );
        unchanged(&cached, &before);
        refusals.push(serde_json::json!({"fixture":label,"actual":format!("{expected:?}")}));
    }
    emit(
        "R04",
        serde_json::json!({"setup":mutation_record(&setup),"refusals":refusals,
        "unchanged_revision":cached.state.revision,"source_bindings_are_not_grants":true}),
    );
}

fn initialize_counted(state: MemoryCellRidgeStateV1) -> MemoryCellRidgeRankOneStateV1 {
    let mut expected = rank_one_trace::snapshot_counts();
    for index in [0, 1] {
        expected[index].0 += 1;
        expected[index].1 += 1;
    }
    let wrapper = MemoryCellRidgeRankOneStateV1::from_state(state).unwrap();
    assert_eq!(rank_one_trace::snapshot_counts(), expected);
    wrapper
}

#[test]
fn r08_reinitialization_expansion_merge_and_factor_bits_have_distinct_bindings() {
    let _trace = TraceScope::begin("R08");
    let _rank_trace = RankTraceScope::begin("R08");
    let (anchor, mut fresh, mut cached) = standard_pair();
    let mut setup = Vec::new();
    for observation in sequence() {
        observe_exact(&mut fresh, observation.clone());
        setup.push(mutation_record(
            &observe_cached(&mut cached, observation).unwrap(),
        ));
    }
    let before = cached.clone();
    let rebuilt = initialize_counted(cached.state().clone());
    exact_unchanged(&rebuilt.state, &cached.state);
    let hard = request(&fresh, &anchor);
    let fresh_proposal = fresh.propose(&anchor, &hard).unwrap();
    let original_proposal = cached.propose(&anchor, &hard).unwrap();
    let rebuilt_proposal = rebuilt.propose(&anchor, &hard).unwrap();
    let rebuilt_comparison = compare_proposals(
        &anchor,
        &rebuilt_proposal,
        &fresh_proposal,
        &[vec![Q as i16]],
        &[0, 5],
    );
    assert_eq!(
        proposal_bytes(&anchor, &original_proposal),
        proposal_bytes(&anchor, &rebuilt_proposal)
    );
    let mut perturbed = cached.clone();
    perturbed.lower[0] = f64::from_bits(perturbed.lower[0].to_bits() + 1);
    let perturbed_proposal = perturbed.propose(&anchor, &hard).unwrap();
    assert_ne!(
        perturbed.factor_identity().unwrap(),
        cached.factor_identity().unwrap()
    );
    assert_ne!(
        receipt(&perturbed_proposal).request_digest,
        receipt(&original_proposal).request_digest
    );
    assert_eq!(
        proposal_bytes(&anchor, &perturbed_proposal),
        proposal_bytes(&anchor, &original_proposal)
    );
    exact_unchanged(&perturbed.state, &cached.state);

    let mut shard = MemoryCellRidgeStateV1::new(&anchor, epoch()).unwrap();
    observe_exact(
        &mut shard,
        row(
            /*identity*/ 4,
            &[Q as i16],
            &[6 * Q],
            /*weight*/ 1,
        ),
    );
    let mut merged = cached.state().clone();
    assert_eq!(
        merged.merge_disjoint(merged.epoch_binding, merged.revision, &shard),
        Ok(MemoryCellRidgeMutationV1::Applied)
    );
    let merged_cache = initialize_counted(merged.clone());
    let merged_hard = request(&merged, &anchor);
    let merged_cached_proposal = merged_cache.propose(&anchor, &merged_hard).unwrap();
    let merged_fresh_proposal = merged.propose(&anchor, &merged_hard).unwrap();
    let merged_comparison = compare_proposals(
        &anchor,
        &merged_cached_proposal,
        &merged_fresh_proposal,
        &[vec![Q as i16]],
        &[0, 5],
    );
    assert_eq!(
        merged_cache.propose(&anchor, &hard),
        Err(MemoryCellRidgeRankOneErrorV1::Proposal(
            MemoryCellRidgeProposalErrorV1::State(MemoryCellRidgeErrorV1::StaleRevision)
        ))
    );

    let expansion = cached
        .state()
        .expand_features(
            &anchor,
            &MemoryCellRidgeExpansionRequestV1 {
                expected_epoch: cached.state.epoch_binding,
                expected_revision: cached.state.revision,
                expected_active_digest: anchor.digest,
                active_generation: 1,
                new_epoch: digest(b"expanded-epoch"),
                additional_hidden_width: 1,
                first_layer_columns: vec![-(Q as i16), 0],
            },
        )
        .unwrap();
    let expanded_anchor =
        MemoryCellArtifactV1::from_bytes(&expansion.padded_anchor_artifact).unwrap();
    let expanded_cache = initialize_counted(expansion.state.clone());
    assert_eq!((cached.lower.len(), expanded_cache.lower.len()), (4, 9));
    assert_eq!(
        (
            cached.initialization().factor_bytes,
            expanded_cache.initialization().factor_bytes
        ),
        (32, 72)
    );
    let expanded_hard = request(&expansion.state, &expanded_anchor);
    let expanded_cached_proposal = expanded_cache
        .propose(&expanded_anchor, &expanded_hard)
        .unwrap();
    let expanded_fresh_proposal = expansion
        .state
        .propose(&expanded_anchor, &expanded_hard)
        .unwrap();
    let expanded_comparison = compare_proposals(
        &expanded_anchor,
        &expanded_cached_proposal,
        &expanded_fresh_proposal,
        &[vec![Q as i16]],
        &[0, 0, 5],
    );
    assert_eq!(
        cached.propose(&expanded_anchor, &expanded_hard),
        Err(MemoryCellRidgeRankOneErrorV1::Proposal(
            MemoryCellRidgeProposalErrorV1::State(MemoryCellRidgeErrorV1::EpochMismatch)
        ))
    );
    let mut transplanted = expanded_cache.clone();
    transplanted.lower = cached.lower.clone();
    let transplanted_before = transplanted.clone();
    assert_eq!(
        transplanted.propose(&expanded_anchor, &expanded_hard),
        Err(MemoryCellRidgeRankOneErrorV1::Solver(
            MemoryCellRidgeSolveErrorV1::Statistics(MemoryCellRidgeErrorV1::InvalidStatistics)
        ))
    );
    unchanged(&transplanted, &transplanted_before);
    unchanged(&cached, &before);
    emit(
        "R08",
        serde_json::json!({
            "setup":setup,"rebuilt":rebuilt_comparison,"merged":merged_comparison,
            "expanded":expanded_comparison,
            "incremental_factor_identity":cached.factor_identity().unwrap().to_string(),
            "rebuilt_factor_identity":rebuilt.factor_identity().unwrap().to_string(),
            "incremental_factor_bits":lower_bits(&cached),"rebuilt_factor_bits":lower_bits(&rebuilt),
            "private_one_ulp_identity":perturbed.factor_identity().unwrap().to_string(),
            "private_one_ulp_proposal":proposal_record(&perturbed_proposal),
            "expanded_factor_identity":expanded_cache.factor_identity().unwrap().to_string(),
            "explicit_reinitializations":3,"expanded_reextracted_rows":expansion.receipt.reextracted_active_rows,
            "new_feature_novelty_claim":false,"adoption_claim":false
        }),
    );
}
