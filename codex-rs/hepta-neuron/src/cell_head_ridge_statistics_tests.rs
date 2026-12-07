use super::CellHeadRidgeStatisticsV1;
use crate::*;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;
type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

#[path = "cell_head_ridge_subtraction_tests.rs"]
mod subtraction;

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

fn parent(width: usize, generation: u64, encoder: &[u8]) -> TestResult<CellHeadV1> {
    let cell = StableId::new("cell:stats")?;
    let generation = Generation::new(generation)?;
    let encoder = Digest32::of_bytes(encoder);
    let weights = vec![0; width * 3];
    let bias = vec![Q / 2, 0, Q / 2];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, /*action_width*/ 1, &weights, &bias,
        /*abstain_threshold_q24*/ Q,
    );
    Ok(CellHeadV1::new(
        cell, generation, encoder, digest, width, /*action_width*/ 1, weights, bias,
        /*abstain_threshold_q24*/ Q,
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
            request_id: StableId::new(format!("row:{id}"))?,
            generation: head.generation(),
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        },
        std::slice::from_ref(head.cell_id()),
    )?;
    Ok(CellHeadFitSampleV1 {
        row_id: Digest32::of_bytes(&id.to_be_bytes()),
        source_digest: Digest32::of_bytes(b"synthetic-source-assertion"),
        features,
        targets_q24,
    })
}

fn plan() -> CellHeadRidgePlanV1 {
    CellHeadRidgePlanV1 {
        ridge: 1.0,
        maximum_parameter_delta_q24: 16 * Q,
        maximum_solver_payload_bytes: 1_048_576,
        maximum_solver_multiply_adds: 100_000_000,
    }
}

#[test]
fn real_split_merge_and_singleton_orders_fit_and_cold_infer_like_batch() -> TestResult {
    let parent = parent(/*width*/ 2, /*generation*/ 1, b"encoder")?;
    let rows = [(-Q, -Q), (-Q, Q), (Q, -Q), (Q, Q)]
        .into_iter()
        .enumerate()
        .map(|(id, (x, y))| sample(&parent, id, vec![x, y], vec![y + Q / 4, x / 2]))
        .collect::<TestResult<Vec<_>>>()?;
    let batch = fit_cell_head_ridge(&parent, &plan(), &rows)?;
    let full = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows)?;
    let left = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows[..2])?;
    let right = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows[2..])?;
    let mut merged = left.clone();
    merged.merge(&right)?;
    let mut reversed = right;
    reversed.merge(&left)?;
    let mut singletons = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows[3..])?;
    for row in rows[..3].iter().rev() {
        singletons.merge(&CellHeadRidgeStatisticsV1::from_samples(
            &parent,
            std::slice::from_ref(row),
        )?)?;
    }
    assert_eq!((&merged, &reversed, &singletons), (&full, &full, &full));
    assert_eq!(merged.digest(), full.digest());
    let fit = merged.fit(&parent, &plan())?;
    let cold = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?;
    assert_eq!(
        (&cold, fit.artifact()),
        (batch.artifact(), batch.artifact())
    );
    assert_ne!(fit.receipt().plan_digest, batch.receipt().plan_digest);
    assert_eq!(fit.receipt().authority, AuthorityPosture::DENY_ALL);
    let holdout = [sample(
        cold.head(),
        /*id*/ 100,
        vec![Q / 2, -Q / 4],
        vec![0, Q / 4],
    )?];
    let measured = fit.evaluate_holdout(cold.head(), &holdout)?;
    assert_eq!((measured.rows, measured.target_values), (1, 2));
    assert_eq!(
        cold.head().evaluate(&holdout[0].features)?,
        batch.artifact().head().evaluate(&holdout[0].features)?
    );
    let replay = [sample(
        cold.head(),
        /*id*/ 101,
        vec![-Q, -Q],
        vec![0, 0],
    )?];
    assert_eq!(
        fit.evaluate_holdout(cold.head(), &replay).map(|_| ()),
        Err(CellHeadRidgeError::SplitOverlap)
    );
    Ok(())
}

#[test]
fn bias_prior_is_added_once_and_local_weight_average_is_different() -> TestResult {
    let parent = parent(/*width*/ 1, /*generation*/ 1, b"encoder")?;
    let a = CellHeadRidgeStatisticsV1::from_samples(
        &parent,
        &[sample(&parent, /*id*/ 1, vec![0], vec![Q, 0])?],
    )?;
    let b = CellHeadRidgeStatisticsV1::from_samples(
        &parent,
        &[sample(&parent, /*id*/ 2, vec![0], vec![3 * Q, 0])?],
    )?;
    let local_a = a.fit(&parent, &plan())?;
    let local_b = b.fit(&parent, &plan())?;
    let mut merged = a;
    merged.merge(&b)?;
    let fit = merged.fit(&parent, &plan())?;
    assert_eq!(
        fit.artifact().head().bias_q24(),
        [3 * Q / 2, 0, Q / 2].as_slice()
    );
    let averaged =
        (local_a.artifact().head().bias_q24()[0] + local_b.artifact().head().bias_q24()[0]) / 2;
    assert_ne!(averaged, fit.artifact().head().bias_q24()[0]);
    Ok(())
}

#[test]
fn content_identity_canonicalizes_order_and_binds_source_even_when_moments_match() -> TestResult {
    let parent = parent(/*width*/ 1, /*generation*/ 1, b"encoder")?;
    let mut rows = vec![
        sample(&parent, /*id*/ 1, vec![Q], vec![Q, 0])?,
        sample(&parent, /*id*/ 2, vec![Q], vec![Q, 0])?,
    ];
    let first = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows)?;
    rows.reverse();
    assert_eq!(
        CellHeadRidgeStatisticsV1::from_samples(&parent, &rows)?,
        first
    );
    rows[0].source_digest = Digest32::of_bytes(b"different-source-assertion");
    let changed = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows)?;
    assert_eq!(
        (&changed.gram_q48, &changed.rhs_q48),
        (&first.gram_q48, &first.rhs_q48)
    );
    assert_ne!(changed.digest(), first.digest());
    Ok(())
}

#[test]
fn failed_merges_preserve_all_state_and_identical_inputs_with_new_ids_are_allowed() -> TestResult {
    let parent = parent(/*width*/ 1, /*generation*/ 1, b"encoder")?;
    let row = sample(&parent, /*id*/ 1, vec![Q], vec![Q, 0])?;
    let mut stats = CellHeadRidgeStatisticsV1::from_samples(&parent, std::slice::from_ref(&row))?;
    let original = stats.clone();
    assert_eq!(stats.merge(&original), Err(CellHeadRidgeError::Samples));
    assert_eq!(stats, original);
    for other_parent in [
        self::parent(/*width*/ 1, /*generation*/ 2, b"encoder")?,
        self::parent(/*width*/ 1, /*generation*/ 1, b"other")?,
    ] {
        let other = CellHeadRidgeStatisticsV1::from_samples(
            &other_parent,
            &[sample(&other_parent, /*id*/ 2, vec![Q], vec![Q, 0])?],
        )?;
        assert_eq!(stats.merge(&other), Err(CellHeadRidgeError::Binding));
        assert_eq!(stats, original);
        assert_eq!(
            stats.fit(&other_parent, &plan()).map(|_| ()),
            Err(CellHeadRidgeError::Binding)
        );
    }
    let distinct = CellHeadRidgeStatisticsV1::from_samples(
        &parent,
        &[sample(&parent, /*id*/ 2, vec![Q], vec![Q, 0])?],
    )?;
    let mut corrupt = distinct.clone();
    corrupt.rhs_q48[0] = i128::MAX;
    assert_eq!(stats.merge(&corrupt), Err(CellHeadRidgeError::Numerical));
    assert_eq!(stats, original);
    stats.merge(&distinct)?;
    assert_eq!(stats.rows.len(), 2);
    Ok(())
}

#[test]
fn row_and_solver_budgets_reject_without_mutating_statistics() -> TestResult {
    let parent = parent(/*width*/ 1, /*generation*/ 1, b"encoder")?;
    let rows = (0..257)
        .map(|id| sample(&parent, id, vec![Q], vec![Q, 0]))
        .collect::<TestResult<Vec<_>>>()?;
    assert_eq!(
        CellHeadRidgeStatisticsV1::from_samples(&parent, &rows).map(|_| ()),
        Err(CellHeadRidgeError::Samples)
    );
    let mut full = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows[..256])?;
    let original = full.clone();
    let extra = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows[256..])?;
    assert_eq!(full.merge(&extra), Err(CellHeadRidgeError::Samples));
    assert_eq!(full, original);
    let mut limited = plan();
    limited.maximum_solver_payload_bytes = 1;
    assert_eq!(
        full.fit(&parent, &limited).map(|_| ()),
        Err(CellHeadRidgeError::Budget)
    );
    assert_eq!(full, original);
    let wide = self::parent(/*width*/ 65, /*generation*/ 1, b"encoder")?;
    assert_eq!(
        CellHeadRidgeStatisticsV1::from_samples(&wide, &[]).map(|_| ()),
        Err(CellHeadRidgeError::Plan)
    );
    let mut bad = rows[..2].to_vec();
    bad[1].targets_q24 = vec![0; 1_024];
    assert_eq!(
        CellHeadRidgeStatisticsV1::from_samples(&parent, &bad).map(|_| ()),
        Err(CellHeadRidgeError::Samples)
    );
    Ok(())
}

#[path = "cell_head_ridge_interval_tests.rs"]
mod interval;
