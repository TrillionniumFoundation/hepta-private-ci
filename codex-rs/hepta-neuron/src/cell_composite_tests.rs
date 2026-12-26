use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

use super::*;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;

const Q: i64 = 1 << 24;

fn must<T, E: fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected result: {error:?}"),
    }
}

fn id(raw: &str) -> StableId {
    must(StableId::new(raw))
}

fn digest(raw: &[u8]) -> Digest32 {
    Digest32::of_bytes(raw)
}

fn block(cell: &str, first_action: usize, scores: &[i64]) -> CellCompositeBlockV1 {
    let generation = must(Generation::new(/*value*/ 7));
    let encoder = digest(b"shared-encoder");
    let mut weights = vec![0; (scores.len() + 2) * 2];
    for (row, values) in weights.chunks_exact_mut(2).take(scores.len()).enumerate() {
        let action = (first_action + row) as i64;
        values[0] = (action % 3 - 1) * (Q / 2);
        values[1] = (action % 5 - 2) * (Q / 4);
    }
    let biases: Vec<_> = scores.iter().copied().chain([0, 0]).collect();
    let cell_id = id(cell);
    let head_digest = canonical_cell_head_digest_v1(
        &cell_id,
        generation,
        encoder,
        /*input_width*/ 2,
        scores.len(),
        &weights,
        &biases,
        /*abstain_threshold_q24*/ 0,
    );
    CellCompositeBlockV1 {
        contract: HeadLearningContractV1 {
            encoder_digest: encoder,
            feature_schema_digest: digest(b"features"),
            normalization_digest: digest(b"normalization"),
            target_units_digest: digest(b"global-logit-units"),
            objective_digest: digest(b"global-objective"),
            prior_digest: digest(b"global-prior"),
            generation,
            feature_width: 2,
            action_ids: (first_action..first_action + scores.len())
                .map(|action| id(&format!("action:{action:02}")))
                .collect(),
        },
        head: must(CellHeadV1::new(
            cell_id,
            generation,
            encoder,
            head_digest,
            /*input_width*/ 2,
            scores.len(),
            weights,
            biases,
            /*abstain_threshold_q24*/ 0,
        )),
    }
}

struct IdentityEncoder;

impl SharedEncoderDriver for IdentityEncoder {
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

fn batch(features: &[i64], cells: &[&str], generation: u64) -> SharedFeatureBatchV1 {
    let generation = must(Generation::new(generation));
    let encoder_digest = digest(b"shared-encoder");
    let mut owner = must(SharedEncoderOwnerV1::new(
        encoder_digest,
        generation,
        IdentityEncoder,
    ));
    must(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: id("execution:composite"),
            generation,
            encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(features),
            input_features_q24: features.to_vec(),
        },
        &cells.iter().map(|raw| id(raw)).collect::<Vec<_>>(),
    ))
}

fn model(blocks: Vec<CellCompositeBlockV1>) -> CellCompositeHeadV1 {
    must(CellCompositeHeadV1::new(
        digest(b"frozen-training-snapshot"),
        blocks,
    ))
}

fn reload(value: &Value) -> Result<CellCompositeHeadV1, CellCompositeErrorV1> {
    let bytes = must(serde_json::to_vec(value));
    CellCompositeHeadV1::from_artifact(&bytes, digest(&bytes))
}

#[test]
fn integer_oracle_matches_complete_27_action_vector_and_artifact_roundtrip() {
    let biases: Vec<_> = (0..27).map(|index| (index - 13) * Q / 64).collect();
    let blocks = vec![
        block("cell:left", /*first_action*/ 0, &biases[..16]),
        block("cell:right", /*first_action*/ 16, &biases[16..]),
    ];
    let composite = model(blocks.clone());
    let bytes = must(composite.to_artifact());
    let loaded = must(CellCompositeHeadV1::from_artifact(&bytes, digest(&bytes)));
    assert_eq!(&loaded, &composite);
    for x0 in [-Q, -Q / 3, 0, Q / 7, Q] {
        for x1 in [-Q, -Q / 3, 0, Q / 7, Q] {
            let input = batch(
                &[x0, x1],
                &["cell:left", "cell:right"],
                /*generation*/ 7,
            );
            let result = must(loaded.evaluate(&input));
            let oracle: Vec<i64> = blocks
                .iter()
                .flat_map(|part| {
                    part.head
                        .weights_q24()
                        .chunks_exact(2)
                        .zip(part.head.bias_q24())
                        .take(part.head.action_width())
                        .map(|(w, b)| {
                            ((i128::from(*b) * i128::from(Q)
                                + i128::from(w[0]) * i128::from(x0)
                                + i128::from(w[1]) * i128::from(x1))
                                / i128::from(Q)) as i64
                        })
                })
                .collect();
            let winner = must(
                oracle
                    .iter()
                    .enumerate()
                    .max_by_key(|(index, score)| (**score, std::cmp::Reverse(*index)))
                    .ok_or("empty oracle"),
            )
            .0;
            assert_eq!(
                (result.action_logits_q24(), result.winner_index()),
                (oracle.as_slice(), winner)
            );
            assert_eq!(result, must(composite.evaluate(&input)));
        }
    }
}

#[test]
fn global_order_controls_negative_ties_and_is_part_of_identity() {
    let left = block("cell:left", /*first_action*/ 0, &[-7, -7]);
    let right = block("cell:right", /*first_action*/ 2, &[-7]);
    let original = model(vec![left.clone(), right.clone()]);
    let reordered = model(vec![right, left]);
    let input = batch(&[0, 0], &["cell:right", "cell:left"], /*generation*/ 7);
    assert_eq!(must(original.evaluate(&input)).winner_index(), 0);
    assert_eq!(must(reordered.evaluate(&input)).winner_index(), 0);
    assert_eq!(
        (&original.action_ids()[0], &reordered.action_ids()[0]),
        (&id("action:00"), &id("action:02"))
    );
    assert_ne!(original.definition_digest(), reordered.definition_digest());
    assert_ne!(
        must(original.evaluate(&input)).decision_digest(),
        must(reordered.evaluate(&input)).decision_digest()
    );
}

#[test]
fn any_missing_stale_or_bad_width_block_refuses_the_complete_decision() {
    let composite = model(vec![
        block("cell:left", /*first_action*/ 0, &[1]),
        block("cell:right", /*first_action*/ 1, &[2]),
    ]);
    for (input, block, error) in [
        (
            batch(&[0, 0], &["cell:left"], /*generation*/ 7),
            1,
            CellHeadError::CellNotInBatch,
        ),
        (
            batch(&[0, 0], &["cell:left", "cell:right"], /*generation*/ 8),
            0,
            CellHeadError::GenerationMismatch,
        ),
        (
            batch(&[0], &["cell:left", "cell:right"], /*generation*/ 7),
            0,
            CellHeadError::FeatureWidthMismatch,
        ),
    ] {
        assert_eq!(
            composite.evaluate(&input),
            Err(CellCompositeErrorV1::Head { block, error })
        );
    }
}

#[test]
fn semantic_mismatch_and_duplicate_global_actions_are_rejected() {
    let left = block("cell:left", /*first_action*/ 0, &[1]);
    let mut right = block("cell:right", /*first_action*/ 1, &[2]);
    right.contract.normalization_digest = digest(b"different-normalization");
    assert_eq!(
        CellCompositeHeadV1::new(digest(b"snapshot"), vec![left.clone(), right]),
        Err(CellCompositeErrorV1::ContractMismatch)
    );
    assert_eq!(
        CellCompositeHeadV1::new(
            digest(b"snapshot"),
            vec![left.clone(), block("cell:right", /*first_action*/ 0, &[2])]
        ),
        Err(CellCompositeErrorV1::DuplicateAction)
    );
    assert_eq!(
        CellCompositeHeadV1::new(
            digest(b"snapshot"),
            vec![left.clone(), block("cell:left", /*first_action*/ 1, &[2])]
        ),
        Err(CellCompositeErrorV1::DuplicateCell)
    );
    let mut incompatible = left;
    incompatible.contract.generation = must(Generation::new(/*value*/ 8));
    assert_eq!(
        CellCompositeHeadV1::new(digest(b"snapshot"), vec![incompatible]),
        Err(CellCompositeErrorV1::Learning(
            HeadLearningErrorV1::HeadMismatch
        ))
    );
}

#[test]
fn artifact_pin_version_shape_and_integer_encoding_are_enforced() {
    let composite = model(vec![block("cell:left", /*first_action*/ 0, &[1])]);
    let bytes = must(composite.to_artifact());
    assert_eq!(
        CellCompositeHeadV1::from_artifact(&bytes, digest(b"wrong")),
        Err(CellCompositeErrorV1::ArtifactDigest)
    );
    let original: Value = must(serde_json::from_slice(&bytes));
    let mut value = original.clone();
    value["schema"] = json!("hepta.cell-composite-head.v2");
    assert_eq!(reload(&value), Err(CellCompositeErrorV1::ArtifactVersion));
    value = original.clone();
    value["generation"] = json!(8);
    assert_eq!(
        reload(&value),
        Err(CellCompositeErrorV1::Head {
            block: 0,
            error: CellHeadError::ParameterDigestMismatch
        })
    );
    value = original.clone();
    value["blocks"][0]["weights_q24"] = json!([0]);
    assert_eq!(
        reload(&value),
        Err(CellCompositeErrorV1::Head {
            block: 0,
            error: CellHeadError::ParameterShapeMismatch
        })
    );
    value = original.clone();
    value["blocks"][0]["weights_q24"][0] = json!(0.25);
    assert_eq!(reload(&value), Err(CellCompositeErrorV1::ArtifactEncoding));
    for invalid in ["NaN", "Infinity", "1e309"] {
        let text = String::from_utf8(bytes.clone())
            .unwrap_or_default()
            .replace(
                "\"abstain_threshold_q24\":0",
                &format!("\"abstain_threshold_q24\":{invalid}"),
            );
        assert_eq!(
            CellCompositeHeadV1::from_artifact(text.as_bytes(), digest(text.as_bytes())),
            Err(CellCompositeErrorV1::ArtifactEncoding)
        );
    }
    value = original;
    value["unrecognized"] = json!(1);
    assert_eq!(reload(&value), Err(CellCompositeErrorV1::ArtifactEncoding));
    let mut duplicate = String::from_utf8(bytes).unwrap_or_default();
    duplicate.insert_str(1, "\"schema\":\"hepta.cell-composite-head.v1\",");
    assert_eq!(
        CellCompositeHeadV1::from_artifact(duplicate.as_bytes(), digest(duplicate.as_bytes())),
        Err(CellCompositeErrorV1::ArtifactEncoding)
    );
}

#[test]
fn later_block_overflow_or_uncertainty_never_yields_a_partial_winner() {
    for uncertainty in [0, 1] {
        let left = block("cell:left", /*first_action*/ 0, &[1]);
        let mut right = block("cell:right", /*first_action*/ 1, &[2]);
        let weights = if uncertainty == 0 {
            vec![8 * Q, 8 * Q, 0, 0, 0, 0]
        } else {
            vec![0; 6]
        };
        let bias = vec![2, 0, uncertainty];
        let head_digest = canonical_cell_head_digest_v1(
            right.head.cell_id(),
            right.head.generation(),
            right.head.encoder_digest(),
            /*input_width*/ 2,
            /*action_width*/ 1,
            &weights,
            &bias,
            /*abstain_threshold_q24*/ 0,
        );
        right.head = must(CellHeadV1::new(
            right.head.cell_id().clone(),
            right.head.generation(),
            right.head.encoder_digest(),
            head_digest,
            /*input_width*/ 2,
            /*action_width*/ 1,
            weights,
            bias,
            /*abstain_threshold_q24*/ 0,
        ));
        let composite = model(vec![left, right]);
        let expected = if uncertainty == 0 {
            CellCompositeErrorV1::Head {
                block: 1,
                error: CellHeadError::OutputRangeViolation,
            }
        } else {
            CellCompositeErrorV1::BlockAbstained(1)
        };
        assert_eq!(
            composite.evaluate(&batch(
                &[Q, Q],
                &["cell:left", "cell:right"],
                /*generation*/ 7
            )),
            Err(expected)
        );
    }
}
