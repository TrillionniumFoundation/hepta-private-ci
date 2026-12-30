//! A represented-weight counterexample through the actual campaign and head.
//! This tests the candidate boundary; it is not a natural-data quality result.

use super::*;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use pretty_assertions::assert_eq;

struct IdentityDriver;

impl SharedEncoderDriver for IdentityDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(
                &request.input_features_q24,
            ),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn actual_logit(head: &CellHeadV1, features: &[i64]) -> i64 {
    let request = SharedEncoderRequestV1 {
        request_id: must(StableId::new("quantization:actual-use")),
        generation: head.generation(),
        encoder_digest: head.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(features),
        input_features_q24: features.to_vec(),
    };
    let mut owner = must(SharedEncoderOwnerV1::new(
        head.encoder_digest(),
        head.generation(),
        IdentityDriver,
    ));
    let batch = must(owner.encode_for_cells(&request, std::slice::from_ref(head.cell_id())));
    let output = must(head.evaluate(&batch));
    assert!(!output.abstain);
    output.action_logits_q24[0]
}

// For this integral-feature, zero-target example, Q24 output truncation is exact.
// Return twice the full ridge objective in Q48 units, including the fixed anchor.
fn twice_objective_q48(head: &CellHeadV1, actual_prediction: i64) -> i128 {
    let action = [
        head.weights_q24()[0],
        head.weights_q24()[1],
        head.bias_q24()[0],
    ];
    i128::from(actual_prediction).pow(2)
        + action
            .iter()
            .zip([1_i64, 0, 0])
            .map(|(word, anchor)| (i128::from(*word) - i128::from(anchor)).pow(2))
            .sum::<i128>()
}

#[test]
fn source_exact_rebuild_can_raise_q24_loss_without_granting_use_or_reward() {
    let cell = must(StableId::new("cell:quantization-counterexample"));
    let generation = must(Generation::new(7));
    let encoder = Digest32::of_bytes(b"quantization:identity-encoder");
    // One action row, one value row and one uncertainty row; the action's
    // original anchor is (one raw Q24 unit, 0, bias 0).
    let weights = vec![1, 0, 0, 0, 0, 0];
    let bias = vec![0, 0, 0];
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder,
        /*input_width*/ 2,
        /*action_width*/ 1,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ 0,
    );
    let anchor = must(CellHeadV1::new(
        cell,
        generation,
        encoder,
        digest,
        /*input_width*/ 2,
        /*action_width*/ 1,
        weights,
        bias,
        /*abstain_threshold_q24*/ 0,
    ));
    let actions = vec![must(StableId::new("action:scalar"))];
    let prior = must(AnchoredHeadPriorV1::from_cell_head(
        &anchor,
        actions.clone(),
        Q,
    ));
    let contract = HeadLearningContractV1 {
        encoder_digest: encoder,
        feature_schema_digest: Digest32::of_bytes(b"quantization:two-features"),
        normalization_digest: Digest32::of_bytes(b"quantization:identity"),
        target_units_digest: Digest32::of_bytes(b"quantization:scalar-q24"),
        objective_digest: anchored_head_ridge_objective_v1(),
        prior_digest: prior.digest(),
        generation,
        feature_width: 2,
        action_ids: actions,
    };
    let campaign = must(AnchoredCellHeadCampaignV1::new(
        must(StableId::new("campaign:quantization-counterexample")),
        anchor,
        CellHeadLearningDeclarationV1 {
            semantic_owner_record_digest: Digest32::of_bytes(b"quantization:fixture-owner"),
            source_head_digest: digest,
            contract: contract.clone(),
        },
        Q,
        AnchoredHeadCampaignLimitsV1 {
            maximum_partitions: 2,
            maximum_anchor_delta_l2_q24: Q as u64,
            maximum_step_delta_l2_q24: Q as u64,
        },
    ));
    let partition = |name: &str, features: Vec<i64>| {
        must(HeadStatisticsPartitionV1::new(
            must(StableId::new(name)),
            Digest32::of_bytes(name.as_bytes()),
            must(HeadStatisticsV1::from_rows(
                contract.clone(),
                &[HeadTrainingRowV1 {
                    sample_id: Digest32::of_bytes(name.as_bytes()),
                    features_q24: features,
                    targets_q24: vec![0],
                }],
            )),
        ))
    };
    let old = partition("source:old", vec![4 * Q, 0]);
    let new = partition("source:new", vec![3 * Q, -3 * Q]);
    let first = must(campaign.revise(campaign.digest(), &[], std::slice::from_ref(&old)));
    assert_eq!(
        &first.solution().expect("old source solve").action_parameters_q24,
        &[0, 0, 0],
    );
    let rebuilt = must(first.revise(
        first.digest(),
        &[removal(&old)],
        std::slice::from_ref(&new),
    ));
    let direct = must(campaign.revise(campaign.digest(), &[], &[new]));
    assert_eq!(rebuilt.solution(), direct.solution());
    assert_eq!(
        &rebuilt.solution().expect("new source solve").action_parameters_q24,
        &[1, 0, 0],
    );
    assert_eq!(rebuilt.window().statistics().expect("retained source").sample_count(), 1);
    assert_eq!(rebuilt.anchor_declaration(), campaign.anchor_declaration());
    assert_eq!(rebuilt.step_squared_l2_q48(), 1);
    assert_eq!(rebuilt.head().generation().get(), 9);

    let old_logit = actual_logit(first.head(), &[3 * Q, -3 * Q]);
    let new_logit = actual_logit(rebuilt.head(), &[3 * Q, -3 * Q]);
    assert_eq!((old_logit, new_logit), (0, 3));
    assert_eq!(
        (
            twice_objective_q48(first.head(), old_logit),
            twice_objective_q48(rebuilt.head(), new_logit),
        ),
        (1, 9),
    );
    // The new objective rises by 4/Q^2 after the real solver's ties-even
    // quantization. The source-exact rebuild is still candidate-only: it must
    // not be mistaken for a task gain, an adopted head, or reward authority.
    assert_eq!(rebuilt.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(first.window().statistics().expect("unchanged parent").sample_count(), 1);
    assert_eq!(first.head().generation().get(), 8);
}
