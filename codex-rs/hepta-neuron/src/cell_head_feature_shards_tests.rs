use pretty_assertions::assert_eq;

use super::super::tests::batch;
use super::super::tests::head;
use super::super::tests::must;
use super::*;

#[test]
fn exported_feature_slices_reject_other_columns_and_heads() {
    let original = head(
        /*width*/ 4,
        /*actions*/ 1,
        vec![0; 12],
        vec![0; 3],
    );
    let other = head(
        /*width*/ 4,
        /*actions*/ 1,
        vec![1; 12],
        vec![0; 3],
    );
    let batch = batch(
        &original,
        "request:slices",
        /*input*/ 1,
        vec![1, 2, 3, 4],
    );
    let left = must(original.column_shard(0..2));
    let right_slice = must(must(original.column_shard(2..4)).feature_slice(&batch));
    let other_slice = must(must(other.column_shard(0..2)).feature_slice(&batch));
    let plan = original.merge_plan();
    let other_context = must(other.merge_plan().merge_context(&batch));
    drop(original);
    drop(other);
    drop(batch);
    assert_eq!(
        left.evaluate_feature_slice(&right_slice),
        Err(CellHeadPartialErrorV1::InvalidRange)
    );
    assert_eq!(
        left.evaluate_feature_slice(&other_slice),
        Err(CellHeadPartialErrorV1::BindingMismatch)
    );
    assert_eq!(
        plan.merge_with_context(&other_context, &[]),
        Err(CellHeadPartialErrorV1::BindingMismatch)
    );
}

#[test]
fn retained_merge_context_rejects_other_requests_inputs_and_features() {
    let head = head(/*width*/ 2, /*actions*/ 1, vec![0; 6], vec![0; 3]);
    let original = batch(&head, "request:context", /*input*/ 1, vec![1, 2]);
    let plan = head.merge_plan();
    let context = must(plan.merge_context(&original));
    let shard = must(head.column_shard(0..2));
    let slice = must(shard.feature_slice(&original));
    let other_contexts = [
        batch(&head, "request:other", /*input*/ 1, vec![1, 2]),
        batch(&head, "request:context", /*input*/ 2, vec![1, 2]),
        batch(&head, "request:context", /*input*/ 1, vec![1, 3]),
    ]
    .map(|batch| must(plan.merge_context(&batch)));
    let expected = head.evaluate(&original).map_err(Into::into);
    drop(head);
    drop(original);
    let part = must(shard.evaluate_feature_slice(&slice));
    assert_eq!(
        plan.merge_with_context(&context, std::slice::from_ref(&part)),
        expected
    );
    for other in other_contexts {
        assert_eq!(
            plan.merge_with_context(&other, std::slice::from_ref(&part)),
            Err(CellHeadPartialErrorV1::BindingMismatch)
        );
    }
}
