use super::*;
use crate::CellEdgeObjectiveV1;
use crate::CellEdgeSelectionError;
use crate::CellEdgeSelectionPlanV1;
use crate::CellEdgeTopologyV1;
use crate::CellEdgeTrainingRowV1;
use crate::CellHeadRidgeError;
use crate::CellHeadRidgePlanV1;
use crate::select_cell_edge;
use pretty_assertions::assert_eq;

#[path = "cell_edge_frozen_panel_tests.rs"]
mod frozen_panel;

fn models(calls: &Arc<AtomicUsize>, upstream_weight: i64) -> (CellHeadV1, Vec<u8>) {
    let owner = base(calls);
    let encoder = owner.encoder_digest();
    let generation = owner.generation();
    let parent = head("edge-child", encoder, generation, vec![vec![0]; 3]);
    let upstream = head(
        "edge-parent",
        encoder,
        generation,
        vec![vec![upstream_weight], vec![0], vec![0]],
    );
    (
        parent,
        CellHeadArtifactV1::from_head(upstream).to_bytes().unwrap(),
    )
}

fn rows() -> Vec<CellEdgeTrainingRowV1> {
    [-Q, 0, Q]
        .into_iter()
        .enumerate()
        .map(|(index, x)| CellEdgeTrainingRowV1 {
            row_id: Digest32::of_bytes(&(index as u64).to_be_bytes()),
            source_digest: Digest32::of_bytes(b"authored-absolute-value-control"),
            input_q24: vec![x],
            targets_q24: vec![x.abs(), 0],
        })
        .collect()
}

fn plan(edge_price_q24: u64) -> CellEdgeSelectionPlanV1 {
    CellEdgeSelectionPlanV1 {
        fit: CellHeadRidgePlanV1 {
            ridge: 1.0,
            maximum_parameter_delta_q24: Q,
            maximum_solver_payload_bytes: 512,
            maximum_solver_multiply_adds: 256,
        },
        objective: CellEdgeObjectiveV1 {
            ridge_q24: Q as u64,
            edge_price_q24,
        },
    }
}

#[test]
fn original_ridge_and_integer_heads_choose_both_structures_under_declared_prices() {
    for (price, expected) in [
        (0, CellEdgeTopologyV1::Relu),
        (Q as u64, CellEdgeTopologyV1::Direct),
    ] {
        let calls = Arc::new(AtomicUsize::new(0));
        let (parent, source) = models(&calls, Q);
        let run = select_cell_edge(&parent, &source, &plan(price), &rows(), || Ok(base(&calls)));
        assert_eq!(run.selected, Some(expected));
        assert_eq!(calls.load(Ordering::SeqCst), 12);
        let direct = run.attempts[0].outcome.as_ref().unwrap();
        let linked = run.attempts[1].outcome.as_ref().unwrap();
        assert_eq!(direct.artifact.head().bias_q24(), &[Q / 2, 0, 0]);
        assert_eq!(direct.score.objective_q72, 1_u128 << 72);
        // Independent normal equations for x=-1,0,1, y=abs(x), lambda=1:
        // direct bias=1/2; linked (x,ReLU(x),bias)=(-2,6,7)/17.
        let (w, v, b) = (-((2 * Q + 8) / 17), (6 * Q + 8) / 17, (7 * Q + 8) / 17);
        assert_eq!(linked.artifact.head().weights_q24(), &[w, v, 0, 0, 0, 0]);
        assert_eq!(linked.artifact.head().bias_q24(), &[b, 0, 0]);
        let sq = |x: i64| i128::from(x).unsigned_abs().pow(2);
        let exact_q48 = sq(b - w - Q) + sq(b) + sq(w + v + b - Q) + sq(w) + sq(v) + sq(b);
        assert_eq!(linked.score.extra_arithmetic_units, 21);
        assert_eq!(
            linked.score.objective_q72,
            exact_q48 * Q as u128 + u128::from(price) * 21 * (1_u128 << 48)
        );
        for (index, attempt) in run.attempts.iter().enumerate() {
            let edge = attempt.encoder_cost.as_ref().unwrap();
            assert_eq!(attempt.downstream_affine_products_bound, [9, 18][index]);
            assert_eq!(
                (attempt.fit_attempts, attempt.downstream_evaluation_attempts),
                (1, 3)
            );
            assert_eq!(
                (
                    attempt.trainable_scalars,
                    attempt.downstream_scalars,
                    attempt.upstream_scalars
                ),
                [(4, 6, 0), (6, 9, 6)][index]
            );
            assert_eq!(
                (
                    edge.calls,
                    edge.base_owner_attempts,
                    edge.upstream_head_attempts,
                    edge.failed_calls
                ),
                [(6, 6, 0, 0), (6, 6, 6, 0)][index]
            );
            assert!(attempt.elapsed_nanos >= attempt.fit_elapsed_nanos + edge.elapsed_nanos);
        }
        let selected = match expected {
            CellEdgeTopologyV1::Direct => direct,
            CellEdgeTopologyV1::Relu => linked,
        };
        let cold = CellHeadArtifactV1::from_bytes(&selected.artifact.to_bytes().unwrap())
            .unwrap()
            .into_head();
        let source = match expected {
            CellEdgeTopologyV1::Direct => CellEdgeSourceV1::Direct { input_width: 1 },
            CellEdgeTopologyV1::Relu => CellEdgeSourceV1::Relu {
                artifact_bytes: source,
            },
        };
        let mut owner = CellEdgeEncoderV1::new(base(&calls), source)
            .unwrap()
            .into_owner(cold.generation())
            .unwrap();
        let batch = encode(&mut owner, cold.cell_id(), vec![2 * Q]).unwrap();
        let output = cold.evaluate(&batch).unwrap();
        let prediction = if expected == CellEdgeTopologyV1::Direct {
            Q / 2
        } else {
            2 * w + 2 * v + b
        };
        assert_eq!(output.action_logits_q24.as_ref(), &[prediction]);
        assert_eq!(
            owner.into_driver().cost().upstream_head_attempts,
            u64::from(expected == CellEdgeTopologyV1::Relu)
        );
    }
}

#[test]
fn an_unused_real_edge_is_removed_by_the_declared_exact_tie_rule() {
    let calls = Arc::new(AtomicUsize::new(0));
    let (parent, source) = models(&calls, /*upstream_weight*/ 0);
    let run = select_cell_edge(
        &parent,
        &source,
        &plan(/*edge_price_q24*/ 0),
        &rows(),
        || Ok(base(&calls)),
    );
    assert_eq!(run.selected, Some(CellEdgeTopologyV1::Direct));
    assert_eq!(
        run.attempts[0]
            .outcome
            .as_ref()
            .unwrap()
            .score
            .objective_q72,
        run.attempts[1]
            .outcome
            .as_ref()
            .unwrap()
            .score
            .objective_q72
    );
    assert_eq!(calls.load(Ordering::SeqCst), 12);
    assert_eq!(
        run.attempts[1]
            .encoder_cost
            .as_ref()
            .unwrap()
            .upstream_head_attempts,
        6
    );
}

#[test]
fn missing_source_and_failed_fits_keep_all_attempts_and_never_select_partial_success() {
    let calls = Arc::new(AtomicUsize::new(0));
    let (parent, source) = models(&calls, Q);
    let missing = select_cell_edge(&parent, &[], &plan(/*edge_price_q24*/ 0), &rows(), || {
        Ok(base(&calls))
    });
    assert_eq!(missing.selected, None);
    assert!(missing.attempts[0].outcome.is_ok());
    assert_eq!(
        missing.attempts[1].outcome.as_ref().err(),
        Some(&CellEdgeSelectionError::Source(CellEdgeError::Artifact))
    );
    assert_eq!(calls.load(Ordering::SeqCst), 6);
    assert_eq!(missing.attempts[1].fit_attempts, 0);
    assert!(missing.attempts[1].encoder_cost.is_none());
    let mut refused = plan(/*edge_price_q24*/ 0);
    refused.fit.maximum_solver_multiply_adds = 0;
    let failed = select_cell_edge(&parent, &source, &refused, &rows(), || Ok(base(&calls)));
    assert_eq!(failed.selected, None);
    for attempt in &failed.attempts {
        assert_eq!(
            attempt.outcome.as_ref().err(),
            Some(&CellEdgeSelectionError::Fit(CellHeadRidgeError::Budget))
        );
        assert_eq!(
            (attempt.fit_attempts, attempt.downstream_evaluation_attempts),
            (1, 0)
        );
        assert_eq!(
            attempt.encoder_cost.as_ref().unwrap().base_owner_attempts,
            3
        );
        assert!(attempt.elapsed_nanos >= attempt.fit_elapsed_nanos);
    }
    assert_eq!(calls.load(Ordering::SeqCst), 12);
}

#[test]
fn original_row_budget_and_exact_ridge_coefficient_are_checked_before_factory_work() {
    let calls = Arc::new(AtomicUsize::new(0));
    let factories = AtomicUsize::new(0);
    let (parent, source) = models(&calls, Q);
    let mut mismatched = plan(/*edge_price_q24*/ 0);
    mismatched.fit.ridge = 2.0;
    for (rows, plan, expected) in [
        (
            vec![rows()[0].clone(); 257],
            plan(/*edge_price_q24*/ 0),
            CellEdgeSelectionError::Rows,
        ),
        (rows(), mismatched, CellEdgeSelectionError::Plan),
    ] {
        let run = select_cell_edge(&parent, &source, &plan, &rows, || {
            factories.fetch_add(1, Ordering::SeqCst);
            Ok(base(&calls))
        });
        assert_eq!(run.selected, None);
        for attempt in run.attempts {
            assert_eq!(attempt.outcome.as_ref().err(), Some(&expected));
            assert_eq!(attempt.fit_attempts, 0);
        }
    }
    assert_eq!(factories.load(Ordering::SeqCst), 0);
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}

#[test]
fn invalid_late_rows_are_rejected_before_any_factory_or_encoder_work() {
    let mut cases = Vec::new();
    for case in 0..9 {
        let mut input = rows();
        match case {
            0 => input[2].row_id = Digest32::ZERO,
            1 => input[2].source_digest = Digest32::ZERO,
            2 => input[2].row_id = input[0].row_id,
            3 => input[2].targets_q24.clear(),
            4 => input[2].targets_q24 = vec![0; 4097],
            5 => input[2].targets_q24[0] = crate::MAX_CELL_HEAD_Q24_V1 + 1,
            6 => input[2].input_q24.clear(),
            7 => input[2].input_q24 = vec![0; crate::MAX_SHARED_ENCODER_FEATURES_V1 + 1],
            8 => input[2].input_q24[0] = i64::MAX,
            _ => unreachable!(),
        }
        let calls = Arc::new(AtomicUsize::new(0));
        let factories = AtomicUsize::new(0);
        let (parent, source) = models(&calls, Q);
        let run = select_cell_edge(
            &parent,
            &source,
            &plan(/*edge_price_q24*/ 0),
            &input,
            || {
                factories.fetch_add(1, Ordering::SeqCst);
                Ok(base(&calls))
            },
        );
        assert_eq!(run.selected, None);
        assert!(run.attempts.iter().all(|attempt| attempt.outcome.is_err()));
        cases.push((
            factories.load(Ordering::SeqCst),
            calls.load(Ordering::SeqCst),
            run.attempts.map(|attempt| attempt.fit_attempts),
        ));
    }
    assert_eq!(cases, vec![(0, 0, [0, 0]); 9]);
}

#[test]
fn oversized_upstream_artifact_is_refused_before_factory_and_copy() {
    let calls = Arc::new(AtomicUsize::new(0));
    let factories = AtomicUsize::new(0);
    let (parent, _) = models(&calls, Q);
    let oversized = vec![b' '; crate::MAX_CELL_HEAD_ARTIFACT_BYTES_V1 + 1];
    let run = select_cell_edge(
        &parent,
        &oversized,
        &plan(/*edge_price_q24*/ 0),
        &rows(),
        || {
            factories.fetch_add(1, Ordering::SeqCst);
            Ok(base(&calls))
        },
    );
    assert_eq!(run.selected, None);
    assert!(run.attempts[0].outcome.is_ok());
    assert_eq!(
        run.attempts[1].outcome.as_ref().err(),
        Some(&CellEdgeSelectionError::Source(CellEdgeError::Artifact))
    );
    assert_eq!(run.attempts[1].fit_attempts, 0);
    assert!(run.attempts[1].encoder_cost.is_none());
    assert_eq!(factories.load(Ordering::SeqCst), 1);
    assert_eq!(calls.load(Ordering::SeqCst), 6);
}

#[path = "cell_edge_flat_tests.rs"]
mod flat;
