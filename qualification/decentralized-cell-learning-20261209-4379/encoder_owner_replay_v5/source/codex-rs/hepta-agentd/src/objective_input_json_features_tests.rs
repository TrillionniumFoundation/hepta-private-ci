//! Existing authenticated owner fixture with a deliberately untrained Encoder.

use super::*;
use crate::ObjectiveJsonEncodeRequestV1;
use crate::ObjectiveJsonEncoderProfileV1;
use crate::ObjectiveJsonFeatureErrorV1;
use crate::objective_json_byte_profile_digest_v1;
use crate::objective_semantic_byte_profile_digest_v1;
use codex_hepta_objective::decode_objective_function_v1;

fn json_profile() -> ObjectiveJsonEncoderProfileV1 {
    let original = encoder_profile();
    ObjectiveJsonEncoderProfileV1 {
        encoder_digest: original.encoder_digest,
        encoder_generation: original.encoder_generation,
        output_width: original.output_width,
        parameter_scope: original.parameter_scope,
        ordered_cell_ids: original.ordered_cell_ids,
    }
}

fn json_request(fixture: &FeatureFixture) -> ObjectiveJsonEncodeRequestV1 {
    let original = fixture.request();
    ObjectiveJsonEncodeRequestV1 {
        request_id: original.request_id,
        observation_digest: original.observation_digest,
        source_authority_epoch: original.source_authority_epoch,
        source_generation: original.source_generation,
    }
}

#[tokio::test]
async fn objective_json_features_use_exact_canonical_owner_body_and_current_source() {
    let fixture = FeatureFixture::new(0).await;
    let profile = json_profile();
    let seen = Arc::new(Mutex::new(Vec::new()));
    let mut encoder = SharedEncoderOwnerV1::new(
        profile.encoder_digest,
        profile.encoder_generation,
        FixtureEncoder {
            seen: Arc::clone(&seen),
            output_width: 2,
            during_forward: None,
        },
    )
    .unwrap();
    let request = json_request(&fixture);
    let witness = fixture
        .replay
        .encode_json_body_for_cells(&fixture.store, request.clone(), &profile, &mut encoder)
        .await
        .unwrap();
    let record = fixture.observed.record();
    let decoded = decode_objective_function_v1(&record.objective_function_v1_bytes).unwrap();
    let expected: Vec<i64> = decoded
        .canonical_bytes()
        .iter()
        .map(|value| i64::from(*value) << 16)
        .collect();
    assert_eq!(
        seen.lock().unwrap().as_slice(),
        &[SharedEncoderRequestV1 {
            request_id: request.request_id.clone(),
            generation: profile.encoder_generation,
            encoder_digest: profile.encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&expected),
            input_features_q24: expected.clone(),
        }]
    );
    assert_ne!(
        record.objective_function_v1_bytes,
        record.objective_semantic_bytes
    );
    assert_ne!(
        objective_json_byte_profile_digest_v1(),
        objective_semantic_byte_profile_digest_v1()
    );
    assert_ne!(
        profile.digest().unwrap(),
        encoder_profile().digest().unwrap()
    );
    assert_eq!(witness.protocol_digest(), decoded.protocol_digest());
    assert_eq!(witness.objective_digest(), record.snapshot.objective_digest);
    assert_eq!(
        witness.observation_digest(),
        fixture.observed.observation_digest()
    );
    assert_eq!(witness.run_id(), &record.snapshot.run_id);
    assert_eq!(
        witness.source_authority_epoch(),
        request.source_authority_epoch
    );
    assert_eq!(witness.source_generation(), request.source_generation);
    assert_eq!(
        witness.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let features = witness
        .read_features(&fixture.store, &profile)
        .await
        .unwrap();
    assert_eq!(features.feature_vector_q24(), &expected[..2]);
    assert_eq!(features.cell_ids(), profile.ordered_cell_ids.as_slice());
    let mut second_request = request;
    second_request.request_id = id("encode:json:second");
    let second = fixture
        .replay
        .encode_json_body_for_cells(&fixture.store, second_request, &profile, &mut encoder)
        .await
        .unwrap();
    assert_eq!(witness.input_digest(), second.input_digest());
    assert_eq!(witness.feature_digest(), second.feature_digest());
    assert_ne!(witness.request_id(), second.request_id());
    assert_ne!(witness.witness_digest(), second.witness_digest());
    let mut wrong = profile.clone();
    wrong.parameter_scope = "different-model".into();
    assert!(witness.read_features(&fixture.store, &wrong).await.is_err());
    fixture
        .store
        .revoke_shared_experience(&fixture.access, &fixture.source)
        .await
        .unwrap();
    assert!(
        witness
            .read_features(&fixture.store, &profile)
            .await
            .is_err()
    );
    assert!(
        fixture
            .replay
            .encode_json_body_for_cells(
                &fixture.store,
                json_request(&fixture),
                &profile,
                &mut encoder,
            )
            .await
            .is_err()
    );
    assert_eq!(seen.lock().unwrap().len(), 2);
    fixture.finish().await;
}

#[tokio::test]
async fn objective_json_features_refuse_wrong_source_and_owner_before_forward() {
    let fixture = FeatureFixture::new(0).await;
    let profile = json_profile();
    let seen = Arc::new(Mutex::new(Vec::new()));
    let mut encoder = SharedEncoderOwnerV1::new(
        profile.encoder_digest,
        profile.encoder_generation,
        FixtureEncoder {
            seen: Arc::clone(&seen),
            output_width: 2,
            during_forward: None,
        },
    )
    .unwrap();
    for field in [
        "epoch",
        "generation",
        "observation",
        "scope",
        "encoder",
        "encoder-generation",
        "duplicate-cell",
    ] {
        let mut request = json_request(&fixture);
        let mut changed = profile.clone();
        match field {
            "epoch" => request.source_authority_epoch += 1,
            "generation" => request.source_generation += 1,
            "observation" => request.observation_digest = digest("other-json-observation"),
            "scope" => changed.parameter_scope = "other-model".into(),
            "encoder" => changed.encoder_digest = digest("other-encoder"),
            "encoder-generation" => changed.encoder_generation = Generation::new(8).unwrap(),
            "duplicate-cell" => changed
                .ordered_cell_ids
                .push(changed.ordered_cell_ids[0].clone()),
            _ => unreachable!(),
        }
        assert!(
            fixture
                .replay
                .encode_json_body_for_cells(&fixture.store, request, &changed, &mut encoder,)
                .await
                .is_err(),
            "{field}"
        );
    }
    assert!(seen.lock().unwrap().is_empty());
    fixture.finish().await;
}

#[tokio::test]
async fn objective_json_features_refuse_oversized_captured_json_without_truncation() {
    let fixture = FeatureFixture::new(24).await;
    assert!(fixture.observed.record().objective_function_v1_bytes.len() > 4096);
    let profile = json_profile();
    let seen = Arc::new(Mutex::new(Vec::new()));
    let mut encoder = SharedEncoderOwnerV1::new(
        profile.encoder_digest,
        profile.encoder_generation,
        FixtureEncoder {
            seen: Arc::clone(&seen),
            output_width: 2,
            during_forward: None,
        },
    )
    .unwrap();
    assert!(matches!(
        fixture
            .replay
            .encode_json_body_for_cells(
                &fixture.store,
                json_request(&fixture),
                &profile,
                &mut encoder,
            )
            .await,
        Err(ObjectiveJsonFeatureErrorV1::InputBound)
    ));
    assert!(seen.lock().unwrap().is_empty());
    fixture.finish().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_json_features_refuse_revocation_during_completed_forward() {
    let fixture = FeatureFixture::new(0).await;
    let profile = json_profile();
    let store = fixture.store.clone();
    let access = fixture.access.clone();
    let source = fixture.source.clone();
    let seen = Arc::new(Mutex::new(Vec::new()));
    let mut encoder = SharedEncoderOwnerV1::new(
        profile.encoder_digest,
        profile.encoder_generation,
        FixtureEncoder {
            seen: Arc::clone(&seen),
            output_width: 2,
            during_forward: Some(Box::new(move || {
                tokio::task::block_in_place(|| {
                    tokio::runtime::Handle::current().block_on(async {
                        store
                            .revoke_shared_experience(&access, &source)
                            .await
                            .unwrap();
                    })
                });
            })),
        },
    )
    .unwrap();
    assert!(matches!(
        fixture
            .replay
            .encode_json_body_for_cells(
                &fixture.store,
                json_request(&fixture),
                &profile,
                &mut encoder,
            )
            .await,
        Err(ObjectiveJsonFeatureErrorV1::SourceAfterEncoding(_))
    ));
    assert_eq!(seen.lock().unwrap().len(), 1);
    fixture.finish().await;
}

#[tokio::test]
async fn objective_json_features_refuse_actual_output_shape_drift() {
    let fixture = FeatureFixture::new(0).await;
    let profile = json_profile();
    let seen = Arc::new(Mutex::new(Vec::new()));
    let mut encoder = SharedEncoderOwnerV1::new(
        profile.encoder_digest,
        profile.encoder_generation,
        FixtureEncoder {
            seen: Arc::clone(&seen),
            output_width: 3,
            during_forward: None,
        },
    )
    .unwrap();
    assert!(matches!(
        fixture
            .replay
            .encode_json_body_for_cells(
                &fixture.store,
                json_request(&fixture),
                &profile,
                &mut encoder,
            )
            .await,
        Err(ObjectiveJsonFeatureErrorV1::OutputWidth)
    ));
    assert_eq!(seen.lock().unwrap().len(), 1);
    fixture.finish().await;
}

#[path = "objective_input_qwen_v5_replay_tests.rs"]
mod qwen_v5;
