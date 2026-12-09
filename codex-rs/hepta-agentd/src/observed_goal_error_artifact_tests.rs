//! Import/manifest corruption fixtures; these do not execute an encoder or fit.

use super::artifact_payload::FrozenObservedGoalErrorArtifactV1;
use super::artifact_payload::ObservedGoalErrorArtifactProfileV1;
use super::math_tests;
use crate::SemanticPredictionResultV1;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;

fn fixture() -> SemanticPredictionResultV1<FrozenObservedGoalErrorArtifactV1> {
    let (original, model) = math_tests::original();
    let mut value: Value = serde_json::from_slice(&original)?;
    let metadata = Digest32::of_bytes(b"explicit-mechanism-fixture-not-real-training");
    value["source_plan_sha256"] = json!(metadata.to_string());
    value["heads"][0]["training_data_sha256"] = json!(metadata.to_string());
    let original = serde_json::to_vec(&value)?;
    FrozenObservedGoalErrorArtifactV1::from_frozen_readout(
        &original,
        Digest32::of_bytes(&original),
        model.original_readout()?,
    )
}

#[test]
fn research_payload_restores_exact_bytes_and_rejects_changed_frames()
-> SemanticPredictionResultV1<()> {
    let value = fixture()?;
    let restored = FrozenObservedGoalErrorArtifactV1::decode(value.payload())?;
    assert_eq!(restored.payload(), value.payload());
    assert_eq!(restored.model, value.model);
    let mut changed = value.payload().to_vec();
    let last = changed.len() - 1;
    changed[last] ^= 1;
    assert!(FrozenObservedGoalErrorArtifactV1::decode(&changed).is_err());
    assert!(FrozenObservedGoalErrorArtifactV1::decode(&changed[..last]).is_err());
    let mut trailing = value.payload().to_vec();
    trailing.push(/*value*/ 0);
    assert!(FrozenObservedGoalErrorArtifactV1::decode(&trailing).is_err());
    Ok(())
}

#[test]
fn research_manifest_binds_target_schema_dataset_and_numerical_lineage()
-> SemanticPredictionResultV1<()> {
    let artifact = fixture()?;
    let metadata = Digest32::of_bytes(b"explicit-publication-profile-fixture");
    let now = 50;
    let manifest = artifact.manifest(ObservedGoalErrorArtifactProfileV1 {
        artifact_id: StableId::new("research-model")?,
        producer_id: StableId::new("research-producer")?,
        training_code_digest: metadata,
        runtime_tuple_digest: metadata,
        device_profile_digest: metadata,
        created_at: now,
        expires_at: 100,
    })?;
    artifact.require_manifest(&manifest, now)?;
    let foreign = Digest32::of_bytes(b"other-semantics-or-training-data");
    for index in 0..6 {
        let mut changed = manifest.manifest.clone();
        match index {
            0 => changed.objective_class_digest = foreign,
            1 => changed.schema_profile_digest = foreign,
            2 => changed.source_dataset_digests = vec![foreign],
            3 => changed.normalization_digest = foreign,
            4 => changed.compatibility_digest = foreign,
            5 => changed.lineage_digests = vec![foreign],
            _ => unreachable!(),
        }
        let changed = validate_artifact_manifest_v2(changed, now)?;
        assert!(artifact.require_manifest(&changed, now).is_err());
    }
    let expired = 101;
    assert!(artifact.require_manifest(&manifest, expired).is_err());
    Ok(())
}

#[test]
fn research_import_requires_original_training_metadata() -> SemanticPredictionResultV1<()> {
    let (original, model) = math_tests::original();
    assert!(
        FrozenObservedGoalErrorArtifactV1::from_frozen_readout(
            &original,
            Digest32::of_bytes(&original),
            model.original_readout()?,
        )
        .is_err()
    );
    Ok(())
}
