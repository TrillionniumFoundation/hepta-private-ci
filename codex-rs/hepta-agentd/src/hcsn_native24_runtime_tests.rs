//! Isolated negative integration: no Replay grant, publication or selector is made.

use std::fs::File;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts as artifacts;
use codex_hepta_neuron::HcsnNative24CyclicProfileV1;
use codex_hepta_neuron::HcsnNative24CyclicScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::HcsnNative24LoadV1;
use crate::HcsnNative24ModelProfileV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;
use crate::intuition_policy::shared_terminal_runtime_tests::support::id;

fn unpublished_proposal(fixture: &Fixture) -> HcsnNative24LoadV1 {
    let profile = HcsnNative24ModelProfileV1::fixed_contexts();
    let bytes = fixture
        .root
        .path()
        .join("unpublished-native24-negative.bin");
    std::fs::write(&bytes, []).expect("isolated empty files");
    let generation = Generation::new(/*value*/ 1).expect("generation");
    let manifest = artifacts::LearningArtifactManifestV2 {
        artifact_id: id("native24-unpublished-negative"),
        kind: artifacts::ArtifactKind::Model,
        generation,
        provenance_mode: artifacts::ProvenanceModeV1::DatasetIndependent,
        source_dataset_digests: Vec::new(),
        lineage_digests: vec![digest("unpublished")],
        predecessor_ids: Vec::new(),
        rollback_predecessor: None,
        bytes_digest: digest("unpublished-payload"),
        encoded_size_bytes: 248,
        training_code_digest: digest("no-training-attestation"),
        runtime_tuple_digest: profile.runtime,
        device_profile_digest: profile.device,
        objective_class_digest: profile.objective,
        compatibility_digest: profile.compatibility,
        schema_profile_digest: profile.schema,
        normalization_digest: profile.normalization,
        producer_id: id("negative-proposal-only"),
        created_at: 1,
        expires_at: u64::MAX,
    };
    // Deliberately unsigned rejected input. It is never treated as an authority.
    let selection = artifacts::SignedArtifactSelectionV1 {
        selection_id: id("unsigned-negative-selection"),
        artifact_id: manifest.artifact_id.clone(),
        registry_id: id("no-selected-registry"),
        withdrawal_scope_digest: Digest32::ZERO,
        registry_head_digest: Digest32::ZERO,
        current_witness_digest: Digest32::ZERO,
        current_trust_digest: Digest32::ZERO,
        artifact_kind: manifest.kind,
        artifact_generation: generation,
        predecessor_id: None,
        content_digest: manifest.bytes_digest,
        objective_digest: profile.objective,
        support_digest: Digest32::ZERO,
        compatibility_digest: profile.compatibility,
        encoded_size_bytes: 248,
        selector_id: id("no-trusted-selector"),
        selector_credential_digest: Digest32::ZERO,
        signing_key_digest: Digest32::ZERO,
        authority_epoch: 0,
        issued_at: 1,
        expires_at: u64::MAX,
        signature: [0; 64],
    };
    HcsnNative24LoadV1 {
        scope: HcsnNative24CyclicScopeV1 {
            artifact: manifest.bytes_digest,
            profile: HcsnNative24CyclicProfileV1::FixedUpwindHostF64,
            session: digest("unpublished-session"),
            physical_source: digest("unpublished-source"),
            owner_results: [digest("unpublished-owner-0"), digest("unpublished-owner-1")],
            boundary: digest("unpublished-boundary"),
        },
        manifest,
        selection,
        policy_id: Sha256Digest::parse("11".repeat(32)).expect("unknown policy syntax"),
        snapshot: File::open(&bytes).expect("empty snapshot"),
        payload: File::open(&bytes).expect("empty payload"),
    }
}

#[tokio::test]
async fn native24_unpublished_input_is_bounded_and_missing_authority_never_returns_a_model() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let mut oversized = unpublished_proposal(&fixture);
    oversized.manifest.lineage_digests = vec![digest("unpublished"); 1025];
    assert!(matches!(
        tokio::time::timeout(
            std::time::Duration::from_millis(200),
            fixture
                .handle
                .call(Request::LoadNative24(Box::new(oversized)))
        )
        .await
        .expect("bound checked before an unstarted queue"),
        Err(Error::Binding("native24 manifest bounds"))
    ));
    fixture
        .state
        .mark_app_server_ready()
        .expect("isolated owner ready");
    let task = fixture.start();
    assert!(matches!(
        fixture
            .handle
            .call(Request::LoadNative24(Box::new(unpublished_proposal(
                &fixture
            ))))
            .await,
        Err(Error::Binding("native24 family not configured"))
    ));
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
