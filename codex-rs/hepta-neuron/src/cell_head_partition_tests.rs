use pretty_assertions::assert_eq;

use std::sync::Arc;

use super::*;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

type TestResult<T = ()> = Result<T, Box<dyn StdError>>;
const Q: i64 = 1 << 24;
const M: i64 = 8 * Q;

struct NumericFixtureEncoder(Arc<AtomicUsize>);

impl SharedEncoderDriver for NumericFixtureEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.0.fetch_add(1, Ordering::SeqCst);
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

struct Fixture {
    head: CellHeadV1,
    batch: SharedFeatureBatchV1,
    forwards: Arc<AtomicUsize>,
}

fn fixture(
    features: Vec<i64>,
    weights: Vec<i64>,
    bias: Vec<i64>,
    threshold: i64,
) -> TestResult<Fixture> {
    let cell = StableId::new("cell:local-partition")?;
    let generation = Generation::new(/*value*/ 7)?;
    let encoder = Digest32::of_bytes(b"authored numeric identity encoder");
    let head = CellHeadV1::new(
        cell.clone(),
        generation,
        encoder,
        canonical_cell_head_digest_v1(
            &cell,
            generation,
            encoder,
            features.len(),
            bias.len() - 2,
            &weights,
            &bias,
            threshold,
        ),
        features.len(),
        bias.len() - 2,
        weights,
        bias,
        threshold,
    )?;
    let request = SharedEncoderRequestV1 {
        request_id: StableId::new("request:local-partition")?,
        generation,
        encoder_digest: encoder,
        input_digest: canonical_shared_encoder_input_digest_v1(&features),
        input_features_q24: features,
    };
    let forwards = Arc::new(AtomicUsize::new(0));
    let mut owner = SharedEncoderOwnerV1::new(
        encoder,
        generation,
        NumericFixtureEncoder(Arc::clone(&forwards)),
    )?;
    let batch = owner.encode_for_cells(&request, &[cell])?;
    Ok(Fixture {
        head,
        batch,
        forwards,
    })
}

fn parity(fixture: &Fixture) -> TestResult {
    let serial = fixture
        .head
        .evaluate(&fixture.batch)
        .map_err(CellHeadPartitionErrorV1::Head);
    for partitions in [1, 2, 4] {
        if partitions <= fixture.head.input_width() {
            assert_eq!(
                fixture
                    .head
                    .evaluate_partitioned_local_v1(&fixture.batch, partitions),
                serial
            );
        }
    }
    assert_eq!(fixture.forwards.load(Ordering::SeqCst), 1);
    Ok(())
}

#[test]
fn uneven_ranges_and_final_signed_truncation_match_the_original_kernel() -> TestResult {
    for width in [1, 2, 3, 4, 5, 7] {
        let values: Vec<i64> = (1..=width).map(|v| v as i64).collect();
        let mut weights = vec![0; 4 * width];
        for (i, weight) in weights[..width].iter_mut().enumerate() {
            *weight = (i as i64 + 1) * Q;
        }
        let f = fixture(values.clone(), weights, vec![0; 4], /*threshold*/ 0)?;
        parity(&f)?;
        assert_eq!(
            f.head.evaluate(&f.batch)?.action_logits_q24[0],
            values.iter().map(|v| v * v).sum::<i64>()
        );
    }
    for sign in [-1, 1] {
        let mut weights = vec![0; 16];
        weights[..4].fill(sign * (Q - 1));
        let f = fixture(vec![1; 4], weights, vec![0; 4], /*threshold*/ 0)?;
        parity(&f)?;
        assert_eq!(
            f.head
                .evaluate_partitioned_local_v1(&f.batch, /*partitions*/ 4)?
                .action_logits_q24[0],
            sign * 3
        );
    }
    Ok(())
}

#[test]
fn large_unrounded_partials_cancel_without_i64_or_output_clamping() -> TestResult {
    let width = 4096;
    let mut weights = vec![0; 4 * width];
    weights[..width / 2].fill(M);
    weights[width / 2..width].fill(-M);
    let f = fixture(
        vec![M; width],
        weights,
        vec![M, -M, 0, 0],
        /*threshold*/ 0,
    )?;
    let partial = accumulate(
        &f.head,
        f.batch.feature_vector_q24(),
        /*row*/ 0,
        /*slot*/ 0,
        /*start*/ 0,
        width / 4,
    )?;
    assert_eq!(
        partial.sum,
        i128::from(M) * CELL_HEAD_Q24_SCALE + 1024 * i128::from(M) * i128::from(M)
    );
    assert!(partial.sum > i128::from(i64::MAX));
    parity(&f)?;
    assert_eq!(
        f.head.evaluate(&f.batch)?.action_logits_q24.as_ref(),
        &[M, -M]
    );
    Ok(())
}

#[test]
fn bias_all_output_rows_and_abstain_boundaries_are_preserved() -> TestResult {
    for threshold in [M, M - 1] {
        let f = fixture(vec![0; 4], vec![0; 16], vec![M, -M, M, M], threshold)?;
        parity(&f)?;
        let output = f
            .head
            .evaluate_partitioned_local_v1(&f.batch, /*partitions*/ 4)?;
        assert_eq!(output.action_logits_q24.as_ref(), &[M, -M]);
        assert_eq!(
            (output.value_q24, output.uncertainty_q24, output.abstain),
            (M, M, threshold < M)
        );
    }
    for row in 0..4 {
        let mut weights = vec![0; 16];
        weights[row * 4] = Q;
        let mut bias = vec![0; 4];
        bias[row] = M;
        let f = fixture(vec![1, 0, 0, 0], weights, bias, M)?;
        assert_eq!(
            f.head.evaluate(&f.batch),
            Err(CellHeadError::OutputRangeViolation)
        );
        parity(&f)?;
    }
    let negative = fixture(
        vec![0; 4],
        vec![0; 16],
        vec![0, 0, 0, -1],
        /*threshold*/ 0,
    )?;
    assert_eq!(
        negative.head.evaluate(&negative.batch),
        Err(CellHeadError::OutputRangeViolation)
    );
    parity(&negative)?;
    let wide = fixture(vec![0; 4], vec![0; 72], vec![1; 18], /*threshold*/ 1)?;
    parity(&wide)?;
    assert_eq!(wide.head.evaluate(&wide.batch)?.action_logits_q24.len(), 16);
    Ok(())
}

#[test]
fn original_identity_refusals_and_partition_bounds_are_preserved() -> TestResult {
    let f = fixture(vec![1; 4], vec![0; 16], vec![0; 4], /*threshold*/ 0)?;
    for (cell, generation, encoder, width, error) in [
        (
            "cell:local-partition",
            7,
            Digest32::of_bytes(b"other encoder"),
            4,
            CellHeadError::EncoderBindingMismatch,
        ),
        (
            "cell:local-partition",
            8,
            f.head.encoder_digest(),
            4,
            CellHeadError::GenerationMismatch,
        ),
        (
            "cell:missing",
            7,
            f.head.encoder_digest(),
            4,
            CellHeadError::CellNotInBatch,
        ),
        (
            "cell:local-partition",
            7,
            f.head.encoder_digest(),
            3,
            CellHeadError::FeatureWidthMismatch,
        ),
    ] {
        let cell = StableId::new(cell)?;
        let generation = Generation::new(generation)?;
        let weights = vec![0; 4 * width];
        let bias = vec![0; 4];
        let digest = canonical_cell_head_digest_v1(
            &cell, generation, encoder, width, /*action_width*/ 2, &weights, &bias,
            /*abstain_threshold_q24*/ 0,
        );
        let head = CellHeadV1::new(
            cell, generation, encoder, digest, width, /*action_width*/ 2, weights, bias,
            /*abstain_threshold_q24*/ 0,
        )?;
        assert_eq!(head.evaluate(&f.batch), Err(error));
        for k in [1, 2, 4] {
            assert_eq!(
                head.evaluate_partitioned_local_v1(&f.batch, k),
                Err(CellHeadPartitionErrorV1::Head(error))
            );
        }
    }
    for k in [0, 3, 5, usize::MAX] {
        assert_eq!(
            f.head.evaluate_partitioned_local_v1(&f.batch, k),
            Err(CellHeadPartitionErrorV1::InvalidPartitionCount(k))
        );
    }
    let narrow = fixture(vec![0; 2], vec![0; 8], vec![0; 4], /*threshold*/ 0)?;
    assert_eq!(
        narrow
            .head
            .evaluate_partitioned_local_v1(&narrow.batch, /*partitions*/ 4),
        Err(CellHeadPartitionErrorV1::InvalidPartitionCount(4))
    );
    assert_eq!(f.forwards.load(Ordering::SeqCst), 1);
    Ok(())
}

#[test]
fn local_reduction_requires_every_exact_range_and_slot_once() -> TestResult {
    let f = fixture(vec![1; 4], vec![1; 16], vec![0; 4], /*threshold*/ 0)?;
    let first = accumulate(
        &f.head,
        f.batch.feature_vector_q24(),
        /*row*/ 0,
        /*slot*/ 0,
        /*start*/ 0,
        /*end*/ 2,
    )?;
    let second = accumulate(
        &f.head,
        f.batch.feature_vector_q24(),
        /*row*/ 0,
        /*slot*/ 1,
        /*start*/ 2,
        /*end*/ 4,
    )?;
    assert_eq!(
        reduce_partials(
            /*width*/ 4,
            /*partitions*/ 2,
            &[first.clone(), second.clone()]
        )?,
        4
    );
    let mut overlap = second.clone();
    overlap.start = 1;
    let mut gap = second.clone();
    gap.end = 3;
    for parts in [
        vec![first.clone()],
        vec![first.clone(), first.clone()],
        vec![second, first.clone()],
        vec![first.clone(), overlap],
        vec![first, gap],
    ] {
        assert_eq!(
            reduce_partials(/*width*/ 4, /*partitions*/ 2, &parts),
            Err(CellHeadPartitionErrorV1::IncompleteCoverage)
        );
    }
    Ok(())
}

#[test]
fn typed_constructor_limits_required_by_the_prefix_proof_remain_active() -> TestResult {
    let mut weights = vec![0; 16];
    weights[0] = M + 1;
    let parameter = fixture(vec![0; 4], weights, vec![0; 4], /*threshold*/ 0)
        .err()
        .ok_or("expected parameter refusal")?;
    assert_eq!(
        parameter.downcast_ref::<CellHeadError>(),
        Some(&CellHeadError::ParameterRangeViolation)
    );
    let input = fixture(
        vec![M + 1; 4],
        vec![0; 16],
        vec![0; 4],
        /*threshold*/ 0,
    )
    .err()
    .ok_or("expected input refusal")?;
    assert_eq!(
        input.downcast_ref::<SharedEncoderError>(),
        Some(&SharedEncoderError::InputRangeViolation)
    );
    Ok(())
}
