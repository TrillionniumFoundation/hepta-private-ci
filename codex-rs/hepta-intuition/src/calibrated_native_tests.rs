use super::*;

fn compare_original(request: CalibratedDecisionRequestV1, routing: KernelRiskRouting) {
    validate_request(&request)
        .unwrap_or_else(|error| panic!("valid comparison request: {error:?}"));
    let expected = reduce_rust(&request, routing).and_then(
        |(disposition, propensities, abstain_probability, slow_path_probability)| {
            let receipt_digest = digest_receipt(
                &request,
                &disposition,
                &propensities,
                abstain_probability,
                slow_path_probability,
            )?;
            Ok(CalibratedIntuitionReceiptV1 {
                decision_id: request.decision_id.clone(),
                disposition,
                propensities,
                abstain_probability,
                slow_path_probability,
                completeness_receipt_digest: request.completeness.receipt_digest,
                calibration_artifact_digest: request.calibration.artifact_digest,
                ood_artifact_digest: request.ood.artifact_digest,
                receipt_digest,
                authority: AuthorityPosture::DENY_ALL,
            })
        },
    );
    assert_eq!(decide_calibrated_with_routing(request, routing), expected);
}

#[test]
fn native_matches_original_signed_extremes_and_canonical_ties() {
    let one = ProbabilityQ32::ONE.raw();
    for left in [i64::MIN, -1, 0, 1, i64::MAX] {
        for right in [i64::MIN, -1, 0, 1, i64::MAX] {
            for left_confidence in [one / 2, one] {
                for right_confidence in [one / 2, one] {
                    for risk in [RiskClass::Low, RiskClass::Elevated, RiskClass::High] {
                        for routing in [
                            KernelRiskRouting::RequestRisk,
                            KernelRiskRouting::ProfileSlowPath,
                        ] {
                            let mut request = request_with(
                                vec![
                                    candidate(
                                        "candidate:a",
                                        left,
                                        left_confidence,
                                        /*ood*/ 0,
                                        one,
                                    ),
                                    candidate(
                                        "candidate:b",
                                        right,
                                        right_confidence,
                                        /*ood*/ 0,
                                        one,
                                    ),
                                ],
                                AssignmentModeV1::Deterministic,
                            );
                            request.risk_class = risk;
                            compare_original(request, routing);
                        }
                    }
                }
            }
        }
    }
}

#[test]
fn native_matches_original_maximum_candidate_sets() {
    let one = ProbabilityQ32::ONE.raw();
    for count in [1, MAX_CANDIDATES] {
        for winner in [0, count - 1] {
            let rows = (0..count)
                .map(|index| {
                    candidate(
                        &format!("candidate:{index:03}"),
                        if index == winner { i64::MAX } else { i64::MIN },
                        one,
                        /*ood*/ 0,
                        one,
                    )
                })
                .collect();
            compare_original(
                request_with(rows, AssignmentModeV1::Deterministic),
                KernelRiskRouting::RequestRisk,
            );
        }
    }
}

#[test]
fn native_matches_original_masks_and_assignment_error_precedence() {
    let one = ProbabilityQ32::ONE.raw();
    for mask in 0..16 {
        for threshold_case in 0..3 {
            for assignment_case in 0..3 {
                for risk in [RiskClass::Low, RiskClass::Elevated, RiskClass::High] {
                    for routing in [
                        KernelRiskRouting::RequestRisk,
                        KernelRiskRouting::ProfileSlowPath,
                    ] {
                        let mut left =
                            candidate("candidate:a", i64::MIN, one / 2, one / 4, one / 2);
                        let mut right =
                            candidate("candidate:b", i64::MAX, one, /*ood*/ 0, one / 2);
                        left.legal = mask & 1 != 0;
                        left.hard_veto = mask & 2 != 0;
                        right.legal = mask & 4 != 0;
                        right.hard_veto = mask & 8 != 0;
                        if threshold_case == 1 {
                            left.ood_score = probability(one / 4 + 1);
                            right.calibrated_confidence = probability(one / 2 - 1);
                        } else if threshold_case == 2 {
                            left.calibrated_confidence = probability(one / 2 - 1);
                            right.ood_score = probability(one / 4 + 1);
                        }
                        let assignment = if assignment_case == 0 {
                            AssignmentModeV1::Deterministic
                        } else {
                            AssignmentModeV1::CounterBased {
                                random_stream_digest: digest(b"native-original-stream"),
                                draw: if assignment_case == 1 {
                                    ProbabilityQ32::ZERO
                                } else {
                                    ProbabilityQ32::ONE
                                },
                                abstain_probability: ProbabilityQ32::ZERO,
                            }
                        };
                        let mut request = request_with(vec![left, right], assignment);
                        request.risk_class = risk;
                        compare_original(request, routing);
                    }
                }
            }
        }
    }
}

#[test]
fn native_matches_original_draw_boundaries_and_complete_propensities() {
    let one = ProbabilityQ32::ONE.raw();
    for probabilities in [[0, 1, one - 1], [1, one - 2, 1], [one / 2, 0, 0], [0, 0, 0]] {
        for draw in [0, 1, one / 2, one - 2, one - 1, one] {
            let rows = probabilities
                .into_iter()
                .enumerate()
                .map(|(index, assignment)| {
                    candidate(
                        &format!("candidate:{index:03}"),
                        /*utility*/ -1,
                        one,
                        /*ood*/ 0,
                        assignment,
                    )
                })
                .collect();
            let request = request_with(
                rows,
                AssignmentModeV1::CounterBased {
                    random_stream_digest: digest(b"native-original-stream"),
                    draw: probability(draw),
                    abstain_probability: probability(one - probabilities.iter().sum::<u64>()),
                },
            );
            compare_original(request, KernelRiskRouting::RequestRisk);
        }
    }
}
