use super::checked;
use super::control;
use super::five_menu;
use super::hash;
use super::id;
use crate::ContinuousAffineDyadicQ56V1;
use crate::ContinuousAffineSeedV1;
use crate::ContinuousAffineVjpErrorV1;
use crate::ContinuousAffineVjpProgressV1;
use crate::EpisodeRiccatiGraphV1;
use crate::EpisodeWorkAccountV1;
use crate::RiccatiCotangentQ32V1;
use codex_hepta_neuron::ModalityInputV1;
use codex_hepta_neuron::ModalityProjectorV1;
use codex_hepta_neuron::MultimodalStemProjectionV1;
use codex_hepta_neuron::MultimodalStemRequestV1;
use codex_hepta_neuron::canonical_modality_projector_digest_v1;
use codex_hepta_neuron::canonical_multimodal_source_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

#[path = "riccati_affine_head_vjp_tests.rs"]
mod head;

const Q24: i64 = 1_i64 << 24;
const Q32: i64 = 1_i64 << 32;
const Q56: i128 = 1_i128 << 56;

fn complete() -> (EpisodeWorkAccountV1, EpisodeRiccatiGraphV1) {
    let (model, graph) = five_menu();
    let account = EpisodeWorkAccountV1::new(control());
    let mut owner = checked(EpisodeRiccatiGraphV1::new(&account));
    checked(owner.solve(&model, &graph));
    (account, owner)
}
fn exact(raw: i64) -> RiccatiCotangentQ32V1 {
    RiccatiCotangentQ32V1 {
        lower_raw: raw,
        upper_raw: raw,
    }
}
fn fraction(numerator: i128, denominator: i128) -> ContinuousAffineDyadicQ56V1 {
    assert_eq!(Q56 % denominator, 0);
    let raw = numerator * (Q56 / denominator);
    ContinuousAffineDyadicQ56V1 {
        lower_numerator: raw,
        upper_numerator: raw,
    }
}
fn projector(width: usize, weights: Vec<i64>, biases: Vec<i64>) -> ModalityProjectorV1 {
    let modality = id("present-test-modality");
    let generation = checked(Generation::new(1));
    let digest = canonical_modality_projector_digest_v1(
        &modality,
        generation,
        width,
        biases.len(),
        &weights,
        &biases,
    );
    checked(ModalityProjectorV1::new(
        modality,
        generation,
        digest,
        width,
        biases.len(),
        weights,
        biases,
    ))
}
fn seed(
    projector: &ModalityProjectorV1,
    input: &[i64],
    values: Vec<RiccatiCotangentQ32V1>,
) -> ContinuousAffineSeedV1 {
    ContinuousAffineSeedV1 {
        parameter_digest: projector.projector_digest(),
        input_feature_digest: canonical_shared_encoder_feature_digest_v1(input),
        cotangents: values,
    }
}
fn native(projector: &ModalityProjectorV1, input: &[i64]) -> Vec<i64> {
    let stem = checked(MultimodalStemProjectionV1::new(
        projector.generation(),
        vec![projector.clone()],
    ));
    let inputs = vec![ModalityInputV1 {
        modality_id: projector.modality_id().clone(),
        features_q24: input.to_vec(),
    }];
    let output = checked(stem.project(&MultimodalStemRequestV1 {
        generation: projector.generation(),
        source_digest: canonical_multimodal_source_digest_v1(&inputs),
        modality_manifest_digest: stem.manifest_digest(),
        inputs,
    }));
    output.feature_vector_q24()[..projector.output_width()].to_vec()
}
fn weighted_numerator(weights: &[i64], biases: &[i64], input: &[i64], lambda: &[i64]) -> i128 {
    // Independent scalar pairing, denominator 2^80. It is only the VJP test
    // functional, never a replacement production NDU objective.
    (0..biases.len())
        .map(|r| {
            let y = i128::from(biases[r]) * i128::from(Q24)
                + (0..input.len())
                    .map(|c| i128::from(weights[r * input.len() + c]) * i128::from(input[c]))
                    .sum::<i128>();
            i128::from(lambda[r]) * y
        })
        .sum()
}

#[test]
fn projector_uses_real_parameters_and_exact_all_coordinate_finite_differences() {
    let weights = vec![Q24 / 2, -Q24 / 4, -Q24, 3 * Q24 / 4];
    let biases = vec![Q24 / 8, -Q24 / 2];
    let input = vec![3 * Q24 / 2, -Q24 / 2];
    let lambda = vec![3 * Q32 / 4, -Q32 / 2];
    let p = projector(/*width*/ 2, weights.clone(), biases.clone());
    let request = seed(&p, &input, lambda.iter().copied().map(exact).collect());
    let (account, mut owner) = complete();
    let primal = owner.solution().cloned();
    let before = account.snapshot().spent_units;
    let mut out = ContinuousAffineVjpProgressV1::default();
    checked(owner.continuous_present_projector_pullback(&p, &input, &request, &mut out));
    assert!(out.completed());
    assert_eq!(
        out.rows().iter().map(|x| x.native_q24).collect::<Vec<_>>(),
        native(&p, &input)
    );
    assert_eq!(native(&p, &input), vec![Q24, -19 * Q24 / 8]);
    assert_eq!(
        out.weight_cotangents(),
        [
            fraction(9, 8),
            fraction(-3, 8),
            fraction(-3, 4),
            fraction(1, 4)
        ]
    );
    assert_eq!(out.bias_cotangents(), [fraction(3, 4), fraction(-1, 2)]);
    assert_eq!(out.input_cotangents(), [fraction(7, 8), fraction(-9, 16)]);
    assert!(
        out.rows()
            .iter()
            .all(|r| r.frozen_residual_numerator_q48 == 0)
    );
    assert_eq!(
        account.snapshot().spent_units - before,
        1 + 1024 + 64 * (4 + 2 + 2)
    );
    assert_eq!(
        out.charged_work_units(),
        account.snapshot().spent_units - before
    );
    assert_eq!(owner.solution().cloned(), primal);
    for index in 0..weights.len() {
        let mut plus = weights.clone();
        let mut minus = weights.clone();
        plus[index] += 1;
        minus[index] -= 1;
        let derivative = (weighted_numerator(&plus, &biases, &input, &lambda)
            - weighted_numerator(&minus, &biases, &input, &lambda))
            / 2;
        assert_eq!(out.weight_cotangents()[index].lower_numerator, derivative);
    }
    for index in 0..biases.len() {
        let mut plus = biases.clone();
        let mut minus = biases.clone();
        plus[index] += 1;
        minus[index] -= 1;
        assert_eq!(
            out.bias_cotangents()[index].lower_numerator,
            (weighted_numerator(&weights, &plus, &input, &lambda)
                - weighted_numerator(&weights, &minus, &input, &lambda))
                / 2
        );
    }
    for index in 0..input.len() {
        let mut plus = input.clone();
        let mut minus = input.clone();
        plus[index] += 1;
        minus[index] -= 1;
        assert_eq!(
            out.input_cotangents()[index].lower_numerator,
            (weighted_numerator(&weights, &biases, &plus, &lambda)
                - weighted_numerator(&weights, &biases, &minus, &lambda))
                / 2
        );
    }
    let spent = account.snapshot().spent_units;
    assert_eq!(
        owner.continuous_present_projector_pullback(&p, &input, &request, &mut out),
        Err(ContinuousAffineVjpErrorV1::ReusedAttempt)
    );
    assert_eq!(account.snapshot().spent_units, spent);
}

#[test]
fn native_half_ticks_are_truncated_and_frozen_residuals_anchor_the_extension() {
    let p = projector(/*width*/ 1, vec![3], vec![0]); // Three Q24 weight ticks.
    let (account, mut owner) = complete();
    let before = account.snapshot().spent_units;
    for sign in [-1, 1] {
        let input = [sign * Q24 / 2];
        let mut out = ContinuousAffineVjpProgressV1::default();
        checked(owner.continuous_present_projector_pullback(
            &p,
            &input,
            &seed(&p, &input, vec![exact(Q32)]),
            &mut out,
        ));
        assert_eq!(native(&p, &input), vec![sign]); // RNE would return +/-2.
        assert_eq!(out.rows()[0].native_q24, sign);
        assert_eq!(
            out.rows()[0].frozen_residual_numerator_q48,
            -i128::from(sign * Q24 / 2)
        );
        assert_eq!(
            out.rows()[0].affine_numerator_q48 + out.rows()[0].frozen_residual_numerator_q48,
            i128::from(sign * Q24)
        );
        assert_eq!(out.weight_cotangents()[0], fraction(i128::from(sign), 2));
        assert_eq!(
            checked(out.input_cotangents()[0].outward_q32()),
            exact(3 * (Q32 / Q24))
        );
        assert_eq!(native(&p, &[input[0] - 1]), native(&p, &[input[0] + 1]));
        assert_ne!(out.input_cotangents()[0], fraction(0, 1));
    }
    assert_eq!(
        account.snapshot().spent_units - before,
        2 * (1 + 1024 + 64 * 3)
    );
}

#[test]
fn interval_seeds_keep_sign_and_input_sums_without_term_rounding() {
    let p = projector(
        /*width*/ 2,
        vec![Q24 / 2, -Q24 / 4, -Q24, 3 * Q24 / 4],
        vec![Q24 / 8, -Q24 / 2],
    );
    let input = [3 * Q24 / 2, -Q24 / 2];
    let seed = seed(
        &p,
        &input,
        vec![
            RiccatiCotangentQ32V1 {
                lower_raw: Q32 / 2,
                upper_raw: 3 * Q32 / 4,
            },
            RiccatiCotangentQ32V1 {
                lower_raw: -Q32 / 2,
                upper_raw: -Q32 / 4,
            },
        ],
    );
    let (_, mut owner) = complete();
    let mut out = ContinuousAffineVjpProgressV1::default();
    checked(owner.continuous_present_projector_pullback(&p, &input, &seed, &mut out));
    assert_eq!(
        out.input_cotangents()[0],
        ContinuousAffineDyadicQ56V1 {
            lower_numerator: fraction(1, 2).lower_numerator,
            upper_numerator: fraction(7, 8).upper_numerator,
        }
    );
    assert_eq!(
        out.input_cotangents()[1],
        ContinuousAffineDyadicQ56V1 {
            lower_numerator: fraction(-9, 16).lower_numerator,
            upper_numerator: fraction(-5, 16).upper_numerator,
        }
    );
    for (numerator, lower, upper) in [(1, 0, 1), (-1, -1, 0)] {
        assert_eq!(
            checked(
                ContinuousAffineDyadicQ56V1 {
                    lower_numerator: numerator,
                    upper_numerator: numerator
                }
                .outward_q32()
            ),
            RiccatiCotangentQ32V1 {
                lower_raw: lower,
                upper_raw: upper
            }
        );
    }
    assert_eq!(
        ContinuousAffineDyadicQ56V1 {
            lower_numerator: i128::MIN,
            upper_numerator: i128::MAX
        }
        .outward_q32(),
        Err(ContinuousAffineVjpErrorV1::CotangentRange)
    );
}

#[test]
fn invalid_seed_and_open_domain_guards_keep_paid_prefixes_without_outputs() {
    for case in 0..4 {
        let p = projector(/*width*/ 1, vec![Q24], vec![0]);
        let input = [if case == 3 { 8 * Q24 } else { Q24 / 2 }];
        let mut request = seed(&p, &input, vec![exact(Q32)]);
        let expected = match case {
            0 => {
                request.cotangents.clear();
                ContinuousAffineVjpErrorV1::Shape
            }
            1 => {
                request.cotangents[0] = crate::RiccatiCotangentQ32V1 {
                    lower_raw: 1,
                    upper_raw: 0,
                };
                ContinuousAffineVjpErrorV1::CotangentRange
            }
            2 => {
                request.cotangents[0] = exact((1_i64 << 48) + 1);
                ContinuousAffineVjpErrorV1::CotangentRange
            }
            _ => ContinuousAffineVjpErrorV1::Boundary,
        };
        let (account, mut owner) = complete();
        let before = account.snapshot().spent_units;
        let mut out = ContinuousAffineVjpProgressV1::default();
        assert_eq!(
            owner.continuous_present_projector_pullback(&p, &input, &request, &mut out),
            Err(expected.clone())
        );
        assert_eq!(out.first_error(), Some(&expected));
        assert!(!out.completed() && out.rows().is_empty() && out.binding().is_none());
        assert_eq!(
            account.snapshot().spent_units - before,
            out.charged_work_units()
        );
        assert!(out.charged_work_units() > 0);
    }
}

#[test]
fn later_native_rejection_retains_the_first_affine_row_and_no_parameter_mutation() {
    let p = projector(/*width*/ 1, vec![0, 7 * Q24], vec![0, 0]);
    let original = p.clone();
    let input = [2 * Q24];
    let (account, mut owner) = complete();
    let mut out = ContinuousAffineVjpProgressV1::default();
    assert_eq!(
        owner.continuous_present_projector_pullback(
            &p,
            &input,
            &seed(&p, &input, vec![exact(Q32), exact(Q32)]),
            &mut out
        ),
        Err(ContinuousAffineVjpErrorV1::NativeOutputRange)
    );
    assert!(!out.completed());
    assert_eq!(out.rows().len(), 1);
    assert_eq!(out.weight_cotangents(), [fraction(2, 1)]);
    assert_eq!(out.bias_cotangents(), [fraction(1, 1)]);
    assert_eq!(out.input_cotangents(), [fraction(0, 1)]);
    assert_eq!(p, original);
    assert!(account.snapshot().first_failure.is_some());
}

#[test]
fn incomplete_cancelled_and_insufficient_accounts_stop_before_affine_allocation() {
    use codex_hepta_bellman_operator::WorkControlV1;
    let p = projector(/*width*/ 1, vec![Q24], vec![0]);
    let input = [Q24 / 2];
    let request = seed(&p, &input, vec![exact(Q32)]);
    let account = EpisodeWorkAccountV1::new(control());
    let mut incomplete = checked(EpisodeRiccatiGraphV1::new(&account));
    let mut out = ContinuousAffineVjpProgressV1::default();
    assert_eq!(
        incomplete.continuous_present_projector_pullback(&p, &input, &request, &mut out),
        Err(ContinuousAffineVjpErrorV1::IncompleteGraph)
    );
    assert_eq!(out.charged_work_units(), 1);
    assert!(out.binding().is_none() && out.input_cotangents().is_empty());

    let (limits, cancellation) = checked(WorkControlV1::new(
        /*max_duration_millis*/ 10_000,
        /*max_operations*/ 200_000_000,
    ));
    let account = EpisodeWorkAccountV1::new(limits);
    let mut cancelled = checked(EpisodeRiccatiGraphV1::new(&account));
    let (model, graph) = five_menu();
    checked(cancelled.solve(&model, &graph));
    cancellation.cancel();
    let mut out = ContinuousAffineVjpProgressV1::default();
    assert!(matches!(
        cancelled.continuous_present_projector_pullback(&p, &input, &request, &mut out),
        Err(ContinuousAffineVjpErrorV1::Work(_))
    ));
    assert_eq!(out.charged_work_units(), 0);
    assert!(out.binding().is_none() && out.input_cotangents().is_empty());

    // Measure the fixed primal structural prefix, then give the independent
    // identical attempt exactly that prefix plus VJP entry admission. This
    // deliberately forces the following 192-unit vector reservation to fail.
    let (baseline_account, _baseline) = complete();
    let prefix = baseline_account.snapshot().spent_units;
    assert!(prefix + 1025 < 200_000_000);
    let limits = checked(WorkControlV1::new(
        /*max_duration_millis*/ 10_000,
        prefix + 1025,
    ))
    .0;
    let account = EpisodeWorkAccountV1::new(limits);
    let mut limited = checked(EpisodeRiccatiGraphV1::new(&account));
    checked(limited.solve(&model, &graph));
    assert_eq!(account.snapshot().spent_units, prefix);
    let mut out = ContinuousAffineVjpProgressV1::default();
    assert!(matches!(
        limited.continuous_present_projector_pullback(&p, &input, &request, &mut out),
        Err(ContinuousAffineVjpErrorV1::Work(_))
    ));
    assert_eq!(out.charged_work_units(), 1025);
    assert_eq!(account.snapshot().first_rejected_units, Some(192));
    assert!(out.binding().is_none() && out.input_cotangents().is_empty());
}
