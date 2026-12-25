use super::*;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use crate::CellEdgeHeldoutArtifactV1;
use crate::CellEdgeObjectiveV1;
use crate::CellEdgeSelectionPlanV1;
use crate::CellEdgeTrainingRowV1;
use crate::CellHeadRidgePlanV1;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::canonical_cell_head_digest_v1;
use crate::select_cell_edge;

const Q: i64 = 1 << 24;
type Calls = Arc<Mutex<Vec<SharedEncoderRequestV1>>>;

#[derive(Clone, Copy)]
enum Mode {
    Identity,
    Refuse(i64),
    Shift(i64),
}

struct Driver {
    calls: Calls,
    mode: Mode,
}

impl SharedEncoderDriver for Driver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls.lock().unwrap().push(request.clone());
        let mut features = request.input_features_q24.clone();
        match self.mode {
            Mode::Identity => {}
            Mode::Refuse(value) if features[0] == value => {
                return Err(SharedEncoderDriverError::Unavailable);
            }
            Mode::Refuse(_) => {}
            Mode::Shift(value) => features[0] += value,
        }
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&features),
            feature_vector_q24: features,
        })
    }
}

fn base(calls: &Calls, mode: Mode) -> SharedEncoderOwnerV1<Driver> {
    SharedEncoderOwnerV1::new(
        Digest32::of_bytes(b"authored-numerical-driver"),
        Generation::new(2).unwrap(),
        Driver {
            calls: calls.clone(),
            mode,
        },
    )
    .unwrap()
}

fn head(name: &str, actions: usize, first_weight: i64) -> CellHeadV1 {
    let cell = StableId::new(name).unwrap();
    let generation = Generation::new(2).unwrap();
    let encoder = Digest32::of_bytes(b"authored-numerical-driver");
    let mut weights = vec![0; actions + 2];
    weights[0] = first_weight;
    let bias = vec![0; actions + 2];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, /*input_width*/ 1, actions, &weights, &bias,
        /*abstain_threshold_q24*/ 0,
    );
    CellHeadV1::new(
        cell, generation, encoder, digest, /*input_width*/ 1, actions, weights, bias,
        /*abstain_threshold_q24*/ 0,
    )
    .unwrap()
}

fn rewrite(bytes: &[u8], change: impl FnOnce(&mut Vec<i64>, &mut Vec<i64>)) -> Vec<u8> {
    let head = CellHeadArtifactV1::from_bytes(bytes).unwrap().into_head();
    let mut weights = head.weights_q24().to_vec();
    let mut bias = head.bias_q24().to_vec();
    change(&mut weights, &mut bias);
    let digest = canonical_cell_head_digest_v1(
        head.cell_id(),
        head.generation(),
        head.encoder_digest(),
        head.input_width(),
        head.action_width(),
        &weights,
        &bias,
        head.abstain_threshold_q24(),
    );
    let changed = CellHeadV1::new(
        head.cell_id().clone(),
        head.generation(),
        head.encoder_digest(),
        digest,
        head.input_width(),
        head.action_width(),
        weights,
        bias,
        head.abstain_threshold_q24(),
    )
    .unwrap();
    CellHeadArtifactV1::from_head(changed).to_bytes().unwrap()
}

struct Fixture {
    calls: Calls,
    parent: Vec<u8>,
    direct: Vec<u8>,
    relu: Vec<u8>,
    upstream: Vec<u8>,
    plan: CellEdgeHeldoutPlanV1,
    rows: Vec<CellEdgeHeldoutRowV1>,
    exclusions: Vec<CellEdgeHeldoutExcludedRowV1>,
}

impl Fixture {
    fn new() -> Self {
        let calls = Arc::new(Mutex::new(Vec::new()));
        let parent = head(
            "heldout-downstream",
            /*actions*/ 2,
            /*first_weight*/ 0,
        );
        let upstream =
            CellHeadArtifactV1::from_head(head("heldout-upstream", /*actions*/ 1, Q))
                .to_bytes()
                .unwrap();
        let training: Vec<_> = [-Q, 0, Q]
            .into_iter()
            .enumerate()
            .map(|(index, x)| CellEdgeTrainingRowV1 {
                row_id: Digest32::of_bytes(format!("training-{index}").as_bytes()),
                source_digest: Digest32::of_bytes(b"authored-training-source"),
                input_q24: vec![x],
                targets_q24: vec![x.abs(), 0, 0],
            })
            .collect();
        let fit = CellEdgeSelectionPlanV1 {
            fit: CellHeadRidgePlanV1 {
                ridge: 1.0,
                maximum_parameter_delta_q24: 8 * Q,
                maximum_solver_payload_bytes: 4096,
                maximum_solver_multiply_adds: 4096,
            },
            objective: CellEdgeObjectiveV1 {
                ridge_q24: Q as u64,
                edge_price_q24: 0,
            },
        };
        let selected = select_cell_edge(&parent, &upstream, &fit, &training, || {
            Ok(base(&calls, Mode::Identity))
        });
        let direct = selected.attempts[0]
            .outcome
            .as_ref()
            .unwrap()
            .artifact
            .to_bytes()
            .unwrap();
        let relu = selected.attempts[1]
            .outcome
            .as_ref()
            .unwrap()
            .artifact
            .to_bytes()
            .unwrap();
        let mut exclusions: Vec<_> = training
            .iter()
            .map(|row| CellEdgeHeldoutExcludedRowV1 {
                row_id: row.row_id,
                input_digest: canonical_shared_encoder_input_digest_v1(&row.input_q24),
            })
            .collect();
        exclusions.push(CellEdgeHeldoutExcludedRowV1 {
            row_id: Digest32::of_bytes(b"optimization-retention-row"),
            input_digest: canonical_shared_encoder_input_digest_v1(&[Q / 2]),
        });
        calls.lock().unwrap().clear();
        Self {
            calls,
            parent: CellHeadArtifactV1::from_head(parent).to_bytes().unwrap(),
            direct,
            relu,
            upstream,
            plan: CellEdgeHeldoutPlanV1 {
                evaluation_scope_digest: Digest32::of_bytes(b"authored-fixed-evaluation-scope"),
                action_semantics_digest: Digest32::of_bytes(b"ordered-authored-actions"),
            },
            rows: [-2 * Q, 2 * Q]
                .into_iter()
                .enumerate()
                .map(|(index, x)| CellEdgeHeldoutRowV1 {
                    row_id: Digest32::of_bytes(format!("heldout-{index}").as_bytes()),
                    source_digest: Digest32::of_bytes(b"authored-heldout-source"),
                    input_q24: vec![x],
                    targets_q24: vec![x.abs(), 0, 0],
                })
                .collect(),
            exclusions,
        }
    }

    fn candidates(&self) -> CellEdgeHeldoutCandidatesV1<'_> {
        let action_semantics_digest = self.plan.action_semantics_digest;
        CellEdgeHeldoutCandidatesV1 {
            no_change: CellEdgeHeldoutArtifactV1 {
                bytes: &self.parent,
                action_semantics_digest,
            },
            direct: CellEdgeHeldoutArtifactV1 {
                bytes: &self.direct,
                action_semantics_digest,
            },
            relu: CellEdgeHeldoutArtifactV1 {
                bytes: &self.relu,
                action_semantics_digest,
            },
            upstream_bytes: &self.upstream,
        }
    }

    fn run(&self, mode: Mode) -> CellEdgeHeldoutRunV1 {
        evaluate_cell_edge_holdout(
            &self.candidates(),
            &self.plan,
            &self.rows,
            &self.exclusions,
            || Ok(base(&self.calls, mode)),
        )
        .unwrap()
    }
}

#[test]
fn cold_three_path_execution_matches_independent_ridge_predictions_and_costs() {
    let fixture = Fixture::new();
    let run = fixture.run(Mode::Identity);
    assert_eq!(run.comparison_error(), None);
    assert_eq!(run.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(fixture.calls.lock().unwrap().len(), 6);
    let (w, v, b) = (-((2 * Q + 8) / 17), (6 * Q + 8) / 17, (7 * Q + 8) / 17);
    let square = |x: i64| i128::from(x).unsigned_abs().pow(2);
    let errors = [
        8 * square(Q),
        9 * square(Q) / 2,
        square(b - 2 * w - 2 * Q) + square(b + 2 * w + 2 * v - 2 * Q),
    ];
    for (index, attempt) in run.attempts().iter().enumerate() {
        assert_eq!(
            attempt.complete_metrics,
            Some(CellEdgeHeldoutMetricsV1 {
                rows: 2,
                action_matches: 2,
                action_squared_error_q48: errors[index],
                value_squared_error_q48: 0,
            })
        );
        assert_eq!(
            (
                attempt.base_owner_attempts,
                attempt.downstream_head_attempts,
                attempt.downstream_affine_products_bound
            ),
            (2, 2, [8, 8, 16][index])
        );
        assert_eq!(attempt.observations.len(), 2);
        assert!(
            attempt.observations.iter().all(|row| row
                .output
                .as_ref()
                .unwrap()
                .action_logits_q24
                .len()
                == 2)
        );
    }
    assert_eq!(
        run.attempts()[1]
            .encoder_cost
            .as_ref()
            .unwrap()
            .upstream_head_attempts,
        0
    );
    assert_eq!(
        run.attempts()[2]
            .encoder_cost
            .as_ref()
            .unwrap()
            .upstream_head_attempts,
        2
    );
    assert_eq!(
        run.attempts()[2]
            .edge_binding
            .as_ref()
            .unwrap()
            .upstream_artifact_digest,
        Some(Digest32::of_bytes(&fixture.upstream))
    );
    assert_eq!(
        run.attempts()[2].observations[0]
            .output
            .as_ref()
            .unwrap()
            .action_logits_q24
            .as_ref(),
        &[b - 2 * w, 0]
    );
    assert_eq!(
        run.attempts()[2].observations[1]
            .output
            .as_ref()
            .unwrap()
            .action_logits_q24
            .as_ref(),
        &[b + 2 * w + 2 * v, 0]
    );
}

#[test]
fn complete_preflight_rejects_late_invalid_rows_overlap_and_frozen_identity_before_factory() {
    let mut fixture = Fixture::new();
    for case in 0..10 {
        let mut rows = fixture.rows.clone();
        let expected = match case {
            0 => {
                rows[1].row_id = fixture.exclusions[0].row_id;
                Error::SplitOverlap
            }
            1 => {
                rows[1].input_q24 = vec![Q];
                Error::SplitOverlap
            }
            2 => {
                rows[1].input_q24 = vec![Q / 2];
                Error::SplitOverlap
            }
            3 => {
                rows[1].targets_q24.clear();
                Error::Rows
            }
            4 => {
                rows[1].targets_q24[2] = MAX_CELL_HEAD_Q24_V1 + 1;
                Error::Rows
            }
            5 => {
                rows[1].input_q24 = vec![0; 4097];
                Error::Rows
            }
            6 => {
                rows[1].row_id = rows[0].row_id;
                Error::Rows
            }
            7 => {
                rows[1].source_digest = Digest32::ZERO;
                Error::Rows
            }
            8 => {
                rows = vec![rows[0].clone(); MAX_ROWS + 1];
                Error::Rows
            }
            9 => {
                rows[1].targets_q24.pop();
                Error::Rows
            }
            _ => unreachable!(),
        };
        let mut factories = 0;
        let result = evaluate_cell_edge_holdout(
            &fixture.candidates(),
            &fixture.plan,
            &rows,
            &fixture.exclusions,
            || {
                factories += 1;
                Ok(base(&fixture.calls, Mode::Identity))
            },
        );
        assert_eq!(result.unwrap_err(), expected);
        assert_eq!(factories, 0);
    }
    let direct = fixture.direct.clone();
    for changed in [
        fixture.parent.clone(),
        rewrite(&direct, |_, bias| {
            *bias.last_mut().unwrap() = 1;
        }),
    ] {
        fixture.direct = changed;
        let mut factories = 0;
        assert_eq!(
            evaluate_cell_edge_holdout(
                &fixture.candidates(),
                &fixture.plan,
                &fixture.rows,
                &fixture.exclusions,
                || {
                    factories += 1;
                    Ok(base(&fixture.calls, Mode::Identity))
                }
            )
            .unwrap_err(),
            Error::Binding
        );
        assert_eq!(factories, 0);
    }
    assert!(fixture.calls.lock().unwrap().is_empty());
}

#[test]
fn late_real_backend_failures_keep_every_path_row_and_failed_cost_without_partial_metrics() {
    let fixture = Fixture::new();
    let run = fixture.run(Mode::Refuse(2 * Q));
    assert_eq!(fixture.calls.lock().unwrap().len(), 6);
    assert_eq!(run.comparison_error(), Some(Error::Incomplete));
    for attempt in run.attempts() {
        assert_eq!(
            (
                attempt.base_owner_attempts,
                attempt.downstream_head_attempts,
                attempt.observations.len()
            ),
            (2, 1, 2)
        );
        assert!(attempt.observations[0].output.is_ok());
        assert_eq!(attempt.observations[1].output, Err(Error::Encoder));
        assert!(attempt.observations[1].request_id.is_some());
        assert_eq!(attempt.complete_metrics, None);
    }
    assert_eq!(
        run.attempts()[2]
            .encoder_cost
            .as_ref()
            .unwrap()
            .failed_calls,
        1
    );
}

#[test]
fn replaced_upstream_and_failed_factory_keep_other_real_attempts_and_not_run_slots() {
    let mut fixture = Fixture::new();
    fixture.upstream = rewrite(&fixture.upstream, |weights, _| {
        weights[0] = 2 * Q;
    });
    let run = fixture.run(Mode::Identity);
    assert_eq!(fixture.calls.lock().unwrap().len(), 4);
    assert_eq!(run.attempts()[2].setup_error, Some(Error::Binding));
    assert!(
        run.attempts()[..2]
            .iter()
            .all(|attempt| attempt.complete_metrics.is_some())
    );
    assert!(
        run.attempts()[2]
            .observations
            .iter()
            .all(|row| row.request_id.is_none() && row.output == Err(Error::NotRun))
    );
    assert_eq!(run.comparison_error(), Some(Error::Incomplete));

    let fixture = Fixture::new();
    let mut factories = 0;
    let run = evaluate_cell_edge_holdout(
        &fixture.candidates(),
        &fixture.plan,
        &fixture.rows,
        &fixture.exclusions,
        || {
            factories += 1;
            if factories == 1 {
                Err(SharedEncoderError::Driver(
                    SharedEncoderDriverError::Unavailable,
                ))
            } else {
                Ok(base(&fixture.calls, Mode::Identity))
            }
        },
    )
    .unwrap();
    assert_eq!((factories, fixture.calls.lock().unwrap().len()), (3, 4));
    assert_eq!(run.attempts()[0].setup_error, Some(Error::Factory));
    assert!(
        run.attempts()[1..]
            .iter()
            .all(|attempt| attempt.complete_metrics.is_some())
    );
    assert_eq!(run.comparison_error(), Some(Error::Incomplete));
}

#[test]
fn same_declared_encoder_with_actual_base_prefix_drift_cannot_form_a_comparison() {
    let fixture = Fixture::new();
    let mut factories = 0;
    let run = evaluate_cell_edge_holdout(
        &fixture.candidates(),
        &fixture.plan,
        &fixture.rows,
        &fixture.exclusions,
        || {
            factories += 1;
            Ok(base(
                &fixture.calls,
                if factories == 2 {
                    Mode::Shift(Q)
                } else {
                    Mode::Identity
                },
            ))
        },
    )
    .unwrap();
    assert_eq!(fixture.calls.lock().unwrap().len(), 6);
    assert!(
        run.attempts()
            .iter()
            .all(|attempt| attempt.complete_metrics.is_some())
    );
    assert_eq!(run.comparison_error(), Some(Error::Binding));
    assert_ne!(
        run.attempts()[0].observations[0].base_feature_digest,
        run.attempts()[1].observations[0].base_feature_digest
    );
}

#[test]
fn actual_abstentions_retain_full_outputs_but_never_complete_metrics() {
    let mut fixture = Fixture::new();
    for artifact in [&mut fixture.parent, &mut fixture.direct, &mut fixture.relu] {
        *artifact = rewrite(artifact, |_, bias| {
            *bias.last_mut().unwrap() = Q / 2;
        });
    }
    let run = fixture.run(Mode::Identity);
    assert_eq!(fixture.calls.lock().unwrap().len(), 6);
    assert_eq!(run.comparison_error(), Some(Error::Incomplete));
    for attempt in run.attempts() {
        assert_eq!(attempt.complete_metrics, None);
        assert_eq!(attempt.downstream_head_attempts, 2);
        assert!(attempt.observations.iter().all(|row| {
            let output = row.output.as_ref().unwrap();
            output.abstain && output.uncertainty_q24 == Q / 2 && output.action_logits_q24.len() == 2
        }));
    }
}

#[test]
fn complete_scope_order_targets_sources_and_exclusions_change_input_binding() {
    let fixture = Fixture::new();
    let original_run = fixture.run(Mode::Identity);
    let original = original_run.input_binding_digest();
    let mut bindings = BTreeSet::from([original.into_array()]);
    for case in 0..7 {
        let mut rows = fixture.rows.clone();
        let mut exclusions = fixture.exclusions.clone();
        let mut plan = fixture.plan;
        match case {
            0 => rows.reverse(),
            1 => rows[1].targets_q24[2] = Q / 3,
            2 => exclusions[0].row_id = Digest32::of_bytes(b"changed-exclusion-id"),
            3 => plan.evaluation_scope_digest = Digest32::of_bytes(b"other-evaluation-scope"),
            4 => rows[1].source_digest = Digest32::of_bytes(b"other-declared-source"),
            5 => rows[1].input_q24 = vec![3 * Q],
            6 => rows[1].targets_q24[1] = Q / 3,
            _ => unreachable!(),
        }
        let run =
            evaluate_cell_edge_holdout(&fixture.candidates(), &plan, &rows, &exclusions, || {
                Ok(base(&fixture.calls, Mode::Identity))
            })
            .unwrap();
        assert_eq!(run.comparison_error(), None);
        assert!(bindings.insert(run.input_binding_digest().into_array()));
        if case == 1 || case == 6 {
            let changed_component_error = i128::from(Q / 3).unsigned_abs().pow(2);
            for (index, attempt) in run.attempts().iter().enumerate() {
                let mut expected = original_run.attempts()[index].complete_metrics.unwrap();
                if case == 1 {
                    expected.value_squared_error_q48 += changed_component_error;
                } else {
                    // The winning target stays action 0; action 1 still counts.
                    expected.action_squared_error_q48 += changed_component_error;
                }
                assert_eq!(attempt.complete_metrics, Some(expected));
            }
        }
    }
    assert_eq!(fixture.calls.lock().unwrap().len(), 48);
}

#[test]
fn actual_driver_request_ids_bind_path_row_and_scope_without_changing_predictions() {
    let mut fixture = Fixture::new();
    let first = fixture.run(Mode::Identity);
    fixture.plan.evaluation_scope_digest =
        Digest32::of_bytes(b"second-scope-for-physical-requests");
    let second = fixture.run(Mode::Identity);
    let calls = fixture.calls.lock().unwrap();
    assert_eq!(calls.len(), 12);
    let mut ids = BTreeSet::new();
    for (call, observed) in calls
        .iter()
        .zip([&first, &second].into_iter().flat_map(|run| {
            run.attempts()
                .iter()
                .flat_map(|attempt| &attempt.observations)
        }))
    {
        assert_eq!(observed.request_id.as_ref(), Some(&call.request_id));
        assert_eq!(observed.input_digest, call.input_digest);
        assert!(call.request_id.as_str().len() <= 90);
        assert!(ids.insert(call.request_id.clone()));
    }
    assert_eq!(
        first.attempts()[0].complete_metrics,
        second.attempts()[0].complete_metrics
    );
    for (before, after) in first.attempts()[0]
        .observations
        .iter()
        .zip(&second.attempts()[0].observations)
    {
        assert_eq!(before.output, after.output);
    }
}
