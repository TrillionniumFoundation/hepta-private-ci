use crate::CellHeadError;
use crate::CellHeadPartitionErrorV1;
use crate::CellHeadV1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

enum Coordinates {
    Original,
    Swapped,
}

struct CoordinateDriver {
    encoder: Digest32,
    coordinates: Coordinates,
}

impl SharedEncoderDriver for CoordinateDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        if request.encoder_digest != self.encoder {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let mut values = request.input_features_q24.clone();
        if matches!(self.coordinates, Coordinates::Swapped) {
            values.swap(/*a*/ 0, /*b*/ 1);
        }
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: self.encoder,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&values),
            feature_vector_q24: values,
        })
    }
}

fn head(owner: &SharedEncoderOwnerV1<CoordinateDriver>, name: &str, scale: i64) -> CellHeadV1 {
    let cell = id(name);
    let weights = vec![scale, 0, 0, 0, 0, 0];
    let bias = vec![0, 0, 0];
    let digest = canonical_cell_head_digest_v1(
        &cell,
        owner.generation(),
        owner.encoder_digest(),
        /*input_width*/ 2,
        /*action_width*/ 1,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ 0,
    );
    checked(CellHeadV1::new(
        cell,
        owner.generation(),
        owner.encoder_digest(),
        digest,
        /*input_width*/ 2,
        /*action_width*/ 1,
        weights,
        bias,
        /*abstain_threshold_q24*/ 0,
    ))
}

fn request(owner: &SharedEncoderOwnerV1<CoordinateDriver>) -> SharedEncoderRequestV1 {
    let input = vec![Q, 2 * Q];
    SharedEncoderRequestV1 {
        request_id: id("feature-space-probe"),
        generation: owner.generation(),
        encoder_digest: owner.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(&input),
        input_features_q24: input,
    }
}

#[test]
fn runtime_feature_context_must_reject_same_shape_coordinate_aliases() {
    let original = definition();
    checked(original.semantic_digest());
    let mut owner = checked(SharedEncoderOwnerV1::from_runtime_config(
        &original.runtime,
        CoordinateDriver {
            encoder: original.runtime.encoder_digest,
            coordinates: Coordinates::Original,
        },
    ));
    let trained_head = head(&owner, "trained-head", Q);
    let original_request = request(&owner);
    let original_batch = checked(owner.encode_for_cells(
        &original_request,
        std::slice::from_ref(trained_head.cell_id()),
    ));
    assert_eq!(
        checked(trained_head.evaluate(&original_batch))
            .action_logits_q24
            .as_ref(),
        &[Q]
    );
    let mut outcomes = Vec::new();
    let mut partition_outcomes = Vec::new();
    for field in ["tokenizer", "preprocessor", "normalization", "quantization"] {
        let mut changed = original.clone();
        match field {
            "tokenizer" => changed.runtime.tokenizer_digest = d("different-tokenizer"),
            "preprocessor" => changed.runtime.preprocessor_digest = d("coordinate-swap"),
            "normalization" => {
                changed.native.normalization_digest = d("different-normalizer");
                changed.runtime.normalization_digest = changed.native.normalization_digest;
                changed.runtime.native_config_digest = checked(changed.native.digest());
            }
            "quantization" => changed.runtime.quantization_digest = d("different-quantization"),
            _ => unreachable!(),
        }
        checked(changed.semantic_digest());
        assert_eq!(
            changed.runtime.encoder_digest,
            original.runtime.encoder_digest
        );
        assert_eq!(changed.runtime.generation, original.runtime.generation);
        assert_eq!(
            changed.runtime.input_feature_dimension,
            original.runtime.input_feature_dimension
        );
        let mut other_owner = checked(SharedEncoderOwnerV1::from_runtime_config(
            &changed.runtime,
            CoordinateDriver {
                encoder: changed.runtime.encoder_digest,
                coordinates: Coordinates::Swapped,
            },
        ));
        let other_request = request(&other_owner);
        let other_batch = checked(
            other_owner
                .encode_for_cells(&other_request, std::slice::from_ref(trained_head.cell_id())),
        );
        assert_eq!(other_batch.feature_vector_q24(), &[2 * Q, Q]);
        outcomes.push((
            field,
            trained_head
                .evaluate(&other_batch)
                .map(|output| output.action_logits_q24.to_vec()),
        ));
        partition_outcomes.push((
            field,
            trained_head.evaluate_partitioned_local_v1(&other_batch, /*partitions*/ 2),
        ));
    }
    assert_eq!(
        outcomes,
        ["tokenizer", "preprocessor", "normalization", "quantization"]
            .into_iter()
            .map(|field| (field, Err(CellHeadError::EncoderBindingMismatch)))
            .collect::<Vec<_>>()
    );
    assert_eq!(
        partition_outcomes,
        ["tokenizer", "preprocessor", "normalization", "quantization"]
            .into_iter()
            .map(|field| (
                field,
                Err(CellHeadPartitionErrorV1::Head(
                    CellHeadError::EncoderBindingMismatch,
                )),
            ))
            .collect::<Vec<_>>()
    );
}

#[test]
fn equivalent_feature_context_shares_across_distinct_cell_dynamics() {
    let first = definition();
    let mut second = first.clone();
    second.cell_id = id("other-cell");
    second.runtime.config_id = id("other-config");
    second.runtime.model_id = id("other-model");
    second.runtime.model_manifest_digest = d("other-model-manifest");
    second.runtime.weights_digest = d("other-private-weights");
    second.runtime.head_digest = d("other-private-head");
    second.native.model_digest = second.runtime.head_digest;
    second.native.activity_decay_q24 = Q / 2;
    second.runtime.native_config_digest = checked(second.native.digest());
    second.runtime.calibration.calibration_artifact_digest = d("other-calibration");
    checked(first.semantic_digest());
    checked(second.semantic_digest());
    let mut first_owner = checked(SharedEncoderOwnerV1::from_runtime_config(
        &first.runtime,
        CoordinateDriver {
            encoder: first.runtime.encoder_digest,
            coordinates: Coordinates::Original,
        },
    ));
    let second_owner = checked(SharedEncoderOwnerV1::from_runtime_config(
        &second.runtime,
        CoordinateDriver {
            encoder: second.runtime.encoder_digest,
            coordinates: Coordinates::Original,
        },
    ));
    assert_eq!(first_owner.encoder_digest(), second_owner.encoder_digest());
    let first_head = head(&first_owner, "first-head", Q);
    let second_head = head(&second_owner, "second-head", 2 * Q);
    let input = request(&first_owner);
    let batch = checked(first_owner.encode_for_cells(
        &input,
        &[first_head.cell_id().clone(), second_head.cell_id().clone()],
    ));
    let first_features = checked(
        batch
            .features_for_cell(first_head.cell_id())
            .ok_or("missing"),
    );
    let second_features = checked(
        batch
            .features_for_cell(second_head.cell_id())
            .ok_or("missing"),
    );
    assert!(std::ptr::eq(first_features, second_features));
    assert_eq!(
        checked(first_head.evaluate(&batch))
            .action_logits_q24
            .as_ref(),
        &[Q]
    );
    assert_eq!(
        checked(second_head.evaluate(&batch))
            .action_logits_q24
            .as_ref(),
        &[2 * Q]
    );
}

#[derive(Clone, Copy)]
enum ChangedRuntimeOutput {
    Request,
    Generation,
    Width,
}

struct ChangedRuntimeDriver {
    inner: CoordinateDriver,
    changed: ChangedRuntimeOutput,
}

impl SharedEncoderDriver for ChangedRuntimeDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        let mut output = self.inner.encode(request)?;
        match self.changed {
            ChangedRuntimeOutput::Request => output.request_id = id("another-invocation"),
            ChangedRuntimeOutput::Generation => {
                output.generation = checked(Generation::new(/*value*/ 2))
            }
            ChangedRuntimeOutput::Width => {
                output.feature_vector_q24.pop();
                output.feature_digest =
                    canonical_shared_encoder_feature_digest_v1(&output.feature_vector_q24);
            }
        }
        Ok(output)
    }
}

#[test]
fn runtime_feature_context_retains_request_generation_and_exact_width_binding() {
    for (changed, expected) in [
        (
            ChangedRuntimeOutput::Request,
            SharedEncoderError::RequestBindingMismatch,
        ),
        (
            ChangedRuntimeOutput::Generation,
            SharedEncoderError::GenerationMismatch,
        ),
        (
            ChangedRuntimeOutput::Width,
            SharedEncoderError::OutputWidthMismatch {
                expected: 2,
                actual: 1,
            },
        ),
    ] {
        let config = definition().runtime;
        let mut owner = checked(SharedEncoderOwnerV1::from_runtime_config(
            &config,
            ChangedRuntimeDriver {
                inner: CoordinateDriver {
                    encoder: config.encoder_digest,
                    coordinates: Coordinates::Original,
                },
                changed,
            },
        ));
        let input = vec![Q, 2 * Q];
        let request = SharedEncoderRequestV1 {
            request_id: id("bound-invocation"),
            generation: config.generation,
            encoder_digest: owner.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_features_q24: input,
        };
        assert_eq!(
            owner.encode_for_cells(&request, &[id("bound-cell")]),
            Err(expected),
        );
    }
}
