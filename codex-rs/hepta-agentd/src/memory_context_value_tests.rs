//! Qualification data only: exercise the actual Bellman codec, pinned artifact
//! reader and signed CURRENT verifier. The samples below certify no production
//! calibration accuracy and do not activate a production selector.

use std::fs::File;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularOperatorPlanV1;
use codex_hepta_bellman_operator::TabularOperatorSampleV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_bellman_operator::fit_tabular_operator_strict_v2;
use codex_hepta_learning_artifacts::ArtifactEvent;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_artifacts::CreateOnlyArtifactFile;
use codex_hepta_learning_artifacts::RegistrySnapshotReceipt;
use codex_hepta_learning_artifacts::StateChange;
use codex_hepta_learning_artifacts::write_candidate_payload;
use codex_hepta_learning_artifacts::write_registry_snapshot;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::*;

fn hash(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture ID")
}

struct Fixture {
    directory: tempfile::TempDir,
    registry: ArtifactRegistry,
    receipt: RegistrySnapshotReceipt,
    candidate: Mutex<Option<RevalidatingCandidate>>,
    value: MemoryContextValueCalibrationV1,
    pin: MemoryContextValueCalibrationPinV1,
    predictions: Vec<TabularOperatorPredictionV1>,
    bytes: Vec<u8>,
}

fn fixture() -> Fixture {
    let directory = tempfile::tempdir().expect("original artifact directory");
    let sensor = id("query-bound-to-actual-fixture");
    let actions = [id("memory-a"), id("memory-b")];
    let raw = [-(1_i64 << 32), 3_i64 << 32];
    let model = fit_tabular_operator_strict_v2(TabularOperatorPlanV1 {
        artifact_id: id("raw-model"),
        producer_id: id("fixture-trainer"),
        generation: Generation::new(2).expect("generation"),
        objective_digest: hash("exact-semantic-objective"),
        dataset_digest: hash("original-model-dataset"),
        sensor_core_digest: hash("exact-memory-query-revision-encoder"),
        training_profile_digest: hash("original-table-profile"),
        minimum_samples_per_cell: 2,
        sensor_ids: vec![sensor.clone()],
        action_ids: actions.to_vec(),
        samples: actions
            .iter()
            .zip(raw)
            .enumerate()
            .flat_map(|(index, (action, raw))| {
                let sensor = sensor.clone();
                [0, 1].map(move |replicate| TabularOperatorSampleV1 {
                    sample_id: id(&format!("cell-{index}-sample-{replicate}")),
                    sensor_id: sensor.clone(),
                    action_id: action.clone(),
                    target: FixedQ32::from_raw(raw),
                    evidence_digest: hash(&format!("cell-{index}-evidence-{replicate}")),
                })
            })
            .collect(),
    })
    .expect("fit actual bounded original Bellman fixture");
    let model_bytes = encode_tabular_payload_v1(&model).expect("original codec");
    let model_pin = TabularPayloadPinV1 {
        payload_digest: Digest32::of_bytes(&model_bytes),
        artifact_digest: model.artifact_digest,
        objective_digest: model.objective_digest,
        dataset_digest: model.dataset_digest,
        sensor_core_digest: model.sensor_core_digest,
        training_profile_digest: model.training_profile_digest,
        generation: model.generation,
    };
    let loaded = LoadedTabularOperatorV1::from_pinned_payload(&model_bytes, &model_pin)
        .expect("original model loader");
    let predictions = loaded
        .predict_batch(&sensor, &actions)
        .expect("original actual predictions");
    let value = MemoryContextValueCalibrationV1 {
        artifact_id: id("independently-selected-calibration-fixture"),
        task_digest: hash("signed-intent"),
        objective_protocol_digest: hash("exact-canonical-objective-protocol"),
        model_artifact_id: model.artifact_id.clone(),
        model_pin,
        calibration_dataset_digest: hash("independent-calibration-observations"),
        value_profile_digest: hash("explicit-per-memory-bounded-benefit-fixture"),
        generation: Generation::new(4).expect("calibration generation"),
        rows: predictions
            .iter()
            .enumerate()
            .map(|(index, prediction)| MemoryContextValueCalibrationRowV1 {
                sensor_id: prediction.sensor_id.clone(),
                action_id: prediction.action_id.clone(),
                raw_value: prediction.value,
                cell_evidence_digest: prediction.cell_evidence_digest,
                expected_value: FixedQ32::from_raw(if index == 0 {
                    1_i64 << 30
                } else {
                    3_i64 << 30
                }),
                calibration_evidence_digest: hash(&format!("independent-observation-cell-{index}")),
            })
            .collect(),
    };
    let bytes = encode_memory_context_value_calibration_v1(&value).expect("candidate codec");
    let pin = MemoryContextValueCalibrationPinV1 {
        payload_digest: Digest32::of_bytes(&bytes),
        task_digest: value.task_digest,
        objective_protocol_digest: value.objective_protocol_digest,
        model_artifact_id: value.model_artifact_id.clone(),
        model_pin: value.model_pin.clone(),
        calibration_dataset_digest: value.calibration_dataset_digest,
        value_profile_digest: value.value_profile_digest,
        generation: value.generation,
    };
    let manifest = ArtifactManifest {
        artifact_id: value.artifact_id.clone(),
        kind: ArtifactKind::Parameters,
        generation: value.generation,
        predecessor_id: None,
        content_digest: pin.payload_digest,
        objective_digest: pin.model_pin.objective_digest,
        support_digest: pin.calibration_dataset_digest,
        producer_id: id("independent-calibration-fixture"),
        compatibility_digest: memory_context_value_semantics_v1(),
        encoded_size_bytes: bytes.len() as u64,
    };
    let mut registry = ArtifactRegistry::new();
    registry
        .append(ArtifactEvent::Register {
            event_id: id("register-calibration"),
            manifest: manifest.clone(),
        })
        .expect("actual registry registration");
    write_candidate_payload(
        CreateOnlyArtifactFile::create(&directory.path().join("payload")).unwrap(),
        &registry,
        &manifest.artifact_id,
        &bytes,
    )
    .expect("actual payload");
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(&directory.path().join("snapshot")).unwrap(),
        &registry,
        hash("original-registry-binding"),
    )
    .expect("actual registry snapshot");
    let candidate = load_pinned_candidate(
        File::open(directory.path().join("snapshot")).unwrap(),
        File::open(directory.path().join("payload")).unwrap(),
        PinnedCandidateSpec {
            registry_receipt: receipt,
            manifest,
        },
    )
    .expect("actual complete pinned loader");
    Fixture {
        directory,
        registry,
        receipt,
        candidate: Mutex::new(Some(RevalidatingCandidate::new(candidate))),
        value,
        pin,
        predictions,
        bytes,
    }
}

fn original_current(fixture: &Fixture) -> Result<VerifiedCurrentRegistryViewV1, String> {
    crate::cognitive_ranker::verified_fixture_current_view(
        File::open(fixture.directory.path().join("snapshot")).unwrap(),
        fixture.receipt,
        Digest32::ZERO,
    )
}

#[test]
fn explicit_calibration_preserves_raw_predictions_and_returns_original_order_without_clamping() {
    let fixture = fixture();
    let value = MemoryContextValueCalibrationV1::decode(&fixture.bytes, &fixture.pin).unwrap();
    assert_eq!(value, fixture.value);
    let before = fixture.predictions.clone();
    let reversed = vec![before[1].clone(), before[0].clone()];
    assert_eq!(
        value.values(&reversed).unwrap(),
        vec![
            FixedQ32::from_raw(3_i64 << 30),
            FixedQ32::from_raw(1_i64 << 30)
        ]
    );
    assert_eq!(fixture.predictions, before);
    assert_eq!(before[0].value.raw(), -(1_i64 << 32));
    assert_eq!(before[1].value.raw(), 3_i64 << 32);
    assert!(
        before
            .iter()
            .all(|row| row.learned && row.synthetic && row.authority == AuthorityPosture::DENY_ALL)
    );
}

#[test]
fn every_independent_task_objective_model_dataset_and_profile_pin_is_required() {
    let fixture = fixture();
    for fault in 0..13 {
        let mut pin = fixture.pin.clone();
        match fault {
            0 => pin.task_digest = hash("other-task"),
            1 => pin.objective_protocol_digest = hash("other-protocol"),
            2 => pin.model_artifact_id = id("another-model"),
            3 => pin.model_pin.payload_digest = hash("other-payload"),
            4 => pin.model_pin.artifact_digest = hash("other-model-artifact"),
            5 => pin.model_pin.objective_digest = hash("other-objective"),
            6 => pin.model_pin.dataset_digest = hash("other-dataset"),
            7 => pin.model_pin.sensor_core_digest = hash("other-encoder"),
            8 => pin.model_pin.training_profile_digest = hash("other-training"),
            9 => pin.model_pin.generation = Generation::new(3).unwrap(),
            10 => pin.calibration_dataset_digest = hash("other-calibration-data"),
            11 => pin.value_profile_digest = hash("other-value-estimand"),
            12 => pin.generation = Generation::new(5).unwrap(),
            _ => unreachable!(),
        }
        assert!(
            MemoryContextValueCalibrationV1::decode(&fixture.bytes, &pin).is_err(),
            "fault {fault}"
        );
    }
}

#[test]
fn calibration_rejects_out_of_range_unordered_duplicate_and_unevidenced_rows() {
    let fixture = fixture();
    for fault in 0..7 {
        let mut value = fixture.value.clone();
        match fault {
            0 => value.rows[0].expected_value = FixedQ32::from_raw(-1),
            1 => value.rows[0].expected_value = FixedQ32::from_raw(FixedQ32::ONE.raw() + 1),
            2 => value.rows.reverse(),
            3 => value.rows[1] = value.rows[0].clone(),
            4 => value.rows[0].cell_evidence_digest = Digest32::ZERO,
            5 => value.rows[0].calibration_evidence_digest = Digest32::ZERO,
            6 => value.rows.clear(),
            _ => unreachable!(),
        }
        assert!(
            encode_memory_context_value_calibration_v1(&value).is_err(),
            "fault {fault}"
        );
    }
    let mut wire: serde_json::Value = serde_json::from_slice(&fixture.bytes).unwrap();
    wire["caller_supplied_default"] = serde_json::json!(1);
    let bytes = serde_json::to_vec(&wire).unwrap();
    let mut pin = fixture.pin.clone();
    pin.payload_digest = Digest32::of_bytes(&bytes);
    assert!(MemoryContextValueCalibrationV1::decode(&bytes, &pin).is_err());
}

#[test]
fn unknown_or_changed_prediction_refuses_the_complete_group_without_default_values() {
    let fixture = fixture();
    for fault in 0..7 {
        let mut predictions = fixture.predictions.clone();
        match fault {
            0 => predictions[1].action_id = id("unsupported-corrected-record"),
            1 => predictions[1].sensor_id = id("another-query"),
            2 => predictions[1].value = FixedQ32::ZERO,
            3 => predictions[1].cell_evidence_digest = hash("other-cell"),
            4 => predictions[1].artifact_id = id("foreign-model"),
            5 => predictions[1].learned = false,
            6 => predictions[1].synthetic = false,
            _ => unreachable!(),
        }
        assert!(fixture.value.values(&predictions).is_err(), "fault {fault}");
    }
    assert!(fixture.value.values(&[]).is_err());
}

#[test]
fn actual_registry_revocation_closes_the_original_candidate_without_replaying_a_prior_view() {
    let mut fixture = fixture();
    let calls = AtomicUsize::new(0);
    let values = with_value_candidate(
        &fixture.candidate,
        || original_current(&fixture),
        || {
            calls.fetch_add(1, Ordering::SeqCst);
            fixture.value.values(&fixture.predictions)
        },
    )
    .unwrap();
    assert_eq!(values.len(), 2);
    let predecessor = fixture.registry.snapshot().head_digest;
    fixture
        .registry
        .append(ArtifactEvent::Revoke(StateChange {
            event_id: id("actual-revoke"),
            artifact_id: fixture.value.artifact_id.clone(),
            evaluator_id: id("independent-fixture-selector"),
            reason_digest: hash("withdraw-calibration-support"),
        }))
        .unwrap();
    let revoked = fixture.directory.path().join("revoked");
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(&revoked).unwrap(),
        &fixture.registry,
        hash("original-registry-binding"),
    )
    .unwrap();
    assert!(
        with_value_candidate(
            &fixture.candidate,
            || {
                crate::cognitive_ranker::verified_fixture_current_view(
                    File::open(&revoked).unwrap(),
                    receipt,
                    predecessor,
                )
            },
            || {
                calls.fetch_add(1, Ordering::SeqCst);
                Ok(())
            }
        )
        .is_err()
    );
    assert!(
        with_value_candidate(
            &fixture.candidate,
            || original_current(&fixture),
            || {
                calls.fetch_add(1, Ordering::SeqCst);
                Ok(())
            }
        )
        .is_err()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        std::fs::read(fixture.directory.path().join("payload")).unwrap(),
        fixture.bytes
    );
}

#[test]
fn failed_current_or_selection_read_cannot_revive_the_original_cache() {
    for selection_failed in [false, true] {
        let fixture = fixture();
        let actual = with_value_candidate(
            &fixture.candidate,
            || {
                if selection_failed {
                    original_current(&fixture)
                } else {
                    Err("original reader retired".to_string())
                }
            },
            || Err::<(), _>("current selector withdrew the exact calibration".to_string()),
        );
        assert!(actual.is_err());
        assert!(
            with_value_candidate(&fixture.candidate, || original_current(&fixture), || Ok(()))
                .is_err()
        );
    }
}

#[test]
fn dropping_the_original_registry_reader_does_not_leave_an_owned_observation_authority() {
    struct Current {
        path: std::path::PathBuf,
        receipt: RegistrySnapshotReceipt,
    }
    impl CurrentCognitiveRegistry for Current {
        fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String> {
            crate::cognitive_ranker::verified_fixture_current_view(
                File::open(&self.path).map_err(|error| error.to_string())?,
                self.receipt,
                Digest32::ZERO,
            )
        }
    }
    let fixture = fixture();
    let original: Arc<dyn CurrentCognitiveRegistry> = Arc::new(Current {
        path: fixture.directory.path().join("snapshot"),
        receipt: fixture.receipt,
    });
    let weak = Arc::downgrade(&original);
    with_value_candidate(
        &fixture.candidate,
        || {
            weak.upgrade()
                .ok_or("original reader retired".to_string())?
                .current()
        },
        || Ok(()),
    )
    .unwrap();
    drop(original);
    assert!(
        with_value_candidate(
            &fixture.candidate,
            || weak
                .upgrade()
                .ok_or("original reader retired".to_string())?
                .current(),
            || Ok(())
        )
        .is_err()
    );
}

#[test]
fn unselected_calibration_candidate_evaluates_exact_payload_without_owner_or_selection() {
    let fixture = fixture();
    let original_predictions = fixture.predictions.clone();
    let original_head = fixture.registry.snapshot().head_digest;
    let values = MemoryContextValueCalibrationV1::evaluate_candidate_bytes(
        &fixture.bytes,
        &fixture.pin,
        &fixture.predictions,
    )
    .expect("execute unselected actual Parameters payload");
    assert_eq!(
        values,
        vec![
            FixedQ32::from_raw(1_i64 << 30),
            FixedQ32::from_raw(3_i64 << 30)
        ]
    );
    assert_eq!(fixture.predictions, original_predictions);
    assert_eq!(fixture.predictions[0].value.raw(), -(1_i64 << 32));
    assert_eq!(fixture.predictions[1].value.raw(), 3_i64 << 32);
    assert_eq!(fixture.registry.snapshot().head_digest, original_head);
    assert_eq!(
        std::fs::read(fixture.directory.path().join("payload")).unwrap(),
        fixture.bytes
    );
    // No verified selector, live value owner or Context observation was created.
}

#[test]
fn unselected_calibration_candidate_rejects_wrong_pin_and_modified_payload() {
    let fixture = fixture();
    let mut wrong = fixture.pin.clone();
    wrong.payload_digest = hash("different-selected-bytes");
    assert!(
        MemoryContextValueCalibrationV1::evaluate_candidate_bytes(
            &fixture.bytes,
            &wrong,
            &fixture.predictions,
        )
        .is_err()
    );
    let mut wrong = fixture.pin.clone();
    wrong.calibration_dataset_digest = hash("different-independent-data");
    assert!(
        MemoryContextValueCalibrationV1::evaluate_candidate_bytes(
            &fixture.bytes,
            &wrong,
            &fixture.predictions,
        )
        .is_err()
    );
    let mut changed = fixture.bytes.clone();
    changed[0] ^= 1;
    assert!(
        MemoryContextValueCalibrationV1::evaluate_candidate_bytes(
            &changed,
            &fixture.pin,
            &fixture.predictions,
        )
        .is_err()
    );
}

#[test]
fn unselected_calibration_candidate_rejects_whole_unsupported_group_without_fallback() {
    let fixture = fixture();
    let mut unsupported = fixture.predictions.clone();
    unsupported[1].action_id = id("new-memory-revision-not-in-calibration");
    assert!(
        MemoryContextValueCalibrationV1::evaluate_candidate_bytes(
            &fixture.bytes,
            &fixture.pin,
            &unsupported,
        )
        .is_err()
    );
    assert!(
        MemoryContextValueCalibrationV1::evaluate_candidate_bytes(
            &fixture.bytes,
            &fixture.pin,
            &[],
        )
        .is_err()
    );
    assert_eq!(
        MemoryContextValueCalibrationV1::evaluate_candidate_bytes(
            &fixture.bytes,
            &fixture.pin,
            &fixture.predictions,
        )
        .unwrap(),
        vec![
            FixedQ32::from_raw(1_i64 << 30),
            FixedQ32::from_raw(3_i64 << 30)
        ]
    );
}
