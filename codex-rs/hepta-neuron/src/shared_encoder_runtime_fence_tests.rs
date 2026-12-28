use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use pretty_assertions::assert_eq;
use std::sync::Mutex;

#[derive(Clone, Copy)]
enum Fault {
    None,
    Request,
    Generation,
    Encoder,
    Width,
}

type RecordedDriverRequest = Arc<Mutex<Option<SharedEncoderRequestV1>>>;

struct ProbeDriver {
    artifact_digest: Digest32,
    fault: Fault,
    last_request: RecordedDriverRequest,
}

impl SharedEncoderDriver for ProbeDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        *self.last_request.lock().expect("driver observation") = Some(request.clone());
        if request.encoder_digest != self.artifact_digest {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let mut values = request.input_features_q24.clone();
        if matches!(self.fault, Fault::Width) {
            values.pop();
        }
        let mut output = SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: self.artifact_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&values),
            feature_vector_q24: values,
        };
        match self.fault {
            Fault::Request => output.request_id = id("different-driver-request"),
            Fault::Generation => {
                output.generation = checked(Generation::new(request.generation.get() + 1));
            }
            Fault::Encoder => output.encoder_digest = Digest32::of_bytes(b"different-artifact"),
            Fault::None | Fault::Width => {}
        }
        Ok(output)
    }
}

fn setup(
    fault: Fault,
) -> (
    SharedEncoderOwnerV1<ProbeDriver>,
    SharedEncoderRequestV1,
    RecordedDriverRequest,
) {
    let definition = definition();
    let last_request = Arc::new(Mutex::new(None));
    let owner = checked(SharedEncoderOwnerV1::from_runtime_config(
        &definition.runtime,
        ProbeDriver {
            artifact_digest: definition.runtime.encoder_digest,
            fault,
            last_request: Arc::clone(&last_request),
        },
    ));
    assert_ne!(owner.encoder_digest(), definition.runtime.encoder_digest);
    let values = vec![1 << 24, 2 << 24];
    let request = SharedEncoderRequestV1 {
        request_id: id("runtime-composition-request"),
        generation: owner.generation(),
        encoder_digest: owner.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(&values),
        input_features_q24: values,
    };
    (owner, request, last_request)
}

#[test]
fn runtime_feature_identity_preserves_request_and_generation_through_driver() {
    let (mut owner, request, last_request) = setup(Fault::None);
    let driver_request = SharedEncoderRequestV1 {
        encoder_digest: definition().runtime.encoder_digest,
        ..request.clone()
    };
    let cells = [id("cell:runtime-a"), id("cell:runtime-b")];
    let batch = checked(owner.encode_for_cells(&request, &cells));
    assert_eq!(
        *last_request.lock().expect("actual driver request"),
        Some(driver_request),
    );
    assert_eq!(batch.request_id(), &request.request_id);
    assert_eq!(batch.generation(), request.generation);
    assert_eq!(batch.encoder_digest(), request.encoder_digest);
    assert_eq!(batch.feature_vector_q24(), request.input_features_q24);
    assert_eq!(batch.cell_ids(), cells);
}

#[test]
fn runtime_feature_identity_rejects_misbound_driver_outputs_before_sharing() {
    for (fault, expected) in [
        (Fault::Request, SharedEncoderError::RequestBindingMismatch),
        (Fault::Generation, SharedEncoderError::GenerationMismatch),
        (Fault::Encoder, SharedEncoderError::EncoderBindingMismatch),
        (
            Fault::Width,
            SharedEncoderError::OutputWidthMismatch {
                expected: 2,
                actual: 1,
            },
        ),
    ] {
        let (mut owner, request, _last_request) = setup(fault);
        assert_eq!(
            owner.encode_for_cells(&request, &[id("cell:runtime-a"), id("cell:runtime-b")]),
            Err(expected)
        );
    }
}

#[test]
fn runtime_feature_context_rejects_changed_coordinates_before_driver_execution() {
    let original = definition();
    let (owner, request, _last_request) = setup(Fault::None);
    assert_eq!(
        owner.encoder_digest(),
        checked(canonical_shared_encoder_space_digest_v1(&original.runtime)),
    );
    for field in [
        "tokenizer",
        "preprocessor",
        "normalization",
        "quantization",
        "feature_width",
    ] {
        let mut changed = original.clone();
        match field {
            "tokenizer" => {
                changed.runtime.tokenizer_digest = Digest32::of_bytes(b"other-tokenizer");
            }
            "preprocessor" => {
                changed.runtime.preprocessor_digest = Digest32::of_bytes(b"other-preprocessor");
            }
            "normalization" => {
                changed.native.normalization_digest = Digest32::of_bytes(b"other-normalization");
                changed.runtime.normalization_digest = changed.native.normalization_digest;
                changed.runtime.native_config_digest = checked(changed.native.digest());
            }
            "quantization" => {
                changed.runtime.quantization_digest = Digest32::of_bytes(b"other-quantization");
            }
            "feature_width" => {
                changed.runtime.input_feature_dimension = 1;
            }
            _ => unreachable!(),
        }
        assert_eq!(
            changed.runtime.encoder_digest,
            original.runtime.encoder_digest,
        );
        assert_eq!(changed.runtime.generation, original.runtime.generation);
        let last_request = Arc::new(Mutex::new(None));
        let mut changed_owner = checked(SharedEncoderOwnerV1::from_runtime_config(
            &changed.runtime,
            ProbeDriver {
                artifact_digest: changed.runtime.encoder_digest,
                fault: Fault::None,
                last_request: Arc::clone(&last_request),
            },
        ));
        assert_ne!(changed_owner.encoder_digest(), owner.encoder_digest());
        assert_eq!(
            changed_owner.encode_for_cells(&request, &[id("cell:runtime-a")]),
            Err(SharedEncoderError::EncoderBindingMismatch),
        );
        assert!(last_request.lock().expect("no driver dispatch").is_none());
    }
}

#[test]
fn runtime_feature_context_accepts_distinct_private_cell_state() {
    let original = definition();
    let (_, request, _last_request) = setup(Fault::None);
    let mut changed = original.clone();
    changed.cell_id = id("other-runtime-cell");
    changed.runtime.config_id = id("other-runtime-config");
    changed.runtime.model_id = id("other-runtime-model");
    changed.runtime.model_manifest_digest = Digest32::of_bytes(b"other-manifest");
    changed.runtime.weights_digest = Digest32::of_bytes(b"other-private-weights");
    changed.runtime.head_digest = Digest32::of_bytes(b"other-private-head");
    changed.native.model_digest = changed.runtime.head_digest;
    changed.native.activity_decay_q24 = 1 << 23;
    changed.runtime.native_config_digest = checked(changed.native.digest());
    changed.runtime.calibration.calibration_artifact_digest =
        Digest32::of_bytes(b"other-private-calibration");
    checked(original.semantic_digest());
    checked(changed.semantic_digest());
    let last_request = Arc::new(Mutex::new(None));
    let mut owner = checked(SharedEncoderOwnerV1::from_runtime_config(
        &changed.runtime,
        ProbeDriver {
            artifact_digest: changed.runtime.encoder_digest,
            fault: Fault::None,
            last_request: Arc::clone(&last_request),
        },
    ));
    assert_eq!(owner.encoder_digest(), request.encoder_digest);
    let cells = [id("cell:runtime-a"), id("cell:runtime-b")];
    let batch = checked(owner.encode_for_cells(&request, &cells));
    let expected_driver_request = SharedEncoderRequestV1 {
        encoder_digest: original.runtime.encoder_digest,
        ..request.clone()
    };
    assert_eq!(
        *last_request.lock().expect("actual driver request"),
        Some(expected_driver_request),
    );
    assert_eq!(batch.encoder_digest(), request.encoder_digest);
    assert_eq!(batch.generation(), request.generation);
    assert_eq!(batch.feature_vector_q24(), request.input_features_q24);
    assert_eq!(batch.cell_ids(), cells);
    let first: &[i64] = checked(
        batch
            .features_for_cell(&cells[0])
            .ok_or("missing first cell"),
    );
    let second: &[i64] = checked(
        batch
            .features_for_cell(&cells[1])
            .ok_or("missing second cell"),
    );
    assert!(std::ptr::eq(first, second));
}
