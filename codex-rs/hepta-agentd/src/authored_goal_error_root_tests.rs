use super::*;
use crate::SemanticEncoderIdentityV1;
use std::collections::BTreeMap;

fn basis() -> Result<FrozenSoftwareFeatureBasisV1> {
    let d = Digest32::of_bytes(b"authored protocol fixture; no actual model").to_string();
    FrozenSoftwareFeatureBasisV1::new(SemanticEncoderIdentityV1 {
        model_repository: "unit/explicit-authored-protocol".into(), model_revision: "a".repeat(40),
        weight_files: BTreeMap::from([("model.safetensors".into(), d.clone())]),
        tokenizer_sha256: d.clone(), prompt_template_sha256: d.clone(), hidden_layer: -1,
        normalization: "none; final prompt token float32; no train/test shared whitening".into(), backend_sha256: d,
    }, Digest32::of_bytes(b"unit base dependency"))
}

#[test]
fn full_authored_root_recovery_rejects_rehashed_data_parameters_and_unknown_origins() -> Result<()> {
    let root = AuthoredGoalErrorRootV1::initialize(basis()?)?;
    assert_eq!(AuthoredGoalErrorRootV1::from_original_bytes(root.payload(), root.digest())?, root);
    // Each mutation supplies a matching new hash: the authored law, not only
    // a transport checksum, must reject every old-statistic/nonzero parameter.
    let start = root.payload.len() - (3 * WIDTH + 1) * 8;
    for offset in [0, WIDTH * 8, 2 * WIDTH * 8, 3 * WIDTH * 8] {
        for number in [1.0_f64, -0.0_f64, f64::NAN] {
            let mut bytes = root.payload.clone();
            bytes[start + offset..start + offset + 8].copy_from_slice(&number.to_le_bytes());
            assert!(AuthoredGoalErrorRootV1::from_original_bytes(&bytes, Digest32::of_bytes(&bytes)).is_err());
        }
    }
    let mut wrong_basis: serde_json::Value = serde_json::from_slice(root.basis.original_bytes())?;
    wrong_basis["calibration"] = serde_json::json!({"kind":"legacy-fit"});
    let bytes = serde_json::to_vec(&wrong_basis)?;
    assert!(FrozenSoftwareFeatureBasisV1::from_original_bytes(&bytes, Digest32::of_bytes(&bytes)).is_err());
    assert!(AuthoredGoalErrorRootV1::from_original_bytes(br#"{"schema":"hepta.software-pred-checkpoint.v1"}"#, Digest32::of_bytes(br#"{"schema":"hepta.software-pred-checkpoint.v1"}"#)).is_err());
    let mut input = vec![1.25_f32; WIDTH];
    input[0] = -0.5;
    assert_eq!(root.estimate_goal_error(&input)?, 0.5);
    input[0] = f32::INFINITY;
    assert!(root.estimate_goal_error(&input).is_err());
    Ok(())
}

#[test]
fn root_manifest_binds_external_basis_and_does_not_forge_training_or_legacy_profile() -> Result<()> {
    let root = AuthoredGoalErrorRootV1::initialize(basis()?)?;
    let manifest = root.manifest(AuthoredGoalErrorRootPinsV1 {
        artifact_id: StableId::new("unit-authored-root")?, objective_class_digest: Digest32::of_bytes(b"unit objective"),
        runtime_tuple_digest: Digest32::of_bytes(b"unit runtime"), device_profile_digest: Digest32::of_bytes(b"unit device"),
        producer_id: StableId::new("unit-authored-owner")?,
    }, /*created_at*/ 1, /*expires_at*/ 60)?;
    assert_eq!((manifest.provenance_mode,manifest.source_dataset_digests,manifest.predecessor_ids),
        (ProvenanceModeV1::DatasetIndependent,vec![],vec![]));
    assert_eq!(manifest.bytes_digest,root.digest());
    assert!(manifest.lineage_digests.contains(&root.basis.digest()));
    assert_ne!(manifest.schema_profile_digest,Digest32::of_bytes(b"hepta.observed-goal-error.research-artifact.signed-f32-f64.v1"));
    Ok(())
}
