use super::*;
use crate::CellHeadV1;
use crate::HeadCongruenceMomentsErrorV1;
use crate::HeadRidgeConfigV1;
use crate::HeadRidgeErrorV1;
use crate::HeadSddMomentsErrorV1;
use crate::HeadStatisticsV1;
use crate::HeadTrainingRowV1;
use crate::canonical_cell_head_digest_v1;
use crate::compile_head_psd_sum_ridge_v1;
use crate::compile_head_ridge_v1;
use crate::head_ridge_objective_digest_v1;
use crate::head_ridge_prior_digest_v1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;
const Q2: i128 = (Q as i128) * (Q as i128);

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

fn sample_id(value: usize) -> Digest32 {
    Digest32::of_bytes(&(value as u64).to_be_bytes())
}

fn zero_feature_moments(
    contract: HeadLearningContractV1,
    samples: Vec<Digest32>,
) -> HeadSddMomentsV1 {
    let width = contract.feature_width + 1;
    let mut gram = vec![0; width * width];
    gram[width * width - 1] = samples.len() as i128 * Q2;
    let rhs = vec![0; width * contract.action_ids.len()];
    must(HeadSddMomentsV1::from_declared_moments(
        contract, samples, gram, rhs,
    ))
}

struct Fixture {
    head: CellHeadV1,
    contract: HeadLearningContractV1,
    config: HeadRidgeConfigV1,
    rows: Vec<HeadTrainingRowV1>,
    left: HeadCongruenceMomentsV1,
    right: HeadCongruenceMomentsV1,
    tail: HeadSddMomentsV1,
}

impl Fixture {
    fn new() -> Self {
        let cell = must(StableId::new("cell:psd-sum"));
        let generation = must(Generation::new(/*value*/ 1));
        let encoder = Digest32::of_bytes(b"psd-sum:encoder");
        let weights = vec![0, 0, 0, 0, Q / 4, 0, 0, Q / 8];
        let bias = vec![0, 0, Q / 8, Q / 4];
        let digest = canonical_cell_head_digest_v1(
            &cell,
            generation,
            encoder,
            /*input_width*/ 2,
            /*action_width*/ 2,
            &weights,
            &bias,
            /*abstain_threshold_q24*/ Q / 2,
        );
        let head = must(CellHeadV1::new(
            cell,
            generation,
            encoder,
            digest,
            /*input_width*/ 2,
            /*action_width*/ 2,
            weights,
            bias,
            /*abstain_threshold_q24*/ Q / 2,
        ));
        let actions = vec![must(StableId::new("left")), must(StableId::new("right"))];
        let contract = HeadLearningContractV1 {
            encoder_digest: encoder,
            feature_schema_digest: Digest32::of_bytes(b"two-canonical-features"),
            normalization_digest: Digest32::of_bytes(b"identity-normalization"),
            target_units_digest: Digest32::of_bytes(b"action-targets"),
            objective_digest: head_ridge_objective_digest_v1(Q as u32),
            prior_digest: must(head_ridge_prior_digest_v1(&head, &actions)),
            generation,
            feature_width: 2,
            action_ids: actions,
        };
        let rows: Vec<_> = [
            ([1, 2], [1, -2]),
            ([-1, -2], [-1, 2]),
            ([2, 1], [2, -1]),
            ([-2, -1], [-2, 1]),
            ([0, 0], [1, -1]),
        ]
        .into_iter()
        .enumerate()
        .map(|(index, (features, targets))| HeadTrainingRowV1 {
            sample_id: sample_id(index + 1),
            features_q24: features.into_iter().map(|x| x * Q).collect(),
            targets_q24: targets.into_iter().map(|x| x * Q).collect(),
        })
        .collect();
        let declare = |slice: &[HeadTrainingRowV1], transform| {
            let stats = must(HeadStatisticsV1::from_rows(contract.clone(), slice));
            must(HeadCongruenceMomentsV1::from_declared_moments(
                contract.clone(),
                slice.iter().map(|r| r.sample_id).collect(),
                stats.gram_q48().to_vec(),
                stats.rhs_q48().to_vec(),
                transform,
            ))
        };
        let left = declare(&rows[..2], vec![1, 0, 0, -2, 1, 0, 0, 0, 1]);
        let right = declare(&rows[2..4], vec![1, 0, 0, -1, 2, 0, 0, 0, 1]);
        let tail_stats = must(HeadStatisticsV1::from_rows(contract.clone(), &rows[4..]));
        let tail = must(HeadSddMomentsV1::from_declared_moments(
            contract.clone(),
            vec![rows[4].sample_id],
            tail_stats.gram_q48().to_vec(),
            tail_stats.rhs_q48().to_vec(),
        ));
        Self {
            head,
            contract,
            rows,
            left,
            right,
            tail,
            config: HeadRidgeConfigV1 {
                regularization_q24: Q as u32,
                maximum_delta_squared_q48: u128::MAX,
                maximum_per_action_error_q24: 16,
            },
        }
    }

    fn sums(&self) -> [HeadPsdMomentSumV1; 3] {
        [
            HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Congruence(&self.left)),
            HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Congruence(&self.right)),
            HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Sdd(&self.tail)),
        ]
    }
}

#[test]
fn different_local_bases_match_central_rows_and_independent_closed_form() {
    let fixture = Fixture::new();
    let [left, right, _] = fixture.sums();
    for source in [&fixture.left, &fixture.right] {
        assert_eq!(
            HeadSddMomentsV1::from_declared_moments(
                source.contract().clone(),
                source.sample_ids().iter().copied().collect(),
                source.gram_q48().to_vec(),
                source.rhs_q48().to_vec(),
            ),
            Err(HeadSddMomentsErrorV1::NotDiagonallyDominant)
        );
    }
    let sum = must(left.merge_exact(&right));
    let rows = must(HeadStatisticsV1::from_rows(
        fixture.contract,
        &fixture.rows[..4],
    ));
    assert_eq!(
        (sum.gram_q48(), sum.rhs_q48()),
        (rows.gram_q48(), rows.rhs_q48())
    );
    let actual = must(compile_head_psd_sum_ridge_v1(
        &sum,
        &fixture.head,
        &fixture.config,
    ));
    let mut expected = must(compile_head_ridge_v1(&rows, &fixture.head, &fixture.config));
    assert_ne!(actual.statistics_digest, expected.statistics_digest);
    expected.statistics_digest = sum.digest();
    assert_eq!(actual, expected);
    // In real units, G=[[10,8,0],[8,10,0],[0,0,4]], n=4 and lambda=1.
    // Solving (G+4I)w=(10,8,0) gives (19/33,8/33,0); action 2 is swapped/negated.
    let p = (19 * Q + 16) / 33;
    let r = (8 * Q + 16) / 33;
    assert_eq!(
        (actual.candidate.weights_q24(), actual.candidate.bias_q24()),
        (
            [p, r, -r, -p, Q / 4, 0, 0, Q / 8].as_slice(),
            [0, 0, Q / 8, Q / 4].as_slice()
        )
    );
}

#[test]
fn mixed_sources_are_associative_commutative_and_retain_complete_coverage() {
    let fixture = Fixture::new();
    let [a, b, c] = fixture.sums();
    let left = must(must(a.merge_exact(&b)).merge_exact(&c));
    let right = must(a.merge_exact(&must(c.merge_exact(&b))));
    assert_eq!(left, right);
    assert_eq!(left.digest(), right.digest());
    assert_eq!(
        left.source_digests(),
        &BTreeSet::from([
            fixture.left.digest(),
            fixture.right.digest(),
            fixture.tail.digest(),
        ])
    );
    assert_eq!(
        left.sample_ids(),
        &fixture
            .rows
            .iter()
            .map(|r| r.sample_id)
            .collect::<BTreeSet<_>>()
    );
    let rows = must(HeadStatisticsV1::from_rows(fixture.contract, &fixture.rows));
    let mut expected = must(compile_head_ridge_v1(&rows, &fixture.head, &fixture.config));
    expected.statistics_digest = left.digest();
    assert_eq!(
        must(compile_head_psd_sum_ridge_v1(
            &left,
            &fixture.head,
            &fixture.config
        )),
        expected
    );
}

#[test]
fn a_psd_sum_needs_neither_local_transform_to_validate_the_sum() {
    let fixture = Fixture::new();
    let rows: Vec<_> = [2, 3]
        .into_iter()
        .enumerate()
        .map(|(index, x)| HeadTrainingRowV1 {
            sample_id: sample_id(index + 101),
            features_q24: vec![x * Q, 0],
            targets_q24: vec![x * Q, -x * Q],
        })
        .collect();
    let transforms = [
        vec![1, 0, 0, 0, 1, 0, -1, 0, 2],
        vec![1, 0, 0, 0, 1, 0, -1, 0, 3],
    ];
    let declarations: Vec<_> = rows
        .iter()
        .zip(&transforms)
        .map(|(row, transform)| {
            let local = must(HeadStatisticsV1::from_rows(
                fixture.contract.clone(),
                std::slice::from_ref(row),
            ));
            must(HeadCongruenceMomentsV1::from_declared_moments(
                fixture.contract.clone(),
                vec![row.sample_id],
                local.gram_q48().to_vec(),
                local.rhs_q48().to_vec(),
                transform.clone(),
            ))
        })
        .collect();
    let central = must(HeadStatisticsV1::from_rows(fixture.contract.clone(), &rows));
    let sample_ids: Vec<_> = rows.iter().map(|row| row.sample_id).collect();
    assert_eq!(
        HeadSddMomentsV1::from_declared_moments(
            fixture.contract.clone(),
            sample_ids.clone(),
            central.gram_q48().to_vec(),
            central.rhs_q48().to_vec(),
        ),
        Err(HeadSddMomentsErrorV1::NotDiagonallyDominant)
    );
    for transform in transforms {
        assert_eq!(
            HeadCongruenceMomentsV1::from_declared_moments(
                fixture.contract.clone(),
                sample_ids.clone(),
                central.gram_q48().to_vec(),
                central.rhs_q48().to_vec(),
                transform,
            ),
            Err(HeadCongruenceMomentsErrorV1::NotTransformedDiagonallyDominant)
        );
    }
    let a = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Congruence(&declarations[0]));
    let b = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Congruence(&declarations[1]));
    let sum = must(a.merge_exact(&b));
    let actual = must(compile_head_psd_sum_ridge_v1(
        &sum,
        &fixture.head,
        &fixture.config,
    ));
    let mut expected = must(compile_head_ridge_v1(
        &central,
        &fixture.head,
        &fixture.config,
    ));
    expected.statistics_digest = sum.digest();
    assert_eq!(actual, expected);
    // G=[[13,0,5],[0,0,0],[5,0,2]], RHS=(13,0,5), n=2 and lambda=1.
    // Solving (G+2I)w=RHS gives (27/35,0,2/7), with the second action negated.
    let weight = (27 * Q + 17) / 35;
    let bias = (2 * Q + 3) / 7;
    assert_eq!(
        (actual.candidate.weights_q24(), actual.candidate.bias_q24()),
        (
            [weight, 0, -weight, 0, Q / 4, 0, 0, Q / 8].as_slice(),
            [bias, -bias, Q / 8, Q / 4].as_slice()
        ),
    );
}

#[test]
fn overlapping_leaves_reject_without_partial_merge() {
    let fixture = Fixture::new();
    let [a, b, _] = fixture.sums();
    let before = a.clone();
    assert_eq!(
        a.merge_exact(&a),
        Err(HeadPsdMomentSumErrorV1::DuplicateSample)
    );
    let combined = must(a.merge_exact(&b));
    assert_eq!(
        combined.merge_exact(&b),
        Err(HeadPsdMomentSumErrorV1::DuplicateSample)
    );
    let different_claim = zero_feature_moments(fixture.contract, vec![fixture.rows[0].sample_id]);
    let overlap = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Sdd(&different_claim));
    assert_eq!(
        a.merge_exact(&overlap),
        Err(HeadPsdMomentSumErrorV1::DuplicateSample)
    );
    assert_eq!(a, before);
}

#[test]
fn every_semantic_coordinate_and_action_order_requires_exact_agreement() {
    let fixture = Fixture::new();
    let [a, _, _] = fixture.sums();
    let other = Digest32::of_bytes(b"different-semantic-pin");
    let mut variants = vec![fixture.contract; 9];
    variants[0].encoder_digest = other;
    variants[1].feature_schema_digest = other;
    variants[2].normalization_digest = other;
    variants[3].target_units_digest = other;
    variants[4].objective_digest = other;
    variants[5].prior_digest = other;
    variants[6].generation = must(Generation::new(/*value*/ 2));
    variants[7].action_ids.reverse();
    variants[8].feature_width = 3;
    for contract in variants {
        let source = zero_feature_moments(contract, vec![sample_id(/*value*/ 100)]);
        let b = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Sdd(&source));
        assert_eq!(
            a.merge_exact(&b),
            Err(HeadPsdMomentSumErrorV1::ContractMismatch)
        );
    }
}

#[test]
fn union_sample_limit_is_enforced_before_producing_a_larger_sum() {
    let fixture = Fixture::new();
    let full = zero_feature_moments(
        fixture.contract.clone(),
        (0..MAX_ROWS).map(sample_id).collect(),
    );
    let extra = zero_feature_moments(fixture.contract, vec![sample_id(MAX_ROWS)]);
    let a = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Sdd(&full));
    let b = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Sdd(&extra));
    let before = a.digest();
    assert_eq!(a.merge_exact(&b), Err(HeadPsdMomentSumErrorV1::Capacity));
    assert_eq!((a.sample_count(), a.digest()), (MAX_ROWS, before));
}

#[test]
fn changing_a_valid_leaf_basis_changes_provenance_not_the_solution() {
    let fixture = Fixture::new();
    let [a, b, _] = fixture.sums();
    let changed = must(HeadCongruenceMomentsV1::from_declared_moments(
        fixture.contract,
        fixture.left.sample_ids().iter().copied().collect(),
        fixture.left.gram_q48().to_vec(),
        fixture.left.rhs_q48().to_vec(),
        fixture.left.transform().iter().map(|x| 2 * x).collect(),
    ));
    let other = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Congruence(&changed));
    let first = must(a.merge_exact(&b));
    let second = must(other.merge_exact(&b));
    assert_ne!(first.digest(), second.digest());
    assert_eq!(
        must(compile_head_psd_sum_ridge_v1(
            &first,
            &fixture.head,
            &fixture.config
        ))
        .candidate,
        must(compile_head_psd_sum_ridge_v1(
            &second,
            &fixture.head,
            &fixture.config
        ))
        .candidate
    );
}

#[test]
fn aggregated_solver_preserves_objective_error_and_trust_region_gates() {
    let fixture = Fixture::new();
    let [a, b, _] = fixture.sums();
    let sum = must(a.merge_exact(&b));
    let actual = must(compile_head_psd_sum_ridge_v1(
        &sum,
        &fixture.head,
        &fixture.config,
    ));
    let mut config = fixture.config.clone();
    config.maximum_delta_squared_q48 = actual.delta_squared_q48 - 1;
    assert_eq!(
        compile_head_psd_sum_ridge_v1(&sum, &fixture.head, &config),
        Err(HeadRidgeErrorV1::TrustRegion)
    );
    config.maximum_delta_squared_q48 += 1;
    assert_eq!(
        must(compile_head_psd_sum_ridge_v1(&sum, &fixture.head, &config)),
        actual
    );
    config.regularization_q24 += 1;
    assert_eq!(
        compile_head_psd_sum_ridge_v1(&sum, &fixture.head, &config),
        Err(HeadRidgeErrorV1::Binding)
    );
    config = fixture.config;
    config.maximum_per_action_error_q24 = 0;
    assert_eq!(
        compile_head_psd_sum_ridge_v1(&sum, &fixture.head, &config),
        Err(HeadRidgeErrorV1::NumericallyUnresolved)
    );
}
