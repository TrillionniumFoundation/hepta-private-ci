//! Authored parity controls, not a task-quality or performance study.
use super::*;
use crate::CellEdgeCostV1;
use crate::CellEdgeScoreV1;
use crate::CellHeadFitSampleV1;
use crate::fit_cell_head_ridge;
use pretty_assertions::assert_eq;

#[derive(Debug, Eq, PartialEq)]
enum FlatError {
    Encoder(SharedEncoderError),
    Fit(CellHeadRidgeError),
}

struct FlatResult {
    artifact: CellHeadArtifactV1,
    score: CellEdgeScoreV1,
    cost: CellEdgeCostV1,
}

fn flat_owner(
    calls: &Arc<AtomicUsize>,
    bytes: &[u8],
    topology: CellEdgeTopologyV1,
    generation: Generation,
) -> SharedEncoderOwnerV1<CellEdgeEncoderV1<Identity>> {
    let source = match topology {
        CellEdgeTopologyV1::Direct => CellEdgeSourceV1::Direct { input_width: 1 },
        CellEdgeTopologyV1::Relu => CellEdgeSourceV1::Relu {
            artifact_bytes: bytes.to_vec(),
        },
    };
    CellEdgeEncoderV1::new(base(calls), source)
        .unwrap()
        .into_owner(generation)
        .unwrap()
}

// Independent orchestration: direct original ridge calls, no selector attempt
// or selected artifact is an input. Separate owners repeat the same immutable
// Cell definition and real feature producer; no batch or owner is relabeled.
fn flat_fit(
    parent: &CellHeadV1,
    source: &[u8],
    topology: CellEdgeTopologyV1,
    plan: &CellEdgeSelectionPlanV1,
    rows: &[CellEdgeTrainingRowV1],
    calls: &Arc<AtomicUsize>,
    fits: &AtomicUsize,
) -> Result<FlatResult, FlatError> {
    let mut owner = flat_owner(calls, source, topology, parent.generation());
    let encoder = owner.encoder_digest();
    let width = match topology {
        CellEdgeTopologyV1::Direct => 1,
        CellEdgeTopologyV1::Relu => 2,
    };
    assert_eq!((parent.input_width(), parent.action_width()), (1, 1));
    // Explicit fixture matrices, including the frozen uncertainty row.
    let w = parent.weights_q24();
    let weights = match topology {
        CellEdgeTopologyV1::Direct => vec![w[0], w[1], w[2]],
        CellEdgeTopologyV1::Relu => vec![w[0], 0, w[1], 0, w[2], 0],
    };
    let bias = parent.bias_q24().to_vec();
    let digest = canonical_cell_head_digest_v1(
        parent.cell_id(),
        parent.generation(),
        encoder,
        width,
        /*action_width*/ 1,
        &weights,
        &bias,
        parent.abstain_threshold_q24(),
    );
    let prior = CellHeadV1::new(
        parent.cell_id().clone(),
        parent.generation(),
        encoder,
        digest,
        width,
        /*action_width*/ 1,
        weights,
        bias,
        parent.abstain_threshold_q24(),
    )
    .unwrap();
    let mut samples = Vec::new();
    for row in rows {
        samples.push(CellHeadFitSampleV1 {
            row_id: row.row_id,
            source_digest: row.source_digest,
            features: encode(&mut owner, prior.cell_id(), row.input_q24.clone())
                .map_err(FlatError::Encoder)?,
            targets_q24: row.targets_q24.clone(),
        });
    }
    fits.fetch_add(1, Ordering::SeqCst);
    let fitted = fit_cell_head_ridge(&prior, &plan.fit, &samples).map_err(FlatError::Fit)?;
    let artifact = CellHeadArtifactV1::from_bytes(&fitted.artifact().to_bytes().unwrap()).unwrap();
    let head = artifact.head();
    let mut owner = owner.into_driver().into_owner(head.generation()).unwrap();
    let mut loss = 0_u128;
    for row in rows {
        let batch = encode(&mut owner, head.cell_id(), row.input_q24.clone())
            .map_err(FlatError::Encoder)?;
        let output = head.evaluate(&batch).unwrap();
        assert!(!output.abstain);
        let actual = [output.action_logits_q24[0], output.value_q24];
        for (predicted, target) in actual.into_iter().zip(&row.targets_q24) {
            loss += (i128::from(predicted) - i128::from(*target))
                .unsigned_abs()
                .pow(2);
        }
    }
    let drift = head
        .weights_q24()
        .iter()
        .chain(head.bias_q24())
        .zip(prior.weights_q24().iter().chain(prior.bias_q24()))
        .map(|(new, old)| (i128::from(*new) - i128::from(*old)).unsigned_abs().pow(2))
        .sum();
    let work = match topology {
        CellEdgeTopologyV1::Direct => 0,
        CellEdgeTopologyV1::Relu => 7, // d=1, u=1, a=1: 3+1+3.
    };
    Ok(FlatResult {
        artifact,
        score: plan.objective.score(loss, drift, rows.len(), work).unwrap(),
        cost: owner.into_driver().cost().clone(),
    })
}

#[test]
fn feature_matched_flat_fits_and_cold_outputs_match_original_structures_and_priors() {
    let priors = [
        (vec![0; 3], vec![0; 3], 0),
        (vec![Q / 4, -Q / 8, Q / 32], vec![Q / 8, -Q / 16, Q / 8], Q),
    ];
    for (weights, bias, threshold) in priors {
        for price in [0, Q as u64] {
            let selector_calls = Arc::new(AtomicUsize::new(0));
            let flat_calls = Arc::new(AtomicUsize::new(0));
            let flat_fits = AtomicUsize::new(0);
            let (original, source) = models(&selector_calls, Q);
            let digest = canonical_cell_head_digest_v1(
                original.cell_id(),
                original.generation(),
                original.encoder_digest(),
                /*input_width*/ 1,
                /*action_width*/ 1,
                &weights,
                &bias,
                threshold,
            );
            let parent = CellHeadV1::new(
                original.cell_id().clone(),
                original.generation(),
                original.encoder_digest(),
                digest,
                /*input_width*/ 1,
                /*action_width*/ 1,
                weights.clone(),
                bias.clone(),
                threshold,
            )
            .unwrap();
            let plan = plan(price);
            let rows = rows();
            let run =
                select_cell_edge(&parent, &source, &plan, &rows, || Ok(base(&selector_calls)));
            assert_eq!(selector_calls.load(Ordering::SeqCst), 12);
            let mut scores = Vec::new();
            for (index, topology) in [CellEdgeTopologyV1::Direct, CellEdgeTopologyV1::Relu]
                .into_iter()
                .enumerate()
            {
                let flat = flat_fit(
                    &parent,
                    &source,
                    topology,
                    &plan,
                    &rows,
                    &flat_calls,
                    &flat_fits,
                )
                .unwrap();
                let linked = run.attempts[index].outcome.as_ref().unwrap();
                assert_eq!(
                    flat.artifact.to_bytes().unwrap(),
                    linked.artifact.to_bytes().unwrap()
                );
                assert_eq!(flat.score, linked.score);
                scores.push(flat.score.objective_q72);
                assert_eq!(
                    (
                        flat.cost.calls,
                        flat.cost.base_owner_attempts,
                        flat.cost.upstream_head_attempts
                    ),
                    [(6, 6, 0), (6, 6, 6)][index]
                );
                let flat_head = CellHeadArtifactV1::from_bytes(&flat.artifact.to_bytes().unwrap())
                    .unwrap()
                    .into_head();
                let edge_head =
                    CellHeadArtifactV1::from_bytes(&linked.artifact.to_bytes().unwrap())
                        .unwrap()
                        .into_head();
                let mut flat_encoded =
                    flat_owner(&flat_calls, &source, topology, flat_head.generation());
                let mut edge_owner =
                    flat_owner(&selector_calls, &source, topology, edge_head.generation());
                // Fresh inputs test equality, not held-out task efficacy.
                for x in [-2 * Q, 2 * Q] {
                    let flat_batch =
                        encode(&mut flat_encoded, flat_head.cell_id(), vec![x]).unwrap();
                    let edge_batch = encode(&mut edge_owner, edge_head.cell_id(), vec![x]).unwrap();
                    assert_eq!(flat_batch, edge_batch);
                    assert_eq!(
                        flat_head.evaluate(&flat_batch),
                        edge_head.evaluate(&edge_batch)
                    );
                }
            }
            let flat_selected = if scores[1] < scores[0] {
                CellEdgeTopologyV1::Relu
            } else {
                CellEdgeTopologyV1::Direct
            };
            assert_eq!(run.selected, Some(flat_selected));
            assert_eq!(flat_fits.load(Ordering::SeqCst), 2);
            assert_eq!(run.attempts.iter().map(|a| a.fit_attempts).sum::<u64>(), 2);
            // 4N training/score forwards plus four fresh comparison forwards per arm.
            assert_eq!(flat_calls.load(Ordering::SeqCst), 16);
            assert_eq!(selector_calls.load(Ordering::SeqCst), 16);
        }
    }
}

#[test]
fn flat_controls_keep_refused_fits_and_unused_upstream_value_refusal() {
    let selector_calls = Arc::new(AtomicUsize::new(0));
    let flat_calls = Arc::new(AtomicUsize::new(0));
    let flat_fits = AtomicUsize::new(0);
    let (parent, source) = models(&selector_calls, Q);
    let mut refused = plan(/*edge_price_q24*/ 0);
    refused.fit.maximum_solver_multiply_adds = 0;
    let run = select_cell_edge(&parent, &source, &refused, &rows(), || {
        Ok(base(&selector_calls))
    });
    for topology in [CellEdgeTopologyV1::Direct, CellEdgeTopologyV1::Relu] {
        assert_eq!(
            flat_fit(
                &parent,
                &source,
                topology,
                &refused,
                &rows(),
                &flat_calls,
                &flat_fits
            )
            .err(),
            Some(FlatError::Fit(CellHeadRidgeError::Budget))
        );
    }
    assert_eq!(run.selected, None);
    assert_eq!(flat_fits.load(Ordering::SeqCst), 2);
    assert_eq!(
        (
            flat_calls.load(Ordering::SeqCst),
            selector_calls.load(Ordering::SeqCst)
        ),
        (6, 6)
    );
    let upstream = head(
        "unused-value-overflow",
        parent.encoder_digest(),
        parent.generation(),
        vec![vec![Q], vec![8 * Q], vec![0]],
    );
    let source = CellHeadArtifactV1::from_head(upstream).to_bytes().unwrap();
    let mut rows = rows();
    rows.truncate(/*len*/ 1);
    rows[0].input_q24 = vec![2 * Q];
    let plan = plan(/*edge_price_q24*/ 0);
    let run = select_cell_edge(&parent, &source, &plan, &rows, || Ok(base(&selector_calls)));
    assert_eq!(run.selected, None);
    assert!(
        flat_fit(
            &parent,
            &source,
            CellEdgeTopologyV1::Direct,
            &plan,
            &rows,
            &flat_calls,
            &flat_fits,
        )
        .is_ok()
    );
    let error = SharedEncoderError::Driver(SharedEncoderDriverError::Rejected);
    assert_eq!(
        run.attempts[1].outcome.as_ref().err(),
        Some(&CellEdgeSelectionError::Encoder(error.clone()))
    );
    assert_eq!(
        flat_fit(
            &parent,
            &source,
            CellEdgeTopologyV1::Relu,
            &plan,
            &rows,
            &flat_calls,
            &flat_fits
        )
        .err(),
        Some(FlatError::Encoder(error))
    );
    assert_eq!(run.attempts[1].fit_attempts, 0);
    assert_eq!(flat_fits.load(Ordering::SeqCst), 3);
    assert_eq!(
        (
            flat_calls.load(Ordering::SeqCst),
            selector_calls.load(Ordering::SeqCst)
        ),
        (9, 9)
    );
}
