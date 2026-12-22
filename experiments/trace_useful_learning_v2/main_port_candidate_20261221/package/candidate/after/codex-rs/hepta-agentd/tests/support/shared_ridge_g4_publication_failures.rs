//! Negative current-owner and original-file boundaries; no fake runtime token.
use super::*;
use super::super::super::super::super::super::cancellation::AfterAppend;
use tracing_subscriber::prelude::*;

pub(super) async fn built(s: &Setup, owner: &mut RegisteredRidgeReadoutOwnerV1<'_>, tag: &str)
    -> (SharedRidgeReadoutCandidateV4, SharedExperienceUseV1)
{
    let (fit, source) = fitted(s, owner, tag).await;
    let SharedRidgeReadoutBuildOutcomeV4::Candidate(candidate) = owner.build_descendant_readout_artifact_v4(
        &owner.version().unwrap(), fit, &s.r.owner, 50,
    ).await.unwrap() else { panic!("changed fixture required"); };
    (candidate, source)
}

#[tokio::test]
async fn g4_bad_publication_metadata_closes_actual_consumer_before_any_owner_commit() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = registered(&s, &s.r.experiment.owner, slot).await;
    let version = owner.version().unwrap();
    let (mut candidate, _) = built(&s, &mut owner, "g4-invalid-operation").await;
    let original = request4(&s.r, &candidate);
    let mut invalid = original.clone();
    invalid.operation_id = id("g4-wrong-operation-metadata");
    let registry = s.r.owner.registry().snapshot();
    let history = owner.history();
    let error = owner.publish_descendant_readout_artifact_v4(&version, &mut candidate, &mut s.r.owner, invalid)
        .await.err().unwrap();
    assert!(matches!(error, RidgeReadoutPublicationErrorV4::Artifact(
        codex_hepta_intelligence::CellRidgeArtifactErrorV1::Binding("readout candidate manifest binding"))));
    assert!(owner.version().is_err());
    assert_eq!(owner.history(), history);
    assert_eq!(s.r.owner.registry().snapshot(), registry);
    assert!(candidate.publication_history(&s.r.owner, &original).unwrap().is_none());
}

#[tokio::test]
async fn g4_publication_rejects_pending_and_actual_reopen_epoch_without_appending() {
    for pending in [true, false] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut owner = registered(&s, &s.r.experiment.owner, slot).await;
        let version = owner.version().unwrap();
        let registration = owner.registration_identity().clone();
        let (mut candidate, _) = built(&s, &mut owner, "g4-denied-publication").await;
        let request = request4(&s.r, &candidate);
        if pending {
            let journal = s.files.root.path().join("journal");
            let previous_bytes = fs::metadata(&journal).unwrap().len();
            let observer = WorkerPhaseObserver::new("hepta.ridge.descendant.authorized_source");
            let release = observer.release_guard();
            let subscriber = tracing_subscriber::registry().with(AfterAppend { inner: observer.clone(), journal, previous_bytes });
            {
                let future = owner.execute_v1(&version, id("g4-publication-pending"), id("g4-publication-pending-query"),
                    &[0, 0, 0], &s.r.owner, 50).with_subscriber(subscriber);
                tokio::pin!(future);
                tokio::select! {
                    biased;
                    _ = observer.notify.notified() => {},
                    result = &mut future => panic!("actual durable Begin required: {}", result.is_ok()),
                }
            }
            observer.assert_observed(); drop(release);
            assert_eq!(owner.history().records.last().unwrap().kind, RidgeReadoutRecordKindV1::Begin);
        } else {
            drop(owner);
            owner = s.r.host.reopen_registered_ridge_readout_g3_v1(
                &registration, cold(&s.r, &s.files, &s.identity, &s.publish).await, s.files.handles(),
                &s.r.experiment.owner, native::selector(&s.r.publication.config.trust, native::selector_key()), &s.r.owner, 50,
            ).await.unwrap();
            assert!(owner.version().unwrap().epoch() > version.epoch());
        }
        let current = if pending { version.clone() } else { owner.version().unwrap() };
        let history = owner.history();
        let registry = s.r.owner.registry().snapshot();
        let error = owner.publish_descendant_readout_artifact_v4(&current, &mut candidate, &mut s.r.owner, request.clone()).await.err().unwrap();
        if pending {
            assert!(matches!(error, RidgeReadoutPublicationErrorV4::Registered(
                RegisteredRidgeReadoutErrorV1::Readout(codex_hepta_agentd::RidgeReadoutErrorV1::Closed))));
        } else {
            assert!(matches!(error, RidgeReadoutPublicationErrorV4::Registered(
                RegisteredRidgeReadoutErrorV1::Binding("g4 publication registered model/prefix"))));
        }
        assert!(owner.version().is_err());
        assert_eq!(owner.history(), history);
        assert_eq!(s.r.owner.registry().snapshot(), registry);
        assert!(candidate.publication_history(&s.r.owner, &request).unwrap().is_none());
    }
}

#[tokio::test]
async fn g4_build_requires_current_native_owner_and_rejects_fixture_ancestor_expiry() {
    for foreign in [true, false] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut owner = registered(&s, &s.r.experiment.owner, slot).await;
        let version = owner.version().unwrap();
        let (fit, _) = fitted(&s, &mut owner, "g4-build-owner-recheck").await;
        let registry = s.r.owner.registry().snapshot();
        let error = if foreign {
            let mut foreign_fixture = publication::PublicationFixture::new(id("ridge-trainer"));
            foreign_fixture.config.storage_binding = digest("g4-publication-foreign-storage");
            let mut foreign_owner = LearningArtifactOwnerService::open(foreign_fixture.config.clone()).unwrap();
            for (sequence, manifest, payload) in [
                (1, s.r.pin.artifact.numerical.parent_manifest.manifest.clone(),
                    codex_hepta_neuron::encode_cell_head_payload_v1(&fixture::profile().prior_head().unwrap())),
                (2, s.r.request.admission.validated_manifest.manifest.clone(), s.r.request.payload.clone()),
                (3, s.publish.admission.validated_manifest.manifest.clone(), s.publish.payload.clone()),
            ] {
                let request = foreign_fixture.parameter_request(&foreign_owner, manifest, payload, sequence);
                foreign_owner.publish(request).unwrap();
            }
            assert_eq!(foreign_owner.registry().records().len(), 3);
            assert_ne!(foreign_owner.current_registry_view(50).unwrap().receipt().binding,
                owner.registration_identity().artifact_storage_binding);
            owner.build_descendant_readout_artifact_v4(&version, fit, &foreign_owner, 50).await.err().unwrap()
        } else {
            owner.build_descendant_readout_artifact_v4(&version, fit, &s.r.owner, 61).await.err().unwrap()
        };
        if foreign {
            assert!(matches!(error, RidgeReadoutPublicationErrorV4::Registered(
                RegisteredRidgeReadoutErrorV1::Binding("registered current native owner"))));
        }
        assert!(owner.version().is_err());
        assert_eq!(s.r.owner.registry().snapshot(), registry);
    }
}

#[tokio::test]
async fn g4_all_three_source_layers_close_consumers_and_preserve_publication_ack() {
    for layer in ["original", "g3", "extended_original", "g4"] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut owner = registered(&s, &s.r.experiment.owner, slot).await;
        let version = owner.version().unwrap();
        let (mut candidate, source4) = built(&s, &mut owner, "g4-revocation").await;
        let request = request4(&s.r, &candidate);
        let identity = save4(&s, &candidate, &request);
        let receipt = owner.publish_descendant_readout_artifact_v4(&version, &mut candidate, &mut s.r.owner, request.clone()).await.unwrap();
        let mut restored = load4(&s, &request, &identity).await.unwrap();
        let source = match layer { "original" => &s.r.current, "g3" => &s.g3_source, "extended_original" => &s.original4, _ => &source4 };
        s.r.store.revoke_shared_experience(&s.r.memory_owner, source).await.unwrap();
        let registry = s.r.owner.registry().snapshot();
        assert!(restored.host.predict_descendant_readout_candidate_v4(&mut restored.candidate,
            &s.r.experiment.owner, &s.r.owner, id("g4-revoked-forward"), &[0, 0, 0], 50).await.is_err());
        assert!(matches!(restored.host.revalidate_loaded_readout_candidate_v4(&mut restored.candidate,
            &s.r.experiment.owner, &s.r.owner, 50).await,
            Err(RidgeReadoutPublicationErrorV4::Readout(codex_hepta_agentd::RidgeReadoutErrorV1::Closed))));
        assert!(load4(&s, &request, &identity).await.is_err());
        let error = owner.publish_descendant_readout_artifact_v4(&version, &mut candidate, &mut s.r.owner, request.clone()).await.err().unwrap();
        let RidgeReadoutPublicationErrorV4::PublishedUnavailable { receipt: historical, .. } = error
            else { panic!("ACK must survive {layer} revocation"); };
        assert_eq!(*historical, receipt);
        assert!(owner.version().is_err());
        assert_eq!(candidate.publication_history(&s.r.owner, &request).unwrap(), Some(receipt));
        assert_eq!(s.r.owner.registry().snapshot(), registry);
    }
}

#[tokio::test]
async fn g4_cold_rejects_repinned_bad_claims_and_different_actual_files() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = registered(&s, &s.r.experiment.owner, slot).await;
    let version = owner.version().unwrap();
    let (mut candidate, _) = built(&s, &mut owner, "g4-bad-cold-files").await;
    let request = request4(&s.r, &candidate);
    let identity = save4(&s, &candidate, &request);
    let prior_snapshot = s.r.owner.current_registry_view(50).unwrap().receipt();
    let receipt = owner.publish_descendant_readout_artifact_v4(&version, &mut candidate, &mut s.r.owner, request.clone()).await.unwrap();
    drop(owner);
    let original = fs::read(s.files.root.path().join("g4.restore")).unwrap();
    let mut changed = original.clone();
    *changed.last_mut().unwrap() ^= 1;
    assert!(decode_shared_ridge_readout_restore_v4(&changed).is_ok());
    saved::staged(&s.files.root.path().join("g4-bad-signature.restore"), |mut file| {
        file.write_all(&changed).unwrap(); file.sync_all().unwrap();
    });
    let repinned = SharedRidgeReadoutRestoreIdentityV4 { bytes_digest: Digest32::of_bytes(&changed), byte_count: changed.len() as u64 };
    let mut files = files4(&s, &request);
    files.candidate_restore = File::open(s.files.root.path().join("g4-bad-signature.restore")).unwrap();
    assert!(matches!(s.r.host.load_readout_from_restore_v4(files, &repinned, &s.r.experiment.owner, &s.r.owner, 50).await,
        Err(RidgeReadoutPublicationErrorV4::Source(_))));
    let mut files = files4(&s, &request);
    files.candidate_snapshot = File::open(s.r.publication.config.root.join("registries")
        .join(format!("{}-{}.snapshot", prior_snapshot.head_digest, prior_snapshot.file_digest))).unwrap();
    assert!(matches!(s.r.host.load_readout_from_restore_v4(files, &identity, &s.r.experiment.owner, &s.r.owner, 50).await,
        Err(RidgeReadoutPublicationErrorV4::Artifact(_))));
    let mut files = files4(&s, &request);
    files.candidate_payload = saved::owner_files(&s.r.publication.config.root, &s.r.owner, &s.publish).1;
    assert!(matches!(s.r.host.load_readout_from_restore_v4(files, &identity, &s.r.experiment.owner, &s.r.owner, 50).await,
        Err(RidgeReadoutPublicationErrorV4::Restore(_))));
    let mut files = files4(&s, &request);
    files.ancestor_g3.candidate_restore = File::open(s.files.root.path().join("g4.restore")).unwrap();
    assert!(s.r.host.load_readout_from_restore_v4(files, &identity, &s.r.experiment.owner, &s.r.owner, 50).await.is_err());
    let mut trailing = original.clone(); trailing.push(0);
    assert!(decode_shared_ridge_readout_restore_v4(&trailing).is_err());
    assert!(decode_shared_ridge_readout_restore_v4(&original[..original.len() - 1]).is_err());
    assert_eq!(fs::read(s.files.root.path().join("g4.restore")).unwrap(), original);
    assert_eq!(candidate.publication_history(&s.r.owner, &request).unwrap(), Some(receipt));
    assert_eq!(s.r.owner.registry().records().len(), 4);
}
