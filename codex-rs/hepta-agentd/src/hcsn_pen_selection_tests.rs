//! Synthetic test credentials, real existing actor/registry/Memory and frozen model.
use super::Fixture;
use super::WitnessMode;
use super::digest;
use super::id;
use super::support::MODEL;
use super::support::Publication;
use super::support::load;
use super::support::publish;
use crate::HcsnPenModelErrorV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_learning_artifacts as artifacts;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::time::Duration;

fn selection(
    fixture: &Fixture,
    publication: &Publication,
) -> (
    artifacts::ArtifactSelectionVerifierV1,
    artifacts::SignedArtifactSelectionV1,
) {
    let owner = &fixture.owner.as_ref().expect("unstarted owner").artifacts;
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let current = owner.current_registry_view(now).expect("signed CURRENT");
    let owner_key = SigningKey::from_bytes(&[9; 32]);
    let selector_key = SigningKey::from_bytes(&[71; 32]);
    let scope = owner.withdrawal_registry().scope_digest().expect("scope");
    let owner_signer = artifacts::TrustedArtifactSignerV1 {
        signer_id: id("native-artifact-authority"),
        verifying_key: owner_key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: fixture.signing.now - 1_000,
        expires_at: fixture.signing.now + 120_000,
        revoked_at: None,
    };
    let trust = artifacts::ArtifactOwnerTrustV1 {
        registry_id: id("native-artifacts"),
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(/*value*/ 1).expect("generation"),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![owner_signer.clone()],
        head_signers: vec![owner_signer],
    };
    let verifier = artifacts::ArtifactSelectionVerifierV1::new(
        artifacts::ArtifactSelectionTrustV1 {
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: scope,
            minimum_authority_epoch: 1,
            selectors: vec![artifacts::TrustedArtifactSelectorV1 {
                selector_id: id("independent-pen-selector"),
                verifying_key: selector_key.verifying_key().to_bytes(),
                minimum_authority_epoch: 1,
                maximum_authority_epoch: 1,
                valid_from: fixture.signing.now,
                expires_at: fixture.signing.now + 120_000,
                revoked_at: None,
            }],
        },
        &trust,
    )
    .expect("independent selector trust");
    let manifest = current
        .registry()
        .manifest(&publication.manifest.artifact_id)
        .expect("manifest");
    let mut signed = artifacts::SignedArtifactSelectionV1 {
        selection_id: id("selected-pen-fixture"),
        artifact_id: manifest.artifact_id.clone(),
        registry_id: trust.registry_id,
        withdrawal_scope_digest: scope,
        registry_head_digest: current.receipt().head_digest,
        current_witness_digest: current.witness_digest(),
        current_trust_digest: current.trust_digest(),
        artifact_kind: manifest.kind,
        artifact_generation: manifest.generation,
        predecessor_id: manifest.predecessor_id.clone(),
        content_digest: manifest.content_digest,
        objective_digest: manifest.objective_digest,
        support_digest: manifest.support_digest,
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
        selector_id: id("independent-pen-selector"),
        selector_credential_digest: digest("synthetic-selector-credential"),
        signing_key_digest: Digest32::of_bytes(&selector_key.verifying_key().to_bytes()),
        authority_epoch: 1,
        issued_at: now,
        expires_at: now + 20_000,
        signature: [0; 64],
    };
    signed.signature = selector_key.sign(&signed.signing_bytes()).to_bytes();
    (verifier, signed)
}

fn request(publication: &Publication, selection: &artifacts::SignedArtifactSelectionV1) -> Request {
    Request::LoadSelectedPenPhase {
        manifest: Box::new(publication.manifest.clone()),
        selection: Box::new(selection.clone()),
        policy_id: publication.source.policy_id().clone(),
        snapshot: File::open(&publication.snapshot).expect("snapshot"),
        payload: File::open(&publication.payload).expect("payload"),
    }
}

#[tokio::test]
async fn selected_pen_actor_uses_exact_generation_and_revocation_closes_cloned_handles() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    // A nondefault registered generation checks that the request path does not
    // substitute the process generation. This is not a generation migration.
    let publication = publish(&mut fixture, MODEL, |manifest| {
        manifest.generation = Generation::new(/*value*/ 7).expect("artifact generation");
    })
    .await;
    let (verifier, signed) = selection(&fixture, &publication);
    let current = fixture
        .owner
        .as_ref()
        .expect("owner")
        .artifacts
        .current_registry_view(crate::authbus_ingress::now_ms().expect("clock"))
        .expect("current");
    let expected = verifier
        .verify(&signed, &current, signed.issued_at)
        .expect("verified")
        .selection_digest();
    fixture.owner.as_mut().expect("owner").pen_phase_selector = Some(verifier);
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let legacy = load(&fixture, &publication).await;
    let points: [u8; 16] = super::support::ROWS[14..30]
        .try_into()
        .expect("frozen raw coordinates");
    let Reply::Loaded(model) = fixture
        .handle
        .call(request(&publication, &signed))
        .await
        .expect("selected load")
    else {
        panic!("model")
    };
    let Reply::PenPhasePrediction(reference) = fixture
        .handle
        .call(Request::PredictPenPhase {
            model: legacy,
            points,
        })
        .await
        .expect("legacy numeric")
    else {
        panic!("reference")
    };
    for _ in 0..2 {
        let Reply::SelectedPenPhasePrediction(actual) = fixture
            .handle
            .call(Request::PredictSelectedPenPhase {
                model: model.clone(),
                points,
            })
            .await
            .expect("selected next request")
        else {
            panic!("prediction")
        };
        assert_eq!(
            actual,
            crate::SelectedHcsnPenPhasePredictionV1 {
                selection_digest: expected,
                artifact_generation: signed.artifact_generation,
                prediction: reference.clone(),
            }
        );
        assert_eq!(actual.prediction.authority, AuthorityPosture::DENY_ALL);
    }
    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    fixture
        .source
        .revoke_shared_experience(&access, &publication.source)
        .await
        .expect("real source withdrawal");
    assert!(
        fixture
            .handle
            .call(Request::PredictSelectedPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await
            .is_err()
    );
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictSelectedPenPhase {
                model,
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    assert!(
        fixture
            .handle
            .call(request(&publication, &signed))
            .await
            .is_err()
    );
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn selected_pen_expiry_is_rechecked_at_next_use_and_requires_fresh_cold_load() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await;
    let (verifier, mut signed) = selection(&fixture, &publication);
    let key = SigningKey::from_bytes(&[71; 32]);
    signed.expires_at = signed.issued_at + 2_000;
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    fixture.owner.as_mut().expect("owner").pen_phase_selector = Some(verifier);
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let Reply::Loaded(model) = fixture
        .handle
        .call(request(&publication, &signed))
        .await
        .expect("selected load")
    else {
        panic!("model")
    };
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictSelectedPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await,
        Ok(Reply::SelectedPenPhasePrediction(_))
    ));
    let now = crate::authbus_ingress::now_ms().expect("clock");
    tokio::time::sleep(Duration::from_millis(
        signed.expires_at.saturating_sub(now) + 20,
    ))
    .await;
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictSelectedPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await,
        Err(Error::PenPhase(HcsnPenModelErrorV1::Selection(
            artifacts::ArtifactSelectionError::SelectionContext
        )))
    ));
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictSelectedPenPhase {
                model,
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    signed.selection_id = id("fresh-selected-pen-fixture");
    signed.issued_at = crate::authbus_ingress::now_ms().expect("clock");
    signed.expires_at = signed.issued_at + 10_000;
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    let Reply::Loaded(reopened) = fixture
        .handle
        .call(request(&publication, &signed))
        .await
        .expect("new signed selection and new file handles")
    else {
        panic!("reopened")
    };
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictSelectedPenPhase {
                model: reopened,
                points: [0; 16]
            })
            .await,
        Ok(Reply::SelectedPenPhasePrediction(_))
    ));
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn selected_pen_requests_have_no_unconfigured_or_legacy_fallback() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await;
    let (_, signed) = selection(&fixture, &publication);
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    assert!(matches!(
        fixture.handle.call(request(&publication, &signed)).await,
        Err(Error::Binding("Pen selector is not configured"))
    ));
    let legacy = load(&fixture, &publication).await;
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictSelectedPenPhase {
                model: legacy.clone(),
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model family"))
    ));
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model: legacy,
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn selected_pen_rejects_generation_or_current_identity_drift_before_residency() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await;
    let (verifier, signed) = selection(&fixture, &publication);
    fixture.owner.as_mut().expect("owner").pen_phase_selector = Some(verifier);
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    for kind in 0..3 {
        let mut altered = signed.clone();
        match kind {
            0 => altered.artifact_generation = Generation::new(/*value*/ 2).expect("generation"),
            1 => altered.current_witness_digest = digest("another CURRENT"),
            2 => altered.artifact_id = id("different-artifact"),
            _ => unreachable!(),
        }
        altered.signature = SigningKey::from_bytes(&[71; 32])
            .sign(&altered.signing_bytes())
            .to_bytes();
        assert!(matches!(
            fixture.handle.call(request(&publication, &altered)).await,
            Err(Error::PenPhase(_))
        ));
    }
    let Reply::Loaded(model) = fixture
        .handle
        .call(request(&publication, &signed))
        .await
        .expect("unchanged valid selection")
    else {
        panic!("model")
    };
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model family"))
    ));
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictSelectedPenPhase {
                model,
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test(flavor = "current_thread")]
async fn selected_pen_actor_cancellation_closes_queued_and_future_requests() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await;
    let (verifier, signed) = selection(&fixture, &publication);
    fixture.owner.as_mut().expect("owner").pen_phase_selector = Some(verifier);
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let Reply::Loaded(model) = fixture
        .handle
        .call(request(&publication, &signed))
        .await
        .expect("selected load")
    else {
        panic!("model")
    };
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictSelectedPenPhase {
                model: model.clone(),
                points: [0; 16],
            })
            .await,
        Ok(Reply::SelectedPenPhasePrediction(_))
    ));
    let mut queued = std::pin::pin!(fixture.handle.call(Request::PredictSelectedPenPhase {
        model: model.clone(),
        points: [0; 16],
    }));
    // call() enqueues synchronously before waiting for its reply. This ready
    // poll does not yield the current-thread actor until cancellation is set.
    // This controls queued cancellation; it does not claim in-flight rollback.
    std::future::poll_fn(|context| {
        assert!(std::future::Future::poll(queued.as_mut(), context).is_pending());
        std::task::Poll::Ready(())
    })
    .await;
    fixture.cancellation.cancel();
    assert!(matches!(queued.await, Err(Error::Closed)));
    task.await.expect("join").expect("cancelled owner exits");
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictSelectedPenPhase {
                model,
                points: [0; 16],
            })
            .await,
        Err(Error::Closed)
    ));
    assert!(matches!(
        fixture.handle.call(request(&publication, &signed)).await,
        Err(Error::Closed)
    ));
}
