//! C5 actual native owner/adoption tests, as a child of the real C4 fixture.
use super::*;
use codex_hepta_agentd::RegisteredRidgeReadoutErrorV1;
use codex_hepta_agentd::RestoredSharedRidgeReadoutV3;
use codex_hepta_agentd::RidgeReadoutErrorV1;
use codex_hepta_agentd::RidgeReadoutRecordKindV1;
use codex_hepta_agentd::RidgeReadoutRegistrationIdentityV1;

#[path = "shared_ridge_registered_cancellation.rs"]
mod cancellation;
#[path = "shared_ridge_registered_fixture.rs"]
mod native;
#[path = "shared_ridge_registered_process.rs"]
mod process_registered;

async fn published(
    r: &mut Ready,
    files: &Files,
) -> (
    RidgeReadoutSlotV1,
    SharedRidgeReadoutRestoreIdentityV3,
    LearningArtifactPublishRequestV1,
    SharedExperienceUseV1,
) {
    let (mut slot, descendant, mut candidate, new_source) = changed(r, files).await;
    saved::staged(&files.root.path().join("g2.restore"), |file| {
        write_shared_ridge_restore_v1(file, &r.pin, &r.request).unwrap()
    });
    let publish = request(r, &candidate);
    let identity = saved::staged(&files.root.path().join("g3.restore"), |file| {
        write_shared_ridge_readout_restore_v3(file, &candidate, &publish).unwrap()
    });
    slot.publish_descendant_readout_artifact_v3(
        &slot.version().unwrap(),
        &mut candidate,
        &descendant,
        &r.experiment.owner,
        &mut r.owner,
        publish.clone(),
    )
    .await
    .unwrap();
    (slot, identity, publish, new_source)
}

async fn cold(
    r: &Ready,
    files: &Files,
    identity: &SharedRidgeReadoutRestoreIdentityV3,
    publish: &LearningArtifactPublishRequestV1,
) -> RestoredSharedRidgeReadoutV3 {
    r.host
        .load_readout_from_restore_v3(
            saved::files(
                files.root.path(),
                &r.publication.config.root,
                &r.owner,
                &r.request,
                publish,
            ),
            identity,
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap()
}

#[tokio::test]
async fn native_adoption_preserves_g2_header_and_accepts_inference_tail_then_reopens_g3() {
    let mut r = Ready::new(500).await;
    let files = Files::new();
    let (slot, descendant, mut candidate, _) = changed(&mut r, &files).await;
    saved::staged(&files.root.path().join("g2.restore"), |file| {
        write_shared_ridge_restore_v1(file, &r.pin, &r.request).unwrap()
    });
    let publish = request(&r, &candidate);
    let identity = saved::staged(&files.root.path().join("g3.restore"), |file| {
        write_shared_ridge_readout_restore_v3(file, &candidate, &publish).unwrap()
    });
    let selector = native::selector(&r.publication.config.trust, native::selector_key());
    let mut registered = r
        .host
        .register_ridge_readout_owner_v1(slot, &r.experiment.owner, selector.clone(), &r.owner, 50)
        .await
        .unwrap();
    let expected = registered.registration_identity().clone();
    assert_eq!(
        expected.artifact_storage_binding,
        r.publication.config.storage_binding
    );
    let g2 = registered.version().unwrap();
    let before = registered
        .execute_v1(
            &g2,
            id("registered-g2-inference"),
            id("registered-g2-query"),
            &[-fixture::Q, 0, 0],
            &r.owner,
            50,
        )
        .await
        .unwrap();
    assert_eq!(
        registered.version().unwrap(),
        g2,
        "tail does not replace model CAS"
    );
    assert_eq!(r.owner.registry().records().len(), 2);
    let publication_receipt = registered
        .publish_descendant_readout_artifact_v3(
            &g2,
            &mut candidate,
            &descendant,
            &mut r.owner,
            publish.clone(),
        )
        .await
        .unwrap();
    assert_eq!(
        candidate.publication_history(&r.owner, &publish).unwrap(),
        Some(publication_receipt)
    );
    assert_eq!(r.owner.registry().records().len(), 3);
    assert_eq!(
        registered.registration_identity(),
        &expected,
        "registry head advance retains native storage namespace"
    );
    assert_eq!(
        registered.version().unwrap(),
        g2,
        "publication alone does not adopt"
    );
    let registry = r.owner.registry().snapshot();
    let frontier = r.experiment.owner.witness_frontier().unwrap();
    let selection = native::selection(&r, &publish);
    assert_eq!(
        selector
            .verify(&selection, &r.owner.current_registry_view(50).unwrap(), 50)
            .unwrap()
            .authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let receipt = registered
        .adopt_g3_v1(
            &g2,
            id("native-g3-adoption"),
            cold(&r, &files, &identity, &publish).await,
            selection,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    assert_eq!(receipt.kind, RidgeReadoutRecordKindV1::AdoptedG3);
    let g3 = registered.version().unwrap();
    assert_eq!(g3.epoch(), g2.epoch() + 1);
    assert_ne!(g3.head_digest(), g2.head_digest());
    let after = registered
        .execute_v1(
            &g3,
            id("registered-g3-inference"),
            id("registered-g3-query"),
            &[-fixture::Q, 0, 0],
            &r.owner,
            50,
        )
        .await
        .unwrap();
    assert_eq!(after.output.head_digest, g3.head_digest());
    assert_ne!(
        after.output.action_logits_q24,
        before.output.action_logits_q24
    );
    let history = registered.history();
    assert_eq!(history.binding, expected.original_binding);
    assert_eq!(history.binding.head_digest, g2.head_digest());
    assert_eq!(
        registered
            .readback_v1(
                &id("registered-g3-inference"),
                &id("registered-g3-query"),
                &[-fixture::Q, 0, 0],
                &r.owner,
                50
            )
            .await
            .unwrap(),
        after
    );
    assert_eq!(
        registered.history(),
        history,
        "readback has no forward/journal append"
    );
    drop(registered);

    assert!(matches!(
        r.host
            .open_ridge_readout_slot_v1(
                id("g3-publication-slot"),
                r.parent().await,
                files.handles(),
                &r.experiment.owner,
                &r.owner,
                50
            )
            .await,
        Err(RidgeReadoutErrorV1::RegisteredOwnerRequired)
    ));
    assert!(matches!(
        r.host
            .reopen_registered_ridge_readout_g2_v1(
                &expected,
                r.parent().await,
                files.handles(),
                &r.experiment.owner,
                native::selector(&r.publication.config.trust, native::selector_key()),
                &r.owner,
                50
            )
            .await,
        Err(RegisteredRidgeReadoutErrorV1::RetiredG2)
    ));
    let mut reopened = r
        .host
        .reopen_registered_ridge_readout_g3_v1(
            &expected,
            cold(&r, &files, &identity, &publish).await,
            files.handles(),
            &r.experiment.owner,
            native::selector(&r.publication.config.trust, native::selector_key()),
            &r.owner,
            50,
        )
        .await
        .unwrap();
    assert_eq!(reopened.version().unwrap().epoch(), g3.epoch() + 1);
    assert_eq!(
        reopened.adoption_receipt(&id("native-g3-adoption")),
        Some(receipt)
    );
    let reopened_history = reopened.history();
    assert_eq!(
        reopened
            .readback_v1(
                &id("registered-g3-inference"),
                &id("registered-g3-query"),
                &[-fixture::Q, 0, 0],
                &r.owner,
                50
            )
            .await
            .unwrap(),
        after
    );
    assert_eq!(reopened.history(), reopened_history);
    assert_eq!(r.owner.registry().snapshot(), registry);
    assert_eq!(r.experiment.owner.witness_frontier().unwrap(), frontier);
}

#[tokio::test]
async fn native_adoption_rejects_bad_signature_changed_epoch_and_another_actual_file_pair() {
    for scenario in ["bad_signature", "changed_epoch", "foreign_capture"] {
        let mut r = Ready::new(500).await;
        let files = Files::new();
        let other_files = Files::new();
        let (mut slot, identity, publish, _) = published(&mut r, &files).await;
        let mut selection = native::selection(&r, &publish);
        if scenario == "foreign_capture" {
            drop(slot);
            slot = r
                .host
                .open_ridge_readout_slot_v1(
                    id("g3-publication-slot"),
                    r.parent().await,
                    other_files.handles(),
                    &r.experiment.owner,
                    &r.owner,
                    50,
                )
                .await
                .unwrap();
        }
        let mut registered = r
            .host
            .register_ridge_readout_owner_v1(
                slot,
                &r.experiment.owner,
                native::selector(&r.publication.config.trust, native::selector_key()),
                &r.owner,
                50,
            )
            .await
            .unwrap();
        let mut version = registered.version().unwrap();
        if scenario == "changed_epoch" {
            version = registered
                .advance_epoch(&version, &r.owner, 50)
                .await
                .unwrap();
        }
        if scenario == "bad_signature" {
            selection.signature[0] ^= 1;
        }
        let history = registered.history();
        let registry = r.owner.registry().snapshot();
        let result = registered
            .adopt_g3_v1(
                &version,
                id("rejected-adoption"),
                cold(&r, &files, &identity, &publish).await,
                selection,
                &r.owner,
                50,
            )
            .await;
        if scenario == "bad_signature" {
            assert!(matches!(
                result,
                Err(RegisteredRidgeReadoutErrorV1::Selection(
                    ArtifactSelectionError::InvalidSignature
                ))
            ));
        } else {
            assert!(matches!(
                result,
                Err(RegisteredRidgeReadoutErrorV1::Readout(
                    RidgeReadoutErrorV1::Conflict
                ))
            ));
        }
        assert!(registered.version().is_err());
        assert_eq!(registered.history(), history);
        assert!(
            registered
                .adoption_receipt(&id("rejected-adoption"))
                .is_none()
        );
        assert_eq!(r.owner.registry().snapshot(), registry);
    }
}

#[tokio::test]
async fn adopted_owner_rechecks_both_source_scopes_and_retains_original_commit() {
    for old in [true, false] {
        let mut r = Ready::new(500).await;
        let files = Files::new();
        let (slot, identity, publish, new_source) = published(&mut r, &files).await;
        let mut registered = r
            .host
            .register_ridge_readout_owner_v1(
                slot,
                &r.experiment.owner,
                native::selector(&r.publication.config.trust, native::selector_key()),
                &r.owner,
                50,
            )
            .await
            .unwrap();
        let receipt = registered
            .adopt_g3_v1(
                &registered.version().unwrap(),
                id("withdrawn-g3-adoption"),
                cold(&r, &files, &identity, &publish).await,
                native::selection(&r, &publish),
                &r.owner,
                50,
            )
            .await
            .unwrap();
        let version = registered.version().unwrap();
        let history = registered.history();
        r.store
            .revoke_shared_experience(&r.memory_owner, if old { &r.current } else { &new_source })
            .await
            .unwrap();
        assert!(
            registered
                .execute_v1(
                    &version,
                    id("withdrawn-g3-inference"),
                    id("withdrawn-g3-query"),
                    &[0, 0, 0],
                    &r.owner,
                    50
                )
                .await
                .is_err()
        );
        assert!(registered.version().is_err());
        assert_eq!(registered.history(), history);
        assert_eq!(
            registered.adoption_receipt(&id("withdrawn-g3-adoption")),
            Some(receipt)
        );
    }
}

#[tokio::test]
async fn registered_g2_training_returns_full_no_change_input_without_adopting() {
    let r = Ready::new(500).await;
    let files = Files::new();
    let (parent, descendant, prepared, _) = authorized(&r).await;
    let summary = prepared.summary().clone();
    let snapshot = prepared.snapshot().unwrap().clone();
    let slot = r
        .host
        .open_ridge_readout_slot_v1(
            id("registered-no-change"),
            parent,
            files.handles(),
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let mut registered = r
        .host
        .register_ridge_readout_owner_v1(
            slot,
            &r.experiment.owner,
            native::selector(&r.publication.config.trust, native::selector_key()),
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let version = registered.version().unwrap();
    let fitted = registered
        .fit_descendant_readout_v1(
            &version,
            id("registered-no-change-fit"),
            &descendant,
            prepared,
            &r.owner,
            RidgeReadoutFitBudgetV1 {
                maximum_elapsed_micros: 60_000_000,
                maximum_numeric_working_bytes: 2 << 20,
            },
            50,
        )
        .await
        .unwrap();
    assert!(!fitted.has_action_change());
    assert_eq!(&fitted.binding().input, &summary);
    registered
        .execute_v1(
            &version,
            id("registered-during-no-change"),
            id("no-change-query"),
            &[0, 0, 0],
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let SharedRidgeReadoutBuildOutcomeV3::NoParameterChange(retained) = registered
        .build_descendant_readout_artifact_v3(&version, fitted, &descendant, &r.owner, 50)
        .await
        .unwrap()
    else {
        panic!("same fixed objective must return the unchanged full input");
    };
    assert_eq!(&retained.binding().input, &summary);
    let recovered_input = retained.into_fixed_anchor_state().unwrap();
    assert_eq!(recovered_input.snapshot().unwrap(), &snapshot);
    assert_eq!(registered.version().unwrap(), version);
    assert_eq!(r.owner.registry().records().len(), 2);
}

#[path = "shared_ridge_detached_fit.rs"]
mod detached_fit;

#[path = "shared_ridge_g4_target.rs"]
mod g4_target;
