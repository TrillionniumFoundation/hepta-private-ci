//! Actual artifact-owner tests for row-source metadata. Memory Replay admission
//! and revocation belong to the Agentd source-row integration tests.

use super::*;
use pretty_assertions::assert_eq;

fn fitted_v2() -> (CellHeadV1, CellRidgeArtifactV2) {
    fitted_candidate(
        /*generation*/ 1,
        vec![d("ancestor")],
        |learner, update, parent| {
            let sources = checked(CellRidgeRowSourcesV1::new(
                update.dataset_digest,
                d("row manifest"),
                vec![d("memory source"), d("ledger dataset"), d("ancestor")],
            ));
            checked(CellRidgeArtifactV2::from_learner(
                learner, update, parent, sources,
            ))
        },
    )
}

fn manifest_v2(
    prior: &CellHeadV1,
    pin: &CellRidgeArtifactPinV2,
    payload: &[u8],
) -> LearningArtifactManifestV2 {
    let numerical = CellRidgeArtifactV1 {
        pin: pin.numerical.clone(),
        payload: payload.to_vec(),
    };
    LearningArtifactManifestV2 {
        source_dataset_digests: pin.source_dataset_digests(),
        compatibility_digest: pin.compatibility_digest(),
        lineage_digests: pin.lineage_digests(),
        ..child_manifest(prior, &numerical)
    }
}

#[test]
fn explicit_v2_owner_cold_readback_and_withdrawal_preserve_historical_ack() {
    for withdrawn in [d("memory source"), d("ancestor")] {
        let (prior, artifact) = fitted_v2();
        let pin = artifact.pin().clone();
        let directory = checked(tempfile::tempdir());
        let key = SigningKey::from_bytes(&[41; 32]);
        let mut config = configuration(directory.path(), &key);
        let mut owner = checked(LearningArtifactOwnerService::open(config.clone()));
        let parent = request(
            &owner,
            &config,
            &key,
            pin.numerical.parent_manifest.manifest.clone(),
            encode_cell_head_payload_v1(&prior),
            /*sequence*/ 1,
        );
        checked(owner.publish(parent));
        let candidate = request(
            &owner,
            &config,
            &key,
            manifest_v2(&prior, &pin, artifact.payload()),
            artifact.payload().to_vec(),
            /*sequence*/ 2,
        );
        let mut expected_sources = vec![
            d("ancestor"),
            d("memory source"),
            d("ledger dataset"),
            pin.numerical.update.dataset_digest,
        ];
        expected_sources.sort_unstable();
        assert_eq!(pin.source_dataset_digests(), expected_sources);
        assert_eq!(
            checked(artifact.acknowledged_receipt(&owner, &candidate)),
            None
        );

        let legacy = CellRidgeArtifactV1 {
            pin: pin.numerical.clone(),
            payload: artifact.payload().to_vec(),
        };
        let v1_request = request(
            &owner,
            &config,
            &key,
            child_manifest(&prior, &legacy),
            legacy.payload().to_vec(),
            /*sequence*/ 2,
        );
        let before = owner.registry().snapshot();
        assert!(publish_cell_ridge_artifact_v1(&legacy, &mut owner, candidate.clone()).is_err());
        assert!(publish_cell_ridge_artifact_v2(&artifact, &mut owner, v1_request).is_err());
        assert_eq!(owner.registry().snapshot(), before);

        let receipt = checked(publish_cell_ridge_artifact_v2(
            &artifact,
            &mut owner,
            candidate.clone(),
        ));
        assert!(!receipt.authority.grants_any());
        let mut changed_request = candidate.clone();
        changed_request.payload[0] ^= 1;
        assert!(
            artifact
                .acknowledged_receipt(&owner, &changed_request)
                .is_err()
        );
        drop(owner);
        config.required_current_head = Some(candidate.signed_current_head.clone());
        let mut owner = checked(LearningArtifactOwnerService::open(config.clone()));
        let (snapshot, payload) = files(&config, &owner, &candidate);
        let mut loaded = checked(load_cell_ridge_artifact_v2(
            &pin, &owner, &candidate, snapshot, payload, /*now*/ 20,
        ));
        let expected = checked(decode_cell_head_payload_v1(
            artifact.payload(),
            pin.numerical.head_digest,
        ));
        assert_eq!(
            checked(loaded.with_head(&owner, /*now*/ 20, Clone::clone)),
            expected
        );
        let (snapshot, payload) = files(&config, &owner, &candidate);
        assert!(
            load_cell_ridge_artifact_v1(
                &pin.numerical,
                &owner,
                &candidate,
                snapshot,
                payload,
                /*now*/ 20,
            )
            .is_err()
        );
        let mut wrong_pin = pin.clone();
        wrong_pin.row_sources = checked(CellRidgeRowSourcesV1::new(
            pin.numerical.update.dataset_digest,
            d("changed cold row manifest"),
            pin.row_sources.source_dataset_digests().to_vec(),
        ));
        let (snapshot, payload) = files(&config, &owner, &candidate);
        assert!(
            load_cell_ridge_artifact_v2(
                &wrong_pin, &owner, &candidate, snapshot, payload, /*now*/ 20,
            )
            .is_err()
        );

        let mut withdrawals = owner.withdrawal_registry().clone();
        checked(withdrawals.append(DatasetWithdrawalNoticeV1 {
            notice_id: id("withdraw-bound-source"),
            dataset_digest: withdrawn,
            source_tombstone_digest: d("tombstone"),
            authority_id: id("authority"),
            credential_chain_digest: d("credential"),
            signing_key_digest: d("withdrawal key"),
            authority_epoch: 1,
            issued_at: 21,
        }));
        checked(owner.install_withdrawal_frontier(withdrawals));
        assert!(matches!(
            loaded.with_head(&owner, /*now*/ 21, |_| panic!("withdrawn source")),
            Err(CellRidgeArtifactErrorV1::Manifest(
                ArtifactClosureError::WithdrawnDataset
            ))
        ));
        assert!(matches!(
            loaded.with_head(&owner, /*now*/ 20, |_| panic!("closed consumer")),
            Err(CellRidgeArtifactErrorV1::Binding("consumer closed"))
        ));
        config.withdrawal_registry = owner.withdrawal_registry().clone();
        config.now = 21;
        drop(owner);
        let mut owner = checked(LearningArtifactOwnerService::open(config.clone()));
        let (snapshot, payload) = files(&config, &owner, &candidate);
        assert!(matches!(
            load_cell_ridge_artifact_v2(
                &pin, &owner, &candidate, snapshot, payload, /*now*/ 21,
            ),
            Err(CellRidgeArtifactErrorV1::Manifest(
                ArtifactClosureError::WithdrawnDataset
            ))
        ));
        assert_eq!(
            checked(artifact.acknowledged_receipt(&owner, &candidate)),
            Some(receipt.clone())
        );
        assert_eq!(
            checked(publish_cell_ridge_artifact_v2(
                &artifact, &mut owner, candidate,
            )),
            receipt
        );
    }
}

#[test]
fn row_manifest_and_source_substitution_reject_without_publication() {
    let (prior, artifact) = fitted_v2();
    let pin = artifact.pin().clone();
    let directory = checked(tempfile::tempdir());
    let key = SigningKey::from_bytes(&[42; 32]);
    let config = configuration(directory.path(), &key);
    let mut owner = checked(LearningArtifactOwnerService::open(config.clone()));
    let parent = request(
        &owner,
        &config,
        &key,
        pin.numerical.parent_manifest.manifest.clone(),
        encode_cell_head_payload_v1(&prior),
        /*sequence*/ 1,
    );
    checked(owner.publish(parent));
    for sources in [
        checked(CellRidgeRowSourcesV1::new(
            pin.numerical.update.dataset_digest,
            d("different row manifest"),
            pin.row_sources.source_dataset_digests().to_vec(),
        )),
        checked(CellRidgeRowSourcesV1::new(
            pin.numerical.update.dataset_digest,
            pin.row_sources.row_manifest_digest(),
            vec![d("different source")],
        )),
    ] {
        let changed = CellRidgeArtifactPinV2 {
            numerical: pin.numerical.clone(),
            row_sources: sources,
        };
        let candidate = request(
            &owner,
            &config,
            &key,
            manifest_v2(&prior, &changed, artifact.payload()),
            artifact.payload().to_vec(),
            /*sequence*/ 2,
        );
        let before = owner.registry().snapshot();
        assert!(artifact.acknowledged_receipt(&owner, &candidate).is_err());
        assert!(publish_cell_ridge_artifact_v2(&artifact, &mut owner, candidate).is_err());
        assert_eq!(owner.registry().snapshot(), before);
    }
}

#[test]
fn row_binding_canonicalizes_sources_and_bounds_the_complete_union() {
    let (_, errors) = fitted_candidate(
        /*generation*/ 1,
        vec![d("ancestor")],
        |learner, update, parent| {
            let canonical = checked(CellRidgeRowSourcesV1::new(
                update.dataset_digest,
                d("rows"),
                vec![d("a"), d("b"), d("a")],
            ));
            assert_eq!(
                canonical,
                checked(CellRidgeRowSourcesV1::new(
                    update.dataset_digest,
                    d("rows"),
                    vec![d("b"), d("a")],
                ))
            );
            assert!(
                CellRidgeRowSourcesV1::new(update.dataset_digest, d("rows"), vec![Digest32::ZERO],)
                    .is_err()
            );
            [
                checked(CellRidgeRowSourcesV1::new(
                    d("different numerical snapshot"),
                    d("rows"),
                    vec![d("a")],
                )),
                checked(CellRidgeRowSourcesV1::new(
                    update.dataset_digest,
                    d("rows"),
                    (0..64).map(|index| d(&format!("source-{index}"))).collect(),
                )),
            ]
            .into_iter()
            .map(|sources| {
                match CellRidgeArtifactV2::from_learner(learner, update, parent.clone(), sources) {
                    Err(CellRidgeArtifactErrorV1::Binding(reason)) => reason,
                    _ => panic!("mismatched snapshot or oversized source union must reject"),
                }
            })
            .collect::<Vec<_>>()
        },
    );
    assert_eq!(errors, vec!["row numerical snapshot", "row source union"]);
}
