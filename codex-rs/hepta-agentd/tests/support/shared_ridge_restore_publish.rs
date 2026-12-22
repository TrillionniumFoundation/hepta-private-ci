//! A-process publication and pre-publication restore sidecar fixture.

use super::*;

fn assert_request_equal(
    a: &LearningArtifactPublishRequestV1,
    b: &LearningArtifactPublishRequestV1,
) {
    assert_eq!(
        (
            &a.operation_id,
            &a.admission,
            &a.payload,
            &a.signed_current_head,
            a.expected_registry_predecessor_head,
            a.now
        ),
        (
            &b.operation_id,
            &b.admission,
            &b.payload,
            &b.signed_current_head,
            b.expected_registry_predecessor_head,
            b.now
        )
    );
}

fn codec_controls(root: &Path, bytes: &[u8]) {
    const HEADER: &[u8] = b"hepta.shared-ridge.restore\0\x01\x02";
    for end in [
        0,
        HEADER.len() - 1,
        HEADER.len(),
        HEADER.len() + 4,
        bytes.len() - 1,
    ] {
        assert!(decode_shared_ridge_restore_v1(&bytes[..end]).is_err());
    }
    let mut wrong = bytes.to_vec();
    wrong[HEADER.len() - 2] = 2;
    assert!(decode_shared_ridge_restore_v1(&wrong).is_err());
    let mut wrong = bytes.to_vec();
    wrong.extend_from_slice(&[0]);
    assert!(decode_shared_ridge_restore_v1(&wrong).is_err());
    let mut wrong = bytes.to_vec();
    wrong[HEADER.len()..HEADER.len() + 4].copy_from_slice(&u32::MAX.to_be_bytes());
    assert!(decode_shared_ridge_restore_v1(&wrong).is_err());

    // Public V1 layout: policy String, snapshot_id String, two digests,
    // two u64 frontiers, then the source_record_digests Vec count.
    let mut count_at = HEADER.len();
    for _ in 0..2 {
        let length = u32::from_be_bytes(bytes[count_at..count_at + 4].try_into().unwrap());
        count_at += 4 + length as usize;
    }
    count_at += 32 + 32 + 8 + 8;
    let original_count = u32::from_be_bytes(bytes[count_at..count_at + 4].try_into().unwrap());
    assert!((1..=4096).contains(&original_count));
    let mut wrong_count = bytes.to_vec();
    wrong_count[count_at..count_at + 4].copy_from_slice(&4097_u32.to_be_bytes());
    assert!(decode_shared_ridge_restore_v1(&wrong_count).is_err());

    let oversized = root.join("oversized.restore");
    File::create(&oversized)
        .unwrap()
        .set_len(MAX_SHARED_RIDGE_RESTORE_BYTES_V1 as u64 + 1)
        .unwrap();
    assert!(read_shared_ridge_restore_v1(File::open(oversized).unwrap()).is_err());
}

pub(super) async fn publish_process(root: &Path, scenario: &str) {
    let Source {
        _root,
        store,
        owner: memory_owner,
        current,
        ..
    } = source_with_scope(
        OWNER_ID,
        &fixture::content().to_string(),
        &fixture::profile().parameter_scope().unwrap(),
    )
    .await;
    let mut experiment = Experiment::new_with_actions(&current, ["read", "abstain"]);
    let store = Arc::new(store);
    let host = restore_host(store.clone());
    let prepared = host
        .prepare_ridge(
            current.policy_id(),
            &experiment.owner,
            &experiment.dataset,
            fixture::profile(),
            experiment.signed.clone(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    let (_, mut plan) = fixture::plan(&prepared, &fixture::profile(), &current);
    // Non-default nested fields make complete definition retention observable.
    plan.definition.native.inhibition.push(InhibitoryEdge {
        source: 0,
        target: 1,
        weight_q24: fixture::Q / 4,
    });
    plan.definition.runtime.native_config_digest = plan.definition.native.digest().unwrap();
    plan.definition.runtime.resource_envelope.checkpoint_bytes = 2 << 20;
    plan.definition.max_input_bytes = 8192;
    plan.update.budget.maximum_steps = 13;
    let mut state = CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 1,
    )
    .unwrap();
    state
        .admit(
            plan.update.scope.clone(),
            &plan.definition,
            plan.update.source_frontier,
            /*writer_epoch*/ 1,
        )
        .unwrap();
    let candidate = host
        .fit_ridge(prepared, &experiment.owner, &state, plan, /*now*/ 50)
        .await
        .unwrap();

    let publication = publication::PublicationFixture::new(id("ridge-trainer"));
    let mut owner = LearningArtifactOwnerService::open(publication.config.clone()).unwrap();
    let parent = publication.parameter_request(
        &owner,
        candidate.pin().numerical.parent_manifest.manifest.clone(),
        encode_cell_head_payload_v1(&fixture::profile().prior_head().unwrap()),
        /*sequence*/ 1,
    );
    owner.publish(parent).unwrap();
    let request = publication.parameter_request(
        &owner,
        fixture::child_manifest(&candidate),
        candidate.payload().to_vec(),
        /*sequence*/ 2,
    );
    let pin = candidate.restore_pin();
    assert_eq!(
        owner.acknowledged_publication_receipt(&request).unwrap(),
        None
    );
    let staged = root.join("restore.bin.staged");
    write_shared_ridge_restore_v1(
        fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&staged)
            .unwrap(),
        &pin,
        &request,
    )
    .unwrap();
    fs::rename(staged, root.join("restore.bin")).unwrap();
    let directory = ManuallyDrop::new(Fixture {
        root: root.to_path_buf(),
    })
    .directory();
    sync_directory_handle(&directory).unwrap();
    // The sidecar is durable before child publication. A failed publication
    // leaves only untrusted claims; B still requires the owner's exact ACK.
    let receipt = host
        .publish_ridge(&candidate, &experiment.owner, &mut owner, request.clone())
        .await
        .unwrap();
    let bytes = fs::read(root.join("restore.bin")).unwrap();
    let decoded = decode_shared_ridge_restore_v1(&bytes).unwrap();
    assert_eq!(decoded.pin, pin);
    let (_, mut payload) = owner_files(publication.directory.path(), &owner, &request);
    assert_request_equal(
        &decoded.publication_request(&mut payload).unwrap(),
        &request,
    );
    assert_eq!(
        encode_shared_ridge_restore_v1(&decoded.pin, &request).unwrap(),
        bytes
    );
    // The writer refuses to overwrite an existing envelope.
    assert!(
        write_shared_ridge_restore_v1(
            fs::OpenOptions::new()
                .write(true)
                .open(root.join("restore.bin"))
                .unwrap(),
            &pin,
            &request
        )
        .is_err()
    );
    codec_controls(root, &bytes);

    let mut changed = pin.clone();
    changed.artifact.numerical.update.source_frontier = digest("different-restored-frontier");
    let changed_bytes = encode_shared_ridge_restore_v1(&changed, &request).unwrap();
    assert_eq!(
        decode_shared_ridge_restore_v1(&changed_bytes).unwrap().pin,
        changed
    );
    fs::write(root.join("changed-frontier.bin"), changed_bytes).unwrap();
    let mut changed_request = request.clone();
    changed_request.operation_id = id("different-restored-operation");
    fs::write(
        root.join("changed-request.bin"),
        encode_shared_ridge_restore_v1(&pin, &changed_request).unwrap(),
    )
    .unwrap();
    let mut historical_clock = request.clone();
    historical_clock.now = 1;
    fs::write(
        root.join("changed-clock.bin"),
        encode_shared_ridge_restore_v1(&pin, &historical_clock).unwrap(),
    )
    .unwrap();

    match scenario {
        "live" => {}
        "memory_revoked" => {
            store
                .revoke_shared_experience(&memory_owner, &current)
                .await
                .unwrap();
        }
        "ledger_corrected" => {
            let mut correction = outcome(
                "first.corrected",
                "first.corrected.outcome",
                Some("first.outcome"),
                1,
            );
            correction.episode_id = id("first.episode");
            let evidence = sign(
                experiment.owner.verifier(),
                "observer",
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&correction),
            );
            let head = experiment
                .owner
                .witness_frontier()
                .unwrap()
                .anchor
                .chain_digest;
            experiment
                .owner
                .append_outcome(head, correction, &evidence, /*now*/ 50)
                .unwrap();
        }
        "ledger_unlearned" => {
            let request = UnlearningLineageRequestV1 {
                record_id: id("withdraw-first-decision"),
                lineage_id: id("restore-unlearning"),
                source_record_id: id("first.decision"),
                dataset_snapshot_id: experiment.dataset.snapshot.snapshot_id.clone(),
                dataset_digest: experiment.dataset.snapshot.dataset_digest,
                artifact_id: pin.artifact.numerical.update.proposal_id.clone(),
                reason_digest: digest("current-source-withdrawal"),
            };
            let evidence = sign(
                experiment.owner.verifier(),
                "privacy-owner",
                LearningEvidenceRoleV1::UnlearningAuthority,
                &unlearning_signing_payload_v1(&request),
            );
            let head = experiment
                .owner
                .witness_frontier()
                .unwrap()
                .anchor
                .chain_digest;
            experiment
                .owner
                .append_unlearning(
                    head,
                    request,
                    &experiment.dataset,
                    &evidence,
                    /*now*/ 50,
                )
                .unwrap();
        }
        "artifact_withdrawn" => {
            let mut withdrawals = owner.withdrawal_registry().clone();
            withdrawals
                .append(DatasetWithdrawalNoticeV1 {
                    notice_id: id("withdraw-ridge-source"),
                    dataset_digest: experiment.dataset.snapshot.dataset_digest,
                    source_tombstone_digest: digest("persisted-source-withdrawal"),
                    authority_id: id("dataset-authority"),
                    credential_chain_digest: digest("withdrawal-credential"),
                    signing_key_digest: digest("withdrawal-key"),
                    authority_epoch: 1,
                    issued_at: 50,
                })
                .unwrap();
            owner.install_withdrawal_frontier(withdrawals).unwrap();
        }
        _ => panic!("unknown restore scenario"),
    }
    let withdrawal = write_dataset_withdrawal_snapshot_beneath(
        root,
        "withdrawals.snapshot",
        owner.withdrawal_registry(),
        digest("ridge-restore-withdrawal-binding"),
    )
    .unwrap();
    sync_directory_handle(&directory).unwrap();
    assert_eq!(
        owner.acknowledged_publication_receipt(&request).unwrap(),
        Some(receipt)
    );
    let ledger_frontier = experiment.owner.witness_frontier().unwrap();
    let artifact_head = owner.registry().snapshot().head_digest;
    assert_eq!(owner.registry().records().len(), 2);

    // Parent supplies TMPDIR/TMP/TEMP, so these retained fixtures all remain
    // inside its cleanup directory. These test paths are not in the envelope.
    let memory_root = _root.keep().join("fleet").canonicalize().unwrap();
    let artifact_root = publication.directory.keep();
    let ledger_root = experiment._files.root.clone();
    assert!(memory_root.starts_with(root.canonicalize().unwrap()));
    assert!(artifact_root.starts_with(root));
    assert!(ledger_root.starts_with(root));
    fs::write(
        root.join("fixture-bootstrap.json"),
        serde_json::to_vec(&serde_json::json!({
            "memory_root": memory_root, "artifact_root": artifact_root, "ledger_root": ledger_root,
            "process_a": std::process::id(), "scenario": scenario,
            "withdrawals": {"head": withdrawal.head_digest.to_string(),
                "file": withdrawal.file_digest.to_string(), "records": withdrawal.records,
                "bytes": withdrawal.encoded_bytes},
            "ledger_frontier": ledger_frontier.anchor.sequence,
            "ledger_head": ledger_frontier.anchor.chain_digest.to_string(),
            "artifact_head": artifact_head.to_string(),
            "envelope_digest": Digest32::of_bytes(&bytes).to_string()
        }))
        .unwrap(),
    )
    .unwrap();
    // Drop every real owner before A exits; preserve only their disk files.
    drop(owner);
    drop(host);
    drop(store);
    let Experiment { _files, owner, .. } = experiment;
    drop(owner);
    std::mem::forget(_files);
}
