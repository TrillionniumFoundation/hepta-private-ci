//! Signed owner/socket/SQLite integration; the Encoder is an explicit fixture.
//! No learned backend, external model, user cohort or teacher distribution here.

use super::*;
use crate::AgentdObjectiveReplayInputV1;
use crate::AgentdObservedObjectiveInputV1;
use crate::ObjectiveInputFeatureErrorV1;
use crate::ObjectiveSemanticEncodeRequestV1;
use crate::ObjectiveSemanticEncoderProfileV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use std::assert_eq;
use std::sync::Mutex;

#[path = "objective_input_episode_tests.rs"]
mod episode;

#[path = "objective_input_json_features_tests.rs"]
mod json_features;

#[path = "objective_input_decision_tests.rs"]
mod decision;

struct FeatureFixture {
    _fixture: Fixture,
    store: CognitiveStore,
    access: CognitiveAccess,
    source: SharedExperienceUseV1,
    replay: AgentdObjectiveReplayInputV1,
    observed: AgentdObservedObjectiveInputV1,
    cancellation: CancellationToken,
    task: tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
}

impl FeatureFixture {
    async fn new(extra_predicates: usize) -> Self {
        let fixture = Fixture::with_profile(ServingProfile::Development).await;
        let identity = fixture.state.identity();
        let capture = Arc::new(
            AgentdObjectiveInputOwnerV1::new(
                identity.agent_id.clone(),
                1,
                ObjectiveInputCapacityV1 {
                    maximum_records: 1,
                    maximum_objective_bytes: 1_048_576,
                },
            )
            .unwrap(),
        );
        let mut profile: serde_json::Value = serde_json::from_slice(&profile_json()).unwrap();
        let mut input = request(&fixture, 1, &["read"]);
        let mut source: serde_json::Value =
            serde_json::from_str(&input.body.source_envelope_json).unwrap();
        for index in 0..extra_predicates {
            let key = format!("feature.predicate.{index}");
            profile["predicates"].as_array_mut().unwrap().push(json!({
                "sourcePredicateId": key, "expectedUnit": "micros",
                "axis": format!("feature.axis.{}.{index}", "x".repeat(96)),
            }));
            source["structuredIntent"]["successPredicates"]
                .as_array_mut()
                .unwrap()
                .push(json!({
                    "predicateId": key, "unit": "micros", "comparator": "lte", "boundQ32": 5000,
                    "evidenceSourceId": "observer.clock", "terminal": false,
                }));
        }
        let parsed = decode_source_envelope_json_v1(&serde_json::to_vec(&source).unwrap()).unwrap();
        source["intentDigest"] = json!(
            canonical_objective_intent_digest_v1(&parsed)
                .unwrap()
                .to_string()
        );
        input.body.source_envelope_json = serde_json::to_string(&source).unwrap();
        sign_request(&fixture, &mut input);
        let (client, cancellation, task) = attach_with_profile(
            &fixture,
            Arc::clone(&capture),
            serde_json::to_vec(&profile).unwrap(),
        )
        .await;
        client.objective_start(input).await.unwrap();
        let observed = capture.get(&id("run.capture.1")).unwrap().unwrap();
        let store = CognitiveStore::open(&identity.layout).await.unwrap();
        let access = CognitiveAccess::agent_private(identity.agent_id.clone());
        let saved = observed
            .save_for_replay(&store, &access, now_seconds())
            .await
            .unwrap();
        let source = grant(&store, &access, saved.memory(), purpose()).await;
        let replay = saved
            .admit_replay(&store, &consumer(), source.policy_id(), &purpose())
            .await
            .unwrap();
        Self {
            _fixture: fixture,
            store,
            access,
            source,
            replay,
            observed,
            cancellation,
            task,
        }
    }

    fn request(&self) -> ObjectiveSemanticEncodeRequestV1 {
        ObjectiveSemanticEncodeRequestV1 {
            request_id: id("encode:objective:1"),
            observation_digest: self.observed.observation_digest(),
            source_authority_epoch: self.observed.record().snapshot.authority_epoch,
            source_generation: self.observed.record().snapshot.generation,
        }
    }

    async fn finish(self) {
        self.cancellation.cancel();
        self.task.await.unwrap().unwrap();
    }
}

fn encoder_profile() -> ObjectiveSemanticEncoderProfileV1 {
    ObjectiveSemanticEncoderProfileV1 {
        encoder_digest: digest("explicit-fixture-encoder"),
        encoder_generation: Generation::new(7).unwrap(),
        output_width: 2,
        parameter_scope: "objective-input.research".into(),
        ordered_cell_ids: vec![id("cell:first"), id("cell:second")],
    }
}

struct FixtureEncoder {
    seen: Arc<Mutex<Vec<SharedEncoderRequestV1>>>,
    output_width: usize,
    during_forward: Option<Box<dyn FnOnce() + Send>>,
}

impl SharedEncoderDriver for FixtureEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.seen.lock().unwrap().push(request.clone());
        if let Some(change_source) = self.during_forward.take() {
            change_source();
        }
        let features = request.input_features_q24[..self.output_width].to_vec();
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&features),
            feature_vector_q24: features,
        })
    }
}

fn fixture_encoder(
    profile: &ObjectiveSemanticEncoderProfileV1,
) -> SharedEncoderOwnerV1<FixtureEncoder> {
    SharedEncoderOwnerV1::new(
        profile.encoder_digest,
        profile.encoder_generation,
        FixtureEncoder {
            seen: Arc::new(Mutex::new(Vec::new())),
            output_width: profile.output_width,
            during_forward: None,
        },
    )
    .unwrap()
}

#[tokio::test]
async fn objective_semantic_features_use_exact_captured_body_and_bind_each_invocation() {
    let fixture = FeatureFixture::new(0).await;
    let profile = encoder_profile();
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
    let request = fixture.request();
    let first = fixture
        .replay
        .encode_semantic_body_for_cells(&fixture.store, request.clone(), &profile, &mut encoder)
        .await
        .unwrap();
    let expected_input: Vec<i64> = fixture
        .observed
        .record()
        .objective_semantic_bytes
        .iter()
        .map(|value| i64::from(*value) << 16)
        .collect();
    assert_eq!(
        seen.lock().unwrap().as_slice(),
        &[SharedEncoderRequestV1 {
            request_id: request.request_id.clone(),
            generation: profile.encoder_generation,
            encoder_digest: profile.encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&expected_input),
            input_features_q24: expected_input.clone(),
        }]
    );
    let features = first.read_features(&fixture.store, &profile).await.unwrap();
    assert_eq!(features.feature_vector_q24(), &expected_input[..2]);
    assert_eq!(features.cell_ids(), profile.ordered_cell_ids.as_slice());
    assert_eq!(
        first.objective_digest(),
        fixture.observed.record().snapshot.objective_digest
    );
    assert_eq!(
        first.source_authority_epoch(),
        request.source_authority_epoch
    );
    assert_eq!(first.source_generation(), request.source_generation);
    assert_eq!(first.run_id(), &fixture.observed.record().snapshot.run_id);
    assert_eq!(first.authority(), AuthorityPosture::DENY_ALL);
    let mut retry_input = request;
    retry_input.request_id = id("encode:objective:2");
    let second = fixture
        .replay
        .encode_semantic_body_for_cells(&fixture.store, retry_input, &profile, &mut encoder)
        .await
        .unwrap();
    assert_ne!(first.witness_digest(), second.witness_digest());
    assert_eq!(first.input_digest(), second.input_digest());
    assert_eq!(first.feature_digest(), second.feature_digest());
    assert_eq!(seen.lock().unwrap().len(), 2);
    let mut changed_profile = profile.clone();
    changed_profile.ordered_cell_ids.reverse();
    assert!(
        first
            .read_features(&fixture.store, &changed_profile)
            .await
            .is_err()
    );
    fixture
        .store
        .revoke_shared_experience(&fixture.access, &fixture.source)
        .await
        .unwrap();
    assert!(first.read_features(&fixture.store, &profile).await.is_err());
    assert!(
        fixture
            .replay
            .encode_semantic_body_for_cells(
                &fixture.store,
                fixture.request(),
                &profile,
                &mut encoder
            )
            .await
            .is_err()
    );
    assert_eq!(seen.lock().unwrap().len(), 2);
    fixture.finish().await;
}

#[tokio::test]
async fn objective_semantic_features_refuse_wrong_source_epoch_scope_and_owner_before_forward() {
    let fixture = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let mut encoder = fixture_encoder(&profile);
    for field in [
        "epoch",
        "generation",
        "observation",
        "scope",
        "encoder",
        "encoder-generation",
        "duplicate-cell",
    ] {
        let mut request = fixture.request();
        let mut changed = profile.clone();
        match field {
            "epoch" => request.source_authority_epoch += 1,
            "generation" => request.source_generation += 1,
            "observation" => request.observation_digest = digest("different-observation"),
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
                .encode_semantic_body_for_cells(&fixture.store, request, &changed, &mut encoder)
                .await
                .is_err(),
            "{field}"
        );
    }
    assert!(encoder.into_driver().seen.lock().unwrap().is_empty());
    fixture.finish().await;
}

#[tokio::test]
async fn objective_semantic_features_refuse_oversize_owner_body_without_truncating() {
    let fixture = FeatureFixture::new(24).await;
    assert!(fixture.observed.record().objective_semantic_bytes.len() > 4096);
    let profile = encoder_profile();
    let mut encoder = fixture_encoder(&profile);
    assert!(matches!(
        fixture
            .replay
            .encode_semantic_body_for_cells(
                &fixture.store,
                fixture.request(),
                &profile,
                &mut encoder
            )
            .await,
        Err(ObjectiveInputFeatureErrorV1::InputBound)
    ));
    assert!(encoder.into_driver().seen.lock().unwrap().is_empty());
    fixture.finish().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_semantic_features_refuse_revocation_during_completed_forward() {
    let fixture = FeatureFixture::new(0).await;
    let profile = encoder_profile();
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
            .encode_semantic_body_for_cells(
                &fixture.store,
                fixture.request(),
                &profile,
                &mut encoder
            )
            .await,
        Err(ObjectiveInputFeatureErrorV1::SourceAfterEncoding(_))
    ));
    assert_eq!(seen.lock().unwrap().len(), 1);
    fixture.finish().await;
}

#[tokio::test]
async fn objective_semantic_features_refuse_actual_output_shape_drift() {
    let fixture = FeatureFixture::new(0).await;
    let profile = encoder_profile();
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
            .encode_semantic_body_for_cells(
                &fixture.store,
                fixture.request(),
                &profile,
                &mut encoder
            )
            .await,
        Err(ObjectiveInputFeatureErrorV1::OutputWidth)
    ));
    assert_eq!(seen.lock().unwrap().len(), 1);
    fixture.finish().await;
}
