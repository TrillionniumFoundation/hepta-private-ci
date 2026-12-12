use std::fmt::Debug;

use pretty_assertions::assert_eq;

use super::*;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;

pub(super) fn must<T, E: Debug>(result: Result<T, E>) -> T {
    result.unwrap_or_else(|error| panic!("fixture failed: {error:?}"))
}

struct FixtureEncoder(Vec<i64>);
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
            feature_digest: canonical_shared_encoder_feature_digest_v1(&self.0),
            feature_vector_q24: self.0.clone(),
        })
    }
}

pub(super) fn batch(
    head: &CellHeadV1,
    request: &str,
    input: i64,
    features: Vec<i64>,
) -> SharedFeatureBatchV1 {
    let mut owner = must(SharedEncoderOwnerV1::new(
        head.encoder_digest(),
        head.generation(),
        FixtureEncoder(features),
    ));
    let request = SharedEncoderRequestV1 {
        request_id: must(StableId::new(request)),
        generation: head.generation(),
        encoder_digest: head.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(&[input]),
        input_features_q24: vec![input],
    };
    must(owner.encode_for_cells(&request, std::slice::from_ref(head.cell_id())))
}

pub(super) fn head(width: usize, actions: usize, weights: Vec<i64>, bias: Vec<i64>) -> CellHeadV1 {
    let cell = must(StableId::new("cell:partial"));
    let generation = must(Generation::new(/*value*/ 7));
    let encoder = Digest32::of_bytes(b"partial-encoder");
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, actions, &weights, &bias,
        /*abstain_threshold_q24*/ 0,
    );
    must(CellHeadV1::new(
        cell, generation, encoder, digest, width, actions, weights, bias,
        /*abstain_threshold_q24*/ 0,
    ))
}

#[test]
fn partitions_preserve_the_entire_native_output_and_action_digest() {
    let mut state = 0x8192_1234_5678_u64;
    let mut next = || {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
        state
    };
    for case in 0..210 {
        let width = [1, 2, 31, 256, 257, 512, 4096][case % 7];
        let actions = 1 + case % 16;
        let features = (0..width)
            .map(|_| (next() % 20001) as i64 - 10000)
            .collect();
        let mut weights = (0..width * (actions + 2))
            .map(|_| (next() % 20001) as i64 - 10000)
            .collect::<Vec<_>>();
        weights[width * (actions + 1)..].fill(0);
        let mut bias = vec![0; actions + 2];
        bias[actions + 1] = 1;
        let head = head(width, actions, weights, bias);
        let batch = batch(&head, "request:partition", /*input*/ 1, features);
        let expected = head.evaluate(&batch).map_err(Into::into);
        let full_weights = Arc::downgrade(&head.weights_q24);
        let plan = head.merge_plan();
        let context = must(plan.merge_context(&batch));
        let mut shards = Vec::new();
        let mut start = 0;
        while start < width {
            let end = (start + 1 + (next() % 113) as usize).min(width);
            let shard = must(head.column_shard(start..end));
            assert_eq!(shard.weights_q24().len(), (end - start) * (actions + 2));
            let slice = must(shard.feature_slice(&batch));
            assert_eq!(
                slice.features_q24(),
                &batch.feature_vector_q24()[start..end]
            );
            shards.push((shard, slice));
            start = end;
        }
        drop(head);
        drop(batch);
        assert!(full_weights.upgrade().is_none());
        drop(full_weights);
        let mut parts: Vec<_> = shards
            .iter()
            .map(|(shard, slice)| must(shard.evaluate_feature_slice(slice)))
            .collect();
        parts.reverse();
        assert_eq!(plan.merge_with_context(&context, &parts), expected);
    }
}

#[test]
fn raw_parts_avoid_signed_early_truncation_and_add_bias_once() {
    let q = CELL_HEAD_Q24_SCALE as i64;
    for sign in [-1, 1] {
        let head = head(
            /*width*/ 2,
            /*actions*/ 1,
            vec![sign * (q - 1), sign * (q - 1), 1, 0, 0, 0],
            vec![0, -1, 1],
        );
        let batch = batch(&head, "request:rounding", /*input*/ 1, vec![1, 1]);
        let parts = [
            must(head.evaluate_partial(&batch, 0..1)),
            must(head.evaluate_partial(&batch, 1..2)),
        ];
        let early = parts
            .iter()
            .map(|part| part.accumulators_q48()[0] / CELL_HEAD_Q24_SCALE)
            .sum::<i128>();
        assert_eq!(early, 0);
        let output = must(head.merge_partials(&batch, &parts));
        assert_eq!(output, must(head.evaluate(&batch)));
        assert_eq!(output.action_logits_q24.as_ref(), &[sign]);
        assert_eq!(output.value_q24, 0);
    }
}

#[test]
fn full_native_width_keeps_i128_cancellation() {
    let width = 4096;
    let mut weights = vec![0; width * 3];
    weights[..width / 2].fill(MAX_CELL_HEAD_Q24_V1);
    weights[width / 2..width].fill(-MAX_CELL_HEAD_Q24_V1);
    let head = head(width, /*actions*/ 1, weights, vec![0; 3]);
    let batch = batch(
        &head,
        "request:wide",
        /*input*/ 1,
        vec![MAX_CELL_HEAD_Q24_V1; width],
    );
    let expected = head.evaluate(&batch).map_err(Into::into);
    let left = must(head.column_shard(0..width / 2));
    let right = must(head.column_shard(width / 2..width));
    let plan = head.merge_plan();
    drop(head);
    let parts = [
        must(left.evaluate_partial(&batch)),
        must(right.evaluate_partial(&batch)),
    ];
    assert!(parts[0].accumulators_q48()[0] > i128::from(i64::MAX));
    assert_eq!(plan.merge_partials(&batch, &parts), expected);
}

#[test]
fn request_input_and_feature_identity_cannot_be_rebound() {
    let head = head(/*width*/ 2, /*actions*/ 1, vec![0; 6], vec![0; 3]);
    let original = batch(&head, "request:original", /*input*/ 1, vec![1, 2]);
    let part = must(head.evaluate_partial(&original, 0..2));
    let others = [
        batch(&head, "request:other", /*input*/ 1, vec![1, 2]),
        batch(&head, "request:original", /*input*/ 2, vec![1, 2]),
        batch(&head, "request:original", /*input*/ 1, vec![1, 3]),
    ];
    let plan = head.merge_plan();
    drop(head);
    for other in others {
        assert_eq!(
            plan.merge_partials(&other, std::slice::from_ref(&part)),
            Err(CellHeadPartialErrorV1::BindingMismatch)
        );
    }
}

#[test]
fn every_binding_channel_is_checked_at_merge() {
    let head = head(/*width*/ 1, /*actions*/ 1, vec![0; 3], vec![0; 3]);
    let batch = batch(&head, "request:binding", /*input*/ 1, vec![1]);
    let original = must(head.evaluate_partial(&batch, 0..1));
    let plan = head.merge_plan();
    drop(head);
    for channel in 0..7 {
        let mut part = original.clone();
        let changed = Digest32::of_bytes(b"changed");
        match channel {
            0 => part.binding.cell_id = must(StableId::new("cell:other")),
            1 => part.binding.head = changed,
            2 => part.binding.encoder = changed,
            3 => part.binding.generation = must(Generation::new(/*value*/ 8)),
            4 => part.binding.request_id = must(StableId::new("request:other")),
            5 => part.binding.input = changed,
            _ => part.binding.feature = changed,
        }
        assert_eq!(
            plan.merge_partials(&batch, &[part]),
            Err(CellHeadPartialErrorV1::BindingMismatch)
        );
    }
}

#[test]
fn missing_retried_and_overlapping_ranges_are_rejected() {
    let head = head(
        /*width*/ 4,
        /*actions*/ 1,
        vec![0; 12],
        vec![0; 3],
    );
    let batch = batch(&head, "request:coverage", /*input*/ 1, vec![0; 4]);
    let left = must(head.evaluate_partial(&batch, 0..2));
    let right = must(head.evaluate_partial(&batch, 2..4));
    let overlap = must(head.evaluate_partial(&batch, 1..4));
    assert_eq!(
        head.column_shard(0..5),
        Err(CellHeadPartialErrorV1::InvalidRange)
    );
    assert_eq!(
        head.column_shard(2..2),
        Err(CellHeadPartialErrorV1::InvalidRange)
    );
    assert_eq!(
        head.evaluate_partial(&batch, 0..5),
        Err(CellHeadPartialErrorV1::InvalidRange)
    );
    assert_eq!(
        head.evaluate_partial(&batch, 2..2),
        Err(CellHeadPartialErrorV1::InvalidRange)
    );
    let plan = head.merge_plan();
    drop(head);
    assert_eq!(
        plan.merge_partials(&batch, &[]),
        Err(CellHeadPartialErrorV1::MissingCoverage)
    );
    assert_eq!(
        plan.merge_partials(&batch, std::slice::from_ref(&left)),
        Err(CellHeadPartialErrorV1::MissingCoverage)
    );
    assert_eq!(
        plan.merge_partials(&batch, &[left.clone(), left.clone(), right]),
        Err(CellHeadPartialErrorV1::Overlap)
    );
    assert_eq!(
        plan.merge_partials(&batch, &[left, overlap]),
        Err(CellHeadPartialErrorV1::Overlap)
    );
}

#[test]
fn malformed_local_values_and_native_output_limits_are_rejected() {
    let head = head(/*width*/ 1, /*actions*/ 1, vec![0; 3], vec![0; 3]);
    let batch = batch(&head, "request:range", /*input*/ 1, vec![1]);
    let original = must(head.evaluate_partial(&batch, 0..1));
    let plan = head.merge_plan();
    drop(head);
    let mut malformed = original.clone();
    malformed.accumulator_q48.pop();
    assert_eq!(
        plan.merge_partials(&batch, &[malformed]),
        Err(CellHeadPartialErrorV1::AccumulatorShape)
    );
    let mut malformed = original.clone();
    malformed.accumulator_q48[0] = i128::from(MAX_CELL_HEAD_Q24_V1).pow(2) + 1;
    assert_eq!(
        plan.merge_partials(&batch, &[malformed]),
        Err(CellHeadPartialErrorV1::AccumulatorRange)
    );
    for row in [0, 2] {
        let mut malformed = original.clone();
        malformed.accumulator_q48[row] = if row == 0 {
            i128::from(MAX_CELL_HEAD_Q24_V1 + 1) * CELL_HEAD_Q24_SCALE
        } else {
            -CELL_HEAD_Q24_SCALE
        };
        assert_eq!(
            plan.merge_partials(&batch, &[malformed]),
            Err(CellHeadPartialErrorV1::Head(
                CellHeadError::OutputRangeViolation
            ))
        );
    }
}

#[test]
fn owned_workers_execute_after_full_head_drop() {
    let width = 257;
    let mut weights: Vec<_> = (0..width * 4).map(|i| (i % 997) as i64 - 498).collect();
    weights[width * 3..].fill(0);
    let head = head(width, /*actions*/ 2, weights, vec![1, -1, 2, 1]);
    let batch = batch(
        &head,
        "request:threads",
        /*input*/ 1,
        (0..width).map(|i| (i as i64 - 128) * 4096).collect(),
    );
    let expected = head.evaluate(&batch).map_err(Into::into);
    let full_weights = Arc::downgrade(&head.weights_q24);
    let plan = head.merge_plan();
    let context = must(plan.merge_context(&batch));
    let shards = [
        must(head.column_shard(0..1)),
        must(head.column_shard(1..129)),
        must(head.column_shard(129..width)),
    ];
    let workers = shards.map(|shard| {
        let slice = must(shard.feature_slice(&batch));
        (shard, slice)
    });
    drop(head);
    drop(batch);
    assert!(full_weights.upgrade().is_none());
    drop(full_weights);
    let parts = std::thread::scope(|scope| {
        let handles: Vec<_> = workers
            .into_iter()
            .map(|(shard, slice)| scope.spawn(move || shard.evaluate_feature_slice(&slice)))
            .collect();
        handles
            .into_iter()
            .rev()
            .map(|handle| must(must(handle.join())))
            .collect::<Vec<_>>()
    });
    assert_eq!(plan.merge_with_context(&context, &parts), expected);
}
