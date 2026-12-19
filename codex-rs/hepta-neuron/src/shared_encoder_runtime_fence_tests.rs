use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use pretty_assertions::assert_eq;

#[derive(Clone, Copy)]
enum Fault {
    None,
    Request,
    Generation,
    Encoder,
    Width,
}

struct ProbeDriver {
    artifact_digest: Digest32,
    fault: Fault,
    last_request: Option<SharedEncoderRequestV1>,
}

impl SharedEncoderDriver for ProbeDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.last_request = Some(request.clone());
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

fn setup(fault: Fault) -> (SharedEncoderOwnerV1<ProbeDriver>, SharedEncoderRequestV1) {
    let definition = definition();
    let owner = checked(SharedEncoderOwnerV1::from_runtime_config(
        &definition.runtime,
        ProbeDriver {
            artifact_digest: definition.runtime.encoder_digest,
            fault,
            last_request: None,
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
    (owner, request)
}

#[test]
fn runtime_feature_identity_preserves_request_and_generation_through_driver() {
    let (mut owner, request) = setup(Fault::None);
    let driver_request = SharedEncoderRequestV1 {
        encoder_digest: owner.driver.artifact_digest,
        ..request.clone()
    };
    let cells = [id("cell:runtime-a"), id("cell:runtime-b")];
    let batch = checked(owner.encode_for_cells(&request, &cells));
    assert_eq!(owner.driver.last_request, Some(driver_request));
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
        let (mut owner, request) = setup(fault);
        assert_eq!(
            owner.encode_for_cells(&request, &[id("cell:runtime-a"), id("cell:runtime-b")]),
            Err(expected)
        );
    }
}
