use super::*;
use pretty_assertions::assert_eq;

fn must<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("zero Head fixture: {error:?}"),
    }
}
fn identity() -> TaskFeatureIdentityV1 {
    TaskFeatureIdentityV1 {
        encoder_sha256: Digest32::of_bytes(b"synthetic-encoder").to_string(),
        checkpoint_revision: "a".repeat(40),
        preprocess_sha256: Digest32::of_bytes(b"synthetic-preprocess").to_string(),
        generation: 1,
        scope_id: "synthetic-zero-head-test".into(),
        purpose: "qualification".into(),
        revocation_epoch: 0,
    }
}
#[test]
fn deterministic_zero_artifact_roundtrips_original_loader_and_forward() {
    let first = must(CapturedTaskHeadInitialArtifactV1::zero_v1(&identity()));
    let second = must(CapturedTaskHeadInitialArtifactV1::zero_v1(&identity()));
    assert_eq!(first.descriptor_bytes(), second.descriptor_bytes());
    assert_eq!(first.manifest_bytes(), second.manifest_bytes());
    assert_eq!(first.weights_le(), second.weights_le());
    assert_eq!(first.weights_le().len(), CAPTURED_TASK_HEAD_WEIGHT_BYTES_V1);
    assert!(first.weights_le().iter().all(|value| *value == 0));
    let head = must(first.load());
    assert_eq!(head.feature_identity(), &identity());
    let prediction = must(head.predict(&vec![0.0; 2049], &identity(), 3));
    assert_eq!(prediction.task_logits, vec![0.0, 0.0]);
    assert_eq!(prediction.task_probabilities, vec![0.5, 0.5]);
    let manifest: serde_json::Value = must(serde_json::from_slice(first.manifest_bytes()));
    assert_eq!(
        manifest["source_head_manifest_sha256"],
        first.descriptor_digest().to_string()
    );
    assert_eq!(
        manifest["source_head_weights_sha256"],
        first.weights_digest().to_string()
    );
    assert_eq!(manifest["mode"], "SHADOW_ONLY");
    assert_eq!(manifest["authority"], "DENY_ALL");
}
#[test]
fn initializer_does_not_relabel_an_invalid_feature_identity() {
    let mut value = identity();
    value.encoder_sha256 = "invalid".into();
    assert!(CapturedTaskHeadInitialArtifactV1::zero_v1(&value).is_err());
}
