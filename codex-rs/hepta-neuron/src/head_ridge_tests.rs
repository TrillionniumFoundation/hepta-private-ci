use super::*;
use crate::HeadLearningContractV1;
use crate::HeadTrainingRowV1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

const SCALE: i64 = 1 << 24;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

fn prior(lambda: f64, parameters: Vec<f64>) -> HeadRidgePriorV1 {
    must(HeadRidgePriorV1::new(
        /*feature_width*/ 1,
        vec![must(StableId::new("action:a"))],
        lambda,
        parameters,
    ))
}

fn contract(prior: &HeadRidgePriorV1) -> HeadLearningContractV1 {
    HeadLearningContractV1 {
        encoder_digest: Digest32::of_bytes(b"fixed-encoder"),
        feature_schema_digest: Digest32::of_bytes(b"feature:x"),
        normalization_digest: Digest32::of_bytes(b"identity"),
        target_units_digest: Digest32::of_bytes(b"utility:q24"),
        objective_digest: head_ridge_objective_digest_v1(),
        prior_digest: prior.digest(),
        generation: must(Generation::new(/*value*/ 1)),
        feature_width: prior.feature_width,
        action_ids: prior.action_ids.clone(),
    }
}

fn template(contract: &HeadLearningContractV1) -> CellHeadV1 {
    let id = must(StableId::new("cell:ridge"));
    let weights = vec![0; (contract.action_ids.len() + 2) * contract.feature_width];
    let mut bias = vec![0; contract.action_ids.len() + 2];
    bias[contract.action_ids.len()] = SCALE;
    bias[contract.action_ids.len() + 1] = SCALE / 4;
    let digest = canonical_cell_head_digest_v1(
        &id,
        contract.generation,
        contract.encoder_digest,
        contract.feature_width,
        contract.action_ids.len(),
        &weights,
        &bias,
        SCALE / 8,
    );
    must(CellHeadV1::new(
        id,
        contract.generation,
        contract.encoder_digest,
        digest,
        contract.feature_width,
        contract.action_ids.len(),
        weights,
        bias,
        SCALE / 8,
    ))
}

fn row(id: u8, feature: i64, target: i64) -> HeadTrainingRowV1 {
    HeadTrainingRowV1 {
        sample_id: Digest32::of_bytes(&[id]),
        features_q24: vec![feature],
        targets_q24: vec![target],
    }
}

#[test]
fn distributed_moments_equal_centralized_solution_with_one_global_prior() {
    let prior = prior(1.0, vec![0.0, 0.0]);
    let contract = contract(&prior);
    let head = template(&contract);
    let first = must(HeadStatisticsV1::from_rows(
        contract.clone(),
        &[row(1, SCALE, SCALE)],
    ));
    let second = must(HeadStatisticsV1::from_rows(
        contract.clone(),
        &[row(2, -SCALE, -SCALE)],
    ));
    let central = must(HeadStatisticsV1::from_rows(
        contract,
        &[row(1, SCALE, SCALE), row(2, -SCALE, -SCALE)],
    ));
    let merged = must(first.merge_exact(&second));
    let fit = must(compile_head_ridge_v1(&merged, &prior, &head));
    assert_eq!(fit, must(compile_head_ridge_v1(&central, &prior, &head)));
    assert!((fit.parameters_f64[0] - 2.0 / 3.0).abs() < 1e-14);
    assert_eq!(fit.parameters_f64[1], 0.0);
    let local_a = must(compile_head_ridge_v1(&first, &prior, &head));
    let local_b = must(compile_head_ridge_v1(&second, &prior, &head));
    let local_mean = (local_a.parameters_f64[0] + local_b.parameters_f64[0]) / 2.0;
    assert!((local_mean - fit.parameters_f64[0]).abs() > 0.3);
    assert_eq!(head, template(central.contract()));
}

struct FixedDriver;

impl SharedEncoderDriver for FixedDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

#[test]
fn compiled_candidate_executes_native_head_and_keeps_untrained_channels() {
    let prior = prior(1.0, vec![0.0, 0.0]);
    let contract = contract(&prior);
    let head = template(&contract);
    let statistics = must(HeadStatisticsV1::from_rows(
        contract.clone(),
        &[row(1, SCALE, SCALE), row(2, -SCALE, -SCALE)],
    ));
    let fit = must(compile_head_ridge_v1(&statistics, &prior, &head));
    let request = SharedEncoderRequestV1 {
        request_id: must(StableId::new("ridge:native-evaluation")),
        generation: contract.generation,
        encoder_digest: contract.encoder_digest,
        input_digest: canonical_shared_encoder_input_digest_v1(&[SCALE]),
        input_features_q24: vec![SCALE],
    };
    let mut encoder = must(SharedEncoderOwnerV1::new(
        contract.encoder_digest,
        contract.generation,
        FixedDriver,
    ));
    let batch = must(encoder.encode_for_cells(&request, &[head.cell_id().clone()]));
    let output = must(fit.head.evaluate(&batch));
    let original = must(head.evaluate(&batch));
    assert_eq!(output.action_logits_q24.as_ref(), &[11_184_811]);
    assert_eq!(
        (output.value_q24, output.uncertainty_q24, output.abstain),
        (
            original.value_q24,
            original.uncertainty_q24,
            original.abstain
        )
    );
    assert_eq!(&fit.head.weights_q24()[1..], &head.weights_q24()[1..]);
    assert_eq!(&fit.head.bias_q24()[1..], &head.bias_q24()[1..]);
    assert_eq!(fit.source_head_digest, head.head_digest());
    assert_ne!(fit.head.head_digest(), head.head_digest());
    assert!(fit.maximum_parameter_quantization_error <= 0.5 / Q24);
    let actual = output.action_logits_q24[0] as f64 / Q24;
    assert!((actual - 2.0 / 3.0).abs() < fit.feature_box_output_quantization_error_bound);
}

#[test]
fn nonzero_prior_and_bias_use_sum_loss_rather_than_mean_loss() {
    let prior = prior(3.0, vec![1.0, 0.5]);
    let contract = contract(&prior);
    let head = template(&contract);
    let statistics = must(HeadStatisticsV1::from_rows(
        contract,
        &[row(1, SCALE, 2 * SCALE), row(2, -SCALE, -2 * SCALE)],
    ));
    let fit = must(compile_head_ridge_v1(&statistics, &prior, &head));
    assert!((fit.parameters_f64[0] - 1.4).abs() < 1e-14);
    assert!((fit.parameters_f64[1] - 0.3).abs() < 1e-14);
    assert!(fit.maximum_scaled_normal_equation_residual < 1e-14);
}

#[test]
fn objective_prior_and_template_bindings_cannot_be_substituted() {
    let prior = prior(1.0, vec![0.0, 0.0]);
    let contract = contract(&prior);
    let head = template(&contract);
    for field in 0..2 {
        let mut wrong = contract.clone();
        if field == 0 {
            wrong.objective_digest = Digest32::of_bytes(b"mean-loss");
        } else {
            wrong.prior_digest = Digest32::of_bytes(b"another-prior");
        }
        let statistics = must(HeadStatisticsV1::from_rows(wrong, &[row(1, SCALE, SCALE)]));
        assert_eq!(
            compile_head_ridge_v1(&statistics, &prior, &head),
            Err(HeadRidgeErrorV1::ContractMismatch)
        );
    }
    let mut changed = contract.clone();
    changed.generation = must(Generation::new(/*value*/ 2));
    let statistics = must(HeadStatisticsV1::from_rows(
        contract,
        &[row(1, SCALE, SCALE)],
    ));
    assert_eq!(
        compile_head_ridge_v1(&statistics, &prior, &template(&changed)),
        Err(HeadRidgeErrorV1::HeadMismatch)
    );
}

#[test]
fn unresolved_systems_and_out_of_range_optima_are_rejected_without_clipping() {
    let tiny = prior(1e-16, vec![0.0, 0.0]);
    let schema = contract(&tiny);
    let head = template(&schema);
    let statistics = must(HeadStatisticsV1::from_rows(schema, &[row(1, SCALE, SCALE)]));
    assert_eq!(
        compile_head_ridge_v1(&statistics, &tiny, &head),
        Err(HeadRidgeErrorV1::NumericallyUnresolved)
    );
    let prior = prior(1e-6, vec![0.0, 0.0]);
    let contract = contract(&prior);
    let head = template(&contract);
    let statistics = must(HeadStatisticsV1::from_rows(
        contract,
        &[
            row(1, SCALE / 1024, 8 * SCALE),
            row(2, -SCALE / 1024, -8 * SCALE),
        ],
    ));
    assert_eq!(
        compile_head_ridge_v1(&statistics, &prior, &head),
        Err(HeadRidgeErrorV1::ParameterRange)
    );
}

#[test]
fn prior_validation_and_action_order_canonicalization_are_explicit() {
    for lambda in [0.0, -1.0, f64::NAN, f64::INFINITY] {
        assert_eq!(
            HeadRidgePriorV1::new(
                /*feature_width*/ 1,
                vec![must(StableId::new("a"))],
                lambda,
                vec![0.0, 0.0]
            ),
            Err(HeadRidgeErrorV1::InvalidPrior)
        );
    }
    let a = must(StableId::new("a"));
    let b = must(StableId::new("b"));
    let first = must(HeadRidgePriorV1::new(
        /*feature_width*/ 1,
        vec![a.clone(), b.clone()],
        /*lambda*/ 2.0,
        vec![1.0, 0.0, 3.0, 4.0],
    ));
    let second = must(HeadRidgePriorV1::new(
        /*feature_width*/ 1,
        vec![b, a],
        /*lambda*/ 2.0,
        vec![3.0, 4.0, 1.0, -0.0],
    ));
    assert_eq!(first.digest(), second.digest());
    let huge = prior(f64::MAX, vec![2.0, -0.5]);
    let contract = contract(&huge);
    let head = template(&contract);
    let statistics = must(HeadStatisticsV1::from_rows(
        contract,
        &[row(1, SCALE, SCALE)],
    ));
    let fit = must(compile_head_ridge_v1(&statistics, &huge, &head));
    assert_eq!(fit.parameters_f64, vec![2.0, -0.5]);
}

#[test]
fn correlated_multiaction_system_recovers_the_realizable_prior() {
    let parameters = vec![1.0, 2.0, -0.5, -1.0, 0.5, 0.25];
    let prior = must(HeadRidgePriorV1::new(
        /*feature_width*/ 2,
        vec![must(StableId::new("a")), must(StableId::new("b"))],
        /*lambda*/ 0.3,
        parameters.clone(),
    ));
    let contract = contract(&prior);
    let head = template(&contract);
    let rows: Vec<_> = [(1, 2), (-1, 0), (2, -1), (0, 1)]
        .into_iter()
        .enumerate()
        .map(|(id, (x, y))| HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(&[id as u8]),
            features_q24: vec![x * SCALE, y * SCALE],
            targets_q24: vec![
                (x + 2 * y) * SCALE - SCALE / 2,
                -x * SCALE + y * SCALE / 2 + SCALE / 4,
            ],
        })
        .collect();
    let statistics = must(HeadStatisticsV1::from_rows(contract, &rows));
    let fit = must(compile_head_ridge_v1(&statistics, &prior, &head));
    for (actual, expected) in fit.parameters_f64.iter().zip(&parameters) {
        assert!((actual - expected).abs() < 1e-14);
    }
    assert_eq!(
        &fit.head.weights_q24()[..4],
        &[SCALE, 2 * SCALE, -SCALE, SCALE / 2]
    );
    assert_eq!(&fit.head.bias_q24()[..2], &[-SCALE / 2, SCALE / 4]);
}
