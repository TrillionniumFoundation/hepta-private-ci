use super::*;
use pretty_assertions::assert_eq;

#[test]
fn r01_add_prefixes_match_fresh_integer_models_and_predictions() {
    let _trace = TraceScope::begin("R01");
    let _rank_trace = RankTraceScope::begin("R01");
    let (anchor, mut fresh, mut cached) = standard_pair();
    let expected = [[2, 2], [0, 4], [0, 5]];
    let inputs = vec![vec![-(Q as i16)], vec![0], vec![Q as i16]];
    let mut prefixes = Vec::new();
    for (observation, words) in sequence().into_iter().zip(expected) {
        observe_exact(&mut fresh, observation.clone());
        let mutation = observe_cached(&mut cached, observation).unwrap();
        assert_eq!(
            (
                mutation.mutation,
                mutation.factor_updated,
                mutation.diagonal_steps,
                mutation.off_diagonal_steps
            ),
            (MemoryCellRidgeMutationV1::Applied, true, 2, 1)
        );
        exact_unchanged(cached.state(), &fresh);
        let hard = request(&fresh, &anchor);
        let a = cached.propose(&anchor, &hard).unwrap();
        let b = fresh.propose(&anchor, &hard).unwrap();
        prefixes.push(serde_json::json!({
            "mutation":mutation_record(&mutation),
            "comparison":compare_proposals(&anchor, &a, &b, &inputs, &words),
            "factor_identity":cached.factor_identity().unwrap().to_string()
        }));
    }
    emit(
        "R01",
        serde_json::json!({
            "prefixes":prefixes,
            "initialization_factor_bytes":cached.initialization().factor_bytes,
            "initialization_factor_wall_ns":cached.initialization().factor_wall_nanos.to_string(),
            "initialization_total_wall_ns":cached.initialization().total_wall_nanos.to_string()
        }),
    );
}

#[test]
fn r05_original_integer_quality_and_movement_guards_are_not_bypassed() {
    let _trace = TraceScope::begin("R05");
    let _rank_trace = RankTraceScope::begin("R05");
    let (anchor, mut fresh, mut cached) = standard_pair();
    for observation in [
        row(
            /*identity*/ 1,
            &[Q as i16],
            &[4 * Q],
            /*weight*/ 1,
        ),
        row(
            /*identity*/ 2,
            &[Q as i16],
            &[8 * Q],
            /*weight*/ 1,
        ),
    ] {
        observe_exact(&mut fresh, observation.clone());
        observe_cached(&mut cached, observation).unwrap();
    }
    let before = cached.clone();
    let mut cases = Vec::new();
    for label in ["strict-preserve", "full-head-drift", "float-trust"] {
        let mut hard = request(&fresh, &anchor);
        let expected = match label {
            "strict-preserve" => {
                hard.hard_guards.constraints[0] = MemoryCellEditConstraintV1 {
                    input_q12: vec![Q as i16],
                    goal: MemoryCellEditGoalV1::PreserveLogits,
                };
                MemoryCellRidgeProposalErrorV1::Integer(
                    MemoryCellWeightEditErrorV1::IntegerResidual,
                )
            }
            "full-head-drift" => {
                hard.hard_guards.maximum_raw_logit_delta_q24 = 0;
                MemoryCellRidgeProposalErrorV1::Integer(MemoryCellWeightEditErrorV1::DriftBudget)
            }
            "float-trust" => {
                hard.hard_guards.maximum_delta_l2 = 0.0;
                MemoryCellRidgeProposalErrorV1::FloatTrustRegion
            }
            _ => unreachable!(),
        };
        assert_eq!(fresh.propose(&anchor, &hard), Err(expected.clone()));
        assert_eq!(
            cached.propose(&anchor, &hard),
            Err(MemoryCellRidgeRankOneErrorV1::Proposal(expected.clone()))
        );
        unchanged(&cached, &before);
        exact_unchanged(&fresh, &before.state);
        cases.push(serde_json::json!({"fixture":label,"fresh_and_cached":format!("{expected:?}")}));
    }
    for label in ["post-quantization-trust", "word-range"] {
        let zero = artifact((1, 1, 1), &[0, 0], &[0, 0]);
        let mut configuration = epoch();
        let (target, expected) = if label == "post-quantization-trust" {
            configuration.lambda_raw = (3 * Q * Q) as u64;
            (3 * Q, MemoryCellWeightEditErrorV1::QuantizedTrustRegion)
        } else {
            (1_i64 << 38, MemoryCellWeightEditErrorV1::QuantizationRange)
        };
        let mut fresh = MemoryCellRidgeStateV1::new(&zero, configuration.clone()).unwrap();
        let mut cached = MemoryCellRidgeRankOneStateV1::from_state(
            MemoryCellRidgeStateV1::new(&zero, configuration).unwrap(),
        )
        .unwrap();
        let observation = row(/*identity*/ 1, &[0], &[target], /*weight*/ 1);
        observe_exact(&mut fresh, observation.clone());
        observe_cached(&mut cached, observation).unwrap();
        let before = cached.clone();
        let mut hard = request(&fresh, &zero);
        hard.hard_guards.maximum_constraint_residual_q24 = 0;
        if label == "post-quantization-trust" {
            hard.hard_guards.constraints[0].goal = MemoryCellEditGoalV1::ReplaceLogitsQ24(vec![Q]);
            hard.hard_guards.maximum_delta_l2 = (7.0 / 8.0) / Q as f64;
        } else {
            hard.hard_guards.maximum_delta_l2 = 1e6;
        }
        let expected = MemoryCellRidgeProposalErrorV1::Integer(expected);
        assert_eq!(fresh.propose(&zero, &hard), Err(expected.clone()));
        assert_eq!(
            cached.propose(&zero, &hard),
            Err(MemoryCellRidgeRankOneErrorV1::Proposal(expected.clone()))
        );
        unchanged(&cached, &before);
        exact_unchanged(&fresh, &before.state);
        cases.push(serde_json::json!({"fixture":label,"target_q24":target,
            "fresh_and_cached":format!("{expected:?}")}));
    }
    emit(
        "R05",
        serde_json::json!({"refusals":cases,"serving_adoption":false}),
    );
}

#[test]
fn r06_private_factor_faults_refuse_and_never_publish_partial_mutations() {
    let _trace = TraceScope::begin("R06");
    let _rank_trace = RankTraceScope::begin("R06");
    let (anchor, _, mut good) = standard_pair();
    observe_cached(
        &mut good,
        row(
            /*identity*/ 1,
            &[Q as i16],
            &[6 * Q],
            /*weight*/ 1,
        ),
    )
    .unwrap();
    let mut refusals = Vec::new();
    for label in [
        "shape",
        "nan",
        "zero-pivot",
        "upper-triangle",
        "epoch",
        "revision",
    ] {
        let mut broken = good.clone();
        let expected = match label {
            "shape" => {
                broken.lower.pop();
                MemoryCellRidgeRankOneErrorV1::Solver(MemoryCellRidgeSolveErrorV1::Statistics(
                    MemoryCellRidgeErrorV1::InvalidStatistics,
                ))
            }
            "nan" => {
                broken.lower[0] = f64::NAN;
                MemoryCellRidgeRankOneErrorV1::Solver(MemoryCellRidgeSolveErrorV1::NonFinite)
            }
            "zero-pivot" => {
                broken.lower[0] = 0.0;
                MemoryCellRidgeRankOneErrorV1::Solver(MemoryCellRidgeSolveErrorV1::NonPositivePivot)
            }
            "upper-triangle" => {
                broken.lower[1] = 1.0;
                MemoryCellRidgeRankOneErrorV1::Solver(MemoryCellRidgeSolveErrorV1::Statistics(
                    MemoryCellRidgeErrorV1::InvalidStatistics,
                ))
            }
            "epoch" => {
                broken.epoch_binding = digest(b"fault-epoch");
                MemoryCellRidgeRankOneErrorV1::FactorBinding
            }
            "revision" => {
                broken.revision += 1;
                MemoryCellRidgeRankOneErrorV1::FactorBinding
            }
            _ => unreachable!(),
        };
        let before = broken.clone();
        assert_eq!(
            observe_cached(
                &mut broken,
                row(
                    /*identity*/ 2,
                    &[Q as i16],
                    &[6 * Q],
                    /*weight*/ 1
                )
            ),
            Err(expected.clone())
        );
        unchanged(&broken, &before);
        assert_eq!(broken.factor_identity(), Err(expected.clone()));
        refusals.push(serde_json::json!({"fault":label,"error":format!("{expected:?}")}));
    }
    let mut broken = good.clone();
    broken.lower[0] *= 2.0;
    let before = broken.clone();
    let actual = broken.propose(&anchor, &request(&broken.state, &anchor));
    assert!(matches!(
        actual,
        Err(MemoryCellRidgeRankOneErrorV1::Proposal(
            MemoryCellRidgeProposalErrorV1::Solver(
                MemoryCellRidgeSolveErrorV1::DiagnosticResidual { .. }
            )
        ))
    ));
    unchanged(&broken, &before);
    refusals
        .push(serde_json::json!({"fault":"finite-wrong-factor","actual":format!("{actual:?}")}));

    let mut broken = good.clone();
    broken.lower[0] = f64::MIN_POSITIVE;
    let before = broken.clone();
    let actual = observe_cached(
        &mut broken,
        row(
            /*identity*/ 2,
            &[Q as i16],
            &[6 * Q],
            /*weight*/ 1,
        ),
    );
    assert_eq!(
        actual,
        Err(MemoryCellRidgeRankOneErrorV1::Solver(
            MemoryCellRidgeSolveErrorV1::NonFinite
        ))
    );
    unchanged(&broken, &before);
    refusals.push(
        serde_json::json!({"fault":"finite-input-overflow-during-update",
        "actual":format!("{actual:?}")}),
    );

    let mut broken = good.clone();
    broken.lower = vec![8192.0, 0.0, 0.0, 1.0];
    let before = broken.clone();
    let actual = broken.remove(
        broken.state.epoch_binding,
        broken.state.revision,
        digest(&[1]),
    );
    assert_eq!(
        actual,
        Err(MemoryCellRidgeRankOneErrorV1::Solver(
            MemoryCellRidgeSolveErrorV1::NonPositivePivot
        ))
    );
    unchanged(&broken, &before);
    refusals.push(
        serde_json::json!({"fault":"later-downdate-pivot-after-private-partial-work",
        "actual":format!("{actual:?}")}),
    );

    let mut broken = good.clone();
    broken.state.statistics.c = i128::MAX;
    let before = broken.clone();
    let actual = observe_cached(
        &mut broken,
        row(
            /*identity*/ 2,
            &[Q as i16],
            &[6 * Q],
            /*weight*/ 1,
        ),
    );
    assert_eq!(
        actual,
        Err(MemoryCellRidgeRankOneErrorV1::State(
            MemoryCellRidgeErrorV1::ArithmeticOverflow
        ))
    );
    unchanged(&broken, &before);
    refusals.push(
        serde_json::json!({"fault":"exact-statistics-overflow","actual":format!("{actual:?}")}),
    );
    emit(
        "R06",
        serde_json::json!({"private_faults":refusals,
        "private_injections_are_not_public_ingress":true,"automatic_fallback":false}),
    );
}

fn numerical_refusal(error: &MemoryCellRidgeSolveErrorV1) -> bool {
    matches!(
        error,
        MemoryCellRidgeSolveErrorV1::NonFinite
            | MemoryCellRidgeSolveErrorV1::NonPositivePivot
            | MemoryCellRidgeSolveErrorV1::DiagnosticResidual { .. }
    )
}

fn raw_diagnostic(result: Result<SolvedHead, MemoryCellRidgeSolveErrorV1>) -> serde_json::Value {
    match result {
        Ok(solved) => serde_json::json!({
            "kind":"solved","words":solved.words,
            "word_bits":solved.words.iter().map(|v|v.to_bits().to_string()).collect::<Vec<_>>(),
            "maximum_relative_residual":solved.report.maximum_relative_residual,
            "factor_wall_ns":solved.report.factor_wall_nanos.to_string(),
            "solve_wall_ns":solved.report.solve_wall_nanos.to_string(),
            "diagnostic_wall_ns":solved.report.diagnostic_wall_nanos.to_string()
        }),
        Err(error) => {
            assert!(
                numerical_refusal(&error),
                "unregistered raw diagnostic failure: {error:?}"
            );
            serde_json::json!({"kind":"refused","actual":format!("{error:?}")})
        }
    }
}

fn proposal_diagnostic(
    anchor: &MemoryCellArtifactV1,
    result: Result<MemoryCellRidgeProposalV1, MemoryCellRidgeProposalErrorV1>,
    fixture: &str,
) -> serde_json::Value {
    match result {
        Ok(proposal) => {
            let bytes = proposal_bytes(anchor, &proposal);
            let candidate = MemoryCellArtifactV1::from_bytes(&bytes).unwrap();
            let second = (candidate.input_dimension + 1) * candidate.hidden_width;
            let words = &candidate.weights[second..];
            if fixture == "half-word" {
                assert_eq!(words[0], 0);
                assert!([0, 1].contains(&words[1]));
                assert_eq!(
                    receipt(&proposal).candidate_objective.total,
                    i128::from(4 * Q * Q)
                );
            }
            let read = candidate
                .predict_q12(&vec![0; candidate.input_dimension])
                .unwrap();
            serde_json::json!({"kind":"accepted","proposal":proposal_record(&proposal),
                "head_words":words,"zero_input_logits_q24":read.logits_q24,
                "artifact_hex":bytes.iter().map(|b|format!("{b:02x}")).collect::<String>()})
        }
        Err(error) => {
            let allowed = match &error {
                MemoryCellRidgeProposalErrorV1::Solver(error) => numerical_refusal(error),
                MemoryCellRidgeProposalErrorV1::FloatTrustRegion
                | MemoryCellRidgeProposalErrorV1::ObjectiveNotImproved => true,
                MemoryCellRidgeProposalErrorV1::Integer(error) => matches!(
                    error,
                    MemoryCellWeightEditErrorV1::IntegerResidual
                        | MemoryCellWeightEditErrorV1::QuantizedTrustRegion
                        | MemoryCellWeightEditErrorV1::DriftBudget
                        | MemoryCellWeightEditErrorV1::QuantizationRange
                ),
                MemoryCellRidgeProposalErrorV1::State(_)
                | MemoryCellRidgeProposalErrorV1::InvalidRequest
                | MemoryCellRidgeProposalErrorV1::ActiveBinding
                | MemoryCellRidgeProposalErrorV1::FeatureMap(_) => false,
            };
            assert!(allowed, "unregistered proposal failure: {error:?}");
            serde_json::json!({"kind":"refused","actual":format!("{error:?}")})
        }
    }
}

#[test]
fn r07_half_word_and_low_lambda_retain_all_registered_diagnostics() {
    let _trace = TraceScope::begin("R07");
    let _rank_trace = RankTraceScope::begin("R07");
    let mut fixtures = Vec::new();
    for fixture in ["half-word", "low-lambda"] {
        let (anchor, mut configuration, rows) = if fixture == "half-word" {
            (
                artifact((1, 1, 1), &[0, 0], &[0, 0]),
                epoch(),
                vec![row(/*identity*/ 1, &[0], &[2 * Q], /*weight*/ 1)],
            )
        } else {
            (
                artifact((2, 2, 1), &[Q as i16, 0, 0, Q as i16, 0, 0], &[0, 0, 0]),
                epoch(),
                vec![
                    row(
                        /*identity*/ 1,
                        &[Q as i16, Q as i16],
                        &[8 * Q],
                        /*weight*/ 65535,
                    ),
                    row(
                        /*identity*/ 2,
                        &[Q as i16, Q as i16],
                        &[10 * Q],
                        /*weight*/ 65535,
                    ),
                    row(
                        /*identity*/ 3,
                        &[-(Q as i16), -(Q as i16)],
                        &[-8 * Q],
                        /*weight*/ 65535,
                    ),
                ],
            )
        };
        configuration.lambda_raw = if fixture == "half-word" {
            (3 * Q * Q) as u64
        } else {
            1
        };
        let mut fresh = MemoryCellRidgeStateV1::new(&anchor, configuration.clone()).unwrap();
        let mut cached = MemoryCellRidgeRankOneStateV1::from_state(
            MemoryCellRidgeStateV1::new(&anchor, configuration).unwrap(),
        )
        .unwrap();
        let mut available = true;
        let mut updates = Vec::new();
        for observation in rows {
            observe_exact(&mut fresh, observation.clone());
            if available {
                let before = cached.clone();
                match observe_cached(&mut cached, observation) {
                    Ok(mutation) => updates.push(mutation_record(&mutation)),
                    Err(error) => {
                        assert!(
                            matches!(&error, MemoryCellRidgeRankOneErrorV1::Solver(e)
                            if numerical_refusal(e)),
                            "unregistered rank failure: {error:?}"
                        );
                        unchanged(&cached, &before);
                        available = false;
                        updates.push(
                            serde_json::json!({"kind":"refused","actual":format!("{error:?}")}),
                        );
                    }
                }
            } else {
                updates.push(serde_json::json!({"kind":"not_attempted",
                    "reason":"earlier cached mutation numerical refusal",
                    "identity":observation.identity.to_string()}));
            }
        }
        let mut hard = request(&fresh, &anchor);
        if fixture == "half-word" {
            hard.minimum_objective_improvement = 0;
            hard.hard_guards.maximum_raw_logit_delta_q24 = 2 * Q;
            hard.hard_guards.maximum_constraint_residual_q24 = Q;
        }
        let fresh_raw = raw_diagnostic(fresh.solve());
        let fresh_proposal = proposal_diagnostic(&anchor, fresh.propose(&anchor, &hard), fixture);
        let cached_result = if available {
            exact_unchanged(&cached.state, &fresh);
            let before = cached.clone();
            let raw = raw_diagnostic(cached.state.solve_with_factor(Some(&cached.lower)));
            let result = cached.propose(&anchor, &hard).map_err(|error| match error {
                MemoryCellRidgeRankOneErrorV1::Proposal(error) => error,
                error => panic!("unexpected wrapper precondition failure: {error:?}"),
            });
            let proposal = proposal_diagnostic(&anchor, result, fixture);
            unchanged(&cached, &before);
            serde_json::json!({"raw":raw,"proposal":proposal,
                "factor_identity":cached.factor_identity().unwrap().to_string()})
        } else {
            serde_json::json!({"kind":"not_attempted",
                "reason":"registered cached mutation stop","retained_revision":cached.state.revision})
        };
        fixtures.push(serde_json::json!({"fixture":fixture,"updates":updates,
            "fresh":{"raw":fresh_raw,"proposal":fresh_proposal},"cached":cached_result,
            "agreement_not_required_near_ties":true,"fallback":false}));
    }
    emit(
        "R07",
        serde_json::json!({"fixtures":fixtures,"is_speed_benchmark":false}),
    );
}
