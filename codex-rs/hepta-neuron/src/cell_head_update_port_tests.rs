use std::fmt::Debug;

use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use super::*;
use crate::CellUpdateBudgetV1;
use crate::HeadLearningContractV1;
use crate::HeadTrainingRowV1;
use crate::LoadedCellHeadPayloadV1;
use crate::canonical_cell_head_digest_v1;

const Q: i64 = 1 << 24;

fn must<T, E: Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("{error:?}"),
    }
}
fn id(value: &str) -> StableId {
    must(StableId::new(value))
}
fn pin(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

struct Fixture {
    source: CellHeadV1,
    declaration: CellHeadLearningDeclarationV1,
    statistics: HeadStatisticsV1,
    binding: CellHeadUpdateBindingV1,
    request: CellUpdateRequestV1,
}

fn mask(parameters: &[StableId]) -> Digest32 {
    let mut bytes = b"hepta.cell.trainable-mask.v1".to_vec();
    for parameter in parameters {
        bytes.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
        bytes.extend_from_slice(parameter.as_str().as_bytes());
    }
    Digest32::of_bytes(&bytes)
}

fn fixture(target_scale: i64) -> Fixture {
    let cell = id("fixture:cell");
    let generation = must(Generation::new(7));
    let encoder = pin("fixture:encoder");
    let weights = vec![0; 4];
    let bias = vec![0, 0, Q / 4, Q / 8];
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder,
        /*input_width*/ 1,
        /*action_width*/ 2,
        &weights,
        &bias,
        Q / 2,
    );
    let source = must(CellHeadV1::new(
        cell.clone(),
        generation,
        encoder,
        digest,
        /*input_width*/ 1,
        /*action_width*/ 2,
        weights,
        bias,
        Q / 2,
    ));
    let actions = vec![id("fixture:action-a"), id("fixture:action-b")];
    let prior = must(AnchoredHeadPriorV1::from_cell_head(
        &source,
        actions.clone(),
        Q,
    ));
    let contract = HeadLearningContractV1 {
        encoder_digest: encoder,
        feature_schema_digest: pin("fixture:features"),
        normalization_digest: pin("fixture:normalization"),
        target_units_digest: pin("fixture:units"),
        objective_digest: anchored_head_ridge_objective_v1(),
        prior_digest: prior.digest(),
        generation,
        feature_width: 1,
        action_ids: actions,
    };
    let declaration = CellHeadLearningDeclarationV1 {
        semantic_owner_record_digest: pin("fixture:semantic-owner"),
        source_head_digest: digest,
        contract: contract.clone(),
    };
    let statistics = must(HeadStatisticsV1::from_rows(
        contract,
        &[
            HeadTrainingRowV1 {
                sample_id: pin("fixture:sample-0"),
                features_q24: vec![0],
                targets_q24: vec![target_scale, 0],
            },
            HeadTrainingRowV1 {
                sample_id: pin("fixture:sample-1"),
                features_q24: vec![Q],
                targets_q24: vec![2 * target_scale, 0],
            },
        ],
    ));
    let binding = CellHeadUpdateBindingV1 {
        scope: CellScopeV1 {
            agent_id: id("fixture:agent"),
            cell_id: cell,
            run_id: id("fixture:run"),
            principal_digest: pin("fixture:principal"),
        },
        base_bundle_digest: pin("fixture:bundle"),
        source_frontier: pin("fixture:frontier"),
        dataset_digest: pin("fixture:dataset"),
        dataset_bytes: 96,
        credit_profile_digest: pin("fixture:credit"),
        action_row_parameters: vec![id("fixture:row-a-and-bias"), id("fixture:row-b-and-bias")],
    };
    let parameters = vec![binding.action_row_parameters[0].clone()];
    let request = CellUpdateRequestV1 {
        proposal_id: id("fixture:proposal"),
        scope: binding.scope.clone(),
        base_bundle_digest: binding.base_bundle_digest,
        source_frontier: binding.source_frontier,
        dataset_digest: binding.dataset_digest,
        dataset_bytes: binding.dataset_bytes,
        credit_profile_digest: binding.credit_profile_digest,
        trainable_mask_digest: mask(&parameters),
        trainable_parameters: parameters,
        from_generation: generation,
        candidate_generation: must(Generation::new(8)),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: 96,
            maximum_steps: 1,
            maximum_elapsed_micros: 10_000_000,
            maximum_working_bytes: 2 * 1024 * 1024,
        },
    };
    Fixture {
        source,
        declaration,
        statistics,
        binding,
        request,
    }
}

impl Fixture {
    fn port(&self) -> CellHeadRidgeUpdatePortV1<'_> {
        must(CellHeadRidgeUpdatePortV1::new(
            &self.source,
            &self.declaration,
            &self.statistics,
            self.binding.clone(),
            CellHeadUpdateSolverV1 {
                lambda_q24: Q,
                maximum_delta_l2_q24: 8 * Q as u64,
            },
        ))
    }
}

fn receipt(outcome: CellUpdateOutcomeV1) -> CellUpdateCandidateV1 {
    match outcome {
        CellUpdateOutcomeV1::Candidate(value) => *value,
        CellUpdateOutcomeV1::NoUpdate => panic!("expected numerical change"),
    }
}

#[test]
fn real_ridge_port_retains_exact_payload_and_only_actual_changed_action_rows() {
    let fixture = fixture(Q);
    let before = fixture.source.clone();
    let mut port = fixture.port();
    let result = receipt(must(port.propose(&fixture.request)));
    let retained = port.retained_candidate(&result).expect("retained payload");
    assert_eq!(retained.receipt(), &result);
    assert_eq!(
        result.changed_parameters,
        vec![fixture.binding.action_row_parameters[0].clone()]
    );
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(result.executed_steps, 1);
    assert!(result.elapsed_micros > 0);
    assert_eq!(
        result.peak_working_bytes,
        port.working_bytes_upper_bound(&fixture.request)
    );
    let loaded = must(LoadedCellHeadPayloadV1::from_payload(
        retained.payload(),
        result.candidate_artifact_digest,
    ));
    assert_eq!(loaded.head(), retained.candidate().head());
    assert_eq!(loaded.head().weights_q24(), &[10_066_330, 0, 0, 0]);
    assert_eq!(loaded.head().bias_q24(), &[13_421_773, 0, Q / 4, Q / 8]);
    assert_eq!(
        loaded.head().generation(),
        fixture.request.candidate_generation
    );
    assert_eq!(fixture.source, before);
    let mut unrelated = result.clone();
    unrelated.candidate_artifact_digest = pin("unrelated-payload");
    assert!(port.retained_candidate(&unrelated).is_none());
}

#[test]
fn replaced_request_cannot_retrieve_a_new_candidate_with_the_same_payload() {
    let fixture = fixture(Q);
    let mut port = fixture.port();
    let original = receipt(must(port.propose(&fixture.request)));
    let previous = port
        .retained_candidate(&original)
        .expect("original request")
        .clone();

    let mut replacement = fixture.request.clone();
    replacement.proposal_id = id("fixture:replacement-proposal");
    replacement.trainable_parameters = fixture.binding.action_row_parameters.clone();
    replacement.trainable_mask_digest = mask(&replacement.trainable_parameters);
    let current = receipt(must(port.propose(&replacement)));
    assert_eq!(
        current.candidate_artifact_digest,
        original.candidate_artifact_digest
    );
    assert!(port.retained_candidate(&original).is_none());
    let retained = port.retained_candidate(&current).expect("current request");
    assert_eq!(retained.request(), &replacement);
    assert_eq!(retained.receipt(), &current);
    assert_eq!(retained.payload(), previous.payload());
    assert_ne!(retained.binding_digest(), previous.binding_digest());
    assert_eq!(receipt(must(port.propose(&replacement))), current);
    assert!(port.retained_candidate(&original).is_none());
    assert_eq!(
        port.retained_candidate(&current)
            .expect("replayed request")
            .receipt(),
        &current
    );
}

#[test]
fn retained_candidate_requires_the_entire_receipt_including_reported_costs() {
    let fixture = fixture(Q);
    let mut port = fixture.port();
    let original = receipt(must(port.propose(&fixture.request)));
    // AuthorityPosture is sealed to DENY_ALL; every other receipt field can be
    // independently changed by an untrusted consumer and must match exactly.
    let mutations: [fn(&mut CellUpdateCandidateV1); 11] = [
        |value| value.proposal_id = id("fixture:other-proposal"),
        |value| value.base_bundle_digest = pin("fixture:other-bundle"),
        |value| value.dataset_digest = pin("fixture:other-dataset"),
        |value| value.credit_profile_digest = pin("fixture:other-credit"),
        |value| value.trainable_mask_digest = pin("fixture:other-mask"),
        |value| value.candidate_generation = must(Generation::new(9)),
        |value| value.candidate_artifact_digest = pin("fixture:other-payload"),
        |value| value.changed_parameters = vec![id("fixture:other-row")],
        |value| value.executed_steps += 1,
        |value| value.elapsed_micros += 1,
        |value| value.peak_working_bytes += 1,
    ];
    for mutate in mutations {
        let mut changed = original.clone();
        mutate(&mut changed);
        assert_ne!(changed, original);
        assert!(port.retained_candidate(&changed).is_none());
        assert_eq!(
            port.retained_candidate(&original)
                .expect("unaltered receipt")
                .receipt(),
            &original
        );
    }
}

#[test]
fn request_binding_and_parameter_failures_preserve_the_existing_candidate() {
    let fixture = fixture(Q);
    let mut port = fixture.port();
    let original = receipt(must(port.propose(&fixture.request)));
    let saved = port.retained_candidate(&original).cloned();
    let mut invalid = Vec::new();
    let mut request = fixture.request.clone();
    request.scope.run_id = id("another-run");
    invalid.push((request, CellExecutionError::ScopeMismatch));
    let mut request = fixture.request.clone();
    request.source_frontier = pin("another-frontier");
    invalid.push((request, CellExecutionError::StaleSource));
    let mut request = fixture.request.clone();
    request.base_bundle_digest = pin("another-bundle");
    invalid.push((request, CellExecutionError::IncompatibleBundle));
    let mut request = fixture.request.clone();
    request.dataset_digest = pin("another-dataset");
    invalid.push((request, CellExecutionError::InvalidInput));
    let mut request = fixture.request.clone();
    request.dataset_bytes += 1;
    invalid.push((request, CellExecutionError::InvalidInput));
    let mut request = fixture.request.clone();
    request.credit_profile_digest = pin("another-credit");
    invalid.push((request, CellExecutionError::InvalidInput));
    let mut request = fixture.request.clone();
    request.trainable_mask_digest = pin("another-mask");
    invalid.push((request, CellExecutionError::InvalidInput));
    for (request, expected) in invalid {
        assert_eq!(port.propose(&request), Err(expected));
        assert_eq!(
            port.last_attempt_cost()
                .expect("attempt cost")
                .solver_invocations,
            0
        );
        assert_eq!(port.retained_candidate(&original).cloned(), saved);
    }
    let mut forbidden = fixture.request.clone();
    forbidden.proposal_id = id("proposal:forbidden-row");
    forbidden.trainable_parameters = vec![fixture.binding.action_row_parameters[1].clone()];
    forbidden.trainable_mask_digest = mask(&forbidden.trainable_parameters);
    assert_eq!(
        port.propose(&forbidden),
        Err(CellExecutionError::InvalidInput)
    );
    assert_eq!(
        port.last_attempt_cost()
            .expect("failed solve accounted")
            .solver_invocations,
        1
    );
    assert_eq!(port.retained_candidate(&original).cloned(), saved);
}

#[test]
fn exact_retry_replays_original_receipt_and_reports_no_new_solve() {
    let fixture = fixture(Q);
    let mut port = fixture.port();
    let original = must(port.propose(&fixture.request));
    assert_eq!(must(port.propose(&fixture.request)), original);
    let replay = port.last_attempt_cost().expect("replay cost");
    assert!(replay.replayed_receipt);
    assert_eq!(replay.solver_invocations, 0);
    let mut conflict = fixture.request.clone();
    conflict.budget.maximum_steps += 1;
    assert_eq!(
        port.propose(&conflict),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(
        port.last_attempt_cost()
            .expect("conflict cost")
            .solver_invocations,
        0
    );
}

#[test]
fn no_update_and_preflight_rejections_keep_costs_without_fabricating_candidates() {
    let fixture = fixture(/*target_scale*/ 0);
    let mut port = fixture.port();
    assert_eq!(
        must(port.propose(&fixture.request)),
        CellUpdateOutcomeV1::NoUpdate
    );
    assert_eq!(
        port.last_attempt_cost()
            .expect("no-update cost")
            .solver_invocations,
        1
    );
    assert!(port.prepared.is_none());
    let mut zero_steps = fixture.request.clone();
    zero_steps.budget.maximum_steps = 0;
    let mut short_dataset = fixture.request.clone();
    short_dataset.budget.maximum_dataset_bytes = 95;
    let mut short_workspace = fixture.request.clone();
    short_workspace.budget.maximum_working_bytes =
        port.working_bytes_upper_bound(&short_workspace) - 1;
    for request in [zero_steps, short_dataset, short_workspace] {
        assert_eq!(
            port.propose(&request),
            Err(CellExecutionError::CapacityExceeded)
        );
        assert_eq!(
            port.last_attempt_cost()
                .expect("preflight cost")
                .solver_invocations,
            0
        );
    }
}

#[test]
fn mismatched_prior_and_duplicate_parameter_map_are_rejected() {
    let mut fixture = fixture(Q);
    fixture.binding.action_row_parameters[1] = fixture.binding.action_row_parameters[0].clone();
    assert!(
        CellHeadRidgeUpdatePortV1::new(
            &fixture.source,
            &fixture.declaration,
            &fixture.statistics,
            fixture.binding.clone(),
            CellHeadUpdateSolverV1 {
                lambda_q24: Q,
                maximum_delta_l2_q24: 8 * Q as u64
            },
        )
        .is_err()
    );
    fixture.binding.action_row_parameters[1] = id("fixture:restored-row-b");
    fixture.declaration.contract.prior_digest = pin("wrong-prior");
    assert!(
        CellHeadRidgeUpdatePortV1::new(
            &fixture.source,
            &fixture.declaration,
            &fixture.statistics,
            fixture.binding.clone(),
            CellHeadUpdateSolverV1 {
                lambda_q24: Q,
                maximum_delta_l2_q24: 8 * Q as u64
            },
        )
        .is_err()
    );
}

#[test]
fn different_admitted_requests_cannot_reuse_one_publication_binding() {
    enum Change {
        Frontier,
        Credit,
        Mapping,
        Dataset,
        Mask,
    }
    let fixture = fixture(Q);
    let mut original = fixture.port();
    let receipt = receipt(must(original.propose(&fixture.request)));
    let retained = original
        .retained_candidate(&receipt)
        .expect("original payload");
    let original_binding = retained.binding_digest();
    let original_payload = retained.payload().to_vec();
    for change in [
        Change::Frontier,
        Change::Credit,
        Change::Mapping,
        Change::Dataset,
        Change::Mask,
    ] {
        let mut binding = fixture.binding.clone();
        let mut request = fixture.request.clone();
        match change {
            Change::Frontier => {
                binding.source_frontier = pin("fixture:other-frontier");
                request.source_frontier = binding.source_frontier;
            }
            Change::Credit => {
                binding.credit_profile_digest = pin("fixture:other-credit");
                request.credit_profile_digest = binding.credit_profile_digest;
            }
            Change::Mapping => {
                binding.action_row_parameters[0] = id("fixture:other-parameter-name");
                request.trainable_parameters = vec![binding.action_row_parameters[0].clone()];
                request.trainable_mask_digest = mask(&request.trainable_parameters);
            }
            Change::Dataset => {
                binding.dataset_digest = pin("fixture:other-admitted-dataset");
                request.dataset_digest = binding.dataset_digest;
            }
            Change::Mask => {
                request.trainable_parameters = binding.action_row_parameters.clone();
                request.trainable_mask_digest = mask(&request.trainable_parameters);
            }
        }
        let mut port = must(CellHeadRidgeUpdatePortV1::new(
            &fixture.source,
            &fixture.declaration,
            &fixture.statistics,
            binding,
            CellHeadUpdateSolverV1 {
                lambda_q24: Q,
                maximum_delta_l2_q24: 8 * Q as u64,
            },
        ));
        let outcome = must(port.propose(&request));
        let CellUpdateOutcomeV1::Candidate(candidate) = outcome else {
            panic!("expected candidate");
        };
        let retained = port
            .retained_candidate(&candidate)
            .expect("retained payload");
        assert_eq!(retained.payload(), original_payload);
        assert_ne!(retained.binding_digest(), original_binding);
    }
}

#[path = "cell_head_strict_q24_tests.rs"]
mod strict_q24;

#[path = "cell_head_dual_q24_tests.rs"]
mod dual_q24;
