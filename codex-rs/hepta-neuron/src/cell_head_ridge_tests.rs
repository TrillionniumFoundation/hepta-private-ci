use std::fmt::Debug;

use super::*;
use crate::HeadTrainingRowV1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::anchored_head_ridge_objective_v1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;

const Q: i64 = 1 << 24;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn source_head(generation: Generation, value_bias_q24: i64) -> CellHeadV1 {
    let cell = must(StableId::new("cell:ridge-bridge"));
    let encoder = Digest32::of_bytes(b"fixture:encoder");
    let weights = vec![Q / 4, -Q / 2, -Q, Q / 2, Q / 2, Q / 4, 0, 0];
    let bias = vec![3 * Q / 4, 0, value_bias_q24, Q / 4];
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder,
        /*input_width*/ 2,
        /*action_width*/ 2,
        &weights,
        &bias,
        Q / 3,
    );
    must(CellHeadV1::new(
        cell,
        generation,
        encoder,
        digest,
        /*input_width*/ 2,
        /*action_width*/ 2,
        weights,
        bias,
        Q / 3,
    ))
}

fn rows() -> Vec<HeadTrainingRowV1> {
    [[-1, 0, 1, 2], [0, 1, 2, -1], [2, -1, 3, 0], [1, 2, -1, 3]]
        .iter()
        .enumerate()
        .map(|(index, values)| HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(&index.to_be_bytes()),
            features_q24: values[..2].iter().map(|x| x * Q).collect(),
            targets_q24: values[2..].iter().map(|x| x * Q).collect(),
        })
        .collect()
}

fn fixture(raw_generation: u64) -> (CellHeadV1, CellHeadLearningDeclarationV1, HeadStatisticsV1) {
    let source = source_head(must(Generation::new(raw_generation)), Q / 8);
    let action_ids = vec![
        must(StableId::new("action:one")),
        must(StableId::new("action:two")),
    ];
    let prior = must(AnchoredHeadPriorV1::from_cell_head(
        &source,
        action_ids.clone(),
        Q,
    ));
    let contract = HeadLearningContractV1 {
        encoder_digest: source.encoder_digest(),
        feature_schema_digest: Digest32::of_bytes(b"fixture:feature-schema"),
        normalization_digest: Digest32::of_bytes(b"fixture:normalization"),
        target_units_digest: Digest32::of_bytes(b"fixture:target-units"),
        objective_digest: anchored_head_ridge_objective_v1(),
        prior_digest: prior.digest(),
        generation: source.generation(),
        feature_width: source.input_width(),
        action_ids,
    };
    let declaration = CellHeadLearningDeclarationV1 {
        semantic_owner_record_digest: Digest32::of_bytes(b"fixture:declared-owner-record"),
        source_head_digest: source.head_digest(),
        contract: contract.clone(),
    };
    (
        source,
        declaration,
        must(HeadStatisticsV1::from_rows(contract, &rows())),
    )
}

struct FixtureEncoder;

impl SharedEncoderDriver for FixtureEncoder {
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
fn actual_prior_becomes_a_read_only_successor_evaluable_by_cell_head() {
    let (source, declaration, statistics) = fixture(/*raw_generation*/ 7);
    let before = source.clone();
    let candidate = must(propose_cell_head_ridge_v1(
        &source,
        &declaration,
        &statistics,
        Q,
        8 * Q as u64,
    ));
    let expected = vec![
        3_306_621,
        -15_268_154,
        24_078_412,
        -3_018_124,
        10_163_975,
        10_563_432,
    ];
    assert_eq!(candidate.solution().action_parameters_q24, expected);
    let head = candidate.head();
    assert_eq!(
        head.weights_q24(),
        &[
            3_306_621,
            -15_268_154,
            -3_018_124,
            10_163_975,
            Q / 2,
            Q / 4,
            0,
            0
        ]
    );
    assert_eq!(head.bias_q24(), &[24_078_412, 10_563_432, Q / 8, Q / 4]);
    assert_eq!(head.abstain_threshold_q24(), source.abstain_threshold_q24());
    assert_eq!(candidate.declaration(), &declaration);
    assert_eq!(candidate.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(source, before);
    assert_eq!(head.generation().get(), 8);

    let features = vec![Q, 0];
    let mut request = SharedEncoderRequestV1 {
        request_id: must(StableId::new("request:ridge-bridge")),
        generation: source.generation(),
        encoder_digest: source.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(&features),
        input_features_q24: features,
    };
    let mut old_owner = must(SharedEncoderOwnerV1::new(
        source.encoder_digest(),
        source.generation(),
        FixtureEncoder,
    ));
    let old_batch =
        must(old_owner.encode_for_cells(&request, std::slice::from_ref(source.cell_id())));
    assert_eq!(
        head.evaluate(&old_batch),
        Err(CellHeadError::GenerationMismatch)
    );
    request.generation = head.generation();
    let mut new_owner = must(SharedEncoderOwnerV1::new(
        head.encoder_digest(),
        head.generation(),
        FixtureEncoder,
    ));
    let batch = must(new_owner.encode_for_cells(&request, std::slice::from_ref(head.cell_id())));
    let output = must(head.evaluate(&batch));
    let old_output = must(source.evaluate(&old_batch));
    assert_eq!(output.action_logits_q24.as_ref(), &[27_385_033, 7_545_308]);
    assert_eq!(
        (output.value_q24, output.uncertainty_q24, output.abstain),
        (
            old_output.value_q24,
            old_output.uncertainty_q24,
            old_output.abstain
        )
    );
}

#[test]
fn changed_frozen_rows_cannot_reuse_a_source_declaration() {
    let (source, declaration, statistics) = fixture(/*raw_generation*/ 7);
    let changed = source_head(source.generation(), Q / 4);
    assert_eq!(
        propose_cell_head_ridge_v1(&changed, &declaration, &statistics, Q, 8 * Q as u64),
        Err(CellHeadRidgeErrorV1::SourceHeadMismatch)
    );
}

#[test]
fn declaration_rejects_unaligned_statistics_and_missing_owner_record() {
    let (source, declaration, statistics) = fixture(/*raw_generation*/ 7);
    let mut altered = declaration.clone();
    altered.contract.action_ids.reverse();
    assert_eq!(
        propose_cell_head_ridge_v1(&source, &altered, &statistics, Q, 8 * Q as u64),
        Err(CellHeadRidgeErrorV1::ContractMismatch)
    );
    altered = declaration.clone();
    altered.contract.normalization_digest = Digest32::of_bytes(b"other-normalization");
    assert_eq!(
        propose_cell_head_ridge_v1(&source, &altered, &statistics, Q, 8 * Q as u64),
        Err(CellHeadRidgeErrorV1::ContractMismatch)
    );
    altered = declaration;
    altered.semantic_owner_record_digest = Digest32::ZERO;
    assert_eq!(
        propose_cell_head_ridge_v1(&source, &altered, &statistics, Q, 8 * Q as u64),
        Err(CellHeadRidgeErrorV1::InvalidDeclaration)
    );
}

#[test]
fn an_agreed_but_false_prior_cannot_replace_actual_head_parameters() {
    let (source, mut declaration, _) = fixture(/*raw_generation*/ 7);
    let false_prior = must(AnchoredHeadPriorV1::new(
        source.input_width(),
        declaration.contract.action_ids.clone(),
        Q,
        vec![0; 6],
    ));
    declaration.contract.prior_digest = false_prior.digest();
    let statistics = must(HeadStatisticsV1::from_rows(
        declaration.contract.clone(),
        &rows(),
    ));
    assert!(solve_anchored_head_ridge_v1(&statistics, &false_prior, 8 * Q as u64).is_ok());
    assert_eq!(
        propose_cell_head_ridge_v1(&source, &declaration, &statistics, Q, 8 * Q as u64),
        Err(CellHeadRidgeErrorV1::Ridge(
            AnchoredHeadRidgeErrorV1::ContractMismatch
        ))
    );
}

#[test]
fn trust_rejection_and_generation_exhaustion_leave_source_unchanged() {
    let (source, declaration, statistics) = fixture(/*raw_generation*/ 7);
    let before = source.clone();
    assert_eq!(
        propose_cell_head_ridge_v1(
            &source,
            &declaration,
            &statistics,
            Q,
            /*maximum_delta_l2_q24*/ 0
        ),
        Err(CellHeadRidgeErrorV1::Ridge(
            AnchoredHeadRidgeErrorV1::TrustRegion
        ))
    );
    assert_eq!(source, before);
    let (source, declaration, statistics) = fixture(u64::MAX);
    assert_eq!(
        propose_cell_head_ridge_v1(&source, &declaration, &statistics, Q, 8 * Q as u64),
        Err(CellHeadRidgeErrorV1::GenerationOverflow)
    );
}

#[test]
fn candidate_receipt_pins_owner_record_and_edit_budget() {
    let (source, mut declaration, statistics) = fixture(/*raw_generation*/ 7);
    let first = must(propose_cell_head_ridge_v1(
        &source,
        &declaration,
        &statistics,
        Q,
        8 * Q as u64,
    ));
    let budget = must(propose_cell_head_ridge_v1(
        &source,
        &declaration,
        &statistics,
        Q,
        9 * Q as u64,
    ));
    declaration.semantic_owner_record_digest = Digest32::of_bytes(b"fixture:another-owner-record");
    let owner = must(propose_cell_head_ridge_v1(
        &source,
        &declaration,
        &statistics,
        Q,
        8 * Q as u64,
    ));
    assert_eq!(first.head(), budget.head());
    assert_eq!(first.head(), owner.head());
    assert_ne!(first.candidate_digest(), budget.candidate_digest());
    assert_ne!(first.candidate_digest(), owner.candidate_digest());
}
