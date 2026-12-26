use super::*;
use crate::*;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const TICK: i64 = 1 << 24;
type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

struct Identity;
impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}

struct Fixture {
    parent: CellHeadArtifactV1,
    binding: CellActionHeadBindingV1,
    supervision: CellActionHeadTrainingSpecV1,
    scope: CellScopeV1,
}

impl Fixture {
    fn new(rows: Vec<Vec<i64>>) -> TestResult<Self> {
        let d = rows[0].len() - 1;
        let k = rows.len() - 2;
        let weights: Vec<_> = rows
            .iter()
            .flat_map(|row| row[..d].iter().copied())
            .collect();
        let bias: Vec<_> = rows.iter().map(|row| row[d]).collect();
        let cell = StableId::new("cell:dual")?;
        let generation = Generation::new(/*value*/ 1)?;
        let encoder = Digest32::of_bytes(b"dual-test-actual-owner-identity");
        let digest = canonical_cell_head_digest_v1(
            &cell, generation, encoder, d, k, &weights, &bias, /*abstain_threshold_q24*/ TICK,
        );
        let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
            cell.clone(),
            generation,
            encoder,
            digest,
            d,
            k,
            weights,
            bias,
            /*abstain_threshold_q24*/ TICK,
        )?);
        let binding = CellActionHeadBindingV1::for_numerical_shared_features(
            CellActionHeadSpecV1 {
                artifact_digest: Digest32::of_bytes(&parent.to_bytes()?),
                source_profile_digest: Digest32::of_bytes(b"controlled-dual-inputs"),
                source_input_width: d,
                candidate_ids: (0..k)
                    .map(|i| StableId::new(format!("action:{i}")))
                    .collect::<Result<_, _>>()?,
            },
            &parent,
        )?;
        let scope = CellScopeV1 {
            agent_id: StableId::new("agent:dual")?,
            cell_id: cell,
            run_id: StableId::new("run:dual")?,
            principal_digest: Digest32::of_bytes(b"principal"),
        };
        let supervision = CellActionHeadTrainingSpecV1 {
            source_scope: scope.clone(),
            route_policy_digest: Digest32::of_bytes(b"route"),
            action_semantics_digest: Digest32::of_bytes(b"ordered-actions"),
            target_recipe_digest: Digest32::of_bytes(b"controlled-onehot"),
        };
        Ok(Self {
            parent,
            binding,
            supervision,
            scope,
        })
    }
    fn fit(
        &self,
        plan: &CellHeadActionOnlyDualPlanV1,
        rows: &[CellHeadFitSampleV1],
    ) -> Result<CellHeadActionOnlyDualFitV1, CellHeadRidgeError> {
        fit_cell_head_action_only_dual(
            &self.binding,
            &self.supervision,
            &self.scope,
            &self.parent,
            plan,
            rows,
        )
    }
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
            request_id: StableId::new(format!("dual-row:{id}"))?,
            generation: head.generation(),
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        },
        std::slice::from_ref(head.cell_id()),
    )?;
    Ok(CellHeadFitSampleV1 {
        row_id: Digest32::of_bytes(&id.to_be_bytes()),
        source_digest: Digest32::of_bytes(b"controlled-test-source-not-a-grant"),
        features,
        targets_q24,
    })
}

fn plan(
    rows: usize,
    width: usize,
    actions: usize,
    ridge_q24: u64,
    gap: CellHeadDualGapThresholdV1,
) -> TestResult<CellHeadActionOnlyDualPlanV1> {
    let c = CellHeadActionOnlyDualCostV1::for_shape(rows, width, actions)?;
    Ok(CellHeadActionOnlyDualPlanV1 {
        ridge_q24,
        maximum_gap: gap,
        maximum_parameter_delta_q24: 16 * TICK,
        budget: CellHeadActionOnlyDualBudgetV1 {
            maximum_fp_proposal_products: c.fp_proposal_products,
            maximum_statistics_products: c.statistics_products,
            maximum_certificate_products: c.certificate_products,
            maximum_bound_squares: c.bound_squares,
            maximum_numerical_payload_bytes: c.numerical_payload_bytes,
        },
    })
}

#[test]
fn dual_nonzero_prior_bias_and_frozen_tail_match_exact_quarters_after_cold_load() -> TestResult {
    // The original binding admits source widths >= 5. The four extra
    // feature/prior columns are truly zero; the bias remains a separate column.
    let f = Fixture::new(vec![
        vec![TICK / 2, 0, 0, 0, 0, TICK / 2],
        vec![-TICK / 4, 0, 0, 0, 0, -TICK / 2],
        vec![TICK / 8, 0, 0, 0, 0, TICK / 8],
        vec![0, 0, 0, 0, 0, TICK / 4],
    ])?;
    let rows = [sample(
        f.parent.head(),
        /*id*/ 0,
        vec![0; 5],
        vec![TICK, 0],
    )?];
    let p = plan(
        /*rows*/ 1,
        /*width*/ 5,
        /*actions*/ 2,
        TICK as u64,
        CellHeadDualGapThresholdV1::from_canonical(
            /*mantissa*/ 0, /*binary_exponent*/ 0,
        )?,
    )?;
    let fit = f.fit(&p, &rows)?;
    let cold = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?;
    assert_eq!(
        (cold.head().weights_q24(), cold.head().bias_q24()),
        (
            [
                TICK / 2,
                0,
                0,
                0,
                0,
                -TICK / 4,
                0,
                0,
                0,
                0,
                TICK / 8,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
            ]
            .as_slice(),
            [3 * TICK / 4, -TICK / 4, TICK / 8, TICK / 4].as_slice(),
        )
    );
    let r = fit.receipt();
    assert_eq!(
        (
            r.certificate.gap_upper_bound.mantissa(),
            r.certificate.gap_upper_bound.binary_exponent()
        ),
        (0, 0)
    );
    assert_eq!(
        r.cost,
        CellHeadActionOnlyDualCostV1 {
            fp_proposal_products: 33,
            statistics_products: 48,
            certificate_products: 96,
            bound_squares: 12,
            fp_payload_bytes: 416,
            statistics_payload_bytes: 1344,
            certificate_payload_bytes: 2440,
            numerical_payload_bytes: 2440,
        }
    );
    assert_eq!(
        (
            r.authority,
            r.certificate.authority,
            r.certificate.ridge_q24
        ),
        (
            AuthorityPosture::DENY_ALL,
            AuthorityPosture::DENY_ALL,
            TICK as u64
        )
    );
    let observed = sample(cold.head(), /*id*/ 1, vec![0; 5], vec![TICK, 0])?;
    let output = cold.head().evaluate(&observed.features)?;
    assert_eq!(
        (
            output.action_logits_q24.as_ref(),
            output.value_q24,
            output.uncertainty_q24
        ),
        ([3 * TICK / 4, -TICK / 4].as_slice(), TICK / 8, TICK / 4)
    );
    assert_eq!(
        cold.head().evaluate(&rows[0].features),
        Err(CellHeadError::GenerationMismatch)
    );
    let legacy = fit_cell_head_action_only_ridge(
        f.parent.head(),
        &CellHeadRidgePlanV1 {
            ridge: 1.0,
            maximum_parameter_delta_q24: 16 * TICK,
            maximum_solver_payload_bytes: 1_048_576,
            maximum_solver_multiply_adds: 1_000_000,
        },
        &rows,
    )?;
    assert_eq!(legacy.artifact().to_bytes()?, cold.to_bytes()?);
    assert_ne!(legacy.receipt().fit.plan_digest, r.plan_digest);
    Ok(())
}

#[test]
fn dual_kernel_condition_and_exact_gap_are_a_distinct_acceptance_domain() -> TestResult {
    let f = Fixture::new(vec![vec![0; 65]; 4])?;
    let rows = [sample(
        f.parent.head(),
        /*id*/ 2,
        vec![0; 64],
        vec![TICK, 0],
    )?];
    let mut p = plan(
        /*rows*/ 1,
        /*width*/ 64,
        /*actions*/ 2,
        /*ridge_q24*/ 1,
        CellHeadDualGapThresholdV1::from_canonical(
            /*mantissa*/ 1, /*binary_exponent*/ -72,
        )?,
    )?;
    let fit = f.fit(&p, &rows)?;
    assert_eq!(fit.artifact().head().bias_q24(), [TICK - 1, 0, 0, 0]);
    let r = fit.receipt();
    assert!(r.kernel_condition_estimate < 2.0);
    assert_eq!(
        (
            r.certificate.gap_upper_bound.mantissa(),
            r.certificate.gap_upper_bound.binary_exponent()
        ),
        (1, -72)
    );
    assert_eq!(
        fit_cell_head_action_only_ridge(
            f.parent.head(),
            &CellHeadRidgePlanV1 {
                ridge: 1.0 / TICK as f64,
                maximum_parameter_delta_q24: 16 * TICK,
                maximum_solver_payload_bytes: 1_048_576,
                maximum_solver_multiply_adds: 1_000_000,
            },
            &rows
        )
        .map(|_| ()),
        Err(CellHeadRidgeError::Condition)
    );
    p.maximum_gap = CellHeadDualGapThresholdV1::from_canonical(
        /*mantissa*/ 1, /*binary_exponent*/ -73,
    )?;
    assert_eq!(
        f.fit(&p, &rows).map(|_| ()),
        Err(CellHeadRidgeError::Numerical)
    );
    p.maximum_gap = CellHeadDualGapThresholdV1::from_canonical(
        /*mantissa*/ 1, /*binary_exponent*/ -72,
    )?;
    p.maximum_parameter_delta_q24 = 0;
    assert_eq!(f.fit(&p, &rows).map(|_| ()), Err(CellHeadRidgeError::Delta));
    Ok(())
}

#[test]
fn dual_real_maximum_rows_and_all_five_exact_budget_boundaries_are_enforced() -> TestResult {
    let f = Fixture::new(vec![vec![0; 65]; 17])?;
    let mut target = vec![0; 15];
    target[0] = TICK;
    let rows: Vec<_> = (0..31)
        .map(|id| sample(f.parent.head(), id, vec![0; 64], target.clone()))
        .collect::<TestResult<_>>()?;
    let exact = plan(
        /*rows*/ 31,
        /*width*/ 64,
        /*actions*/ 15,
        TICK as u64,
        CellHeadDualGapThresholdV1::from_canonical(
            /*mantissa*/ 0, /*binary_exponent*/ 0,
        )?,
    )?;
    let fit = f.fit(&exact, &rows)?;
    let cold = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?;
    assert_eq!(cold.head().bias_q24()[0], 31 * TICK / 32);
    assert_eq!(fit.receipt().certificate.training_rows, 31);
    enum Component {
        Fp,
        Statistics,
        Certificate,
        Squares,
        Payload,
    }
    for component in [
        Component::Fp,
        Component::Statistics,
        Component::Certificate,
        Component::Squares,
        Component::Payload,
    ] {
        let mut short = exact.clone();
        match component {
            Component::Fp => short.budget.maximum_fp_proposal_products -= 1,
            Component::Statistics => short.budget.maximum_statistics_products -= 1,
            Component::Certificate => short.budget.maximum_certificate_products -= 1,
            Component::Squares => short.budget.maximum_bound_squares -= 1,
            Component::Payload => short.budget.maximum_numerical_payload_bytes -= 1,
        }
        assert_eq!(
            f.fit(&short, &rows).map(|_| ()),
            Err(CellHeadRidgeError::Budget)
        );
    }
    let mut oversized = rows;
    oversized.push(sample(
        f.parent.head(),
        /*id*/ 31,
        vec![0; 64],
        target,
    )?);
    assert_eq!(
        f.fit(&exact, &oversized).map(|_| ()),
        Err(CellHeadRidgeError::Samples)
    );
    assert_eq!(
        f.fit(&exact, &[]).map(|_| ()),
        Err(CellHeadRidgeError::Samples)
    );
    Ok(())
}

#[test]
fn dual_exact_lambda_and_profile_binding_refuse_implicit_reinterpretation() -> TestResult {
    let f = Fixture::new(vec![vec![0; 6]; 4])?;
    let mut invalid_source = f.binding.spec.clone();
    invalid_source.source_input_width = 4;
    assert_eq!(
        CellActionHeadBindingV1::for_numerical_shared_features(invalid_source, &f.parent),
        Err(CellActionHeadErrorV1::Binding)
    );
    let rows = [sample(
        f.parent.head(),
        /*id*/ 5,
        vec![0; 5],
        vec![TICK, 0],
    )?];
    let mut p = plan(
        /*rows*/ 1,
        /*width*/ 5,
        /*actions*/ 2,
        1_000_000 * TICK as u64,
        CellHeadDualGapThresholdV1::from_canonical(
            /*mantissa*/ 1, /*binary_exponent*/ 0,
        )?,
    )?;
    let fit = f.fit(&p, &rows)?;
    assert_eq!(fit.receipt().certificate.ridge_q24, 1_000_000 * TICK as u64);
    for invalid in [0, 1_000_000 * TICK as u64 + 1] {
        p.ridge_q24 = invalid;
        assert_eq!(f.fit(&p, &rows).map(|_| ()), Err(CellHeadRidgeError::Plan));
    }
    assert_eq!(
        CellHeadDualGapThresholdV1::from_canonical(/*mantissa*/ 0, /*binary_exponent*/ 1),
        Err(CellHeadRidgeError::Plan)
    );
    assert_eq!(
        CellHeadDualGapThresholdV1::from_canonical(
            /*mantissa*/ 2, /*binary_exponent*/ -1
        ),
        Err(CellHeadRidgeError::Plan)
    );
    p.ridge_q24 = TICK as u64;
    let legacy = CellActionHeadBindingV1::for_head(
        f.binding.spec.clone(),
        f.parent.head(),
        f.parent.head().generation(),
    )?;
    assert_eq!(
        fit_cell_head_action_only_dual(&legacy, &f.supervision, &f.scope, &f.parent, &p, &rows)
            .map(|_| ()),
        Err(CellHeadRidgeError::Binding)
    );
    let mut wrong = rows[0].clone();
    wrong.targets_q24 = vec![TICK, TICK];
    assert_eq!(
        f.fit(&p, &[wrong]).map(|_| ()),
        Err(CellHeadRidgeError::Samples)
    );
    assert_eq!(
        CellHeadActionOnlyDualCostV1::for_shape(
            /*rows*/ 1, /*input_width*/ 64, /*actions*/ 16
        ),
        Err(CellHeadRidgeError::Samples)
    );
    Ok(())
}
