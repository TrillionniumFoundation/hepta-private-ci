use super::*;
use crate::*;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q64: i64 = 1 << 24;
type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

#[test]
fn native_allowance_addition_rounds_up_at_underflow_and_full_mantissa() -> TestResult {
    let zero = CellHeadRidgeGapUpperBoundV1 {
        mantissa: 0,
        binary_exponent: 0,
    };
    assert_eq!(
        zero.add_q96(12)?,
        CellHeadRidgeGapUpperBoundV1 {
            mantissa: 3,
            binary_exponent: -94,
        }
    );
    let tiny = CellHeadRidgeGapUpperBoundV1 {
        mantissa: 1,
        binary_exponent: -120,
    };
    assert_eq!(
        tiny.add_q96(1)?,
        CellHeadRidgeGapUpperBoundV1 {
            mantissa: 1,
            binary_exponent: -95,
        }
    );
    let full = CellHeadRidgeGapUpperBoundV1 {
        mantissa: u128::MAX,
        binary_exponent: -96,
    };
    assert_eq!(
        full.add_q96(u128::MAX)?,
        CellHeadRidgeGapUpperBoundV1 {
            mantissa: 1,
            binary_exponent: 33,
        }
    );
    assert_eq!(full.add_q96(0)?, full);
    let huge = CellHeadRidgeGapUpperBoundV1 {
        mantissa: 1,
        binary_exponent: i32::MAX,
    };
    assert!(matches!(
        huge.add_q96(1),
        Err(CellHeadRidgeError::Numerical)
    ));
    Ok(())
}

struct Identity;
impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}

fn model(
    cell: &str,
    generation: u64,
    encoder: &[u8],
    rows: Vec<Vec<i64>>,
    threshold: i64,
) -> TestResult<CellHeadV1> {
    let cell = StableId::new(cell)?;
    let generation = Generation::new(generation)?;
    let encoder = Digest32::of_bytes(encoder);
    let d = rows[0].len() - 1;
    let a = rows.len() - 2;
    let weights = rows
        .iter()
        .flat_map(|r| r[..d].iter().copied())
        .collect::<Vec<_>>();
    let bias = rows.iter().map(|r| r[d]).collect::<Vec<_>>();
    let digest =
        canonical_cell_head_digest_v1(&cell, generation, encoder, d, a, &weights, &bias, threshold);
    Ok(CellHeadV1::new(
        cell, generation, encoder, digest, d, a, weights, bias, threshold,
    )?)
}

fn sample(
    head: &CellHeadV1,
    id: usize,
    values: Vec<i64>,
    targets_q24: Vec<i64>,
) -> TestResult<CellHeadFitSampleV1> {
    let mut owner = SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), Identity)?;
    let features = owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: StableId::new(format!("certificate:{id}"))?,
            generation: head.generation(),
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        },
        std::slice::from_ref(head.cell_id()),
    )?;
    Ok(CellHeadFitSampleV1 {
        row_id: Digest32::of_bytes(&id.to_be_bytes()),
        source_digest: Digest32::of_bytes(b"synthetic-certificate-source"),
        features,
        targets_q24,
    })
}

#[test]
fn real_fit_and_cold_artifact_match_independent_fraction_certificate() -> TestResult {
    // Independent Fraction oracle: qualification/cell_ridge_certificate_17dd/fraction_fixture.json.
    let parent = model(
        "cell:cert",
        /*generation*/ 1,
        b"encoder",
        vec![
            vec![-3519863, -1680139, -158869],
            vec![-648547, -811695, -3956742],
            vec![0; 3],
        ],
        Q64,
    )?;
    let inputs = [
        [11764997, 4595672],
        [373678, -7724676],
        [-6448175, -15402373],
        [-14252576, -16222641],
        [-10896222, 10511605],
        [5013561, 13849779],
        [121701, 3578103],
        [15795509, 7700627],
        [4438272, 1463812],
    ];
    let targets = [
        [2010496, 14598608],
        [-7470994, 10598287],
        [5733666, -16685328],
        [-3551764, 11992498],
        [1822506, -15650272],
        [8888231, 7705958],
        [11629136, -10883192],
        [-13781250, 12186263],
        [-16035598, 1391208],
    ];
    let rows = inputs
        .into_iter()
        .zip(targets)
        .enumerate()
        .map(|(id, (x, y))| sample(&parent, id, x.to_vec(), y.to_vec()))
        .collect::<TestResult<Vec<_>>>()?;
    let stats = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows)?;
    let plan = CellHeadRidgePlanV1 {
        ridge: 0.125,
        maximum_parameter_delta_q24: 16 * Q64,
        maximum_solver_payload_bytes: 1_048_576,
        maximum_solver_multiply_adds: 100_000_000,
    };
    let fit = stats.fit(&parent, &plan)?;
    let cold = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?;
    assert_eq!(
        (cold.head().weights_q24(), cold.head().bias_q24()),
        (
            &[-7428815, 4988932, 13416484, -5570207, 0, 0][..],
            &[-970628, 1184975, 0][..]
        )
    );
    let certificate = stats.certify_affine_gap(&cold, (Q64 / 8) as u64)?;
    let bound = certificate.gap_upper_bound;
    assert_eq!(
        (bound.mantissa(), bound.binary_exponent()),
        (156701040158563949407869, -118)
    );
    assert_eq!(
        (
            certificate.parent_head_digest,
            certificate.candidate_head_digest,
            certificate.statistics_digest
        ),
        (
            parent.head_digest(),
            cold.head().head_digest(),
            stats.digest()
        )
    );
    assert_eq!(
        (
            certificate.training_rows,
            certificate.trained_outputs,
            certificate.residual_product_count,
            certificate.bound_square_count,
            certificate.authority
        ),
        (9, 2, 30, 6, AuthorityPosture::DENY_ALL)
    );
    assert!(bound.is_at_most(/*mantissa*/ 1, /*binary_exponent*/ -40));
    assert!(!bound.is_at_most(/*mantissa*/ 1, /*binary_exponent*/ -42));
    assert!(bound.is_at_most(bound.mantissa() * 2, bound.binary_exponent() - 1));
    assert!(!bound.is_at_most(bound.mantissa() * 2 - 1, bound.binary_exponent() - 1));
    assert!(bound.is_at_most(/*mantissa*/ 1, i32::MAX));
    assert!(!bound.is_at_most(u128::MAX, i32::MIN));
    assert!(!bound.is_at_most(/*mantissa*/ 0, i32::MAX));
    let mut corrupted = stats;
    corrupted.gram_q48[0] = i128::MAX;
    assert_eq!(
        corrupted
            .certify_affine_gap(&cold, (Q64 / 8) as u64)
            .unwrap_err(),
        CellHeadRidgeError::Numerical
    );
    Ok(())
}

#[test]
fn valid_wide_candidate_certifies_a_202_bit_norm_without_float_or_bigint() -> TestResult {
    let mut parent_rows = vec![vec![-8 * Q64; 65]; 17];
    parent_rows.push(vec![0; 65]);
    let parent = model(
        "cell:cert",
        /*generation*/ 1,
        b"encoder",
        parent_rows,
        Q64,
    )?;
    let training = [sample(
        &parent,
        /*id*/ 0,
        vec![0; 64],
        vec![-8 * Q64; 17],
    )?];
    let stats = CellHeadRidgeStatisticsV1::from_samples(&parent, &training)?;
    let mut candidate_rows = vec![vec![8 * Q64; 65]; 17];
    candidate_rows.push(vec![0; 65]);
    let artifact = CellHeadArtifactV1::from_head(model(
        "cell:cert",
        /*generation*/ 2,
        b"encoder",
        candidate_rows,
        Q64,
    )?);
    let cold = CellHeadArtifactV1::from_bytes(&artifact.to_bytes()?)?;
    let features = sample(cold.head(), /*id*/ 1, vec![0; 64], vec![-8 * Q64; 17])?;
    let output = cold.head().evaluate(&features.features)?;
    assert_eq!(
        (
            output.action_logits_q24.as_ref(),
            output.value_q24,
            output.abstain
        ),
        (&[8 * Q64; 16][..], 8 * Q64, false)
    );
    let certificate = stats.certify_affine_gap(&cold, MAX_RIDGE_Q24)?;
    assert_eq!(
        (
            certificate.gap_upper_bound.mantissa(),
            certificate.gap_upper_bound.binary_exponent()
        ),
        (2488238870683430985895265, -43)
    );
    assert!(
        !certificate
            .gap_upper_bound
            .is_at_most(/*mantissa*/ 282880004352, /*binary_exponent*/ 0)
    );
    assert!(
        certificate
            .gap_upper_bound
            .is_at_most(/*mantissa*/ 282880008705, /*binary_exponent*/ 0)
    );
    Ok(())
}

#[test]
fn exact_zero_and_incompatible_candidate_or_lambda_are_unambiguous() -> TestResult {
    let zeros = vec![vec![0; 2]; 3];
    let parent = model(
        "cell:cert",
        /*generation*/ 1,
        b"encoder",
        zeros.clone(),
        Q64,
    )?;
    let rows = [sample(&parent, /*id*/ 0, vec![Q64], vec![0; 2])?];
    let stats = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows)?;
    let candidate = CellHeadArtifactV1::from_head(model(
        "cell:cert",
        /*generation*/ 2,
        b"encoder",
        zeros.clone(),
        Q64,
    )?);
    let bound = stats
        .certify_affine_gap(&candidate, Q64 as u64)?
        .gap_upper_bound;
    assert_eq!((bound.mantissa(), bound.binary_exponent()), (0, 0));
    assert!(bound.is_at_most(/*mantissa*/ 0, i32::MIN));
    for lambda in [0, MAX_RIDGE_Q24 + 1] {
        assert_eq!(
            stats.certify_affine_gap(&candidate, lambda).unwrap_err(),
            CellHeadRidgeError::Plan
        );
    }
    let mut uncertainty_weight = zeros.clone();
    uncertainty_weight[2][0] = 1;
    let mut uncertainty_bias = zeros.clone();
    uncertainty_bias[2][1] = 1;
    for (cell, generation, encoder, parameters, threshold) in [
        ("other", 2, b"encoder".as_slice(), zeros.clone(), Q64),
        ("cell:cert", 3, b"encoder".as_slice(), zeros.clone(), Q64),
        ("cell:cert", 2, b"other".as_slice(), zeros.clone(), Q64),
        (
            "cell:cert",
            2,
            b"encoder".as_slice(),
            vec![vec![0; 3]; 3],
            Q64,
        ),
        (
            "cell:cert",
            2,
            b"encoder".as_slice(),
            vec![vec![0; 2]; 4],
            Q64,
        ),
        (
            "cell:cert",
            2,
            b"encoder".as_slice(),
            uncertainty_weight,
            Q64,
        ),
        ("cell:cert", 2, b"encoder".as_slice(), uncertainty_bias, Q64),
        ("cell:cert", 2, b"encoder".as_slice(), zeros, Q64 / 2),
    ] {
        let invalid =
            CellHeadArtifactV1::from_head(model(cell, generation, encoder, parameters, threshold)?);
        assert_eq!(
            stats.certify_affine_gap(&invalid, Q64 as u64).unwrap_err(),
            CellHeadRidgeError::Binding
        );
    }
    Ok(())
}
