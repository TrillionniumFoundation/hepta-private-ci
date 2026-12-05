use super::*;

use pretty_assertions::assert_eq;

use crate::CompatibleModelIndexV1;
use crate::LightweightHeadV1;
use crate::RetiredIdRegistryV1;

const Q24: i64 = 1 << 24;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("model ID")
}

fn generation() -> Generation {
    Generation::new(1).expect("generation")
}

fn encoder() -> Digest32 {
    Digest32::of_bytes(b"weighted.encoder")
}

fn head() -> LightweightHeadV1 {
    LightweightHeadV1 {
        head_digest: Digest32::of_bytes(b"opaque.head.label"),
        feature_width: 2,
        output_width: 2,
        weights_q24: vec![vec![Q24 / 2, Q24], vec![Q24, -Q24 / 2]],
        bias_q24: vec![Q24 / 4, -Q24 / 8],
    }
}

fn backend(head: LightweightHeadV1) -> ReferenceBackendBatchV1 {
    let mut models = CompatibleModelIndexV1::new();
    models
        .register(id("model"), generation(), encoder(), head)
        .expect("model");
    ReferenceBackendBatchV1::try_new(models, RetiredIdRegistryV1::new()).expect("backend")
}

#[test]
fn bound_batch_computes_non_identity_weights_and_nonzero_biases() {
    let backend = backend(head());
    let binding = backend.bind_weighted_model(&id("model")).expect("binding");
    let outputs = backend
        .execute_bound_q24(
            encoder(),
            generation(),
            &[Q24 / 2, -Q24 / 4],
            &[binding.clone(), binding.clone()],
        )
        .expect("weighted batch");
    let observed = outputs
        .into_iter()
        .map(|v| (v.binding, v.output_q24))
        .collect::<Vec<_>>();
    assert_eq!(
        observed,
        vec![
            (binding.clone(), vec![Q24 / 4, Q24 / 2]),
            (binding, vec![Q24 / 4, Q24 / 2])
        ]
    );
}

#[test]
fn bound_batch_preserves_signed_truncation_instead_of_ties_even() {
    let mut head = head();
    head.feature_width = 1;
    head.output_width = 1;
    head.weights_q24 = vec![vec![Q24 / 2]];
    head.bias_q24 = vec![0];
    let backend = backend(head);
    let binding = backend.bind_weighted_model(&id("model")).expect("binding");
    for (input, expected) in [(-3, -1), (3, 1)] {
        let outputs = backend
            .execute_bound_q24(
                encoder(),
                generation(),
                &[input],
                std::slice::from_ref(&binding),
            )
            .expect("signed fractional arithmetic");
        assert_eq!(outputs[0].output_q24, vec![expected]);
    }
}

#[test]
fn changed_weights_or_biases_under_the_same_opaque_label_reject_old_bindings() {
    let original = backend(head());
    let binding = original.bind_weighted_model(&id("model")).expect("binding");
    let mut changed_weight = head();
    changed_weight.weights_q24[0][1] += 1;
    let mut changed_bias = head();
    changed_bias.bias_q24[1] += 1;
    for changed in [changed_weight, changed_bias] {
        let replacement = backend(changed);
        let replacement_binding = replacement
            .bind_weighted_model(&id("model"))
            .expect("binding");
        assert_ne!(
            replacement_binding.content_digest(),
            binding.content_digest()
        );
        assert_eq!(
            replacement.execute_bound_q24(
                encoder(),
                generation(),
                &[Q24 / 2, -Q24 / 4],
                &[replacement_binding, binding.clone()],
            ),
            Err(DataPlaneError::InvalidHead)
        );
    }
}

#[test]
fn bound_batch_rejects_encoder_generation_shape_and_range_drift() {
    let backend = backend(head());
    let binding = backend.bind_weighted_model(&id("model")).expect("binding");
    let selections = std::slice::from_ref(&binding);
    assert_eq!(
        backend.execute_bound_q24(
            Digest32::of_bytes(b"other.encoder"),
            generation(),
            &[1, 2],
            selections
        ),
        Err(DataPlaneError::ModelGenerationMismatch)
    );
    assert_eq!(
        backend.execute_bound_q24(
            encoder(),
            Generation::new(2).expect("generation"),
            &[1, 2],
            selections
        ),
        Err(DataPlaneError::ModelGenerationMismatch)
    );
    for (features, expected) in [
        (Vec::new(), DataPlaneError::InvalidFeatures),
        (vec![1], DataPlaneError::FeatureWidthMismatch),
        (vec![0; 513], DataPlaneError::WireDimensionMismatch),
        (vec![8 * Q24 + 1, 0], DataPlaneError::InvalidFeatures),
    ] {
        assert_eq!(
            backend.execute_bound_q24(encoder(), generation(), &features, selections),
            Err(expected)
        );
    }
    assert_eq!(
        backend.execute_bound_q24(encoder(), generation(), &[1, 2], &[]),
        Err(DataPlaneError::InvalidBatchSize)
    );
    assert_eq!(
        backend.bind_weighted_model(&id("missing")),
        Err(DataPlaneError::ModelNotFound)
    );
}

#[test]
fn bound_batch_keeps_retired_ids_and_missing_rollover_targets_closed() {
    let mut models = CompatibleModelIndexV1::new();
    models
        .register(id("old"), generation(), encoder(), head())
        .expect("old model");
    let next = Generation::new(2).expect("next generation");
    models
        .register(id("new"), next, encoder(), head())
        .expect("replacement");
    let before = ReferenceBackendBatchV1::try_new(models.clone(), RetiredIdRegistryV1::new())
        .expect("before");
    let old = before.bind_weighted_model(&id("old")).expect("old binding");
    let active = before
        .bind_weighted_model(&id("new"))
        .expect("active binding");
    let mut retired = RetiredIdRegistryV1::new();
    retired
        .retire(id("old"), generation(), id("new"), next)
        .expect("retirement");
    let after = ReferenceBackendBatchV1::try_new(models, retired).expect("validated rollover");
    assert_eq!(
        after.bind_weighted_model(&id("old")),
        Err(DataPlaneError::ModelRetired)
    );
    assert_eq!(
        after.execute_bound_q24(encoder(), next, &[Q24 / 2, -Q24 / 4], &[active, old]),
        Err(DataPlaneError::ModelRetired)
    );
    let mut invalid = RetiredIdRegistryV1::new();
    invalid
        .retire(id("old"), generation(), id("absent.replacement"), next)
        .expect("record");
    let backend = ReferenceBackendBatchV1::new(CompatibleModelIndexV1::new(), invalid);
    assert_eq!(
        backend.bind_weighted_model(&id("old")),
        Err(DataPlaneError::InvalidRollover)
    );
}

#[test]
fn bound_batch_checks_the_entire_selection_before_any_arithmetic() {
    let mut overrange = head();
    overrange.weights_q24[0] = vec![8 * Q24, 8 * Q24];
    let first = backend(overrange);
    let binding = first.bind_weighted_model(&id("model")).expect("binding");
    let mut different = head();
    different.bias_q24[0] += 1;
    let other = backend(different)
        .bind_weighted_model(&id("model"))
        .expect("other binding");
    // The first selected kernel would fail output range; invalid content at
    // the end must be rejected by batch validation before that kernel executes.
    assert_eq!(
        first.execute_bound_q24(
            encoder(),
            generation(),
            &[8 * Q24, 8 * Q24],
            &[binding.clone(), other]
        ),
        Err(DataPlaneError::InvalidHead)
    );
    assert_eq!(
        first.execute_bound_q24(encoder(), generation(), &[8 * Q24, 8 * Q24], &[binding]),
        Err(DataPlaneError::OutputOutOfRange)
    );
}
