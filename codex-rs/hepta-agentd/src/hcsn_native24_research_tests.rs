//! Real API checks inside a new research namespace, never production adoption.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_learning_artifacts::ArtifactSelectionError;
use codex_hepta_learning_artifacts::ArtifactStorageError;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::AgentdSharedReplayHostV1;
use crate::HcsnNative24ModelErrorV1 as NativeError;
use crate::HcsnNative24ModelProfileV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;
use crate::intuition_policy::shared_terminal_runtime_tests::support::id;

#[path = "hcsn_native24_research_test_support.rs"]
mod research;

#[tokio::test]
async fn native24_research_cold_load_and_real_memory_revocation_destroy_the_resident() {
    let (mut fixture, publication) = research::prepare().await;
    fixture
        .state
        .mark_app_server_ready()
        .expect("isolated owner ready");
    let task = fixture.start();
    let model = research::load(&fixture, &publication).await;
    let Reply::Native24Prediction(output) = fixture
        .handle
        .call(Request::PredictNative24 {
            model: model.clone(),
            selection: Box::new(publication.selection.clone()),
        })
        .await
        .expect("actual typed runtime numeric use")
    else {
        panic!("expected native24 output")
    };
    println!(
        "native24 research actor: one typed prediction returned five outputs; no production adoption"
    );
    let mut selected_bytes = publication.selection.signing_bytes();
    selected_bytes.extend_from_slice(&publication.selection.signature);
    assert_eq!(
        (
            output.artifact_id,
            output.manifest_digest,
            output.scope,
            output.selection_digest,
            output.authority
        ),
        (
            publication.manifest.artifact_id.clone(),
            publication.selection.support_digest,
            publication.scope,
            Digest32::of_bytes(&selected_bytes),
            AuthorityPosture::DENY_ALL
        )
    );
    // The unchanged actual crate cold-consumer output, independently collected
    // from CI attempt 2. Keep the existing 1e-13 vector agreement threshold.
    let expected = [
        0x3fedc1496e1019fb,
        0x3fedd8fc2586832c,
        0x3fedd31b3dc289b4,
        0x3feddc6d81dc0915,
        0x3feddde4d18a4fe6,
    ];
    let squared: f64 = output
        .outputs
        .iter()
        .zip(expected)
        .map(|(row, bits)| (row.terminal - f64::from_bits(bits)).powi(/*n*/ 2))
        .sum();
    assert!(squared <= 1e-26);
    let owner_access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    fixture
        .source
        .revoke_shared_experience(&owner_access, &publication.source)
        .await
        .expect("actual research Memory revocation transaction");
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictNative24 {
                model: model.clone(),
                selection: Box::new(publication.selection.clone()),
            })
            .await,
        Err(Error::Native24(NativeError::Source(
            SharedTerminalCellError::Source(CognitiveStoreError::AccessDenied(_))
        )))
    ));
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictNative24 {
                model,
                selection: Box::new(publication.selection.clone()),
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    assert!(matches!(
        fixture
            .handle
            .call(Request::LoadNative24(Box::new(publication.proposal())))
            .await,
        Err(Error::Native24(NativeError::Source(
            SharedTerminalCellError::Source(CognitiveStoreError::AccessDenied(_))
        )))
    ));
    println!("native24 research actor: real source revocation rejected before another numeric use");
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native24_research_scope_payload_and_signed_selection_fail_closed() {
    let (mut fixture, publication) = research::prepare().await;
    // A real different-purpose grant cannot be converted by a manifest lineage.
    let source = &publication.source;
    let unrelated = fixture
        .source
        .grant_shared_experience(
            &CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone()),
            &SharedExperienceGrantV1 {
                memory_id: source.memory().id.memory_id.clone(),
                memory_revision: source.memory().id.revision,
                consumer: source.consumer().clone(),
                purpose: SharedExperiencePurposeV1::Replay {
                    parameter_scope: "native.terminal".into(),
                    artifact_consumer: fixture.identity.agent_id.clone(),
                },
                expires_at_unix_seconds: source.expires_at_unix_seconds(),
            },
            /*expected_revision*/ 0,
        )
        .await
        .expect("actual unrelated-scope research grant");
    assert!(HcsnNative24ModelProfileV1::source_use_digest(&unrelated).is_err());
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let mut wrong_scope = publication.proposal();
    wrong_scope.policy_id = unrelated.policy_id().clone();
    assert!(matches!(
        fixture
            .handle
            .call(Request::LoadNative24(Box::new(wrong_scope)))
            .await,
        Err(Error::Native24(NativeError::Source(
            SharedTerminalCellError::Source(CognitiveStoreError::AccessDenied(_))
        )))
    ));
    let mut tampered_bytes = *research::PAYLOAD;
    tampered_bytes[247] ^= 1;
    let tampered_path = fixture.root.path().join("research-native24-tampered.bin");
    std::fs::write(&tampered_path, tampered_bytes).expect("isolated rejected bytes");
    let mut tampered = publication.proposal();
    tampered.payload = File::open(tampered_path).expect("rejected payload");
    assert!(matches!(
        fixture
            .handle
            .call(Request::LoadNative24(Box::new(tampered)))
            .await,
        Err(Error::Native24(NativeError::Selection(
            ArtifactSelectionError::Load(PinnedCandidateLoadError::Storage(
                ArtifactStorageError::PayloadMismatch
            ))
        )))
    ));
    let model = research::load(&fixture, &publication).await;
    let mut corrupt_signature = publication.selection.clone();
    corrupt_signature.signature[0] ^= 1;
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictNative24 {
                model: model.clone(),
                selection: Box::new(corrupt_signature),
            })
            .await,
        Err(Error::Native24(NativeError::Selection(
            ArtifactSelectionError::InvalidSignature
        )))
    ));
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictNative24 {
                model,
                selection: Box::new(publication.selection.clone()),
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    let model = research::load(&fixture, &publication).await;
    // This is a real signature from the research selector on an expired window.
    let mut expired = publication.selection.clone();
    expired.issued_at = publication.manifest.created_at - 2;
    expired.expires_at = publication.manifest.created_at - 1;
    publication.resign(&mut expired);
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictNative24 {
                model: model.clone(),
                selection: Box::new(expired),
            })
            .await,
        Err(Error::Native24(NativeError::Selection(
            ArtifactSelectionError::SelectionContext
        )))
    ));
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictNative24 {
                model,
                selection: Box::new(publication.selection.clone()),
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    println!(
        "native24 research rejections: unrelated Replay scope, payload digest, invalid selection signature and expired signed selection; numeric prediction not reached by these paths"
    );
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native24_research_bootstrap_rejects_wrong_scope_and_workspace() {
    enum Mismatch {
        Scope,
        Workspace,
    }
    for mismatch in [Mismatch::Scope, Mismatch::Workspace] {
        let mut fixture = Fixture::new(WitnessMode::Writable).await;
        let now = crate::authbus_ingress::now_ms().expect("native time");
        let authority = research::authority(
            &fixture.root.path().join("research-rejected-bootstrap"),
            now,
        );
        let workspace = match mismatch {
            Mismatch::Scope => fixture.identity.workspace.clone(),
            Mismatch::Workspace => fixture.root.path().join("unrelated-workspace"),
        };
        let parameter_scope = match mismatch {
            Mismatch::Scope => "native.terminal",
            Mismatch::Workspace => HcsnNative24ModelProfileV1::parameter_scope(),
        };
        let replay = AgentdSharedReplayHostV1::new(
            Arc::clone(&fixture.source),
            FederationConsumerAccess::new(
                fixture.identity.agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&workspace),
            ),
            parameter_scope.into(),
            fixture.identity.agent_id.clone(),
        )
        .expect("bounded host");
        let previous = fixture.owner.take().expect("unstarted fixture owner");
        let (bootstrap, _) = SharedTerminalRuntimeBootstrapV1::new(
            fixture.identity.agent_id.clone(),
            fixture.identity.spawn_generation,
            previous.replay,
            Arc::clone(&fixture.learning),
            authority.owner,
            /*capacity*/ 1,
        )
        .expect("public bootstrap");
        let configured = bootstrap.with_native24_family(replay, authority.verifier);
        match mismatch {
            Mismatch::Scope => assert!(matches!(
                configured,
                Err(Error::Cell(SharedTerminalCellError::Binding(
                    "Replay parameter scope"
                )))
            )),
            Mismatch::Workspace => assert!(
                configured
                    .expect("scope alone is valid")
                    .require_identity(&fixture.identity)
                    .is_err()
            ),
        }
    }
}
