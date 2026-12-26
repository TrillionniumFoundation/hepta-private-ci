//! Real-owner fixed-anchor pending-state accumulation and cold reconstruction.
use super::*;
use codex_hepta_agentd::CurrentPublishedRidgeParent;
use codex_hepta_agentd::FixedAnchorRidgeCheckpointV1;
use codex_hepta_agentd::FixedAnchorRidgeStateV1;
use codex_hepta_agentd::SharedRidgeSourceBatchV2;
use codex_hepta_neuron::fit_cell_head_ridge_v1;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::Write;

async fn pending(
    ready: &mut Ready,
) -> (
    CurrentPublishedRidgeParent,
    FixedAnchorRidgeStateV1,
    SharedRidgeSourceBatchV2,
) {
    let mut body = fixture::content();
    ready.append_equal_decision("third", &mut body);
    let (source, _) = ready.wrapper("pending-new-source", &body).await;
    let batch = ready.batch(&source, freeze(&ready.experiment.owner, "pending-new-rows"));
    let mut parent = ready.parent().await;
    let state = ready
        .host
        .prepare_fixed_anchor_ridge_state_v1(
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            std::slice::from_ref(&batch),
            /*now*/ 50,
        )
        .await
        .unwrap();
    (parent, state, batch)
}

fn staged(bytes: &[u8]) -> File {
    let mut file = tempfile::tempfile().unwrap();
    file.write_all(bytes).unwrap();
    file.rewind().unwrap();
    file
}

#[tokio::test]
async fn cumulative_unique_rows_match_whole_batch_under_original_anchor() {
    let mut ready = Ready::new(/*parent_expires_at*/ 500).await;
    let (mut parent, mut incremental, first) = pending(&mut ready).await;
    let before = ready.owner.registry().snapshot();
    let mut body = fixture::content();
    body["observations"]
        .as_array_mut()
        .unwrap()
        .push(serde_json::json!({
            "decision_record_id": "third.decision", "features_q24": [-fixture::Q, 0, 0],
        }));
    ready.append_equal_decision("fourth", &mut body);
    let (source, _) = ready.wrapper("second-pending-source", &body).await;
    let second = ready.batch(&source, freeze(&ready.experiment.owner, "four-rows"));
    ready
        .host
        .extend_fixed_anchor_ridge_state_v1(
            &mut incremental,
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            std::slice::from_ref(&second),
            /*now*/ 50,
        )
        .await
        .unwrap();
    let batch = ready
        .host
        .prepare_fixed_anchor_ridge_state_v1(
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            &[second.clone(), first],
            /*now*/ 50,
        )
        .await
        .unwrap();
    assert_eq!(incremental.snapshot().unwrap(), batch.snapshot().unwrap());
    let snapshot = incremental.snapshot().unwrap().clone();
    assert_eq!(snapshot.anchor, fixture::profile().prior_head().unwrap());
    assert_eq!(
        (
            snapshot.statistics.contract().generation.get(),
            parent.generation().get()
        ),
        (1, 2)
    );
    assert_eq!(
        (snapshot.members.len(), snapshot.statistics.sample_count()),
        (4, 4)
    );
    assert!(
        parent
            .source_dataset_digests()
            .iter()
            .all(|source| snapshot.source_dataset_digests.contains(source))
    );
    let regularization = fixture::profile().regularization_q24();
    let incremental_fit =
        fit_cell_head_ridge_v1(&snapshot.statistics, &snapshot.anchor, regularization).unwrap();
    let bulk = batch.snapshot().unwrap();
    let bulk_fit = fit_cell_head_ridge_v1(&bulk.statistics, &bulk.anchor, regularization).unwrap();
    assert_eq!(incremental_fit.head, bulk_fit.head);
    assert_eq!(
        incremental_fit.exact_normal_residual_q72,
        bulk_fit.exact_normal_residual_q72
    );
    ready
        .host
        .extend_fixed_anchor_ridge_state_v1(
            &mut incremental,
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            &[second],
            /*now*/ 50,
        )
        .await
        .unwrap();
    assert_eq!(incremental.snapshot().unwrap(), &snapshot);
    assert_eq!(ready.owner.registry().snapshot(), before);
}

#[tokio::test]
async fn checkpoint_reopens_real_owners_and_restores_exact_members_and_moments() {
    let mut ready = Ready::new(/*parent_expires_at*/ 500).await;
    let (mut parent, mut state, _) = pending(&mut ready).await;
    let expected = state.snapshot().unwrap().clone();
    let file = tempfile::tempfile().unwrap();
    let identity = ready
        .host
        .write_fixed_anchor_ridge_state_v1(
            &mut state,
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            file.try_clone().unwrap(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    drop(state);
    drop(parent);
    let Ready {
        _root,
        store,
        memory_owner,
        current,
        experiment,
        host: old_host,
        publication,
        owner,
        request,
        pin,
    } = ready;
    drop(owner);
    drop(old_host);
    drop(store);
    let store = reopen(&_root, &current).await;
    let new_host = host(store.clone(), &current);
    let owner = LearningArtifactOwnerService::open(publication.config.clone()).unwrap();
    let Experiment {
        _files,
        owner: ledger,
        dataset,
        records,
        signed,
    } = experiment;
    let frontier = ledger.witness_frontier().unwrap();
    drop(ledger);
    let experiment = Experiment {
        owner: _files.recover_writer(/*limit*/ 64, frontier),
        _files,
        dataset,
        records,
        signed,
    };
    let ready = Ready {
        _root,
        store,
        memory_owner,
        current,
        experiment,
        host: new_host,
        publication,
        owner,
        request,
        pin,
    };
    let mut parent = ready.parent().await;
    let restored = ready
        .host
        .load_fixed_anchor_ridge_state_v1(
            file,
            &identity,
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    assert_eq!(restored.snapshot().unwrap(), &expected);
}

#[tokio::test]
async fn changed_checkpoint_identity_or_rehashed_numeric_claim_is_rejected() {
    let mut ready = Ready::new(/*parent_expires_at*/ 500).await;
    let (mut parent, mut state, _) = pending(&mut ready).await;
    let mut file = tempfile::tempfile().unwrap();
    let identity = ready
        .host
        .write_fixed_anchor_ridge_state_v1(
            &mut state,
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            file.try_clone().unwrap(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    file.rewind().unwrap();
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes).unwrap();
    *bytes.last_mut().unwrap() ^= 1;
    assert!(
        ready
            .host
            .load_fixed_anchor_ridge_state_v1(
                staged(&bytes),
                &identity,
                &mut parent,
                &ready.experiment.owner,
                &ready.owner,
                /*now*/ 50,
            )
            .await
            .is_err()
    );
    let changed_identity = FixedAnchorRidgeCheckpointV1 {
        bytes_digest: Digest32::of_bytes(&bytes),
        byte_count: bytes.len() as u64,
    };
    assert!(matches!(
        ready
            .host
            .load_fixed_anchor_ridge_state_v1(
                staged(&bytes),
                &changed_identity,
                &mut parent,
                &ready.experiment.owner,
                &ready.owner,
                /*now*/ 50,
            )
            .await,
        Err(SharedRidgeCellErrorV1::Binding(
            "fixed-anchor checkpoint reconstruction"
        ))
    ));
}

#[tokio::test]
async fn correction_of_only_new_source_closes_state_while_g2_parent_remains_current() {
    let mut ready = Ready::new(/*parent_expires_at*/ 500).await;
    let (mut parent, mut state, _) = pending(&mut ready).await;
    let file = tempfile::tempfile().unwrap();
    let identity = ready
        .host
        .write_fixed_anchor_ridge_state_v1(
            &mut state,
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            file.try_clone().unwrap(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    let mut correction = outcome(
        "third.corrected",
        "third.corrected.outcome",
        Some("third.outcome"),
        /*value*/ 1,
    );
    correction.episode_id = id("third.episode");
    let ledger = &mut ready.experiment.owner;
    let evidence = sign(
        ledger.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&correction),
    );
    let head = ledger.witness_frontier().unwrap().anchor.chain_digest;
    ledger
        .append_outcome(head, correction, &evidence, /*now*/ 50)
        .unwrap();
    let mut fresh_parent = ready.parent().await;
    assert_eq!(fresh_parent.head_digest(), parent.head_digest());
    assert!(
        ready
            .host
            .extend_fixed_anchor_ridge_state_v1(
                &mut state,
                &mut parent,
                &ready.experiment.owner,
                &ready.owner,
                &[],
                /*now*/ 50,
            )
            .await
            .is_err()
    );
    assert!(state.snapshot().is_err());
    assert!(
        ready
            .host
            .load_fixed_anchor_ridge_state_v1(
                file,
                &identity,
                &mut fresh_parent,
                &ready.experiment.owner,
                &ready.owner,
                /*now*/ 50,
            )
            .await
            .is_err()
    );
}

#[tokio::test]
async fn original_parent_withdrawal_blocks_checkpoint_append_and_restore() {
    let mut ready = Ready::new(/*parent_expires_at*/ 500).await;
    let (mut parent, mut state, batch) = pending(&mut ready).await;
    let mut for_write = ready
        .host
        .prepare_fixed_anchor_ridge_state_v1(
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            &[batch],
            /*now*/ 50,
        )
        .await
        .unwrap();
    let file = tempfile::tempfile().unwrap();
    let identity = ready
        .host
        .write_fixed_anchor_ridge_state_v1(
            &mut state,
            &mut parent,
            &ready.experiment.owner,
            &ready.owner,
            file.try_clone().unwrap(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    let mut restore_parent = ready.parent().await;
    let ack = ready
        .owner
        .acknowledged_publication_receipt(&ready.request)
        .unwrap();
    ready
        .store
        .revoke_shared_experience(&ready.memory_owner, &ready.current)
        .await
        .unwrap();
    let empty = tempfile::tempfile().unwrap();
    assert!(
        ready
            .host
            .write_fixed_anchor_ridge_state_v1(
                &mut for_write,
                &mut parent,
                &ready.experiment.owner,
                &ready.owner,
                empty.try_clone().unwrap(),
                /*now*/ 50,
            )
            .await
            .is_err()
    );
    assert_eq!(empty.metadata().unwrap().len(), 0);
    assert!(for_write.snapshot().is_err());
    assert!(
        ready
            .host
            .extend_fixed_anchor_ridge_state_v1(
                &mut state,
                &mut parent,
                &ready.experiment.owner,
                &ready.owner,
                &[],
                /*now*/ 50,
            )
            .await
            .is_err()
    );
    assert!(state.snapshot().is_err());
    assert!(
        ready
            .host
            .load_fixed_anchor_ridge_state_v1(
                file,
                &identity,
                &mut restore_parent,
                &ready.experiment.owner,
                &ready.owner,
                /*now*/ 50,
            )
            .await
            .is_err()
    );
    assert_eq!(
        ready
            .owner
            .acknowledged_publication_receipt(&ready.request)
            .unwrap(),
        ack
    );
}

#[tokio::test]
async fn conflicting_existing_member_cannot_replace_cumulative_state() {
    let mut ready = Ready::new(/*parent_expires_at*/ 500).await;
    let (mut parent, mut state, _) = pending(&mut ready).await;
    let mut body = fixture::content();
    body["observations"]
        .as_array_mut()
        .unwrap()
        .push(serde_json::json!({
            "decision_record_id": "third.decision", "features_q24": [fixture::Q, 0, 0],
        }));
    let (source, _) = ready.wrapper("conflicting-pending-source", &body).await;
    let batch = ready.batch(
        &source,
        freeze(&ready.experiment.owner, "conflicting-pending-rows"),
    );
    assert!(matches!(
        ready
            .host
            .extend_fixed_anchor_ridge_state_v1(
                &mut state,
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
        state.snapshot(),
        Err(SharedRidgeCellErrorV1::Binding("fixed-anchor state closed"))
    ));
}

#[tokio::test]
async fn fresh_equal_parent_in_other_real_ledger_cannot_migrate_pending_state() {
    let ready = Ready::new(/*parent_expires_at*/ 500).await;
    let mut original_parent = ready.parent().await;
    let mut state = ready
        .host
        .prepare_fixed_anchor_ridge_state_v1(
            &mut original_parent,
            &ready.experiment.owner,
            &ready.owner,
            &[],
            /*now*/ 50,
        )
        .await
        .unwrap();
    let original = state.snapshot().unwrap().clone();
    let registry_before = ready.owner.registry().snapshot();
    let files = Fixture::new();
    let binding = digest("fixed-anchor-other-durable-ledger");
    let backend = DurableLedger::create(files.file("ledger"), binding, /*limit*/ 64).unwrap();
    let witness = LedgerWitnessStore::create(files.file("witness"), binding).unwrap();
    let (root, distribution) = support::signed_trust_fixture();
    let trust = activate_learning_trust(&root, distribution, None, /*now*/ 50).unwrap();
    let mut other = LedgerWriter::from_durable(
        backend,
        witness,
        trust,
        &files.directory(),
        &files.directory(),
    )
    .unwrap();
    // Reconstruct the same signed fixture facts through normal owner append
    // calls. Neither the durable binding nor a parent capability is fabricated.
    for (label, action) in [("first", "read"), ("second", "abstain")] {
        let mut request = decision();
        request.record_id = id(&format!("{label}.decision"));
        request.episode_id = id(&format!("{label}.episode"));
        request.selected_candidate_id = id(action);
        let evidence = sign(
            other.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&request).unwrap(),
        );
        let head = other.witness_frontier().unwrap().anchor.chain_digest;
        let receipt = other
            .append_decision(head, request, &evidence, /*now*/ 50)
            .unwrap();
        let mut result = outcome(
            &format!("{label}.result"),
            &format!("{label}.outcome"),
            None,
            /*value*/ 0,
        );
        result.episode_id = id(&format!("{label}.episode"));
        let evidence = sign(
            other.verifier(),
            "observer",
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&result),
        );
        other
            .append_outcome(receipt.chain_digest, result, &evidence, /*now*/ 50)
            .unwrap();
    }
    assert_ne!(
        ready.experiment.owner.binding_digest(),
        other.binding_digest()
    );
    assert_eq!(
        other.records().unwrap(),
        ready.experiment.owner.records().unwrap()
    );
    assert_eq!(
        other.witness_frontier().unwrap().anchor.chain_digest,
        ready
            .experiment
            .owner
            .witness_frontier()
            .unwrap()
            .anchor
            .chain_digest,
    );
    let records: Vec<_> = other
        .read_dataset_records(&ready.experiment.dataset, /*now*/ 50)
        .unwrap()
        .into_iter()
        .cloned()
        .collect();
    assert_eq!(records, ready.experiment.records);
    let (snapshot, payload) = ready
        .publication
        .parameter_files(&ready.owner, &ready.request);
    let mut other_parent = ready
        .host
        .read_current_published_ridge_parent(
            &ready.pin,
            &other,
            &ready.owner,
            &ready.request,
            snapshot,
            payload,
            /*now*/ 50,
        )
        .await
        .unwrap();
    let independent = ready
        .host
        .prepare_fixed_anchor_ridge_state_v1(
            &mut other_parent,
            &other,
            &ready.owner,
            &[],
            /*now*/ 50,
        )
        .await
        .unwrap();
    let other_snapshot = independent.snapshot().unwrap();
    assert_eq!(
        other_snapshot.parent_head_digest,
        original.parent_head_digest
    );
    assert_eq!(other_snapshot.statistics, original.statistics);
    assert_eq!(other_snapshot.members, original.members);
    assert_ne!(
        other_snapshot.member_index_digest,
        original.member_index_digest
    );
    assert!(matches!(
        ready
            .host
            .extend_fixed_anchor_ridge_state_v1(
                &mut state,
                &mut other_parent,
                &other,
                &ready.owner,
                &[],
                /*now*/ 50,
            )
            .await,
        Err(SharedRidgeCellErrorV1::Binding(
            "fixed-anchor original row scope"
        ))
    ));
    assert!(matches!(
        state.snapshot(),
        Err(SharedRidgeCellErrorV1::Binding("fixed-anchor state closed"))
    ));
    assert!(matches!(
        ready
            .host
            .prepare_fixed_anchor_ridge_state_v1(
                &mut other_parent,
                &other,
                &ready.owner,
                &[],
                /*now*/ 50,
            )
            .await,
        Err(SharedRidgeCellErrorV1::Binding("published parent closed"))
    ));
    assert_eq!(ready.owner.registry().snapshot(), registry_before);
}
