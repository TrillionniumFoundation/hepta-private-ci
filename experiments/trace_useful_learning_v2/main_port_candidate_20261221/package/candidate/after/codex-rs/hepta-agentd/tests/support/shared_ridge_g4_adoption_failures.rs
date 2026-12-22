//! Real authority/current-source failures; each closes the consumer but keeps history.
use super::*;

#[tokio::test]
async fn native_g4_adoption_rejects_actual_bad_selection_epoch_and_foreign_owner() {
    for scenario in ["signature", "epoch", "foreign_owner"] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut runtime = registered(&s, &s.r.experiment.owner, slot).await;
        let g3 = runtime.version().unwrap();
        let (mut candidate, request, identity, _) = built(&s, &mut runtime, "c75-reject-fit").await;
        runtime.publish_descendant_readout_artifact_v4(&g3, &mut candidate, &mut s.r.owner, request.clone()).await.unwrap();
        let restored = load4(&s, &request, &identity).await.unwrap();
        let mut selected = native::selection(&s.r, &request);
        let mut expected = g3;
        if scenario == "signature" { selected.signature[0] ^= 1; }
        if scenario == "epoch" {
            expected = runtime.advance_epoch(&expected, &s.r.owner, 50).await.unwrap();
        }
        let mut foreign_fixture = publication::PublicationFixture::new(id("ridge-trainer"));
        foreign_fixture.config.storage_binding = digest("c75-real-foreign-artifact-store");
        let mut foreign = LearningArtifactOwnerService::open(foreign_fixture.config.clone()).unwrap();
        if scenario == "foreign_owner" {
            for (sequence, manifest, payload) in [
                (1, s.r.pin.artifact.numerical.parent_manifest.manifest.clone(),
                    encode_cell_head_payload_v1(&fixture::profile().prior_head().unwrap())),
                (2, s.r.request.admission.validated_manifest.manifest.clone(), s.r.request.payload.clone()),
                (3, s.publish.admission.validated_manifest.manifest.clone(), s.publish.payload.clone()),
                (4, request.admission.validated_manifest.manifest.clone(), request.payload.clone()),
            ] {
                let publication = foreign_fixture.parameter_request(&foreign, manifest, payload, sequence);
                foreign.publish(publication).unwrap();
            }
            assert_eq!(foreign.registry().records().len(), 4);
            assert_ne!(foreign.current_registry_view(50).unwrap().receipt().binding,
                runtime.registration_identity().artifact_storage_binding);
        }
        let history = runtime.history();
        let registry = s.r.owner.registry().snapshot();
        let owner = if scenario == "foreign_owner" { &foreign } else { &s.r.owner };
        let error = runtime.adopt_g4_v1(&expected, id("c75-rejected-adopt"), restored, selected, owner, 50)
            .await.err().expect("specific actual boundary must reject");
        match scenario {
            "signature" => assert!(matches!(error,
                RegisteredRidgeReadoutErrorV1::Selection(ArtifactSelectionError::InvalidSignature))),
            "epoch" => assert!(matches!(error,
                RegisteredRidgeReadoutErrorV1::Readout(RidgeReadoutErrorV1::Conflict))),
            "foreign_owner" => assert!(matches!(error,
                RegisteredRidgeReadoutErrorV1::Binding("registered current native owner"))),
            _ => unreachable!(),
        }
        assert!(runtime.version().is_err());
        assert_eq!(runtime.history(), history);
        assert!(runtime.g4_adoption_receipt(&id("c75-rejected-adopt")).is_none());
        assert_eq!(s.r.owner.registry().snapshot(), registry);
    }
}

#[tokio::test]
async fn native_g4_rechecks_each_source_layer_before_and_after_adoption_without_fallback() {
    for stage in ["before", "after"] {
        for layer in ["original", "g3", "g4"] {
            let mut s = Setup::new().await;
            let slot = s.slot.take().unwrap();
            let mut runtime = registered(&s, &s.r.experiment.owner, slot).await;
            let g3 = runtime.version().unwrap();
            let (mut candidate, request, identity, source4) = built(&s, &mut runtime, "c75-withdraw-fit").await;
            let ack = runtime.publish_descendant_readout_artifact_v4(&g3, &mut candidate, &mut s.r.owner, request.clone()).await.unwrap();
            let restored = load4(&s, &request, &identity).await.unwrap();
            let selection = native::selection(&s.r, &request);
            let mut pending = Some(restored);
            let committed = if stage == "after" {
                Some(runtime.adopt_g4_v1(&g3, id("c75-withdraw-adopt"), pending.take().unwrap(),
                    selection.clone(), &s.r.owner, 50).await.unwrap())
            } else { None };
            let current = runtime.version().unwrap();
            let history = runtime.history();
            let source = match layer {
                "original" => &s.r.current,
                "g3" => &s.g3_source,
                "g4" => &source4,
                _ => unreachable!(),
            };
            s.r.store.revoke_shared_experience(&s.r.memory_owner, source).await.unwrap();
            let error = if stage == "before" {
                runtime.adopt_g4_v1(&current, id("c75-withdraw-adopt"), pending.take().unwrap(),
                    selection, &s.r.owner, 50).await.map(|_| ()).err()
            } else {
                runtime.execute_v1(&current, id("c75-withdraw-forward"), id("c75-withdraw-query"),
                    &[0, 0, 0], &s.r.owner, 50).await.map(|_| ()).err()
            }.expect("the actual revoked owner source must be reread");
            println!("C75_SOURCE_REJECTION {stage}/{layer}: {error}");
            assert!(runtime.version().is_err());
            assert_eq!(runtime.history(), history);
            assert_eq!(runtime.g4_adoption_receipt(&id("c75-withdraw-adopt")), committed);
            assert_eq!(candidate.publication_history(&s.r.owner, &request).unwrap(), Some(ack));
            assert!(load4(&s, &request, &identity).await.is_err());
        }
    }
}

#[tokio::test]
async fn native_g4_cold_recovery_requires_committed_tag7_and_original_native_files() {
    for scenario in ["not_adopted", "foreign_pair"] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut runtime = registered(&s, &s.r.experiment.owner, slot).await;
        let registration = runtime.registration_identity().clone();
        let g3 = runtime.version().unwrap();
        let (mut candidate, request, identity, _) = built(&s, &mut runtime, "c75-cold-reject-fit").await;
        runtime.publish_descendant_readout_artifact_v4(&g3, &mut candidate, &mut s.r.owner, request.clone()).await.unwrap();
        if scenario == "foreign_pair" {
            runtime.adopt_g4_v1(&g3, id("c75-cold-reject-adopt"), load4(&s, &request, &identity).await.unwrap(),
                native::selection(&s.r, &request), &s.r.owner, 50).await.unwrap();
        }
        let history = runtime.history();
        drop(runtime);
        let original_journal = fs::read(s.files.root.path().join("journal")).unwrap();
        let original_witness = fs::read(s.files.root.path().join("witness")).unwrap();
        let other = Files::new();
        let handles = if scenario == "foreign_pair" {
            fs::write(other.root.path().join("journal"), &original_journal).unwrap();
            fs::write(other.root.path().join("witness"), &original_witness).unwrap();
            other.handles()
        } else { s.files.handles() };
        let result = s.r.host.reopen_registered_ridge_readout_g4_v1(
            &registration, load4(&s, &request, &identity).await.unwrap(), handles, &s.r.experiment.owner,
            native::selector(&s.r.publication.config.trust, native::selector_key()), &s.r.owner, 50,
        ).await;
        if scenario == "not_adopted" {
            assert!(matches!(result, Err(RegisteredRidgeReadoutErrorV1::Binding("registered recovery committed g4 absent"))));
        } else {
            assert!(result.is_err(), "byte-identical alternate files cannot mint the original native pair");
        }
        assert_eq!(fs::read(s.files.root.path().join("journal")).unwrap(), original_journal);
        assert_eq!(fs::read(s.files.root.path().join("witness")).unwrap(), original_witness);
        assert_eq!(RidgeReadoutHistoryV1::recover(s.files.handles(), &registration.original_binding.slot_id).unwrap(), history);
    }
}
