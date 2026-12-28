use std::fmt::Debug;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

use super::*;
use crate::CellHeadV1;
use crate::canonical_cell_head_digest_v1;

struct FakeDriver {
    calls: Arc<AtomicUsize>,
    output_features: Vec<i64>,
}

impl SharedEncoderDriver for FakeDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&self.output_features),
            feature_vector_q24: self.output_features.clone(),
        })
    }
}

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn id(raw: &str) -> StableId {
    match StableId::new(raw) {
        Ok(value) => value,
        Err(error) => panic!("invalid fixture id: {error:?}"),
    }
}

fn shared_encoder_request() -> SharedEncoderRequestV1 {
    let values = vec![1, 2, 3];
    SharedEncoderRequestV1 {
        request_id: id("execution:shared-encoder"),
        generation: Generation::new(/*value*/ 1).unwrap_or_else(|error| panic!("{error:?}")),
        encoder_digest: Digest32::of_bytes(b"encoder"),
        input_digest: canonical_shared_encoder_input_digest_v1(&values),
        input_features_q24: values,
    }
}

fn owner() -> (SharedEncoderOwnerV1<FakeDriver>, Arc<AtomicUsize>) {
    let calls = Arc::new(AtomicUsize::new(0));
    let owner = must(SharedEncoderOwnerV1::new(
        Digest32::of_bytes(b"encoder"),
        Generation::new(1).unwrap_or_else(|error| panic!("{error:?}")),
        FakeDriver {
            calls: Arc::clone(&calls),
            output_features: vec![11, 12, 13, 14],
        },
    ));
    (owner, calls)
}

#[test]
fn one_forward_is_shared_by_all_cells() {
    let (mut owner, calls) = owner();
    let request = shared_encoder_request();
    let cells = vec![id("cell:0"), id("cell:1"), id("cell:2")];
    let batch = must(owner.encode_for_cells(&request, &cells));
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(batch.cell_ids(), cells.as_slice());
    assert_eq!(batch.request_id(), &request.request_id);
    assert_eq!(batch.generation(), request.generation);
    assert_eq!(batch.feature_vector_q24(), &[11, 12, 13, 14]);
    assert_eq!(
        batch.features_for_cell(&cells[0]),
        Some([11, 12, 13, 14].as_slice())
    );
    assert_eq!(batch.features_for_cell(&id("cell:missing")), None);
}

#[test]
fn maximum_cell_capacity_keeps_input_order_and_rejects_late_duplicate() {
    let request = shared_encoder_request();
    let (mut owner, calls) = owner();
    let mut cells: Vec<StableId> = (0..MAX_SHARED_ENCODER_CELLS_V1)
        .map(|index| id(&format!("cell:{index:04}")))
        .collect();
    let batch = must(owner.encode_for_cells(&request, &cells));
    assert_eq!(batch.cell_ids(), cells.as_slice());
    assert_eq!(calls.load(Ordering::SeqCst), 1);

    // A duplicate in the final slot must be rejected before the driver is
    // called a second time, even with the full 4,096-Cell admission budget.
    cells[MAX_SHARED_ENCODER_CELLS_V1 - 1] = cells[0].clone();
    assert_eq!(
        owner.encode_for_cells(&request, &cells),
        Err(SharedEncoderError::DuplicateCellId("cell:0000".to_owned()))
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[test]
fn generation_and_digest_fences_fail_closed() {
    let (mut owner, _calls) = owner();
    let mut request = shared_encoder_request();
    request.generation = Generation::new(/*value*/ 2).unwrap_or_else(|error| panic!("{error:?}"));
    assert_eq!(
        owner.encode_for_cells(&request, &[id("cell:0")]),
        Err(SharedEncoderError::GenerationMismatch)
    );

    let mut request = shared_encoder_request();
    request.generation = Generation::new(/*value*/ 1).unwrap_or_else(|error| panic!("{error:?}"));
    request.encoder_digest = Digest32::of_bytes(b"other");
    assert_eq!(
        owner.encode_for_cells(&request, &[id("cell:0")]),
        Err(SharedEncoderError::EncoderBindingMismatch)
    );
}

#[test]
fn duplicate_cells_and_bad_output_are_rejected_before_sharing() {
    let (mut owner, _calls) = owner();
    let request = shared_encoder_request();
    let cell = id("cell:0");
    assert_eq!(
        owner.encode_for_cells(&request, &[cell.clone(), cell]),
        Err(SharedEncoderError::DuplicateCellId("cell:0".to_owned()))
    );

    struct BadDriver;
    impl SharedEncoderDriver for BadDriver {
        fn encode(
            &mut self,
            request: &SharedEncoderRequestV1,
        ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
            Ok(SharedEncoderOutputV1 {
                request_id: request.request_id.clone(),
                generation: request.generation,
                encoder_digest: request.encoder_digest,
                input_digest: request.input_digest,
                feature_digest: Digest32::of_bytes(b"wrong"),
                feature_vector_q24: vec![1],
            })
        }
    }
    let mut bad_owner = must(SharedEncoderOwnerV1::new(
        Digest32::of_bytes(b"encoder"),
        Generation::new(/*value*/ 1).unwrap_or_else(|error| panic!("{error:?}")),
        BadDriver,
    ));
    assert_eq!(
        bad_owner.encode_for_cells(&request, &[id("cell:0")]),
        Err(SharedEncoderError::OutputDigestMismatch)
    );
}

#[test]
fn stale_driver_request_or_generation_cannot_be_shared() {
    struct MisboundDriver {
        request_id: StableId,
        generation: Generation,
    }

    impl SharedEncoderDriver for MisboundDriver {
        fn encode(
            &mut self,
            request: &SharedEncoderRequestV1,
        ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
            let features = vec![11, 12, 13, 14];
            Ok(SharedEncoderOutputV1 {
                request_id: self.request_id.clone(),
                generation: self.generation,
                encoder_digest: request.encoder_digest,
                input_digest: request.input_digest,
                feature_digest: canonical_shared_encoder_feature_digest_v1(&features),
                feature_vector_q24: features,
            })
        }
    }

    let request = shared_encoder_request();
    let other_generation = Generation::new(/*value*/ 2).unwrap_or_else(|error| panic!("{error:?}"));
    let cases = [
        (
            id("execution:wrong"),
            request.generation,
            SharedEncoderError::RequestBindingMismatch,
        ),
        (
            request.request_id.clone(),
            other_generation,
            SharedEncoderError::GenerationMismatch,
        ),
    ];

    for (request_id, generation, expected) in cases {
        let driver = MisboundDriver {
            request_id,
            generation,
        };
        let mut owner = must(SharedEncoderOwnerV1::new(
            request.encoder_digest,
            request.generation,
            driver,
        ));
        assert_eq!(
            owner.encode_for_cells(&request, &[id("cell:0"), id("cell:1")]),
            Err(expected)
        );
    }
}

#[test]
fn unordered_cells_preserve_order_and_share_one_feature_allocation() {
    let (mut owner, calls) = owner();
    let request = shared_encoder_request();
    let cells = vec![id("cell:z"), id("cell:a"), id("cell:m"), id("cell:b")];
    let batch = must(owner.encode_for_cells(&request, &cells));
    let cloned = batch.clone();
    assert_eq!(batch.cell_ids(), cells.as_slice());
    for cell in &cells {
        let features = batch
            .features_for_cell(cell)
            .unwrap_or_else(|| panic!("missing accepted cell: {cell}"));
        assert_eq!(features, &[11, 12, 13, 14]);
        assert!(std::ptr::eq(features, batch.feature_vector_q24()));
        assert!(std::ptr::eq(
            cloned
                .features_for_cell(cell)
                .unwrap_or_else(|| panic!("missing cloned cell: {cell}")),
            features
        ));
    }
    for absent in ["cell:0", "cell:aa", "cell:zz"] {
        assert_eq!(batch.features_for_cell(&id(absent)), None);
    }
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[test]
fn first_repeated_input_and_request_error_precedence_are_preserved() {
    let (mut owner, calls) = owner();
    let request = shared_encoder_request();
    let cases = [
        (vec!["cell:z", "cell:a", "cell:z", "cell:a"], "cell:z"),
        (vec!["cell:z", "cell:z", "cell:a", "cell:a"], "cell:z"),
        (
            vec!["cell:z", "cell:b", "cell:a", "cell:b", "cell:z", "cell:a"],
            "cell:b",
        ),
        (
            vec!["cell:a", "cell:z", "cell:z", "cell:a", "cell:z"],
            "cell:z",
        ),
    ];
    for (raw_ids, first_repeated) in cases {
        let cells = raw_ids.into_iter().map(id).collect::<Vec<_>>();
        assert_eq!(
            owner.encode_for_cells(&request, &cells),
            Err(SharedEncoderError::DuplicateCellId(
                first_repeated.to_owned()
            ))
        );
    }
    let mut wrong_generation = request.clone();
    wrong_generation.generation =
        Generation::new(request.generation.get() + 1).unwrap_or_else(|error| panic!("{error:?}"));
    assert_eq!(
        owner.encode_for_cells(&wrong_generation, &[id("cell:a"), id("cell:a")]),
        Err(SharedEncoderError::GenerationMismatch)
    );
    assert_eq!(
        owner.encode_for_cells(&request, &[]),
        Err(SharedEncoderError::EmptyCells)
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}

#[test]
fn maximum_cell_batch_is_shared_once_and_overflow_precedes_duplicates() {
    let (mut owner, calls) = owner();
    let request = shared_encoder_request();
    let mut cells = (0..MAX_SHARED_ENCODER_CELLS_V1)
        .rev()
        .map(|index| id(&format!("cell:{index:04}")))
        .collect::<Vec<_>>();
    let batch = must(owner.encode_for_cells(&request, &cells));
    assert_eq!(batch.cell_ids(), cells.as_slice());
    for cell in &cells {
        let features = batch
            .features_for_cell(cell)
            .unwrap_or_else(|| panic!("missing maximum-batch cell: {cell}"));
        assert!(std::ptr::eq(features, batch.feature_vector_q24()));
    }
    assert_eq!(batch.features_for_cell(&id("cell:outside")), None);
    assert_eq!(calls.load(Ordering::SeqCst), 1);

    cells.push(cells[0].clone());
    assert_eq!(
        owner.encode_for_cells(&request, &cells),
        Err(SharedEncoderError::CellLimitExceeded(cells.len()))
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[test]
fn owned_cell_slices_release_the_complete_feature_allocation() {
    let width = MAX_SHARED_ENCODER_FEATURES_V1;
    let request = shared_encoder_request();
    let cell = id("cell:local-slices");
    let mut owner = must(SharedEncoderOwnerV1::new(
        request.encoder_digest,
        request.generation,
        FakeDriver {
            calls: Arc::new(AtomicUsize::new(0)),
            output_features: (0..width).map(|i| i as i64).collect(),
        },
    ));
    let batch = must(owner.encode_for_cells(&request, &[cell.clone(), id("cell:other")]));
    let complete_features = Arc::downgrade(&batch.shared_feature_vector_q24());
    let mut weights = vec![0; width * 3];
    weights[..width].fill(1 << 24);
    let bias = vec![0, 0, 1];
    let digest = canonical_cell_head_digest_v1(
        &cell,
        request.generation,
        request.encoder_digest,
        width,
        /*action_width*/ 1,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ 0,
    );
    let head = must(CellHeadV1::new(
        cell,
        request.generation,
        request.encoder_digest,
        digest,
        width,
        /*action_width*/ 1,
        weights,
        bias,
        /*abstain_threshold_q24*/ 0,
    ));
    let expected = head.evaluate(&batch).map_err(Into::into);
    let plan = head.merge_plan();
    let context = must(plan.merge_context(&batch));
    let workers = [0..1, 1..2048, 2048..width].map(|columns| {
        let shard = must(head.column_shard(columns.clone()));
        let slice = must(shard.feature_slice(&batch));
        assert_eq!(slice.columns(), columns);
        assert_eq!(slice.features_q24(), &batch.feature_vector_q24()[columns]);
        (shard, slice)
    });
    drop(head);
    drop(batch);
    drop(owner);
    assert!(complete_features.upgrade().is_none());
    drop(complete_features);
    let parts: Vec<_> = workers
        .iter()
        .rev()
        .map(|(shard, slice)| must(shard.evaluate_feature_slice(slice)))
        .collect();
    assert_eq!(plan.merge_with_context(&context, &parts), expected);
}
