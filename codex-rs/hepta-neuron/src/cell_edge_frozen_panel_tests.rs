//! Executable fixed-panel experiment, not a cache for arbitrary online drivers.

use super::*;
use pretty_assertions::assert_eq;

#[derive(Clone)]
struct CapturedRow {
    request: SharedEncoderRequestV1,
    output: SharedEncoderOutputV1,
}

#[derive(Clone)]
struct FrozenPanel {
    rows: Arc<[CapturedRow]>,
    hits: Arc<AtomicUsize>,
    misses: Arc<AtomicUsize>,
}

impl SharedEncoderDriver for FrozenPanel {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        match self.rows.iter().find(|row| row.request == *request) {
            Some(row) => {
                self.hits.fetch_add(1, Ordering::SeqCst);
                Ok(row.output.clone())
            }
            None => {
                self.misses.fetch_add(1, Ordering::SeqCst);
                Err(SharedEncoderDriverError::Rejected)
            }
        }
    }
}

fn capture_panel(calls: &Arc<AtomicUsize>, training: &[CellEdgeTrainingRowV1]) -> FrozenPanel {
    let mut owner = base(calls);
    let cell = StableId::new("captured-base-observation").unwrap();
    let rows: Vec<_> = training
        .iter()
        .enumerate()
        .map(|(index, row)| {
            let request = SharedEncoderRequestV1 {
                request_id: StableId::new(format!("edge-row-{index}")).unwrap(),
                generation: owner.generation(),
                encoder_digest: owner.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(&row.input_q24),
                input_features_q24: row.input_q24.clone(),
            };
            let batch = owner
                .encode_for_cells(&request, std::slice::from_ref(&cell))
                .unwrap();
            CapturedRow {
                output: SharedEncoderOutputV1 {
                    request_id: batch.request_id().clone(),
                    generation: batch.generation(),
                    encoder_digest: batch.encoder_digest(),
                    input_digest: batch.input_digest(),
                    feature_digest: batch.feature_digest(),
                    feature_vector_q24: batch.feature_vector_q24().to_vec(),
                },
                request,
            }
        })
        .collect();
    FrozenPanel {
        rows: Arc::from(rows),
        hits: Arc::new(AtomicUsize::new(0)),
        misses: Arc::new(AtomicUsize::new(0)),
    }
}

#[test]
fn frozen_base_panel_reduces_physical_forwards_with_exact_q24_selection() {
    for price in [0, Q as u64] {
        let uncached_calls = Arc::new(AtomicUsize::new(0));
        let captured_calls = Arc::new(AtomicUsize::new(0));
        let (parent, source) = models(&uncached_calls, Q);
        let training = rows();
        let plan = plan(price);
        let baseline = select_cell_edge(&parent, &source, &plan, &training, || {
            Ok(base(&uncached_calls))
        });
        let panel = capture_panel(&captured_calls, &training);
        let cached = select_cell_edge(&parent, &source, &plan, &training, || {
            SharedEncoderOwnerV1::new(
                panel.rows[0].request.encoder_digest,
                panel.rows[0].request.generation,
                panel.clone(),
            )
        });
        assert_eq!(cached.selected, baseline.selected);
        assert_eq!(cached.authority, baseline.authority);
        for (actual, expected) in cached.attempts.iter().zip(&baseline.attempts) {
            assert_eq!(actual.binding, expected.binding);
            let actual_fit = actual.outcome.as_ref().unwrap();
            let expected_fit = expected.outcome.as_ref().unwrap();
            assert_eq!(actual_fit.artifact, expected_fit.artifact);
            assert_eq!(actual_fit.score, expected_fit.score);
            assert_eq!(
                actual_fit.artifact.to_bytes().unwrap(),
                expected_fit.artifact.to_bytes().unwrap()
            );
            let a = actual.encoder_cost.as_ref().unwrap();
            let e = expected.encoder_cost.as_ref().unwrap();
            assert_eq!(
                (
                    a.base_owner_attempts,
                    a.upstream_head_attempts,
                    a.failed_calls
                ),
                (
                    e.base_owner_attempts,
                    e.upstream_head_attempts,
                    e.failed_calls
                )
            );
            assert_eq!(
                actual.downstream_affine_products_bound,
                expected.downstream_affine_products_bound
            );
        }
        assert_eq!(uncached_calls.load(Ordering::SeqCst), 12);
        assert_eq!(captured_calls.load(Ordering::SeqCst), 3);
        assert_eq!(panel.hits.load(Ordering::SeqCst), 12);
        assert_eq!(panel.misses.load(Ordering::SeqCst), 0);
    }
}

#[test]
fn frozen_panel_refuses_request_identity_changes_without_new_physical_work() {
    let calls = Arc::new(AtomicUsize::new(0));
    let mut panel = capture_panel(&calls, &rows());
    let original = panel.rows[0].request.clone();
    for field in 0..5 {
        let mut changed = original.clone();
        match field {
            0 => changed.request_id = StableId::new("different-request").unwrap(),
            1 => changed.generation = changed.generation.next().unwrap(),
            2 => changed.encoder_digest = Digest32::of_bytes(b"different-feature-space"),
            3 => changed.input_digest = Digest32::of_bytes(b"different-input"),
            4 => changed.input_features_q24[0] += 1,
            _ => unreachable!(),
        }
        assert_eq!(
            panel.encode(&changed),
            Err(SharedEncoderDriverError::Rejected)
        );
    }
    assert_eq!(panel.hits.load(Ordering::SeqCst), 0);
    assert_eq!(panel.misses.load(Ordering::SeqCst), 5);
    assert_eq!(calls.load(Ordering::SeqCst), 3);
    assert_eq!(panel.encode(&original).unwrap(), panel.rows[0].output);
    assert_eq!(panel.hits.load(Ordering::SeqCst), 1);
    assert_eq!(panel.misses.load(Ordering::SeqCst), 5);
    assert_eq!(calls.load(Ordering::SeqCst), 3);
}

#[test]
fn frozen_base_recomputes_changed_upstream_edges() {
    let calls = Arc::new(AtomicUsize::new(0));
    let training = rows();
    let panel = capture_panel(&calls, &training);
    let mut runs = Vec::new();
    for weight in [Q, Q / 2] {
        let uncached = Arc::new(AtomicUsize::new(0));
        let (parent, source) = models(&uncached, weight);
        let baseline = select_cell_edge(
            &parent,
            &source,
            &plan(/*edge_price_q24*/ 0),
            &training,
            || Ok(base(&uncached)),
        );
        let run = select_cell_edge(
            &parent,
            &source,
            &plan(/*edge_price_q24*/ 0),
            &training,
            || {
                SharedEncoderOwnerV1::new(
                    panel.rows[0].request.encoder_digest,
                    panel.rows[0].request.generation,
                    panel.clone(),
                )
            },
        );
        assert_eq!(run.selected, baseline.selected);
        for (actual, expected) in run.attempts.iter().zip(&baseline.attempts) {
            assert_eq!(actual.binding, expected.binding);
            assert_eq!(
                actual.outcome.as_ref().unwrap().artifact,
                expected.outcome.as_ref().unwrap().artifact
            );
            assert_eq!(
                actual.outcome.as_ref().unwrap().score,
                expected.outcome.as_ref().unwrap().score
            );
            assert_eq!(actual.downstream_evaluation_attempts, 3);
        }
        assert_eq!(
            run.attempts[1]
                .encoder_cost
                .as_ref()
                .unwrap()
                .upstream_head_attempts,
            6
        );
        assert_eq!(uncached.load(Ordering::SeqCst), 12);
        runs.push(run);
    }
    assert_eq!(runs[0].attempts[0].binding, runs[1].attempts[0].binding);
    assert_ne!(runs[0].attempts[1].binding, runs[1].attempts[1].binding);
    assert_ne!(
        runs[0].attempts[1].outcome.as_ref().unwrap().artifact,
        runs[1].attempts[1].outcome.as_ref().unwrap().artifact
    );
    assert_eq!(calls.load(Ordering::SeqCst), 3);
    assert_eq!(panel.hits.load(Ordering::SeqCst), 24);
    assert_eq!(panel.misses.load(Ordering::SeqCst), 0);
}

#[test]
fn incomplete_frozen_panel_preserves_actual_edge_failure_costs() {
    let calls = Arc::new(AtomicUsize::new(0));
    let training = rows();
    let (parent, source) = models(&calls, Q);
    let panel = capture_panel(&calls, &training[..2]);
    let run = select_cell_edge(
        &parent,
        &source,
        &plan(/*edge_price_q24*/ 0),
        &training,
        || {
            SharedEncoderOwnerV1::new(
                panel.rows[0].request.encoder_digest,
                panel.rows[0].request.generation,
                panel.clone(),
            )
        },
    );
    assert_eq!(run.selected, None);
    for (index, attempt) in run.attempts.iter().enumerate() {
        assert!(attempt.outcome.is_err());
        assert_eq!(attempt.fit_attempts, 0);
        let cost = attempt.encoder_cost.as_ref().unwrap();
        assert_eq!(cost.calls, 3);
        assert_eq!(cost.base_owner_attempts, 3);
        assert_eq!(cost.upstream_head_attempts, [0, 2][index]);
        assert_eq!(cost.failed_calls, 1);
    }
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    assert_eq!(panel.hits.load(Ordering::SeqCst), 4);
    assert_eq!(panel.misses.load(Ordering::SeqCst), 2);
}
