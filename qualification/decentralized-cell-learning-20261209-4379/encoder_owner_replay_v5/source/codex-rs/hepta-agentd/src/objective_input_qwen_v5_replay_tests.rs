//! Closed, test-only replay of one recorded CPU forward. No request other than
//! the original fixture is eligible. This driver never calls a model or tool.

use super::*;
use codex_hepta_neuron::SharedEncoderError;

#[path = "objective_input_qwen_v5_data.rs"]
mod recorded;

fn recorded_request() -> SharedEncoderRequestV1 {
    let decoded = decode_objective_function_v1(recorded::BODY).unwrap();
    assert_eq!(decoded.canonical_bytes(), recorded::BODY);
    assert_eq!(decoded.protocol_digest().to_string(), recorded::BODY_SHA256);
    let values: Vec<i64> = recorded::BODY
        .iter()
        .map(|byte| i64::from(*byte) << 16)
        .collect();
    assert_eq!(
        canonical_shared_encoder_input_digest_v1(&values).to_string(),
        recorded::INPUT
    );
    SharedEncoderRequestV1 {
        request_id: id(recorded::REQUEST),
        generation: Generation::new(5).unwrap(),
        encoder_digest: recorded::ENCODER.parse().unwrap(),
        input_digest: recorded::INPUT.parse().unwrap(),
        input_features_q24: values,
    }
}

struct RecordedQwenV5 {
    accepted: usize,
}

impl SharedEncoderDriver for RecordedQwenV5 {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        if self.accepted != 0 || request != &recorded_request() {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let features = recorded::FEATURES.to_vec();
        let feature_digest = canonical_shared_encoder_feature_digest_v1(&features);
        if feature_digest.to_string() != recorded::FEATURE {
            return Err(SharedEncoderDriverError::Rejected);
        }
        self.accepted += 1;
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest,
            feature_vector_q24: features,
        })
    }
}

fn owner() -> SharedEncoderOwnerV1<RecordedQwenV5> {
    let request = recorded_request();
    SharedEncoderOwnerV1::new(
        request.encoder_digest,
        request.generation,
        RecordedQwenV5 { accepted: 0 },
    )
    .unwrap()
}

#[test]
fn objective_qwen_v5_one_recorded_vector_shared_by_two_cells() {
    let request = recorded_request();
    let cells = [id("v5.first"), id("v5.second")];
    let mut encoder = owner();
    let batch = encoder.encode_for_cells(&request, &cells).unwrap();
    assert_eq!(batch.feature_vector_q24(), recorded::FEATURES.as_slice());
    assert_eq!(batch.feature_digest().to_string(), recorded::FEATURE);
    assert_eq!(batch.input_digest(), request.input_digest);
    assert_eq!(batch.encoder_digest(), request.encoder_digest);
    assert_eq!(batch.generation(), request.generation);
    assert_eq!(batch.request_id(), &request.request_id);
    assert_eq!(batch.cell_ids(), &cells);
    let first = batch.features_for_cell(&cells[0]).unwrap();
    let second = batch.features_for_cell(&cells[1]).unwrap();
    assert!(std::ptr::eq(first, second));
    assert!(batch.features_for_cell(&id("v5.other")).is_none());
    assert!(matches!(
        encoder.encode_for_cells(&request, &cells),
        Err(SharedEncoderError::Driver(
            SharedEncoderDriverError::Rejected
        ))
    ));
    assert_eq!(encoder.into_driver().accepted, 1);
}

#[test]
fn objective_qwen_v5_refuses_rehashed_body_or_new_request_identity() {
    let mut encoder = owner();
    let cells = [id("v5.first")];
    for change in ["rehash", "request", "encoder", "generation"] {
        let mut request = recorded_request();
        match change {
            "rehash" => {
                let body = std::str::from_utf8(recorded::BODY)
                    .unwrap()
                    .replace("fixture.clock", "fixture.other");
                decode_objective_function_v1(body.as_bytes()).unwrap();
                assert_ne!(body.as_bytes(), recorded::BODY);
                request.input_features_q24 = body.bytes().map(|v| i64::from(v) << 16).collect();
                request.input_digest =
                    canonical_shared_encoder_input_digest_v1(&request.input_features_q24);
            }
            "request" => request.request_id = id("v5.another-request"),
            "encoder" => request.encoder_digest = digest("v5.other-model"),
            _ => request.generation = Generation::new(6).unwrap(),
        }
        let refusal = encoder.encode_for_cells(&request, &cells).unwrap_err();
        match change {
            "generation" => assert_eq!(refusal, SharedEncoderError::GenerationMismatch),
            "encoder" => assert_eq!(refusal, SharedEncoderError::EncoderBindingMismatch),
            _ => assert_eq!(
                refusal,
                SharedEncoderError::Driver(SharedEncoderDriverError::Rejected)
            ),
        }
    }
    assert_eq!(encoder.into_driver().accepted, 0);
}

#[tokio::test]
async fn objective_qwen_v5_refuses_distinct_authorized_authbus_fixture() {
    // Only the repository's fixed synthetic capture. No caller-supplied text,
    // stored user data, signing material or live provider is accepted here.
    let fixture = FeatureFixture::new(0).await;
    let observed = fixture
        .replay
        .read_observation(&fixture.store)
        .await
        .unwrap();
    let record = observed.record();
    assert_eq!(record.snapshot.run_id, id("run.capture.1"));
    let body = &record.objective_function_v1_bytes;
    let decoded = decode_objective_function_v1(body).unwrap();
    assert_eq!(
        decoded.protocol_digest(),
        record.objective_function_v1_digest
    );
    assert_eq!(decoded.canonical_bytes(), body);
    assert_ne!(body.as_slice(), recorded::BODY);
    assert!(body.len() <= 4096);
    let mut profile = json_profile();
    let mut encoder = owner();
    profile.encoder_generation = encoder.generation();
    profile.encoder_digest = encoder.encoder_digest();
    profile.output_width = 1024;
    let mut request = json_request(&fixture);
    request.request_id = id(recorded::REQUEST);
    assert!(matches!(
        fixture
            .replay
            .encode_json_body_for_cells(&fixture.store, request, &profile, &mut encoder)
            .await,
        Err(ObjectiveJsonFeatureErrorV1::Encoder(
            SharedEncoderError::Driver(SharedEncoderDriverError::Rejected)
        ))
    ));
    assert_eq!(encoder.into_driver().accepted, 0);
    let current = fixture
        .replay
        .read_observation(&fixture.store)
        .await
        .unwrap();
    assert_eq!(current.observation_digest(), observed.observation_digest());
    let receipt = json!({
        "profile": "fixed-repository-authbus-fixture-only",
        "protocol_digest": decoded.protocol_digest().to_string(),
        "semantic_digest": record.snapshot.objective_digest.to_string(),
        "observation_digest": observed.observation_digest().to_string(),
        "binding_digest": fixture.replay.binding_digest().to_string(),
        "body": std::str::from_utf8(body).unwrap(),
    });
    println!("QWEN_FIXED_AUTHBUS_INPUT={receipt}");
    fixture.finish().await;
}
