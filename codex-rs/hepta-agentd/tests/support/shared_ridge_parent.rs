//! Published-parent identity and source closure through actual durable owners.
use super::*;
use codex_hepta_agentd::SharedRidgeContinuationOutcomeV2;
use codex_hepta_intelligence::CellRidgeRowSourcesV1;

#[path = "shared_ridge_parent_fixture.rs"]
mod parent_fixture;
use parent_fixture::Ready;

#[tokio::test]
async fn cold_published_payload_and_original_ancestry_are_required() {
    let ready = Ready::new(/*parent_expires_at*/ 500).await;
    let parent = ready.parent().await;
    assert_eq!(
        (
            parent.artifact_id(),
            parent.head_digest(),
            parent.generation().get(),
            parent.source_dataset_digests()
        ),
        (
            &ready.pin.artifact.numerical.update.proposal_id,
            ready.pin.artifact.numerical.head_digest,
            2,
            ready
                .request
                .admission
                .validated_manifest
                .manifest
                .source_dataset_digests
                .as_slice()
        )
    );
    let (_, mut actual_payload) = ready
        .publication
        .parameter_files(&ready.owner, &ready.request);
    let mut bytes = Vec::new();
    std::io::Read::read_to_end(&mut actual_payload, &mut bytes).unwrap();
    assert_eq!(bytes, ready.request.payload);
    let before = ready.owner.registry().snapshot();
    let (snapshot, payload) = ready
        .publication
        .parameter_files(&ready.owner, &ready.request);
    drop(payload);
    let wrong_payload = snapshot.try_clone().unwrap();
    assert!(
        ready
            .host
            .read_current_published_ridge_parent(
                &ready.pin,
                &ready.experiment.owner,
                &ready.owner,
                &ready.request,
                snapshot,
                wrong_payload,
                /*now*/ 50,
            )
            .await
            .is_err()
    );
    let mut omitted = ready.pin.clone();
    omitted.artifact.row_sources = CellRidgeRowSourcesV1::new(
        omitted.artifact.row_sources.numerical_snapshot_digest(),
        omitted.artifact.row_sources.row_manifest_digest(),
        vec![ready.experiment.dataset.snapshot.dataset_digest],
    )
    .unwrap();
    let (snapshot, payload) = ready
        .publication
        .parameter_files(&ready.owner, &ready.request);
    assert!(matches!(
        ready
            .host
            .read_current_published_ridge_parent(
                &omitted,
                &ready.experiment.owner,
                &ready.owner,
                &ready.request,
                snapshot,
                payload,
                /*now*/ 50,
            )
            .await,
        Err(SharedRidgeCellErrorV1::Binding(
            "cold source/row/Cell binding"
        ))
    ));
    let prepared = prepare(&ready.host, &ready.experiment, &ready.current).await;
    let (state, mut plan) = fixture::plan(&prepared, &fixture::profile(), &ready.current);
    plan.parent_manifest = ready.request.admission.validated_manifest.clone();
    assert!(matches!(
        ready
            .host
            .fit_ridge(
                prepared,
                &ready.experiment.owner,
                &state,
                plan,
                /*now*/ 50,
            )
            .await,
        Err(SharedRidgeCellErrorV1::Binding("fixed initial parent"))
    ));
    assert_eq!(ready.owner.registry().snapshot(), before);
}

#[tokio::test]
async fn overlapping_snapshot_and_renewed_wrapper_do_not_create_rows() {
    let ready = Ready::new(/*parent_expires_at*/ 500).await;
    let mut parent = ready.parent().await;
    let (wrapper, mut grant) = ready.wrapper("overlap", &fixture::content()).await;
    let dataset = freeze(&ready.experiment.owner, "overlapping.snapshot");
    let before = ready.owner.registry().snapshot();
    let batch = ready.batch(&wrapper, dataset.clone());
    assert!(matches!(
        ready
            .host
            .prepare_ridge_continuation_sources_v2(
                &mut parent,
                &ready.experiment.owner,
                &ready.owner,
                &[batch],
                /*now*/ 50,
            )
            .await
            .unwrap(),
        SharedRidgeContinuationOutcomeV2::NoUpdate
    ));
    grant.expires_at_unix_seconds -= 10;
    let renewed = ready
        .store
        .grant_shared_experience(&ready.memory_owner, &grant, wrapper.policy_revision())
        .await
        .unwrap();
    let batch = ready.batch(&renewed, dataset);
    assert!(matches!(
        ready
            .host
            .prepare_ridge_continuation_sources_v2(
                &mut parent,
                &ready.experiment.owner,
                &ready.owner,
                &[batch],
                /*now*/ 50,
            )
            .await
            .unwrap(),
        SharedRidgeContinuationOutcomeV2::NoUpdate
    ));
    assert_eq!(ready.owner.registry().snapshot(), before);
}

#[tokio::test]
async fn equal_values_from_distinct_decisions_remain_unique_and_union_is_canonical() {
    let mut ready = Ready::new(/*parent_expires_at*/ 500).await;
    let mut body = fixture::content();
    ready.append_equal_decision("third", &mut body);
    ready.append_equal_decision("fourth", &mut body);
    let dataset = freeze(&ready.experiment.owner, "extended.snapshot");
    let (first, _) = ready.wrapper("first-wrapper", &body).await;
    let (second, _) = ready.wrapper("second-wrapper", &body).await;
    let mut batches = vec![
        ready.batch(&first, dataset.clone()),
        ready.batch(&second, dataset),
    ];
    let mut parent = ready.parent().await;
    let SharedRidgeContinuationOutcomeV2::Prepared(mut compiled) = ready
        .host
        .prepare_ridge_continuation_sources_v2(
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            &batches,
            /*now*/ 50,
        )
        .await
        .unwrap()
    else {
        panic!("two new Decision instances required")
    };
    let summary = compiled.summary().clone();
    assert_eq!(
        (
            summary.historical_rows,
            summary.new_rows,
            summary.total_rows,
            summary.retained_sources
        ),
        (2, 2, 4, 3)
    );
    batches.reverse();
    let SharedRidgeContinuationOutcomeV2::Prepared(reversed) = ready
        .host
        .prepare_ridge_continuation_sources_v2(
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            &batches,
            /*now*/ 50,
        )
        .await
        .unwrap()
    else {
        panic!("reordered batches remain nonempty")
    };
    assert_eq!(reversed.summary(), &summary);
    ready
        .host
        .revalidate_ridge_continuation_sources_v2(
            &mut compiled,
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    ready
        .store
        .revoke_shared_experience(&ready.memory_owner, &second)
        .await
        .unwrap();
    assert!(
        ready
            .host
            .revalidate_ridge_continuation_sources_v2(
                &mut compiled,
                &mut parent,
                &ready.experiment.owner,
                &ready.owner,
                /*now*/ 50,
            )
            .await
            .is_err()
    );
    assert!(matches!(
        ready
            .host
            .revalidate_ridge_continuation_sources_v2(
                &mut compiled,
                &mut parent,
                &ready.experiment.owner,
                &ready.owner,
                /*now*/ 50,
            )
            .await,
        Err(SharedRidgeCellErrorV1::Binding(
            "continuation sources closed"
        ))
    ));
}

#[tokio::test]
async fn conflicting_same_member_rejects_and_cannot_reuse_parent_consumer() {
    let ready = Ready::new(/*parent_expires_at*/ 500).await;
    let mut parent = ready.parent().await;
    let mut body = fixture::content();
    body["observations"][0]["features_q24"][0] = serde_json::json!(fixture::Q);
    let (source, _) = ready.wrapper("conflicting-wrapper", &body).await;
    let batch = ready.batch(
        &source,
        freeze(&ready.experiment.owner, "conflicting.snapshot"),
    );
    assert!(matches!(
        ready
            .host
            .prepare_ridge_continuation_sources_v2(
                &mut parent,
                &ready.experiment.owner,
                &ready.owner,
                &[batch],
                /*now*/ 50,
            )
            .await,
        Err(SharedRidgeCellErrorV1::Binding("conflicting Decision row"))
    ));
    assert!(matches!(
        ready
            .host
            .prepare_ridge_continuation_sources_v2(
                &mut parent,
                &ready.experiment.owner,
                &ready.owner,
                &[],
                /*now*/ 50,
            )
            .await,
        Err(SharedRidgeCellErrorV1::Binding("published parent closed"))
    ));
}

#[tokio::test]
async fn old_memory_ledger_and_artifact_revocation_propagate_to_the_parent() {
    for scenario in ["memory", "correction", "unlearning", "artifact"] {
        let mut ready = Ready::new(/*parent_expires_at*/ 500).await;
        let mut body = fixture::content();
        ready.append_equal_decision("third", &mut body);
        let (source, _) = ready.wrapper("still-current-new-source", &body).await;
        let batch = ready.batch(&source, freeze(&ready.experiment.owner, "new-rows"));
        let mut parent = ready.parent().await;
        let ack = ready
            .owner
            .acknowledged_publication_receipt(&ready.request)
            .unwrap();
        match scenario {
            "memory" => {
                ready
                    .store
                    .revoke_shared_experience(&ready.memory_owner, &ready.current)
                    .await
                    .unwrap();
            }
            "correction" => {
                let mut correction = outcome(
                    "first.corrected",
                    "first.corrected.outcome",
                    Some("first.outcome"),
                    /*value*/ 1,
                );
                correction.episode_id = id("first.episode");
                let owner = &mut ready.experiment.owner;
                let evidence = sign(
                    owner.verifier(),
                    "observer",
                    LearningEvidenceRoleV1::Observer,
                    &outcome_signing_payload_v2(&correction),
                );
                let head = owner.witness_frontier().unwrap().anchor.chain_digest;
                owner
                    .append_outcome(head, correction, &evidence, /*now*/ 50)
                    .unwrap();
            }
            "unlearning" => {
                let request = UnlearningLineageRequestV1 {
                    record_id: id("withdraw-first"),
                    lineage_id: id("parent-unlearning"),
                    source_record_id: id("first.decision"),
                    dataset_snapshot_id: ready.experiment.dataset.snapshot.snapshot_id.clone(),
                    dataset_digest: ready.experiment.dataset.snapshot.dataset_digest,
                    artifact_id: parent.artifact_id().clone(),
                    reason_digest: digest("withdrawal"),
                };
                let owner = &mut ready.experiment.owner;
                let evidence = sign(
                    owner.verifier(),
                    "privacy-owner",
                    LearningEvidenceRoleV1::UnlearningAuthority,
                    &unlearning_signing_payload_v1(&request),
                );
                let head = owner.witness_frontier().unwrap().anchor.chain_digest;
                owner
                    .append_unlearning(
                        head,
                        request,
                        &ready.experiment.dataset,
                        &evidence,
                        /*now*/ 50,
                    )
                    .unwrap();
            }
            "artifact" => {
                let mut withdrawals = ready.owner.withdrawal_registry().clone();
                withdrawals
                    .append(DatasetWithdrawalNoticeV1 {
                        notice_id: id("withdraw-parent-source"),
                        dataset_digest: ready.experiment.dataset.snapshot.dataset_digest,
                        source_tombstone_digest: digest("source-withdrawal"),
                        authority_id: id("dataset-authority"),
                        credential_chain_digest: digest("withdrawal-credential"),
                        signing_key_digest: digest("withdrawal-key"),
                        authority_epoch: 1,
                        issued_at: 50,
                    })
                    .unwrap();
                ready
                    .owner
                    .install_withdrawal_frontier(withdrawals)
                    .unwrap();
            }
            _ => unreachable!("fixed test scenarios"),
        }
        assert!(
            ready
                .host
                .prepare_ridge_continuation_sources_v2(
                    &mut parent,
                    &ready.experiment.owner,
                    &ready.owner,
                    &[batch],
                    /*now*/ 50,
                )
                .await
                .is_err(),
            "{scenario}"
        );
        assert_eq!(
            ready
                .owner
                .acknowledged_publication_receipt(&ready.request)
                .unwrap(),
            ack
        );
    }
}

#[tokio::test]
async fn ancestor_expiry_is_checked_even_when_child_manifest_remains_current() {
    let ready = Ready::new(/*parent_expires_at*/ 60).await;
    assert_eq!(
        ready
            .request
            .admission
            .validated_manifest
            .manifest
            .expires_at,
        500
    );
    let (snapshot, payload) = ready
        .publication
        .parameter_files(&ready.owner, &ready.request);
    assert!(matches!(
        ready
            .host
            .read_current_published_ridge_parent(
                &ready.pin,
                &ready.experiment.owner,
                &ready.owner,
                &ready.request,
                snapshot,
                payload,
                /*now*/ 70,
            )
            .await,
        Err(SharedRidgeCellErrorV1::Manifest(_))
    ));
}

#[tokio::test]
async fn other_real_ledger_storage_binding_cannot_reuse_a_parent() {
    let ready = Ready::new(/*parent_expires_at*/ 500).await;
    let mut parent = ready.parent().await;
    let files = Fixture::new();
    let binding = digest("different-durable-ledger");
    let backend = DurableLedger::create(files.file("ledger"), binding, /*limit*/ 64).unwrap();
    let witness = LedgerWitnessStore::create(files.file("witness"), binding).unwrap();
    let (root, signed) = support::signed_trust_fixture();
    let previous = None;
    let trust = activate_learning_trust(&root, signed, previous, /*now*/ 50).unwrap();
    let other = LedgerWriter::from_durable(
        backend,
        witness,
        trust,
        &files.directory(),
        &files.directory(),
    )
    .unwrap();
    assert_ne!(
        ready.experiment.owner.binding_digest(),
        other.binding_digest()
    );
    assert!(matches!(
        ready
            .host
            .prepare_ridge_continuation_sources_v2(
                &mut parent,
                &other,
                &ready.owner,
                &[],
                /*now*/ 50,
            )
            .await,
        Err(SharedRidgeCellErrorV1::Binding("parent Ledger owner/scope"))
    ));
}

#[tokio::test]
async fn exact_64_dependency_boundary_retains_every_old_source() {
    let mut ready = Ready::new(/*parent_expires_at*/ 500).await;
    let mut body = fixture::content();
    ready.append_equal_decision("third", &mut body);
    let mut batches = Vec::new();
    for index in 0..31 {
        let name = format!("source-{index}");
        let (source, _) = ready.wrapper(&name, &body).await;
        batches.push(ready.batch(&source, freeze(&ready.experiment.owner, &name)));
    }
    let mut parent = ready.parent().await;
    let SharedRidgeContinuationOutcomeV2::Prepared(compiled) = ready
        .host
        .prepare_ridge_continuation_sources_v2(
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            &batches[..30],
            /*now*/ 50,
        )
        .await
        .unwrap()
    else {
        panic!("one new row required")
    };
    assert_eq!(
        (
            compiled.summary().new_rows,
            compiled.summary().retained_sources,
            compiled.summary().source_dataset_digests.len()
        ),
        (1, 31, 64)
    );
    assert!(
        parent
            .source_dataset_digests()
            .iter()
            .all(|source| compiled.summary().source_dataset_digests.contains(source))
    );
    assert!(matches!(
        ready
            .host
            .prepare_ridge_continuation_sources_v2(
                &mut parent,
                &ready.experiment.owner,
                &ready.owner,
                &batches,
                /*now*/ 50,
            )
            .await,
        Err(SharedRidgeCellErrorV1::Binding(
            "continuation 64-source union"
        ))
    ));
}

#[path = "shared_ridge_fixed_anchor.rs"]
mod fixed_anchor;

#[path = "shared_ridge_descendant.rs"]
mod descendant;

#[path = "shared_ridge_readout.rs"]
mod readout;
