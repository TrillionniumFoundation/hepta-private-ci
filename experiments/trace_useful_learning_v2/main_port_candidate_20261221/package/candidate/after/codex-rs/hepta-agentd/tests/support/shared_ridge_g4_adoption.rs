//! C75 actual g3-to-g4 adoption and native readout; no whole-Cell/CNS claim.
use super::*;
use codex_hepta_agentd::RidgeReadoutHistoryV1;

#[path = "shared_ridge_g4_adoption_failures.rs"]
mod failures;
#[path = "shared_ridge_g4_adoption_cancellation.rs"]
mod cancellation;
#[path = "shared_ridge_g4_adoption_process.rs"]
mod process_adoption;
#[path = "shared_ridge_g4_adoption_durability.rs"]
mod durability;

async fn built(
    s: &Setup, runtime: &mut RegisteredRidgeReadoutOwnerV1<'_>, tag: &str,
) -> (SharedRidgeReadoutCandidateV4, LearningArtifactPublishRequestV1,
      SharedRidgeReadoutRestoreIdentityV4, SharedExperienceUseV1) {
    let version = runtime.version().unwrap();
    let (fit, source) = fitted(s, runtime, tag).await;
    let SharedRidgeReadoutBuildOutcomeV4::Candidate(candidate) =
        runtime.build_descendant_readout_artifact_v4(&version, fit, &s.r.owner, 50).await.unwrap()
        else { panic!("fixture must produce a changed g4"); };
    let request = request4(&s.r, &candidate);
    let identity = save4(s, &candidate, &request);
    (candidate, request, identity, source)
}
async fn reopen4<'a>(
    s: &Setup, ledger: &'a LedgerWriter, registration: &RidgeReadoutRegistrationIdentityV1,
    request: &LearningArtifactPublishRequestV1, identity: &SharedRidgeReadoutRestoreIdentityV4,
) -> RegisteredRidgeReadoutOwnerV1<'a> {
    s.r.host.reopen_registered_ridge_readout_g4_v1(
        registration, load4(s, request, identity).await.unwrap(), s.files.handles(), ledger,
        native::selector(&s.r.publication.config.trust, native::selector_key()), &s.r.owner, 50,
    ).await.unwrap()
}

#[tokio::test]
async fn native_g4_adoption_preserves_original_header_and_accepts_inference_tail_then_cold_reopens() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut runtime = registered(&s, &s.r.experiment.owner, slot).await;
    let registration = runtime.registration_identity().clone();
    let g3 = runtime.version().unwrap();
    let g3_receipt = runtime.adoption_receipt(&id("g4-target-parent-adoption")).unwrap();
    let prefix = fs::read(s.files.root.path().join("journal")).unwrap();
    let (mut candidate, request, identity, _) = built(&s, &mut runtime, "c75-native-fit").await;
    let ack = runtime.publish_descendant_readout_artifact_v4(&g3, &mut candidate, &mut s.r.owner, request.clone()).await.unwrap();
    let old_output = runtime.execute_v1(&g3, id("c75-g3-tail"), id("c75-g3-query"), &[-fixture::Q, 0, 0], &s.r.owner, 50).await.unwrap();
    assert_eq!(runtime.version().unwrap(), g3, "ordinary inference does not stale the model capture");
    let mut restored = load4(&s, &request, &identity).await.unwrap();
    let expected_output = restored.host.predict_descendant_readout_candidate_v4(
        &mut restored.candidate, &s.r.experiment.owner, &s.r.owner,
        id("c75-g4-query"), &[-fixture::Q, 0, 0], 50,
    ).await.unwrap();
    let registry = s.r.owner.registry().snapshot();
    let frontier = s.r.experiment.owner.witness_frontier().unwrap();
    let selected = native::selection(&s.r, &request);
    let receipt = runtime.adopt_g4_v1(&g3, id("c75-native-adopt"), restored, selected, &s.r.owner, 50).await.unwrap();
    assert_eq!(receipt.kind, RidgeReadoutRecordKindV1::AdoptedG4);
    let g4 = runtime.version().unwrap();
    assert_eq!(g4.epoch(), g3.epoch() + 1);
    assert_ne!(g4.head_digest(), g3.head_digest());
    assert_eq!(g4.head_digest(), candidate.pin().head_digest);
    assert_eq!(runtime.registration_identity(), &registration);
    assert_eq!(runtime.history().binding, registration.original_binding);
    assert_eq!(runtime.adoption_receipt(&id("g4-target-parent-adoption")), Some(g3_receipt.clone()));
    assert_eq!(runtime.g4_adoption_receipt(&id("c75-native-adopt")), Some(receipt.clone()));
    assert!(fs::read(s.files.root.path().join("journal")).unwrap().starts_with(&prefix));
    let result = runtime.execute_v1(&g4, id("c75-g4-forward"), id("c75-g4-query"), &[-fixture::Q, 0, 0], &s.r.owner, 50).await.unwrap();
    assert_eq!(result.output, expected_output);
    assert_ne!(result.output.head_digest, old_output.output.head_digest);
    let history = runtime.history();
    assert_eq!(runtime.readback_v1(&id("c75-g4-forward"), &id("c75-g4-query"), &[-fixture::Q, 0, 0], &s.r.owner, 50).await.unwrap(), result);
    assert_eq!(runtime.history(), history);
    assert!(matches!(
        runtime.readback_v1(&id("c75-g3-tail"), &id("c75-g3-query"), &[-fixture::Q, 0, 0], &s.r.owner, 50).await,
        Err(RegisteredRidgeReadoutErrorV1::CommittedUnavailable { .. })
    ));
    assert!(runtime.version().is_err(), "a retired output cannot silently restore the g3 consumer");
    assert_eq!(runtime.history(), history);
    drop(runtime);

    // In this acknowledged case even witness bytes remain unchanged on the
    // old-g3 rejection. Full unacknowledged recovery is tested separately.
    let journal = fs::read(s.files.root.path().join("journal")).unwrap();
    let witness = fs::read(s.files.root.path().join("witness")).unwrap();
    let old = s.r.host.reopen_registered_ridge_readout_g3_v1(
        &registration, cold(&s.r, &s.files, &s.identity, &s.publish).await, s.files.handles(),
        &s.r.experiment.owner, native::selector(&s.r.publication.config.trust, native::selector_key()), &s.r.owner, 50,
    ).await;
    assert!(matches!(old, Err(RegisteredRidgeReadoutErrorV1::RetiredG3)));
    assert_eq!(fs::read(s.files.root.path().join("journal")).unwrap(), journal);
    assert_eq!(fs::read(s.files.root.path().join("witness")).unwrap(), witness);
    let mut reopened = reopen4(&s, &s.r.experiment.owner, &registration, &request, &identity).await;
    assert_eq!(reopened.version().unwrap().epoch(), g4.epoch() + 1);
    assert_eq!(reopened.g4_adoption_receipt(&id("c75-native-adopt")), Some(receipt));
    assert_eq!(reopened.adoption_receipt(&id("g4-target-parent-adoption")), Some(g3_receipt));
    let before = reopened.history();
    assert_eq!(reopened.readback_v1(&id("c75-g4-forward"), &id("c75-g4-query"), &[-fixture::Q, 0, 0], &s.r.owner, 50).await.unwrap(), result);
    assert_eq!(reopened.history(), before);
    assert_eq!(candidate.publication_history(&s.r.owner, &request).unwrap(), Some(ack));
    assert_eq!(s.r.owner.registry().snapshot(), registry);
    assert_eq!(s.r.experiment.owner.witness_frontier().unwrap(), frontier);
}

#[tokio::test]
async fn native_g4_epoch_fence_rejects_old_version_without_advancing_model_generation() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut runtime = registered(&s, &s.r.experiment.owner, slot).await;
    let g3 = runtime.version().unwrap();
    let (mut candidate, request, identity, _) = built(&s, &mut runtime, "c75-epoch-fit").await;
    runtime.publish_descendant_readout_artifact_v4(&g3, &mut candidate, &mut s.r.owner, request.clone()).await.unwrap();
    runtime.adopt_g4_v1(&g3, id("c75-epoch-adopt"), load4(&s, &request, &identity).await.unwrap(),
        native::selection(&s.r, &request), &s.r.owner, 50).await.unwrap();
    let g4 = runtime.version().unwrap();
    let next = runtime.advance_epoch(&g4, &s.r.owner, 50).await.unwrap();
    assert_eq!(next.epoch(), g4.epoch() + 1);
    assert_eq!(next.head_digest(), g4.head_digest());
    let history = runtime.history();
    assert!(matches!(runtime.execute_v1(&g4, id("c75-stale-forward"), id("c75-stale-query"),
        &[0, 0, 0], &s.r.owner, 50).await,
        Err(RegisteredRidgeReadoutErrorV1::Readout(RidgeReadoutErrorV1::Conflict))));
    assert_eq!(runtime.history(), history);
    assert_eq!(runtime.version().unwrap(), next);
    assert_eq!(s.r.owner.registry().records().len(), 4);
}
